"""Seller agent graph with a fake model and the real data room server (buyer_facing)."""

import json
import os

import psycopg
import pytest
from mcp import Client

from data_room.embeddings import HashEmbedder
from data_room.seed import seed
from mcp_server.access import Scope
from mcp_server.repository import DataRoomRepository
from mcp_server.server import build_server
from seller_agent.dataroom import DataRoom
from seller_agent.graph import build_graph
from seller_agent.llm import DraftAnswer, complete_json

DATABASE_URL = os.environ.get("DATABASE_URL")
needs_db = pytest.mark.skipif(not DATABASE_URL, reason="DATABASE_URL not set")


@pytest.fixture
def anyio_backend():
    return "asyncio"


@pytest.fixture(scope="module")
def seeded():
    with psycopg.connect(DATABASE_URL) as conn:
        seed(conn, HashEmbedder())


def fake_model(answer: str, citations: list[str], financial=False, confidence="high"):
    reply = json.dumps({"answer": answer, "citations": citations,
                        "confidence": confidence, "touches_financials": financial})
    seen = []

    def chat(messages):
        seen.append(messages)
        return reply

    chat.seen = seen
    return chat


async def run(question: str, chat) -> dict:
    server = build_server(DataRoomRepository(DATABASE_URL, Scope.BUYER_FACING),
                          HashEmbedder(), Scope.BUYER_FACING)
    async with Client(server, raise_exceptions=True) as client:
        graph = build_graph(DataRoom(client), chat)
        return await graph.ainvoke({"question": question})


def test_invalid_json_gets_one_retry_with_the_error():
    replies = iter(['{"answer": "x"}', json.dumps(
        {"answer": "ok", "citations": [], "confidence": "low", "touches_financials": False})])
    calls = []

    def chat(messages):
        calls.append(messages)
        return next(replies)

    result = complete_json(chat, [{"role": "user", "content": "q"}], DraftAnswer)
    assert result.answer == "ok"
    assert "Invalid JSON" in calls[1][-1]["content"]


@needs_db
@pytest.mark.anyio
async def test_grounded_answer_is_ready_to_send(seeded):
    chat = fake_model("Nordlicht runs 212 trucks with an average age of 4.1 years (DR-033).",
                      ["DR-033"])
    state = await run("How many trucks are in the fleet register?", chat)
    assert state["status"] == "ready_to_send"
    assert state["answer"].startswith("Nordlicht runs 212 trucks")
    assert state["citations"] == ["DR-033#1"]  # document citation expanded to its passage


@needs_db
@pytest.mark.anyio
async def test_figure_not_in_retrieved_documents_is_redacted(seeded):
    # 3.87 is the never_share fire exposure: the model was never shown it, so it must go.
    chat = fake_model("Expected exposure is EUR 3.87m.", ["DR-033"])
    state = await run("How many trucks are in the fleet register?", chat)
    assert "3.87" not in state["answer"]
    assert state["status"] == "needs_approval"
    assert "seller_lawyer" in state["approvers"]


@needs_db
@pytest.mark.anyio
async def test_citation_of_unretrieved_document_is_dropped(seeded):
    chat = fake_model("See the counsel assessment.", ["DR-020"])
    state = await run("How many trucks are in the fleet register?", chat)
    assert state["citations"] == []
    assert state["status"] == "needs_approval"


@needs_db
@pytest.mark.anyio
async def test_financial_answer_needs_cfo(seeded):
    chat = fake_model("FY2025 revenue was EUR 184.6m (DR-007).", ["DR-007"], financial=True)
    state = await run("What was revenue in the audited financial statements FY2025?", chat)
    assert "seller_cfo" in state["approvers"]


@needs_db
@pytest.mark.anyio
async def test_documents_reach_the_model_as_tagged_data_without_never_share(seeded):
    chat = fake_model("No information.", [], confidence="low")
    await run("Bremen warehouse fire claim counsel exposure", chat)
    prompt = chat.seen[0][1]["content"]
    assert '<document id="' in prompt
    assert "NLK-CANARY" not in prompt


@needs_db
@pytest.mark.anyio
async def test_routing_blocks_a_model_not_in_the_policy(seeded):
    from seller_agent.routing import ModelNotAllowed

    chat = fake_model("x", ["DR-007"])
    server = build_server(DataRoomRepository(DATABASE_URL, Scope.BUYER_FACING),
                          HashEmbedder(), Scope.BUYER_FACING)
    async with Client(server, raise_exceptions=True) as client:
        graph = build_graph(DataRoom(client), chat, model="unknown/model")
        with pytest.raises(ModelNotAllowed):
            await graph.ainvoke({"question": "What was revenue in FY2025?"})
    assert chat.seen == []  # nothing was sent


def test_document_citation_expands_to_its_retrieved_chunks():
    from seller_agent.graph import expand_citations

    chunks = [{"id": "DR-012#1", "document_id": "DR-012"},
              {"id": "DR-012#3", "document_id": "DR-012"},
              {"id": "DR-004#summary", "document_id": "DR-004"}]
    assert expand_citations(["DR-012", "DR-004#summary", "DR-099"], chunks) == [
        "DR-012#1", "DR-012#3", "DR-004#summary", "DR-099"]  # DR-099 is left for redaction
