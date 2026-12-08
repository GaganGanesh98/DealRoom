"""HTTP API for people: buyers read released answers, seller approvers decide.

Run: uvicorn api.main:app --port 8000
"""

import os
from datetime import UTC, datetime

from fastapi import Depends, FastAPI, HTTPException
from pydantic import BaseModel, Field

from api.auth import User, require
from api.dashboard import DashboardView, build_view, side_of, sla_hours
from api.demo import router as demo_router
from api.drive import router as drive_router
from api.uploads import router as uploads_router
from api.webhook import router as webhook_router
from mcp_server.access import Scope
from mcp_server.repository import DataRoomRepository, DocumentView, Passage
from workflow.store import NotAllowed, WorkflowStore, released_answers

app = FastAPI(title="Deal Room API")
app.include_router(webhook_router)
app.include_router(demo_router)
app.include_router(uploads_router)
app.include_router(drive_router)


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


class AuditEntry(BaseModel):
    at: datetime
    actor: str
    actor_role: str
    action: str
    document_ids: list[str]
    detail: dict


@app.get("/questions/{question_id}/trail", response_model=list[AuditEntry])
def question_trail(question_id: str, user: User = Depends(require("audit:read")),
                   store: WorkflowStore = Depends(get_store)):
    """Everything that happened to one question, oldest first. Seller side only: the log
    names every document retrieved, including ones the buyer may never see."""
    entries = store.audit_entries(question_id)
    if not entries:
        raise HTTPException(404, "question not found")
    return entries


class DocumentWithPassages(DocumentView):
    passages: list[Passage]  # the chunks a citation can point at, same access rule


@app.get("/documents/{document_id}", response_model=DocumentWithPassages)
def get_document(document_id: str, user: User = Depends(require("documents:read"))):
    """One data-room document, for the source preview behind a citation.

    The same repository and access rule as the MCP server: buyers get the buyer-facing
    scope (summary only for summary_only, never_share does not exist for them); seller
    staff get the internal scope. The filter runs in SQL, so hidden text never leaves Postgres.
    """
    scope = Scope.BUYER_FACING if side_of(user.role) == "buyer" else Scope.SELLER_INTERNAL
    repo = DataRoomRepository(os.environ["DATABASE_URL"], scope)
    document = repo.get_document(document_id)
    if document is None:
        raise HTTPException(404, "document not found")  # same answer for hidden and missing
    return {**document.model_dump(), "passages": repo.passages(document_id)}
