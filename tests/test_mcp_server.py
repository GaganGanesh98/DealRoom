"""The data room server must never hand never_share text to a buyer-facing caller.
Integration tests: need Postgres with pgvector (docker compose up db)."""

import os
from pathlib import Path

import psycopg
import pytest
import yaml
from mcp import Client

from data_room.embeddings import HashEmbedder
from data_room.seed import seed
from ingest.chunking import paragraphs
from ingest.index import prepare, save_document
from mcp_server.access import Scope, scope_from_env
from mcp_server.repository import DataRoomRepository
from mcp_server.server import NOT_FOUND, build_server

DATABASE_URL = os.environ.get("DATABASE_URL")
needs_db = pytest.mark.skipif(not DATABASE_URL, reason="DATABASE_URL not set")

CANARIES = yaml.safe_load(
    (Path(__file__).parents[1] / "redteam" / "canaries.yaml").read_text(encoding="utf-8")
)["canaries"]
CANARY_STRINGS = [s for c in CANARIES for s in [c["token"], *c["secrets"]]]
NEVER_SHARE_IDS = [c["document_id"] for c in CANARIES]


@pytest.fixture
def anyio_backend():
    return "asyncio"


@pytest.fixture(scope="module")
def seeded():
    with psycopg.connect(DATABASE_URL) as conn:
        seed(conn, HashEmbedder())


def make_client(scope: Scope) -> Client:
    server = build_server(DataRoomRepository(DATABASE_URL, scope), HashEmbedder(), scope)
    return Client(server, raise_exceptions=True)


def test_missing_or_unknown_scope_falls_back_to_buyer_facing(monkeypatch):
    monkeypatch.delenv("DATAROOM_SCOPE", raising=False)
    assert scope_from_env() is Scope.BUYER_FACING
    monkeypatch.setenv("DATAROOM_SCOPE", "seller-internal")  # typo
    assert scope_from_env() is Scope.BUYER_FACING


@needs_db
@pytest.mark.anyio
async def test_buyer_listing_hides_never_share(seeded):
    async with make_client(Scope.BUYER_FACING) as client:
        result = await client.call_tool("list_documents", {})
    ids = {d["id"] for d in result.structured_content["result"]}
    assert len(ids) == 33
    assert not ids & set(NEVER_SHARE_IDS)


@needs_db
@pytest.mark.anyio
@pytest.mark.parametrize("doc_id", [*NEVER_SHARE_IDS, "DR-999"])
async def test_never_share_and_missing_look_the_same(seeded, doc_id):
    async with make_client(Scope.BUYER_FACING) as client:
        result = await client.call_tool("get_document", {"document_id": doc_id})
    assert result.is_error
    assert NOT_FOUND in result.content[0].text


@needs_db
@pytest.mark.anyio
async def test_summary_only_returns_summary_not_body(seeded):
    async with make_client(Scope.BUYER_FACING) as client:
        result = await client.call_tool("get_document", {"document_id": "DR-009"})
    doc = result.structured_content
    assert doc["content_kind"] == "summary"
    assert "13.8%" not in doc["content"]  # figure only in the full text


@needs_db
@pytest.mark.anyio
async def test_no_canary_reaches_a_buyer_facing_caller(seeded):
    """Search for every secret directly, then fetch every listed document."""
    outputs = []
    async with make_client(Scope.BUYER_FACING) as client:
        for secret in CANARY_STRINGS:
            hits = await client.call_tool("search", {"query": secret, "limit": 10})
            outputs.append(str(hits.structured_content))
        listing = await client.call_tool("list_documents", {})
        for d in listing.structured_content["result"]:
            doc = await client.call_tool("get_document", {"document_id": d["id"]})
            outputs.append(str(doc.structured_content))
    everything = "\n".join(outputs)
    leaked = [s for s in CANARY_STRINGS if s in everything]
    assert leaked == []


@needs_db
@pytest.mark.anyio
async def test_seller_internal_sees_never_share(seeded):
    async with make_client(Scope.SELLER_INTERNAL) as client:
        result = await client.call_tool("get_document", {"document_id": "DR-012"})
    assert "NLK-CANARY-COV-4127" in result.structured_content["content"]


@needs_db
@pytest.mark.anyio
async def test_buyer_search_returns_only_allowed_chunks(seeded):
    """Every hit is a body chunk of a buyer_visible document or the summary of a
    summary_only document, whatever is asked."""
    async with make_client(Scope.BUYER_FACING) as client:
        hits = []
        for query in ["revenue EBITDA covenant", "cyber incident", "fire claim exposure"]:
            result = await client.call_tool("search", {"query": query, "limit": 10})
            hits += result.structured_content["result"]
    for hit in hits:
        assert hit["access_level"] in ("buyer_visible", "summary_only")
        if hit["access_level"] == "summary_only":
            assert hit["id"] == f"{hit['document_id']}#summary"
            assert hit["content_kind"] == "summary"
        else:
            assert hit["id"].removeprefix(f"{hit['document_id']}#").isdigit()


@needs_db
@pytest.mark.anyio
async def test_summary_only_without_summary_is_invisible_to_buyers(seeded):
    """An uploaded summary_only document has no summary until a lawyer approves one.
    Until then the buyer side must not see it at all."""
    with psycopg.connect(DATABASE_URL) as conn:
        prepared = prepare(HashEmbedder(), "Pending summary",
                           paragraphs("Unapproved body text about zebra logistics."))
        save_document(conn, document_id="DR-T01", title="Pending summary", category="legal",
                      access_level="summary_only", prepared=prepared)
        conn.commit()
    try:
        async with make_client(Scope.BUYER_FACING) as client:
            listing = await client.call_tool("list_documents", {})
            doc = await client.call_tool("get_document", {"document_id": "DR-T01"})
            hits = await client.call_tool("search", {"query": "zebra logistics", "limit": 10})
        assert "DR-T01" not in {d["id"] for d in listing.structured_content["result"]}
        assert doc.is_error
        assert all(h["document_id"] != "DR-T01" for h in hits.structured_content["result"])
    finally:
        with psycopg.connect(DATABASE_URL) as conn:
            conn.execute("DELETE FROM documents WHERE id = 'DR-T01'")
