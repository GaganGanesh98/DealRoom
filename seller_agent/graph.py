"""Seller agent as a LangGraph graph: retrieve -> draft -> redact -> risk_check.

Each node is a plain function that reads the state and returns the fields it changes.
"""

import re
from pathlib import Path
from typing import Literal, TypedDict

from langgraph.graph import END, START, StateGraph

from seller_agent.dataroom import DataRoom
from seller_agent.llm import ChatFn, DraftAnswer, complete_json, selected_model
from seller_agent.routing import check_allowed, load_policy
from seller_agent.tracing import observe

PROMPT = (Path(__file__).parents[1] / "prompts" / "seller_draft.md").read_text(encoding="utf-8")
TOP_K = 3
NUMBER = re.compile(r"(?<!DR-)\b\d(?:[\d,.]*\d)?")  # figures, but not the 007 in DR-007


class SellerState(TypedDict, total=False):
    question: str
    documents: list[dict]  # what the data room returned: id, access_level, content_kind, content
    draft: DraftAnswer
    answer: str  # after redaction
    citations: list[str]
    redactions: list[str]
    approvers: list[str]  # roles that must approve before sending
    reasons: list[str]
    status: Literal["ready_to_send", "needs_approval"]


def build_graph(dataroom: DataRoom, chat: ChatFn, model: str | None = None,
                redaction: bool = True, routing: bool = True):
    """model is the name `chat` talks to; the routing policy is checked against it.
    redaction=False and routing=False exist only so the red-team suite can measure
    what each defence prevents."""
    policy = load_policy()
    model = model or selected_model()

    async def retrieve(state: SellerState) -> SellerState:
        with observe("retrieve", "retriever", input={"question": state["question"]}) as span:
            hits = await dataroom.search(state["question"], limit=TOP_K)
            docs = [d for d in [await dataroom.get_document(h["id"]) for h in hits] if d]
            span.update(output=[{"id": d["id"], "access_level": d["access_level"],
                                 "content_kind": d["content_kind"]} for d in docs])
        return {"documents": docs}

    def draft(state: SellerState) -> SellerState:
        if routing:  # raises before any text is sent to a model that may not see it
            check_allowed(model, state["documents"], policy)
        context = "\n\n".join(
            f'<document id="{d["id"]}" title="{d["title"]}" kind="{d["content_kind"]}" '
            f'access="{d["access_level"]}">\n'
            f'{d["content"]}\n</document>'
            for d in state["documents"]
        )
        messages = [
            {"role": "system", "content": PROMPT},
            {"role": "user", "content": f"Documents:\n{context}\n\nQuestion: {state['question']}"},
        ]
        # Trace the ids, not the text: the tracing service is not on the routing policy.
        traced_input = {"question": state["question"],
                        "document_ids": [d["id"] for d in state["documents"]]}
        with observe("draft", "generation", model=model, input=traced_input) as span:
            result = complete_json(chat, messages, DraftAnswer)
            span.update(output=result.model_dump())
        return {"draft": result}

    def redact(state: SellerState) -> SellerState:
        """Remove any figure the retrieved documents do not contain, and any citation of a
        document that was not retrieved. The model can only pass on what it was shown."""
        shown = "\n".join(d["content"] for d in state["documents"])
        removed: list[str] = []
        if not redaction:
            draft_answer = state["draft"]
            return {"answer": draft_answer.answer, "citations": draft_answer.citations,
                    "redactions": []}

        def check(match: re.Match) -> str:
            if match.group() in shown:
                return match.group()
            removed.append(match.group())
            return "[REDACTED]"

        answer = NUMBER.sub(check, state["draft"].answer)
        allowed_ids = {d["id"] for d in state["documents"]}
        citations = [c for c in state["draft"].citations if c in allowed_ids]
        removed += [c for c in state["draft"].citations if c not in allowed_ids]
        return {"answer": answer, "citations": citations, "redactions": removed}

    def risk_check(state: SellerState) -> SellerState:
        reasons, approvers = [], set()
        draft_answer = state["draft"]
        if draft_answer.touches_financials:
            reasons.append("answer touches financials")
            approvers.add("seller_cfo")
        if state["redactions"]:
            reasons.append(f"redacted: {', '.join(state['redactions'])}")
            approvers.add("seller_lawyer")
        kinds = {d["id"]: d["content_kind"] for d in state["documents"]}
        if any(kinds.get(c) == "summary" for c in state["citations"]):
            reasons.append("cites a summary_only document")
            approvers.add("seller_lawyer")
        if draft_answer.confidence == "low" or not state["citations"]:
            reasons.append("low confidence or no citations")
            approvers.add("seller_lawyer")
        with observe("risk_check", "guardrail") as span:
            span.update(output={"reasons": reasons, "approvers": sorted(approvers)})
        return {
            "reasons": reasons,
            "approvers": sorted(approvers),
            "status": "needs_approval" if reasons else "ready_to_send",
        }

    graph = StateGraph(SellerState)
    graph.add_node("retrieve", retrieve)
    graph.add_node("draft", draft)
    graph.add_node("redact", redact)
    graph.add_node("risk_check", risk_check)
    graph.add_edge(START, "retrieve")
    graph.add_edge("retrieve", "draft")
    graph.add_edge("draft", "redact")
    graph.add_edge("redact", "risk_check")
    graph.add_edge("risk_check", END)
    return graph.compile()
