"""Approval rules and the append-only audit log. Needs Postgres."""

import os

import psycopg
import pytest

from workflow.migrate import migrate
from workflow.store import NotAllowed, WorkflowStore

DATABASE_URL = os.environ.get("DATABASE_URL")
pytestmark = pytest.mark.skipif(not DATABASE_URL, reason="DATABASE_URL not set")


@pytest.fixture(scope="module")
def store():
    with psycopg.connect(DATABASE_URL) as conn:
        migrate(conn)
    return WorkflowStore(DATABASE_URL)


def state(approvers, answer="Revenue was EUR 184.6m (DR-007#1).", citations=("DR-007#1",)):
    return {
        "answer": answer, "citations": list(citations), "chunks": [{"id": "DR-007#1"}],
        "reasons": ["answer touches financials"] if approvers else [],
        "approvers": approvers, "redactions": [],
        "status": "needs_approval" if approvers else "ready_to_send",
    }


def test_safe_answer_is_sent_and_logged(store):
    qid = store.record_question("How many trucks?", "buyer_agent")
    store.record_outcome(qid, state([]))
    actions = [row[2] for row in store.audit_trail(qid)]
    assert actions == ["question_received", "documents_retrieved", "answer_sent"]


def test_answer_needing_two_roles_is_approved_only_after_both(store):
    qid = store.record_question("Revenue FY2025?", "buyer_agent")
    store.record_outcome(qid, state(["seller_cfo", "seller_lawyer"]))
    assert qid in [p.question_id for p in store.pending("seller_cfo")]

    assert store.decide(qid, "anna", "seller_cfo", approve=True) == "pending"
    assert store.decide(qid, "ben", "seller_lawyer", approve=True) == "approved"
    actions = [row[2] for row in store.audit_trail(qid)]
    assert actions[-2:] == ["approved", "approved"]


def test_wrong_role_cannot_approve(store):
    qid = store.record_question("Revenue FY2025?", "buyer_agent")
    store.record_outcome(qid, state(["seller_cfo"]))
    with pytest.raises(NotAllowed):
        store.decide(qid, "ben", "seller_lawyer", approve=True)  # not asked for
    with pytest.raises(NotAllowed):
        store.decide(qid, "eve", "buyer_partner", approve=True)  # not an approver role


def test_rejected_answer_cannot_be_approved_later(store):
    qid = store.record_question("Margins by lane?", "buyer_agent")
    store.record_outcome(qid, state(["seller_lawyer"]))
    assert store.decide(qid, "ben", "seller_lawyer", approve=False) == "rejected"
    with pytest.raises(NotAllowed):
        store.decide(qid, "ben", "seller_lawyer", approve=True)


def test_edited_answer_becomes_final(store):
    qid = store.record_question("Revenue FY2025?", "buyer_agent")
    store.record_outcome(qid, state(["seller_cfo"]))
    store.decide(qid, "anna", "seller_cfo", approve=True,
                 edited_answer="FY2025 revenue was EUR 184.6m per the audited accounts.")
    with psycopg.connect(DATABASE_URL) as conn:
        final = conn.execute("SELECT final_answer FROM answers WHERE question_id = %s",
                             (qid,)).fetchone()[0]
    assert final.startswith("FY2025 revenue")


def test_reject_reason_is_kept_in_the_audit_log(store):
    qid = store.record_question("Margins by lane?", "buyer_agent")
    store.record_outcome(qid, state(["seller_lawyer"]))
    store.decide(qid, "ben", "seller_lawyer", approve=False, reason="Cites the wrong year")
    with psycopg.connect(DATABASE_URL) as conn:
        detail = conn.execute("SELECT detail FROM audit_log WHERE question_id = %s "
                              "AND action = 'rejected'", (qid,)).fetchone()[0]
    assert detail["reason"] == "Cites the wrong year"


@pytest.mark.parametrize("sql", ["UPDATE audit_log SET action = 'x'",
                                 "DELETE FROM audit_log", "TRUNCATE audit_log"])
def test_audit_log_cannot_be_changed(store, sql):
    with psycopg.connect(DATABASE_URL) as conn:
        with pytest.raises(psycopg.errors.RaiseException, match="append-only"):
            conn.execute(sql)
