"""summary_only uploads: a model drafts (if allowed), a lawyer approves, then buyers see
only the summary. Needs Postgres."""

import json
import os
import uuid

import psycopg
import pytest
from fastapi.testclient import TestClient

from data_room.embeddings import HashEmbedder
from data_room.seed import seed
from ingest.summary import Summariser
from mcp_server.access import Scope
from mcp_server.repository import DataRoomRepository

DATABASE_URL = os.environ.get("DATABASE_URL")
pytestmark = pytest.mark.skipif(not DATABASE_URL, reason="DATABASE_URL not set")


def fake_chat(summary: str):
    seen = []

    def chat(messages):
        seen.append(messages)
        return json.dumps({"summary": summary})

    chat.seen = seen
    return chat


@pytest.fixture
def client():
    os.environ.setdefault("API_SECRET", "test-secret-not-for-production-0123456789abcdef")
    from api.main import app
    from api.uploads import get_embedder

    with psycopg.connect(DATABASE_URL) as conn:
        seed(conn, HashEmbedder())
    app.dependency_overrides[get_embedder] = HashEmbedder
    yield TestClient(app)
    app.dependency_overrides.clear()
    with psycopg.connect(DATABASE_URL) as conn:
        conn.execute("DELETE FROM documents WHERE source <> 'seed'")


def use_summariser(summariser):
    from api.main import app
    from api.uploads import get_summariser
    app.dependency_overrides[get_summariser] = lambda: summariser


def headers(role="seller_lawyer"):
    from api.auth import issue_token
    return {"Authorization": f"Bearer {issue_token('tester', role)}"}


def upload(client, text, level="summary_only"):
    body = f"{text}\n\nref {uuid.uuid4()}".encode()
    response = client.post("/documents", headers=headers(), data={"access_level": level},
                           files={"file": ("contract.txt", body)})
    assert response.status_code == 201, response.text
    return response.json()["document_id"]


def review(client, document_id):
    reviews = client.get("/summaries", headers=headers()).json()
    return next(r for r in reviews if r["document_id"] == document_id)


def buyer_view(document_id, query):
    repo = DataRoomRepository(DATABASE_URL, Scope.BUYER_FACING)
    hits = [h for h in repo.search(HashEmbedder().embed([query])[0], 10)
            if h.document_id == document_id]
    return repo.get_document(document_id), hits


def test_allowed_model_drafts_and_approval_makes_only_the_summary_visible(client):
    chat = fake_chat("A multi-year supply contract with a major retail customer.")
    use_summariser(Summariser(chat, "ollama/llama3.1"))  # local model: may see confidential
    doc_id = upload(client, "Echidna Retail pays EUR 9.9m a year for supply until 2030.")

    assert "Echidna" in chat.seen[0][1]["content"]  # the model saw the full text
    assert review(client, doc_id)["draft"].startswith("A multi-year supply contract")
    assert buyer_view(doc_id, "supply contract retail customer") == (None, [])

    response = client.post(f"/summaries/{doc_id}", json={"approve": True}, headers=headers())
    assert response.json() == {"document_id": doc_id, "status": "approved"}
    document, hits = buyer_view(doc_id, "supply contract retail customer")
    assert document.content_kind == "summary"
    assert "9.9m" not in document.content
    assert [h.id for h in hits] == [f"{doc_id}#summary"]


def test_model_not_allowed_for_confidential_text_is_never_called(client):
    chat = fake_chat("should not happen")
    use_summariser(Summariser(chat, "groq/openai/gpt-oss-120b"))  # max_tier: summary
    doc_id = upload(client, "Confidential pricing schedule.")
    assert chat.seen == []
    pending = review(client, doc_id)
    assert pending["draft"] == "" and pending["drafted_by"] == "none"
    assert "may receive up to 'summary'" in pending["note"]


def test_lawyer_writes_the_summary_when_no_model_is_configured(client):
    use_summariser(None)
    doc_id = upload(client, "Board minutes on the Bremen expansion.")
    assert "SUMMARY_MODEL" in review(client, doc_id)["note"]

    empty = client.post(f"/summaries/{doc_id}", json={"approve": True}, headers=headers())
    assert empty.status_code == 422
    secret = client.post(f"/summaries/{doc_id}", headers=headers(),
                         json={"approve": True, "summary": "Paid to DE89 3704 0044 0532 0130 00"})
    assert secret.status_code == 422 and "IBAN" in secret.json()["detail"]

    written = client.post(f"/summaries/{doc_id}", headers=headers(),
                          json={"approve": True, "summary": "Board minutes on a planned expansion."})
    assert written.json()["status"] == "approved"
    with psycopg.connect(DATABASE_URL) as conn:
        detail = conn.execute("SELECT detail FROM audit_log WHERE action = 'summary_approved' "
                              "AND %s = ANY(document_ids)", (doc_id,)).fetchone()[0]
    assert detail["edited"] is True


def test_rejected_summary_keeps_the_document_hidden(client):
    use_summariser(Summariser(fake_chat("Too revealing."), "ollama/llama3.1"))
    doc_id = upload(client, "Numbat merger memo.")
    response = client.post(f"/summaries/{doc_id}", headers=headers(),
                           json={"approve": False, "reason": "names the target"})
    assert response.json()["status"] == "rejected"
    assert buyer_view(doc_id, "numbat merger memo")[0] is None
    again = client.post(f"/summaries/{doc_id}", json={"approve": True}, headers=headers())
    assert again.status_code == 409


def test_changing_a_document_to_summary_only_asks_for_a_summary(client):
    use_summariser(None)
    doc_id = upload(client, "Fleet leasing terms.", level="buyer_visible")
    client.patch(f"/documents/{doc_id}/access", json={"access_level": "summary_only"},
                 headers=headers())
    assert review(client, doc_id)["drafted_by"] == "none"
    assert buyer_view(doc_id, "fleet leasing terms")[0] is None  # hidden until approved


@pytest.mark.parametrize("role", ["seller_cfo", "buyer_partner"])
def test_only_the_lawyer_reviews_summaries(client, role):
    assert client.get("/summaries", headers=headers(role)).status_code == 403
