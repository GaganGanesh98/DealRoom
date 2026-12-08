"""Audit rows for document actions (uploads, access changes, summaries).

Same append-only audit_log table as the Q&A workflow; question_id stays empty."""

import json

import psycopg


def write_audit(conn: psycopg.Connection, actor: str, role: str, action: str,
                document_ids: list[str], detail: dict) -> None:
    conn.execute(
        "INSERT INTO audit_log (actor, actor_role, action, document_ids, detail) "
        "VALUES (%s, %s, %s, %s, %s)",
        (actor, role, action, document_ids, json.dumps(detail, default=str)),
    )
