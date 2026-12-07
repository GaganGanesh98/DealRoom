"""Dashboard view: open, overdue and in-review questions, shaped for each side.

The buyer side sees only its questions and a public status. The seller side also sees
why an answer is held and which roles must still approve. Drafts never appear here.
"""

import os
from datetime import datetime, timedelta
from typing import Literal

from pydantic import BaseModel

Side = Literal["buyer", "seller"]


class QuestionRow(BaseModel):
    question_id: str
    question: str
    status: Literal["open", "in_review", "answered"]
    age_hours: float
    overdue: bool
    waiting_for: list[str] = []  # seller side only
    reasons: list[str] = []  # seller side only


class DashboardView(BaseModel):
    side: Side
    sla_hours: int
    counts: dict[str, int]
    questions: list[QuestionRow]


def sla_hours() -> int:
    """Hours the seller has to answer before a question counts as overdue."""
    return int(os.environ.get("ANSWER_SLA_HOURS", "48"))


def side_of(role: str) -> Side:
    return "buyer" if role.startswith("buyer_") else "seller"


def _status(answer_status: str | None) -> str:
    if answer_status in ("approved", "sent"):
        return "answered"
    if answer_status == "pending":
        return "in_review"
    return "open"  # not answered yet, or rejected and needing a new answer


def build_view(rows: list[dict], side: Side, now: datetime, sla: int) -> DashboardView:
    questions = []
    for row in rows:
        status = _status(row["answer_status"])
        age = now - row["created_at"]
        seller = side == "seller"
        questions.append(QuestionRow(
            question_id=row["question_id"],
            question=row["question"],
            status=status,
            age_hours=round(age.total_seconds() / 3600, 1),
            overdue=status != "answered" and age > timedelta(hours=sla),
            waiting_for=(row["approvals_needed"] or []) if seller and status == "in_review" else [],
            reasons=(row["reasons"] or []) if seller and status == "in_review" else [],
        ))
    counts = {s: sum(q.status == s for q in questions) for s in ("open", "in_review", "answered")}
    counts["overdue"] = sum(q.overdue for q in questions)
    return DashboardView(side=side, sla_hours=sla, counts=counts, questions=questions)
