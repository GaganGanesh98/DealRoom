"""Webhook intake: only correctly signed, recent requests are accepted."""

import json
import os
import time

import psycopg
import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient

from api.webhook import sign, verify

SECRET = "webhook-test-secret-0123456789abcdef"
DATABASE_URL = os.environ.get("DATABASE_URL")
needs_db = pytest.mark.skipif(not DATABASE_URL, reason="DATABASE_URL not set")


def signed(body: dict, secret=SECRET, timestamp=None):
    raw = json.dumps(body).encode()
    ts = str(int(timestamp if timestamp is not None else time.time()))
    return raw, {"X-DealRoom-Timestamp": ts, "X-DealRoom-Signature": sign(secret, ts, raw),
                 "Content-Type": "application/json"}


def test_correct_signature_passes():
    verify(SECRET, "1000", b"{}", sign(SECRET, "1000", b"{}"), now=1000)


@pytest.mark.parametrize("ts, body, sig, reason", [
    ("1000", b"{}", sign("wrong-secret", "1000", b"{}"), "bad signature"),
    ("1000", b'{"x":1}', sign(SECRET, "1000", b"{}"), "bad signature"),  # body changed
    ("1000", b"{}", sign(SECRET, "1000", b"{}"), "too old"),  # replayed 10 min later
    ("soon", b"{}", "sha256=00", "bad timestamp"),
])
def test_rejections(ts, body, sig, reason):
    now = 1600 if reason == "too old" else 1000
    with pytest.raises(HTTPException, match=reason) as error:
        verify(SECRET, ts, body, sig, now=now)
    assert error.value.status_code == 401


@pytest.fixture(scope="module")
def client():
    os.environ["WEBHOOK_SECRET"] = SECRET
    os.environ.setdefault("API_SECRET", "test-secret-not-for-production-0123456789abcdef")
    from api.main import app
    from workflow.migrate import migrate

    with psycopg.connect(DATABASE_URL) as conn:
        migrate(conn)
    return TestClient(app)


@needs_db
def test_signed_question_is_recorded_and_audited(client):
    raw, headers = signed({"question": "What is the customer churn rate?", "source": "qa-tracker"})
    response = client.post("/intake/questions", content=raw, headers=headers)
    assert response.status_code == 202
    qid = response.json()["question_id"]
    with psycopg.connect(DATABASE_URL) as conn:
        row = conn.execute("SELECT actor, action FROM audit_log WHERE question_id = %s",
                           (qid,)).fetchone()
    assert row == ("webhook:qa-tracker", "question_received")


@needs_db
def test_unsigned_or_missing_headers_rejected(client):
    raw, headers = signed({"question": "What is the churn rate?", "source": "x"}, secret="nope")
    assert client.post("/intake/questions", content=raw, headers=headers).status_code == 401
    assert client.post("/intake/questions", content=raw).status_code == 422  # no headers


@needs_db
def test_signed_but_invalid_body_rejected(client):
    raw, headers = signed({"question": "hi", "source": "x"})  # question too short
    assert client.post("/intake/questions", content=raw, headers=headers).status_code == 422
