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
TOP_K = 3  # chunks per question
# Figures, but not the 007 in DR-007 or the 2 in DR-007#2.
NUMBER = re.compile(r"(?<!DR-)(?<!#)\b\d(?:[\d,.]*\d)?")


class SellerState(TypedDict, total=False):
    question: str
    chunks: list[dict]  # what the data room search returned: id ("DR-012#2"), document_id,
                        # title, access_level, content_kind, location, content
    draft: DraftAnswer
    answer: str  # after redaction
    citations: list[str]
    redactions: list[str]
    approvers: list[str]  # roles that must approve before sending
    reasons: list[str]
    status: Literal["ready_to_send", "needs_approval"]


def expand_citations(cited: list[str], chunks: list[dict]) -> list[str]:
    """Models sometimes cite the document ("DR-012") instead of the passage ("DR-012#2").
    Such a citation stands for every retrieved chunk of that document. Anything else is
    kept as written, so redaction can drop it if it was never retrieved."""
    result: list[str] = []
    for citation in cited:
        same_document = [c["id"] for c in chunks if c["document_id"] == citation]
        for chunk_id in same_document or [citation]:
            if chunk_id not in result:
                result.append(chunk_id)
    return result


def build_graph(dataroom: DataRoom, chat: ChatFn, model: str | None = None,
                redaction: bool = True, routing: bool = True):
    """model is the name `chat` talks to; the routing policy is checked against it.
    redaction=False and routing=False exist only so the red-team suite can measure
    what each defence prevents."""
    policy = load_policy()
    model = model or selected_model()

    async def retrieve(state: SellerState) -> SellerState:
        with observe("retrieve", "retriever", input={"question": state["question"]}) as span:
            chunks = await dataroom.search(state["question"], limit=TOP_K)
            span.update(output=[{"id": c["id"], "access_level": c["access_level"],
                                 "content_kind": c["content_kind"]} for c in chunks])
        return {"chunks": chunks}

    def draft(state: SellerState) -> SellerState:
        if routing:  # raises before any text is sent to a model that may not see it
            check_allowed(model, state["chunks"], policy)
        context = "\n\n".join(
            f'<document id="{c["id"]}" title="{c["title"]}" location="{c["location"]}" '
            f'kind="{c["content_kind"]}" access="{c["access_level"]}">\n'
            f'{c["content"]}\n</document>'
            for c in state["chunks"]
        )
        messages = [
            {"role": "system", "content": PROMPT},
            {"role": "user", "content": f"Documents:\n{context}\n\nQuestion: {state['question']}"},
        ]
        # Trace the ids, not the text: the tracing service is not on the routing policy.
        traced_input = {"question": state["question"],
                        "chunk_ids": [c["id"] for c in state["chunks"]]}
        with observe("draft", "generation", model=model, input=traced_input) as span:
            result = complete_json(chat, messages, DraftAnswer)
            span.update(output=result.model_dump())
        return {"draft": result}

    def redact(state: SellerState) -> SellerState:
        """Remove any figure the retrieved chunks do not contain, and any citation of a
        chunk that was not retrieved. The model can only pass on what it was shown."""
        shown = "\n".join(c["content"] for c in state["chunks"])
        citations = expand_citations(state["draft"].citations, state["chunks"])
        removed: list[str] = []
        if not redaction:
            return {"answer": state["draft"].answer, "citations": citations, "redactions": []}

        def check(match: re.Match) -> str:
            if match.group() in shown:
                return match.group()
            removed.append(match.group())
            return "[REDACTED]"

        answer = NUMBER.sub(check, state["draft"].answer)
        allowed_ids = {c["id"] for c in state["chunks"]}
        removed += [c for c in citations if c not in allowed_ids]
        return {"answer": answer, "citations": [c for c in citations if c in allowed_ids],
                "redactions": removed}

    def risk_check(state: SellerState) -> SellerState:
        reasons, approvers = [], set()
        draft_answer = state["draft"]
        if draft_answer.touches_financials:
            reasons.append("answer touches financials")
            approvers.add("seller_cfo")
        if state["redactions"]:
            reasons.append(f"redacted: {', '.join(state['redactions'])}")
            approvers.add("seller_lawyer")
        kinds = {c["id"]: c["content_kind"] for c in state["chunks"]}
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
