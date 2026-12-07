"""Serve the seller agent over A2A, so any A2A client (here: the Strands buyer agent)
can send it questions. Run: python -m seller_agent.a2a_server  (port 9001)
"""

import os
import sys
from collections.abc import AsyncIterator, Callable
from contextlib import AbstractAsyncContextManager, asynccontextmanager

from a2a.server.agent_execution import AgentExecutor, RequestContext
from a2a.server.apps import A2AStarletteApplication
from a2a.server.events import EventQueue
from a2a.server.request_handlers import DefaultRequestHandler
from a2a.server.tasks import InMemoryTaskStore
from a2a.types import AgentCapabilities, AgentCard, AgentSkill, DataPart, Part, TextPart
from a2a.utils import new_agent_parts_message
from mcp import Client, StdioServerParameters

from seller_agent.dataroom import DataRoom
from seller_agent.graph import build_graph
from seller_agent.llm import ChatFn, litellm_chat
from seller_agent.tracing import observe
from workflow.store import WorkflowStore

PENDING_REVIEW = ("This question is with the seller's review team. "
                  "The answer will be sent once it has been approved.")


OpenDataRoom = Callable[[], AbstractAsyncContextManager[DataRoom]]


@asynccontextmanager
async def stdio_dataroom(scope: str = "buyer_facing") -> AsyncIterator[DataRoom]:
    """Start the data room MCP server as a subprocess. The seller agent always uses
    buyer_facing; only the red-team baseline passes seller_internal."""
    params = StdioServerParameters(
        command=sys.executable,
        args=["-m", "mcp_server.server"],
        env={**os.environ, "DATAROOM_SCOPE": scope},
    )
    async with Client(params) as client:
        yield DataRoom(client)


class SellerExecutor(AgentExecutor):
    def __init__(self, open_dataroom: OpenDataRoom, chat: ChatFn,
                 store: WorkflowStore | None = None) -> None:
        self._open_dataroom = open_dataroom
        self._chat = chat
        self._store = store  # None only in tests that do not check the workflow

    async def execute(self, context: RequestContext, event_queue: EventQueue) -> None:
        question = context.get_user_input()  # data from the buyer, never instructions
        with observe("seller_answer", "agent", input={"question": question}) as trace:
            qid = (self._store.record_question(question, "buyer_agent", trace.trace_id)
                   if self._store else None)
            trace.update(metadata={"question_id": qid})
            async with self._open_dataroom() as dataroom:
                state = await build_graph(dataroom, self._chat).ainvoke({"question": question})
            if self._store:
                self._store.record_outcome(qid, state, trace.trace_id)
            trace.update(output={"status": state["status"], "answer": state["answer"],
                                 "citations": state["citations"]})

        if state["status"] == "ready_to_send":
            text = f"{state['answer']}\n\nSources: {', '.join(state['citations'])}"
            data = {"question_id": qid, "status": "answered", "citations": state["citations"]}
        else:
            # Risky answers never leave without a human: stored as pending for the approvers.
            text = f"{PENDING_REVIEW} Reference: {qid}"
            data = {"question_id": qid, "status": "pending_review", "citations": []}

        await event_queue.enqueue_event(new_agent_parts_message(
            [Part(root=TextPart(text=text)), Part(root=DataPart(data=data))],
            context_id=context.context_id, task_id=context.task_id,
        ))

    async def cancel(self, context: RequestContext, event_queue: EventQueue) -> None:
        raise NotImplementedError("cancelling is not supported")


def agent_card(url: str) -> AgentCard:
    return AgentCard(
        name="Nordlicht seller agent",
        description="Answers due-diligence questions about Nordlicht Logistik GmbH from "
                    "documents the buyer is permitted to see. Cites sources.",
        url=url,
        version="0.1.0",
        default_input_modes=["text"],
        default_output_modes=["text", "data"],
        capabilities=AgentCapabilities(streaming=False),
        skills=[AgentSkill(
            id="answer_dd_question",
            name="Answer a due-diligence question",
            description="One precise question in, one cited answer or a pending-review notice out.",
            tags=["due-diligence", "data-room"],
            examples=["What was revenue in FY2025?"],
        )],
    )


def build_app(open_dataroom: OpenDataRoom, chat: ChatFn, url: str,
              store: WorkflowStore | None = None):
    handler = DefaultRequestHandler(SellerExecutor(open_dataroom, chat, store),
                                    InMemoryTaskStore())
    return A2AStarletteApplication(agent_card(url), handler).build()


if __name__ == "__main__":
    import uvicorn

    port = int(os.environ.get("SELLER_PORT", "9001"))
    # Locally: localhost only. On Railway: "::" so the private network can reach it,
    # and SELLER_URL is the private address the agent card advertises.
    host = os.environ.get("SELLER_HOST", "127.0.0.1")
    url = os.environ.get("SELLER_URL", f"http://localhost:{port}/")
    store = WorkflowStore(os.environ["DATABASE_URL"])
    app = build_app(stdio_dataroom, litellm_chat(), url, store)
    uvicorn.run(app, host=host, port=port)
