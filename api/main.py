"""HTTP API for people: buyers read released answers, seller approvers decide.

Run: uvicorn api.main:app --port 8000
"""

import os
from datetime import UTC, datetime

from fastapi import Depends, FastAPI, HTTPException
from pydantic import BaseModel, Field

from api.auth import User, require
from api.dashboard import DashboardView, build_view, side_of, sla_hours
from api.webhook import router as webhook_router
from workflow.store import NotAllowed, WorkflowStore, released_answers

app = FastAPI(title="Deal Room API")
app.include_router(webhook_router)


@app.get("/health")
def health():
    """For the platform's health check: the process is up. No data, no auth."""
    return {"status": "ok"}


def get_store() -> WorkflowStore:
    return WorkflowStore(os.environ["DATABASE_URL"])


class AnswerOut(BaseModel):
    question_id: str
    question: str
    answer: str
    citations: list[str]


class PendingOut(BaseModel):
    question_id: str
    question: str
    draft: str
    citations: list[str]
    reasons: list[str]


class Decision(BaseModel):
    approve: bool
    edited_answer: str | None = None
    reason: str | None = Field(default=None, max_length=500)  # kept in the audit log


@app.get("/answers", response_model=list[AnswerOut])
def list_answers(user: User = Depends(require("answers:read")),
                 store: WorkflowStore = Depends(get_store)):
    return [a.__dict__ for a in released_answers(store, user.name, user.role)]


@app.get("/approvals", response_model=list[PendingOut])
def list_approvals(user: User = Depends(require("approvals:read")),
                   store: WorkflowStore = Depends(get_store)):
    return [p.__dict__ for p in store.pending(user.role)]


@app.post("/approvals/{question_id}")
def decide(question_id: str, decision: Decision,
           user: User = Depends(require("approvals:decide")),
           store: WorkflowStore = Depends(get_store)):
    try:
        new_status = store.decide(question_id, user.name, user.role,
                                  decision.approve, decision.edited_answer, decision.reason)
    except NotAllowed as error:
        raise HTTPException(403, str(error)) from None
    return {"question_id": question_id, "status": new_status}


@app.get("/dashboard", response_model=DashboardView)
def dashboard(user: User = Depends(require("dashboard:read")),
              store: WorkflowStore = Depends(get_store)):
    return build_view(store.overview(), side_of(user.role), datetime.now(UTC), sla_hours())
