"""Webhook intake: another system (a Q&A tracker, an email gateway) posts buyer questions.

No user logs in here, so the request proves who sent it with an HMAC signature:
    X-DealRoom-Timestamp: unix seconds when it was sent
    X-DealRoom-Signature: sha256=<hex of HMAC-SHA256(WEBHOOK_SECRET, "<timestamp>.<raw body>")>
Signing the timestamp with the body stops an old request being replayed later.
"""

import hashlib
import hmac
import os
import time

from fastapi import APIRouter, Depends, Header, HTTPException, Request
from pydantic import BaseModel, Field, ValidationError

from api.settings import secret
from workflow.store import WorkflowStore

MAX_AGE_SECONDS = 300
router = APIRouter()


class IncomingQuestion(BaseModel):
    question: str = Field(min_length=5, max_length=2000)
    source: str = Field(min_length=1, max_length=100)  # e.g. "qa-tracker"


def sign(secret: str, timestamp: str, body: bytes) -> str:
    digest = hmac.new(secret.encode(), timestamp.encode() + b"." + body, hashlib.sha256)
    return "sha256=" + digest.hexdigest()


def verify(secret: str, timestamp: str, body: bytes, signature: str, now: float) -> None:
    try:
        age = abs(now - int(timestamp))
    except ValueError:
        raise HTTPException(401, "bad timestamp") from None
    if age > MAX_AGE_SECONDS:
        raise HTTPException(401, "request too old")
    # compare_digest takes the same time whether the first or last character differs
    if not hmac.compare_digest(sign(secret, timestamp, body), signature):
        raise HTTPException(401, "bad signature")


def get_store() -> WorkflowStore:
    return WorkflowStore(os.environ["DATABASE_URL"])


@router.post("/intake/questions", status_code=202)
async def intake_question(request: Request,
                          x_dealroom_timestamp: str = Header(),
                          x_dealroom_signature: str = Header(),
                          store: WorkflowStore = Depends(get_store)):
    body = await request.body()  # raw bytes: the signature covers exactly what was sent
    verify(secret("WEBHOOK_SECRET"), x_dealroom_timestamp, body,
           x_dealroom_signature, time.time())
    try:
        incoming = IncomingQuestion.model_validate_json(body)
    except ValidationError as error:
        raise HTTPException(422, error.errors(include_url=False)) from None
    qid = store.record_question(incoming.question, f"webhook:{incoming.source}")
    return {"question_id": qid, "status": "received"}
