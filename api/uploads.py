"""Seller staff add documents to the data room and change who may see them.

POST /documents             one file per request, so the dashboard can show progress and
                            a result per file; a folder upload is many requests.
PATCH /documents/{id}/access  change a document's access level.
GET/POST /summaries         the lawyer's queue of summaries for summary_only documents.
All of them write to the audit log. Demo tokens cannot upload unless DEMO_UPLOADS=true, so a
public demo does not invite people to upload real documents.
"""

import os
from datetime import datetime
from functools import lru_cache

import psycopg
from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from pydantic import BaseModel, Field

from api.auth import User, require
from data_room.embeddings import Embedder
from data_room.models import AccessLevel
from ingest.summary import (ReviewError, Summariser, decide_review, pending_reviews,
                            request_summary, summariser_from_env)
from ingest.upload import MAX_BYTES, UploadRejected, change_access_level, ingest_upload

router = APIRouter()


@lru_cache
def get_embedder() -> Embedder:
    from data_room.embeddings import FastEmbedder  # loads the model once per process

    return FastEmbedder()


def get_summariser() -> Summariser | None:
    return summariser_from_env()


class UploadOut(BaseModel):
    document_id: str
    title: str
    access_level: AccessLevel
    chunks: int
    visible_to_buyers: bool


class AccessChange(BaseModel):
    access_level: AccessLevel


@router.post("/documents", response_model=UploadOut, status_code=201)
def upload_document(file: UploadFile = File(...), access_level: AccessLevel = Form(...),
                    path: str | None = Form(None),
                    user: User = Depends(require("documents:upload")),
                    embedder: Embedder = Depends(get_embedder),
                    summariser: Summariser | None = Depends(get_summariser)):
    """path: the file's place inside an uploaded folder ("Finance/Q3.pdf"), if any."""
    check_uploads_allowed(user)
    data = file.file.read(MAX_BYTES + 1)  # read one byte past the limit, never the whole stream
    return add_document(user, embedder, summariser, filename=path or file.filename or "untitled",
                        data=data, access_level=access_level, source="upload")


def check_uploads_allowed(user: User) -> None:
    if user.name.startswith("demo_") and os.environ.get("DEMO_UPLOADS", "").lower() != "true":
        raise HTTPException(403, "uploads are switched off in the demo")


def add_document(user: User, embedder: Embedder, summariser: Summariser | None, *,
                 filename: str, data: bytes, access_level: AccessLevel, source: str) -> dict:
    """Shared by file uploads and Drive imports: same checks, same audit rows."""
    with psycopg.connect(os.environ["DATABASE_URL"]) as conn:
        try:
            result = ingest_upload(conn, embedder, filename=filename, data=data,
                                   access_level=access_level.value, uploaded_by=user.name,
                                   role=user.role, source=source)
        except UploadRejected as rejected:
            raise HTTPException(rejected.status, rejected.reason) from None
        if result.access_level == AccessLevel.SUMMARY_ONLY:
            request_summary(conn, summariser, result.document_id, user.name, user.role)
    return result.__dict__


@router.patch("/documents/{document_id}/access")
def set_access(document_id: str, change: AccessChange,
               user: User = Depends(require("documents:set_access")),
               summariser: Summariser | None = Depends(get_summariser)):
    with psycopg.connect(os.environ["DATABASE_URL"]) as conn:
        old = change_access_level(conn, document_id, change.access_level.value,
                                  user.name, user.role)
        if old is None:
            raise HTTPException(404, "document not found")
        has_summary = conn.execute("SELECT summary IS NOT NULL FROM documents WHERE id = %s",
                                   (document_id,)).fetchone()[0]
        if change.access_level == AccessLevel.SUMMARY_ONLY and not has_summary:
            request_summary(conn, summariser, document_id, user.name, user.role)
    return {"document_id": document_id, "old": old, "new": change.access_level.value}


class SummaryReviewOut(BaseModel):
    document_id: str
    title: str
    draft: str
    drafted_by: str
    note: str | None
    created_at: datetime


class SummaryDecision(BaseModel):
    approve: bool
    summary: str | None = Field(default=None, max_length=1200)  # the lawyer's own text
    reason: str | None = Field(default=None, max_length=500)


@router.get("/summaries", response_model=list[SummaryReviewOut])
def list_summary_reviews(user: User = Depends(require("summaries:review"))):
    with psycopg.connect(os.environ["DATABASE_URL"]) as conn:
        return pending_reviews(conn)


@router.post("/summaries/{document_id}")
def decide_summary(document_id: str, decision: SummaryDecision,
                   user: User = Depends(require("summaries:review")),
                   embedder: Embedder = Depends(get_embedder)):
    with psycopg.connect(os.environ["DATABASE_URL"]) as conn:
        try:
            status = decide_review(conn, embedder, document_id, user.name, user.role,
                                   decision.approve, decision.summary, decision.reason)
        except ReviewError as error:
            raise HTTPException(error.status, error.reason) from None
    return {"document_id": document_id, "status": status}
