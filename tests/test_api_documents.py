"""GET /documents/{id}: the source preview applies the data-room access rule by role.
Needs Postgres."""

import os

import psycopg
import pytest
from fastapi.testclient import TestClient

from data_room.embeddings import HashEmbedder
from data_room.seed import seed

DATABASE_URL = os.environ.get("DATABASE_URL")
pytestmark = pytest.mark.skipif(not DATABASE_URL, reason="DATABASE_URL not set")


@pytest.fixture(scope="module")
def client():
    os.environ.setdefault("API_SECRET", "test-secret-not-for-production-0123456789abcdef")
    from api.main import app

    with psycopg.connect(DATABASE_URL) as conn:
        seed(conn, HashEmbedder())
    return TestClient(app)


def get(client, role, document_id):
    from api.auth import issue_token
    token = issue_token("tester", role)
    return client.get(f"/documents/{document_id}", headers={"Authorization": f"Bearer {token}"})


def test_buyer_reads_a_buyer_visible_document_in_full(client):
    body = get(client, "buyer_analyst", "DR-007").json()
    assert body["content_kind"] == "full_text"
    assert "184.6" in body["content"]
    assert body["passages"][0]["id"] == "DR-007#1"
    assert body["passages"][0]["location"].startswith("¶1")


def test_buyer_gets_only_the_summary_of_a_summary_only_document(client):
    body = get(client, "buyer_analyst", "DR-009").json()
    assert body["content_kind"] == "summary"
    # The only passage a buyer gets is the summary: no body chunk, no hint of the full text.
    assert [p["id"] for p in body["passages"]] == ["DR-009#summary"]


def test_never_share_document_does_not_exist_for_the_buyer(client):
    assert get(client, "buyer_partner", "DR-012").status_code == 404


def test_seller_reviewer_reads_any_document_in_full(client):
    body = get(client, "seller_lawyer", "DR-012").json()
    assert body["content_kind"] == "full_text"
    assert get(client, "seller_cfo", "DR-009").json()["content_kind"] == "full_text"


def test_admin_cannot_read_documents(client):
    assert get(client, "admin", "DR-007").status_code == 403
