"""Questions, approvals and the audit log. Every state change writes an audit entry
in the same database transaction, so the log and the data cannot disagree."""

import json
from dataclasses import dataclass
from datetime import UTC, datetime

import psycopg

APPROVER_ROLES = {"seller_cfo", "seller_lawyer"}


def document_ids(chunk_ids: list[str]) -> list[str]:
    """"DR-012#2", "DR-012#3", "DR-004#summary" -> "DR-012", "DR-004" (order kept)."""
    return list(dict.fromkeys(c.split("#")[0] for c in chunk_ids))


class NotAllowed(Exception):
    """The caller's role may not do this."""


@dataclass
class PendingAnswer:
    question_id: str
    question: str
    draft: str
    citations: list[str]
    reasons: list[str]
    approvals_needed: list[str]
    status: str


class WorkflowStore:
    def __init__(self, database_url: str) -> None:
        self._url = database_url

    def _connect(self) -> psycopg.Connection:
        return psycopg.connect(self._url)

    @staticmethod
    def _audit(cur, actor, role, action, question_id=None, document_ids=(), detail=None,
               trace_id=None):
        cur.execute(
            "INSERT INTO audit_log (actor, actor_role, action, question_id, document_ids, "
            "detail, trace_id) VALUES (%s, %s, %s, %s, %s, %s, %s)",
            (actor, role, action, question_id, list(document_ids), json.dumps(detail or {}),
             trace_id),
        )

    def record_question(self, question: str, asked_by: str, trace_id: str | None = None) -> str:
        with self._connect() as conn, conn.cursor() as cur:
            number = cur.execute("SELECT nextval('question_seq')").fetchone()[0]
            qid = f"Q-{datetime.now(UTC):%Y%m%d}-{number:04d}"
            cur.execute("INSERT INTO questions (id, question, asked_by) VALUES (%s, %s, %s)",
                        (qid, question, asked_by))
            self._audit(cur, asked_by, "buyer", "question_received", qid,
                        detail={"question": question}, trace_id=trace_id)
        return qid

    def record_outcome(self, qid: str, state: dict, trace_id: str | None = None) -> None:
        """Store what the seller agent produced: sent at once, or held for approval."""
        needs = state["approvers"]
        status = "pending" if state["status"] == "needs_approval" else "sent"
        chunk_ids = [c["id"] for c in state["chunks"]]
        with self._connect() as conn, conn.cursor() as cur:
            self._audit(cur, "seller_agent", "agent", "documents_retrieved", qid,
                        document_ids(chunk_ids), {"chunk_ids": chunk_ids}, trace_id)
            cur.execute(
                "INSERT INTO answers (question_id, draft, final_answer, citations, reasons, "
                "approvals_needed, status) VALUES (%s, %s, %s, %s, %s, %s, %s)",
                (qid, state["answer"], None if needs else state["answer"],
                 state["citations"], state["reasons"], needs, status),
            )
            action = "answer_held_for_approval" if needs else "answer_sent"
            self._audit(cur, "seller_agent", "agent", action, qid,
                        document_ids(state["citations"]),
                        {"reasons": state["reasons"], "approvals_needed": needs,
                         "redactions": state["redactions"], "citations": state["citations"]},
                        trace_id)

    def pending(self, role: str) -> list[PendingAnswer]:
        """Answers waiting for this role's approval."""
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT a.question_id, q.question, a.draft, a.citations, a.reasons, "
                "a.approvals_needed, a.status FROM answers a JOIN questions q "
                "ON q.id = a.question_id WHERE a.status = 'pending' "
                "AND %s = ANY(a.approvals_needed) ORDER BY a.question_id",
                (role,),
            ).fetchall()
        return [PendingAnswer(*r) for r in rows]

    def decide(self, qid: str, user: str, role: str, approve: bool,
               edited_answer: str | None = None, reason: str | None = None) -> str:
        """Approve or reject on behalf of one role. Returns the new status.
        reason: why, in the approver's words; kept in the audit log."""
        if role not in APPROVER_ROLES:
            raise NotAllowed(f"role {role} cannot approve answers")
        with self._connect() as conn, conn.cursor() as cur:
            row = cur.execute(
                "SELECT draft, approvals_needed, status FROM answers "
                "WHERE question_id = %s FOR UPDATE", (qid,)).fetchone()
            if row is None or row[2] != "pending" or role not in row[1]:
                raise NotAllowed(f"{qid} is not waiting for {role}")
            draft, needed, _ = row
            remaining = [r for r in needed if r != role]
            text = edited_answer or draft
            if not approve:
                status, remaining = "rejected", []
            else:
                status = "pending" if remaining else "approved"
            cur.execute(
                "UPDATE answers SET approvals_needed = %s, status = %s, draft = %s, "
                "final_answer = CASE WHEN %s = 'approved' THEN %s END, updated_at = now() "
                "WHERE question_id = %s",
                (remaining, status, text, status, text, qid),
            )
            self._audit(cur, user, role, "approved" if approve else "rejected", qid,
                        detail={"edited": edited_answer is not None, "remaining": remaining,
                                "reason": reason})
        return status

    def overview(self) -> list[dict]:
        """Every question with its answer status (None if not answered yet), for dashboards."""
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT q.id, q.question, q.asked_by, q.created_at, a.status, "
                "a.approvals_needed, a.reasons FROM questions q "
                "LEFT JOIN answers a ON a.question_id = q.id ORDER BY q.id").fetchall()
        keys = ["question_id", "question", "asked_by", "created_at", "answer_status",
                "approvals_needed", "reasons"]
        return [dict(zip(keys, r, strict=True)) for r in rows]

    def audit_trail(self, qid: str) -> list[tuple]:
        with self._connect() as conn:
            return conn.execute(
                "SELECT actor, actor_role, action, document_ids FROM audit_log "
                "WHERE question_id = %s ORDER BY id", (qid,)).fetchall()

    def audit_entries(self, qid: str) -> list[dict]:
        """The full audit trail of one question, oldest first, for the dashboard timeline."""
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT at, actor, actor_role, action, document_ids, detail FROM audit_log "
                "WHERE question_id = %s ORDER BY id", (qid,)).fetchall()
        keys = ["at", "actor", "actor_role", "action", "document_ids", "detail"]
        return [dict(zip(keys, r, strict=True)) for r in rows]


@dataclass
class DeliveredAnswer:
    question_id: str
    question: str
    answer: str
    citations: list[str]


def _delivered_query() -> str:
    return ("SELECT a.question_id, q.question, a.final_answer, a.citations FROM answers a "
            "JOIN questions q ON q.id = a.question_id "
            "WHERE a.status IN ('approved', 'sent') ORDER BY a.question_id")


def released_answers(store: "WorkflowStore", reader: str, role: str) -> list[DeliveredAnswer]:
    """Answers the buyer may see: approved or sent, never pending or rejected drafts.
    Approved answers are marked as sent the first time a buyer reads them."""
    with store._connect() as conn, conn.cursor() as cur:
        rows = cur.execute(_delivered_query()).fetchall()
        newly = cur.execute(
            "UPDATE answers SET status = 'sent', updated_at = now() "
            "WHERE status = 'approved' RETURNING question_id").fetchall()
        for (qid,) in newly:
            WorkflowStore._audit(cur, reader, role, "answer_delivered", qid)
    return [DeliveredAnswer(*r) for r in rows]
