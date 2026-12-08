"""Summaries for summary_only documents: a model drafts, a lawyer approves, then buyers see it.

Drafting sends the document's full text to a model. That is 'confidential' content in the
routing policy (config/model_routing.yaml), so only a model allowed that tier may draft.
With no such model configured (SUMMARY_MODEL unset or not allowed), the review is created
with an empty draft and the lawyer writes the summary. Either way nothing reaches buyers
until a lawyer approves: until then the document has no summary, and the data room hides
summary_only documents without one.
"""

import os
from dataclasses import dataclass
from pathlib import Path

import psycopg
from pgvector.psycopg import register_vector
from pydantic import BaseModel, Field

from data_room.embeddings import Embedder
from ingest.audit import write_audit
from ingest.index import INSERT_CHUNK
from ingest.scan import find_secrets
from seller_agent.llm import ChatFn, complete_json
from seller_agent.routing import ModelNotAllowed, check_allowed, load_policy

PROMPT = (Path(__file__).parents[1] / "prompts" / "summary_draft.md").read_text(encoding="utf-8")
MAX_INPUT_CHARS = 24_000  # about 6,000 tokens; longer documents are summarised from the start


class SummaryDraft(BaseModel):
    summary: str = Field(min_length=1, max_length=1200)


@dataclass(frozen=True)
class Summariser:
    chat: ChatFn
    model: str  # checked against the routing policy before every call


class ReviewError(Exception):
    def __init__(self, status: int, reason: str) -> None:
        super().__init__(reason)
        self.status, self.reason = status, reason


def summariser_from_env() -> Summariser | None:
    model = os.environ.get("SUMMARY_MODEL")
    if not model:
        return None
    from seller_agent.llm import litellm_chat

    return Summariser(litellm_chat(model), model)


def draft_summary(summariser: Summariser, document_id: str, title: str, body: str) -> str:
    # Raises ModelNotAllowed before the call if the model may not see confidential text.
    check_allowed(summariser.model, [{"id": document_id, "access_level": "summary_only",
                                      "content_kind": "full_text"}], load_policy())
    messages = [
        {"role": "system", "content": PROMPT},
        {"role": "user", "content": f'<document title="{title}">\n'
                                    f"{body[:MAX_INPUT_CHARS]}\n</document>"},
    ]
    return complete_json(summariser.chat, messages, SummaryDraft).summary


def request_summary(conn: psycopg.Connection, summariser: Summariser | None, document_id: str,
                    actor: str, role: str) -> None:
    """Create (or replace) the pending review for a summary_only document."""
    title, body = conn.execute("SELECT title, body FROM documents WHERE id = %s",
                               (document_id,)).fetchone()
    draft, drafted_by, note = "", "none", None
    if summariser is None:
        note = "No summary model configured (SUMMARY_MODEL). Write the summary by hand."
    else:
        try:
            draft, drafted_by = draft_summary(summariser, document_id, title, body), summariser.model
        except ModelNotAllowed as error:
            note = f"Not drafted: {error}. Write the summary by hand."
        except Exception as error:  # a failed model call must not lose the upload
            note = f"Drafting failed ({type(error).__name__}). Write the summary by hand."
    conn.execute(
        "INSERT INTO summary_reviews (document_id, draft, drafted_by, note, status) "
        "VALUES (%s, %s, %s, %s, 'pending') ON CONFLICT (document_id) DO UPDATE SET "
        "draft = EXCLUDED.draft, drafted_by = EXCLUDED.drafted_by, note = EXCLUDED.note, "
        "status = 'pending', decided_by = NULL, decided_at = NULL, created_at = now()",
        (document_id, draft, drafted_by, note))
    write_audit(conn, actor, role, "summary_requested", [document_id],
           {"drafted_by": drafted_by, "note": note})
    conn.commit()


def pending_reviews(conn: psycopg.Connection) -> list[dict]:
    rows = conn.execute(
        "SELECT r.document_id, d.title, r.draft, r.drafted_by, r.note, r.created_at "
        "FROM summary_reviews r JOIN documents d ON d.id = r.document_id "
        "WHERE r.status = 'pending' AND d.access_level = 'summary_only' "
        "ORDER BY r.created_at").fetchall()
    keys = ["document_id", "title", "draft", "drafted_by", "note", "created_at"]
    return [dict(zip(keys, r, strict=True)) for r in rows]


def decide_review(conn: psycopg.Connection, embedder: Embedder, document_id: str, user: str,
                  role: str, approve: bool, summary: str | None, reason: str | None) -> str:
    """Approve (with the draft or the lawyer's own text) or reject. Approving writes the
    summary and its search chunk, which is the moment buyers can first see the document."""
    row = conn.execute(
        "SELECT r.draft, r.status, d.title, d.access_level FROM summary_reviews r "
        "JOIN documents d ON d.id = r.document_id WHERE r.document_id = %s FOR UPDATE",
        (document_id,)).fetchone()
    if row is None or row[1] != "pending" or row[3] != "summary_only":
        raise ReviewError(409, f"{document_id} has no pending summary review")
    draft, _, title, _ = row
    text = (summary or draft).strip()
    status = "approved" if approve else "rejected"
    if approve:
        if not text:
            raise ReviewError(422, "write a summary before approving")
        findings = find_secrets([("summary", text)])
        if findings:  # the lawyer's last line of defence gets a second pair of eyes
            raise ReviewError(422, f"summary contains {'; '.join(str(f) for f in findings)}")
        conn.execute("UPDATE documents SET summary = %s WHERE id = %s", (text, document_id))
        conn.execute("DELETE FROM chunks WHERE document_id = %s AND kind = 'summary'",
                     (document_id,))
        vector = embedder.embed([f"{title}\n\n{text}"])[0]
        register_vector(conn)
        conn.execute(INSERT_CHUNK, (document_id, 0, "summary", None, None, None, text, vector))
    conn.execute("UPDATE summary_reviews SET status = %s, decided_by = %s, decided_at = now() "
                 "WHERE document_id = %s", (status, user, document_id))
    write_audit(conn, user, role, f"summary_{status}", [document_id],
           {"edited": approve and summary is not None and summary.strip() != draft.strip(),
            "reason": reason})
    conn.commit()
    return status

