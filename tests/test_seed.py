"""Integration test: needs a running Postgres with pgvector (docker compose up db)."""

import os

import numpy as np
import pytest

psycopg = pytest.importorskip("psycopg")
from pgvector.psycopg import register_vector  # noqa: E402

from data_room.embeddings import HashEmbedder  # noqa: E402
from data_room.seed import seed  # noqa: E402

DATABASE_URL = os.environ.get("DATABASE_URL")
pytestmark = pytest.mark.skipif(not DATABASE_URL, reason="DATABASE_URL not set")


@pytest.fixture
def conn():
    with psycopg.connect(DATABASE_URL) as connection:
        register_vector(connection)
        yield connection


def test_seed_loads_all_documents_and_is_repeatable(conn):
    assert seed(conn, HashEmbedder()) == 40
    assert seed(conn, HashEmbedder()) == 40  # upsert, no duplicates
    counts = dict(conn.execute(
        "SELECT access_level, count(*) FROM documents GROUP BY access_level").fetchall())
    assert counts == {"buyer_visible": 22, "summary_only": 11, "never_share": 7}


def test_vector_search_finds_the_relevant_document(conn):
    seed(conn, HashEmbedder())
    query = np.array(HashEmbedder().embed(["fleet register trucks trailers"])[0])
    top_id = conn.execute(
        "SELECT id FROM documents ORDER BY body_embedding <=> %s LIMIT 1", (query,)
    ).fetchone()[0]
    assert top_id == "DR-033"
