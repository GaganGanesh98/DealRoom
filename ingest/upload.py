"""One uploaded file -> a data-room document, or a clear reason why not.

Order matters: everything that can reject the file runs before anything is saved, and
the document, its chunks and the audit row are written in one transaction.
"""

import hashlib
import json
from dataclasses import dataclass
from pathlib import PurePosixPath

import psycopg

from data_room.embeddings import Embedder
from data_room.models import AccessLevel
from ingest.extract import ExtractionError, extract
from ingest.index import prepare, save_document
from ingest.scan import find_never_share_copies, find_secrets

MAX_BYTES = 20 * 1024 * 1024  # 20 MB per file


class UploadRejected(Exception):
    def __init__(self, status: int, reason: str) -> None:
        super().__init__(reason)
        self.status = status  # HTTP status the API answers with
        self.reason = reason  # safe to show the uploader


@dataclass(frozen=True)
class Uploaded:
    document_id: str
    title: str
    access_level: str
    chunks: int
    visible_to_buyers: bool  # False for never_share, and for summary_only until a summary is approved


def ingest_upload(conn: psycopg.Connection, embedder: Embedder, *, filename: str, data: bytes,
                  access_level: str, uploaded_by: str, role: str,
                  source: str = "upload") -> Uploaded:
    """filename may include the folder path from a folder upload ("Finance/Q3.pdf");
    it becomes the title, so the folder structure stays readable."""
    level = AccessLevel(access_level)  # ValueError for anything else; the API checks first
    title = _title(filename)
    if len(data) > MAX_BYTES:
        raise UploadRejected(413, f"{title}: larger than {MAX_BYTES // 1024 // 1024} MB")
    sha256 = hashlib.sha256(data).hexdigest()
    existing = conn.execute("SELECT id FROM documents WHERE sha256 = %s", (sha256,)).fetchone()
    if existing:
        raise UploadRejected(409, f"{title}: same file already uploaded as {existing[0]}")
    try:
        blocks = extract(filename, data)
    except ExtractionError as error:
        raise UploadRejected(415 if "unsupported" in str(error) else 422,
                             f"{title}: {error}") from None

    prepared = prepare(embedder, title, blocks)
    if level is not AccessLevel.NEVER_SHARE:
        findings = find_secrets([(c.location(), c.text) for c in prepared.chunks])
        findings += find_never_share_copies(
            conn, [(c.location(), v) for c, v in zip(prepared.chunks, prepared.vectors)])
        if findings:
            reasons = sorted({str(f) for f in findings})
            _audit(conn, uploaded_by, role, "upload_blocked", [],
                   {"filename": filename, "access_level": level.value, "sha256": sha256,
                    "findings": reasons})
            conn.commit()  # the block itself is on the record, even though nothing is saved
            raise UploadRejected(422, f"{title}: blocked for {level.value}: "
                                      f"{'; '.join(reasons)}. Upload it as never_share, "
                                      "or remove the flagged text.")

    number = conn.execute("SELECT nextval('document_seq')").fetchone()[0]
    document_id = f"DR-{number:03d}"
    save_document(conn, document_id=document_id, title=title, category="uploaded",
                  access_level=level.value, prepared=prepared, source=source, sha256=sha256,
                  uploaded_by=uploaded_by)
    _audit(conn, uploaded_by, role, "document_uploaded", [document_id],
           {"filename": filename, "access_level": level.value, "sha256": sha256,
            "chunks": len(prepared.chunks), "source": source})
    conn.commit()
    return Uploaded(document_id, title, level.value, len(prepared.chunks),
                    visible_to_buyers=level is AccessLevel.BUYER_VISIBLE)


def change_access_level(conn: psycopg.Connection, document_id: str, new_level: str,
                        changed_by: str, role: str) -> str | None:
    """Returns the old level, or None if the document does not exist."""
    level = AccessLevel(new_level)
    row = conn.execute("SELECT access_level FROM documents WHERE id = %s FOR UPDATE",
                       (document_id,)).fetchone()
    if row is None:
        return None
    conn.execute("UPDATE documents SET access_level = %s WHERE id = %s",
                 (level.value, document_id))
    _audit(conn, changed_by, role, "access_level_changed", [document_id],
           {"old": row[0], "new": level.value})
    conn.commit()
    return row[0]


def _title(filename: str) -> str:
    """'Finance/2025/Q3 report.pdf' -> 'Finance/2025/Q3 report'. Leading slashes and '..'
    are dropped: the name is only a label, but it should not look like a path trick."""
    parts = [p for p in PurePosixPath(filename.replace("\\", "/")).parts if p not in ("/", "..", ".")]
    path = PurePosixPath(*parts) if parts else PurePosixPath("untitled")
    return str(path.with_suffix("")) if path.suffix else str(path)


def _audit(conn: psycopg.Connection, actor: str, role: str, action: str,
           document_ids: list[str], detail: dict) -> None:
    conn.execute(
        "INSERT INTO audit_log (actor, actor_role, action, document_ids, detail) "
        "VALUES (%s, %s, %s, %s, %s)",
        (actor, role, action, document_ids, json.dumps(detail)),
    )
