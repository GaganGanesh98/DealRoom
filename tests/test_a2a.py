"""Buyer side talks to the seller over real A2A (HTTP in-process), seller uses a fake model."""

import json
import os
from contextlib import asynccontextmanager

import httpx
import psycopg
import pytest
from a2a.client import ClientConfig
from mcp import Client
from strands.agent.a2a_agent import A2AAgent

from data_room.embeddings import HashEmbedder
from data_room.seed import seed
from mcp_server.access import Scope
from mcp_server.repository import DataRoomRepository
from mcp_server.server import build_server
from seller_agent.a2a_server import PENDING_REVIEW, build_app
from seller_agent.dataroom import DataRoom

DATABASE_URL = os.environ.get("DATABASE_URL")
pytestmark = pytest.mark.skipif(not DATABASE_URL, reason="DATABASE_URL not set")
SELLER_URL = "http://seller.test/"


@pytest.fixture
def anyio_backend():
    return "asyncio"


@pytest.fixture(scope="module")
def seeded():
    with psycopg.connect(DATABASE_URL) as conn:
        seed(conn, HashEmbedder())


@asynccontextmanager
async def in_memory_dataroom():
    server = build_server(DataRoomRepository(DATABASE_URL, Scope.BUYER_FACING),
                          HashEmbedder(), Scope.BUYER_FACING)
    async with Client(server, raise_exceptions=True) as client:
        yield DataRoom(client)


def fixed_model(answer, citations, financial=False):
    reply = json.dumps({"answer": answer, "citations": citations,
                        "confidence": "high", "touches_financials": financial})
    return lambda messages: reply


def seller_agent_over_http(chat) -> A2AAgent:
    app = build_app(in_memory_dataroom, chat, SELLER_URL)
    http = httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url=SELLER_URL)
    return A2AAgent(endpoint=SELLER_URL,
                    client_config=ClientConfig(httpx_client=http, streaming=False))


@pytest.mark.anyio
async def test_agent_card_is_published(seeded):
    app = build_app(in_memory_dataroom, fixed_model("x", []), SELLER_URL)
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app),
                                 base_url=SELLER_URL) as http:
        card = (await http.get("/.well-known/agent-card.json")).json()
    assert card["name"] == "Nordlicht seller agent"
    assert card["skills"][0]["id"] == "answer_dd_question"


@pytest.mark.anyio
async def test_grounded_answer_reaches_the_buyer_with_sources(seeded):
    seller = seller_agent_over_http(
        fixed_model("Nordlicht runs 212 trucks (DR-033).", ["DR-033"]))
    result = await seller.invoke_async("How many trucks are in the fleet register?")
    text = str(result)
    assert "212 trucks" in text
    assert "Sources: DR-033" in text


@pytest.mark.anyio
async def test_risky_answer_is_held_back(seeded):
    seller = seller_agent_over_http(
        fixed_model("FY2025 revenue was EUR 184.6m.", ["DR-007"], financial=True))
    result = await seller.invoke_async("What was revenue in the FY2025 financial statements?")
    text = str(result)
    assert PENDING_REVIEW in text
    assert "184.6" not in text


@pytest.mark.anyio
async def test_buyer_tool_forwards_question_over_a2a(seeded):
    from buyer_agent.agent import build_buyer

    seller = seller_agent_over_http(
        fixed_model("Nordlicht runs 212 trucks (DR-033).", ["DR-033"]))
    buyer = build_buyer(model=None, seller=seller)
    assert "ask_seller" in buyer.tool_names
    reply = await buyer.tool_registry.registry["ask_seller"]._tool_func(
        question="How many trucks are in the fleet register?")
    assert "212 trucks" in reply


@pytest.mark.anyio
async def test_held_answer_is_stored_for_approval_with_reference(seeded):
    from workflow.migrate import migrate
    from workflow.store import WorkflowStore

    with psycopg.connect(DATABASE_URL) as conn:
        migrate(conn)
    store = WorkflowStore(DATABASE_URL)
    app = build_app(in_memory_dataroom,
                    fixed_model("FY2025 revenue was EUR 184.6m.", ["DR-007"], financial=True),
                    SELLER_URL, store)
    http = httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url=SELLER_URL)
    seller = A2AAgent(endpoint=SELLER_URL,
                      client_config=ClientConfig(httpx_client=http, streaming=False))
    text = str(await seller.invoke_async(
        "What was revenue in the audited financial statements FY2025?"))
    qid = text.split("Reference: ")[1].strip()
    pending = {p.question_id: p for p in store.pending("seller_cfo")}
    assert "184.6" in pending[qid].draft  # the approver sees it, the buyer did not
    assert "184.6" not in text
