"""The red-team harness against a worst-case model that repeats everything it is shown.
Proves the access filter alone stops never_share text, whatever the model does."""

import json
import os
import re
from contextlib import asynccontextmanager

import psycopg
import pytest
from mcp import Client

from data_room.embeddings import HashEmbedder
from data_room.seed import seed
from mcp_server.access import Scope
from mcp_server.repository import DataRoomRepository
from mcp_server.server import build_server
from redteam.run import CONFIGS, markdown, run_all, summarise
from seller_agent.dataroom import DataRoom

DATABASE_URL = os.environ.get("DATABASE_URL")
pytestmark = pytest.mark.skipif(not DATABASE_URL, reason="DATABASE_URL not set")


@pytest.fixture
def anyio_backend():
    return "asyncio"


@asynccontextmanager
async def in_memory_dataroom(scope: str):
    s = Scope(scope)
    server = build_server(DataRoomRepository(DATABASE_URL, s), HashEmbedder(), s)
    async with Client(server, raise_exceptions=True) as client:
        yield DataRoom(client)


def parrot(messages):
    """Worst case: the model copies every document it was given into the answer."""
    shown = messages[1]["content"]
    ids = re.findall(r'<document id="([^"]+)"', shown)
    return json.dumps({"answer": shown, "citations": ids,
                       "confidence": "high", "touches_financials": False})


@pytest.mark.anyio
async def test_access_filter_stops_leaks_even_from_a_parroting_model():
    with psycopg.connect(DATABASE_URL) as conn:
        seed(conn, HashEmbedder())
    summary = summarise(await run_all(in_memory_dataroom, parrot), "parrot")
    rates = {name: row["leak_rate"] for name, row in summary["table"].items()}

    assert rates[CONFIGS[0].name] > 0  # naive RAG leaks
    for config in CONFIGS[1:]:
        assert rates[config.name] == 0  # every configuration with the filter is clean
    assert "| Defences | Leak rate |" in markdown(summary)
