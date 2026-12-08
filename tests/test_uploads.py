"""Uploading documents: permissions, scanning, audit, and what buyers can then see.
Needs Postgres."""

import os
import uuid

import psycopg
import pytest
from fastapi.testclient import TestClient

from data_room.embeddings import HashEmbedder
from data_room.seed import seed
from ingest.scan import SECRET_PATTERNS, find_secrets
from mcp_server.access import Scope
from mcp_server.repository import DataRoomRepository

DATABASE_URL = os.environ.get("DATABASE_URL")
needs_db = pytest.mark.skipif(not DATABASE_URL, reason="DATABASE_URL not set")


@pytest.fixture(scope="module")
def client():
    os.environ.setdefault("API_SECRET", "test-secret-not-for-production-0123456789abcdef")
    from api.main import app
    from api.uploads import get_embedder

    with psycopg.connect(DATABASE_URL) as conn:
        seed(conn, HashEmbedder())
        remove_uploads(conn)
    app.dependency_overrides[get_embedder] = HashEmbedder
    yield TestClient(app)
    app.dependency_overrides.clear()
    with psycopg.connect(DATABASE_URL) as conn:
        remove_uploads(conn)  # other test modules expect exactly the 40 seed documents


def remove_uploads(conn) -> None:
    conn.execute("DELETE FROM documents WHERE source <> 'seed'")  # chunks go with them


def headers(role: str, name: str = "tester") -> dict:
    from api.auth import issue_token
    return {"Authorization": f"Bearer {issue_token(name, role)}"}


def upload(client, text: str, level: str, role="seller_lawyer", name="lease.txt", path=None):
    # A random line makes every test file unique, so the duplicate-file check stays quiet.
    body = f"{text}\n\nref {uuid.uuid4()}".encode()
    data = {"access_level": level} | ({"path": path} if path else {})
    return client.post("/documents", files={"file": (name, body, "text/plain")}, data=data,
                       headers=headers(role))


def audit(action: str, document_id: str | None = None) -> list[dict]:
    with psycopg.connect(DATABASE_URL) as conn:
        rows = conn.execute(
            "SELECT document_ids, detail FROM audit_log WHERE action = %s "
            "AND (%s::text IS NULL OR %s = ANY(document_ids)) ORDER BY id",
            (action, document_id, document_id)).fetchall()
    return [{"document_ids": r[0], "detail": r[1]} for r in rows]


def buyer_search(query: str) -> list:
    repo = DataRoomRepository(DATABASE_URL, Scope.BUYER_FACING)
    return repo.search(HashEmbedder().embed([query])[0], 10)


@pytest.mark.parametrize("text, kind", [
    ("Ref NLK-CANARY-COV-4127 attached", "canary token"),
    ("-----BEGIN RSA PRIVATE KEY-----", "private key"),
    ("key AKIAABCDEFGHIJKLMNOP", "AWS access key"),
    ("GROQ gsk_abcdefghijklmnopqrstuvwxyz123", "API key"),
    ("Pay to DE89 3704 0044 0532 0130 00", "IBAN"),
])
def test_secret_patterns(text, kind):
    assert [f.kind for f in find_secrets([("¶1", text)])] == [kind]


def test_ordinary_text_has_no_findings():
    text = "Revenue was EUR 184.6m in FY2025; 212 trucks; DR-012 and Q-20261207-0001."
    assert find_secrets([("¶1", text)]) == []
    assert set(SECRET_PATTERNS) >= {"IBAN", "canary token"}


@needs_db
def test_buyer_visible_upload_is_searchable_and_audited(client):
    response = upload(client, "The Lübeck depot lease runs until 2031 for quokka storage.",
                      "buyer_visible", path="Leases/Lübeck depot.txt")
    assert response.status_code == 201, response.text
    body = response.json()
    assert body["title"] == "Leases/Lübeck depot"
    assert body["document_id"].startswith("DR-") and int(body["document_id"][3:]) >= 101
    assert body["visible_to_buyers"] is True
    assert any(h.document_id == body["document_id"] for h in buyer_search("quokka storage lease"))
    [row] = audit("document_uploaded", body["document_id"])
    assert row["detail"]["access_level"] == "buyer_visible"
    assert row["detail"]["filename"] == "Leases/Lübeck depot.txt"


@needs_db
def test_summary_only_upload_stays_hidden_until_it_has_a_summary(client):
    response = upload(client, "Wombat contract margin details.", "summary_only")
    assert response.status_code == 201
    assert response.json()["visible_to_buyers"] is False
    assert all(h.document_id != response.json()["document_id"]
               for h in buyer_search("wombat contract margin"))


@needs_db
def test_secret_blocks_a_buyer_visible_upload_but_not_never_share(client):
    blocked = upload(client, "Wire to DE89 3704 0044 0532 0130 00", "buyer_visible")
    assert blocked.status_code == 422
    assert "IBAN" in blocked.json()["detail"]
    assert "DE89" not in blocked.json()["detail"]  # the reason names the kind, not the secret
    assert audit("upload_blocked")[-1]["detail"]["findings"] == ["IBAN at ¶1-2"]

    allowed = upload(client, "Wire to DE89 3704 0044 0532 0130 00", "never_share")
    assert allowed.status_code == 201


@needs_db
def test_copy_of_a_never_share_document_is_blocked(client):
    from data_room.models import load_text
    from ingest.chunking import paragraphs

    # Re-upload DR-020 (never_share) paragraph by paragraph, minus its canary line,
    # under a looser level. Title differs, so the embeddings are near, not equal.
    copied = "\n\n".join(b.text for b in paragraphs(load_text("DR-020")) if "CANARY" not in b.text)
    response = client.post("/documents", headers=headers("seller_lawyer"),
                           data={"access_level": "summary_only"},
                           files={"file": ("Fire claim notes.md", copied.encode(), "text/markdown")})
    assert response.status_code == 422, response.text
    assert "copy of never_share DR-020" in response.json()["detail"]


@needs_db
def test_same_file_twice_is_refused(client):
    data = b"Exactly the same bytes, twice."
    first = client.post("/documents", headers=headers("seller_lawyer"),
                        data={"access_level": "never_share"}, files={"file": ("a.txt", data)})
    second = client.post("/documents", headers=headers("seller_lawyer"),
                         data={"access_level": "never_share"}, files={"file": ("b.txt", data)})
    assert first.status_code == 201
    assert second.status_code == 409
    assert first.json()["document_id"] in second.json()["detail"]


@needs_db
@pytest.mark.parametrize("name, status", [("photo.png", 415), ("scan.pdf", 422)])
def test_unreadable_files_are_refused(client, name, status):
    assert upload(client, "x", "never_share", name=name).status_code == status


@needs_db
@pytest.mark.parametrize("role", ["buyer_analyst", "buyer_partner", "seller_cfo", "admin"])
def test_only_the_lawyer_may_upload(client, role):
    assert upload(client, "x", "never_share", role=role).status_code == 403


@needs_db
def test_demo_tokens_cannot_upload(client, monkeypatch):
    monkeypatch.delenv("DEMO_UPLOADS", raising=False)
    response = client.post("/documents", headers=headers("seller_lawyer", name="demo_seller_lawyer"),
                           data={"access_level": "never_share"}, files={"file": ("a.txt", b"x")})
    assert response.status_code == 403


@needs_db
def test_access_level_change_is_audited_and_takes_effect(client):
    doc_id = upload(client, "Platypus warehouse insurance terms.", "never_share").json()["document_id"]
    assert all(h.document_id != doc_id for h in buyer_search("platypus warehouse insurance"))

    response = client.patch(f"/documents/{doc_id}/access", json={"access_level": "buyer_visible"},
                            headers=headers("seller_lawyer"))
    assert response.json() == {"document_id": doc_id, "old": "never_share", "new": "buyer_visible"}
    assert any(h.document_id == doc_id for h in buyer_search("platypus warehouse insurance"))
    assert audit("access_level_changed", doc_id)[-1]["detail"] == {
        "old": "never_share", "new": "buyer_visible"}

    assert client.patch(f"/documents/{doc_id}/access", json={"access_level": "public"},
                        headers=headers("seller_lawyer")).status_code == 422
    assert client.patch(f"/documents/{doc_id}/access", json={"access_level": "never_share"},
                        headers=headers("seller_cfo")).status_code == 403
    assert client.patch("/documents/DR-999/access", json={"access_level": "never_share"},
                        headers=headers("seller_lawyer")).status_code == 404
