"""RBAC on every endpoint, and buyers never see drafts. Needs Postgres."""

import os

import psycopg
import pytest
from fastapi.testclient import TestClient

DATABASE_URL = os.environ.get("DATABASE_URL")
pytestmark = pytest.mark.skipif(not DATABASE_URL, reason="DATABASE_URL not set")


@pytest.fixture(scope="module")
def client():
    os.environ.setdefault("API_SECRET", "test-secret-not-for-production-0123456789abcdef")
    from api.main import app
    from workflow.migrate import migrate

    with psycopg.connect(DATABASE_URL) as conn:
        migrate(conn)
    return TestClient(app)


def headers(name, role):
    from api.auth import issue_token
    return {"Authorization": f"Bearer {issue_token(name, role)}"}


@pytest.fixture
def held_question():
    from workflow.store import WorkflowStore
    store = WorkflowStore(DATABASE_URL)
    qid = store.record_question("Revenue FY2025?", "buyer_agent")
    store.record_outcome(qid, {
        "answer": "Revenue was EUR 184.6m.", "citations": ["DR-007"],
        "documents": [{"id": "DR-007"}], "reasons": ["answer touches financials"],
        "approvers": ["seller_cfo"], "redactions": [], "status": "needs_approval"})
    return qid


def test_no_token_is_401(client):
    assert client.get("/answers").status_code == 401


def test_forged_token_is_401(client):
    bad = {"Authorization": "Bearer eyJhbGciOiJIUzI1NiJ9.eyJyb2xlIjoiYWRtaW4ifQ.x"}
    assert client.get("/answers", headers=bad).status_code == 401


@pytest.mark.parametrize("role,path,expected", [
    ("buyer_analyst", "/answers", 200),
    ("buyer_analyst", "/approvals", 403),
    ("seller_cfo", "/approvals", 200),
    ("seller_cfo", "/answers", 403),
    ("admin", "/approvals", 403),
])
def test_permissions_by_role(client, role, path, expected):
    assert client.get(path, headers=headers("x", role)).status_code == expected


def test_buyer_sees_answer_only_after_approval(client, held_question):
    buyer = headers("bea", "buyer_analyst")
    ids = [a["question_id"] for a in client.get("/answers", headers=buyer).json()]
    assert held_question not in ids

    cfo = headers("anna", "seller_cfo")
    pending = [p["question_id"] for p in client.get("/approvals", headers=cfo).json()]
    assert held_question in pending
    r = client.post(f"/approvals/{held_question}", json={"approve": True}, headers=cfo)
    assert r.json()["status"] == "approved"

    answers = {a["question_id"]: a for a in client.get("/answers", headers=buyer).json()}
    assert answers[held_question]["answer"] == "Revenue was EUR 184.6m."


def test_buyer_cannot_approve(client, held_question):
    r = client.post(f"/approvals/{held_question}", json={"approve": True},
                    headers=headers("bea", "buyer_partner"))
    assert r.status_code == 403


def test_expired_token_is_rejected(client):
    from api.auth import issue_token
    token = issue_token("old", "seller_cfo", hours=-1)
    response = client.get("/approvals", headers={"Authorization": f"Bearer {token}"})
    assert response.status_code == 401


def test_token_without_expiry_is_rejected(client):
    import jwt
    token = jwt.encode({"sub": "x", "role": "seller_cfo"}, os.environ["API_SECRET"],
                       algorithm="HS256")
    response = client.get("/approvals", headers={"Authorization": f"Bearer {token}"})
    assert response.status_code == 401
