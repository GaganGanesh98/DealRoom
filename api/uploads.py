"""Seller staff add documents to the data room and change who may see them.

POST /documents             one file per request, so the dashboard can show progress and
                            a result per file; a folder upload is many requests.
PATCH /documents/{id}/access  change a document's access level.
Both write to the audit log. Demo tokens cannot upload unless DEMO_UPLOADS=true, so a
public demo does not invite people to upload real documents.
"""

import os
from functools import lru_cache

import psycopg
from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from pydantic import BaseModel

from api.auth import User, require
from data_room.embeddings import Embedder
from data_room.models import AccessLevel
from ingest.upload import MAX_BYTES, UploadRejected, change_access_level, ingest_upload

router = APIRouter()


@lru_cache
def get_embedder() -> Embedder:
    from data_room.embeddings import FastEmbedder  # loads the model once per process

    return FastEmbedder()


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
                    embedder: Embedder = Depends(get_embedder)):
    """path: the file's place inside an uploaded folder ("Finance/Q3.pdf"), if any."""
    if user.name.startswith("demo_") and os.environ.get("DEMO_UPLOADS", "").lower() != "true":
        raise HTTPException(403, "uploads are switched off in the demo")
    data = file.file.read(MAX_BYTES + 1)  # read one byte past the limit, never the whole stream
    with psycopg.connect(os.environ["DATABASE_URL"]) as conn:
        try:
            result = ingest_upload(conn, embedder, filename=path or file.filename or "untitled",
                                   data=data, access_level=access_level.value,
                                   uploaded_by=user.name, role=user.role)
        except UploadRejected as rejected:
            raise HTTPException(rejected.status, rejected.reason) from None
    return result.__dict__


@router.patch("/documents/{document_id}/access")
def set_access(document_id: str, change: AccessChange,
               user: User = Depends(require("documents:set_access"))):
    with psycopg.connect(os.environ["DATABASE_URL"]) as conn:
        old = change_access_level(conn, document_id, change.access_level.value,
                                  user.name, user.role)
    if old is None:
        raise HTTPException(404, "document not found")
    return {"document_id": document_id, "old": old, "new": change.access_level.value}
