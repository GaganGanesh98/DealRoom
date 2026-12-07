"""Dashboard view: statuses, overdue rule, and what each side may see."""

import os
from datetime import UTC, datetime, timedelta

import pytest

from api.dashboard import build_view, side_of

NOW = datetime(2026, 12, 7, 12, tzinfo=UTC)


def row(qid, answer_status, hours_old, needs=None, reasons=None):
    return {"question_id": qid, "question": f"Question {qid}", "asked_by": "buyer_agent",
            "created_at": NOW - timedelta(hours=hours_old), "answer_status": answer_status,
            "approvals_needed": needs, "reasons": reasons}


ROWS = [
    row("Q1", None, 50),  # open and overdue
    row("Q2", "pending", 2, ["seller_cfo"], ["answer touches financials"]),
    row("Q3", "sent", 60),  # answered: never overdue
    row("Q4", "rejected", 1),  # rejected: back to open
]


def test_counts_and_overdue():
    view = build_view(ROWS, "seller", NOW, sla=48)
    assert view.counts == {"open": 2, "in_review": 1, "answered": 1, "overdue": 1}
    assert [q.question_id for q in view.questions if q.overdue] == ["Q1"]


def test_seller_sees_why_an_answer_is_held():
    q2 = build_view(ROWS, "seller", NOW, sla=48).questions[1]
    assert q2.waiting_for == ["seller_cfo"] and q2.reasons == ["answer touches financials"]


def test_buyer_sees_status_but_not_internal_reasons():
    view = build_view(ROWS, "buyer", NOW, sla=48)
    assert all(q.waiting_for == [] and q.reasons == [] for q in view.questions)
    assert view.questions[3].status == "open"  # buyer is not told an answer was rejected


def test_side_from_role():
    assert side_of("buyer_partner") == "buyer"
    assert side_of("seller_lawyer") == "seller"


@pytest.mark.skipif(not os.environ.get("DATABASE_URL"), reason="DATABASE_URL not set")
def test_dashboard_endpoint_by_role():
    from fastapi.testclient import TestClient

    os.environ.setdefault("API_SECRET", "test-secret-not-for-production-0123456789abcdef")
    import psycopg

    from api.auth import issue_token
    from api.main import app
    from workflow.migrate import migrate
    with psycopg.connect(os.environ["DATABASE_URL"]) as conn:
        migrate(conn)
    client = TestClient(app)

    def get(role):
        token = issue_token("t", role)
        return client.get("/dashboard", headers={"Authorization": f"Bearer {token}"})

    assert get("buyer_analyst").json()["side"] == "buyer"
    assert get("seller_cfo").json()["side"] == "seller"
    assert get("admin").status_code == 403
