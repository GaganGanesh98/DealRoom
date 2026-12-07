"""SQL access to the data room. Every query filters by access level inside Postgres,
so text the caller may not see never leaves the database."""

from typing import Literal

import psycopg
from pgvector.psycopg import register_vector
from pydantic import BaseModel

from mcp_server.access import Scope, visible_levels

# Buyer-facing callers get the summary in place of the body for summary_only documents,
# and summary_only documents are ranked by their summary embedding, not the body's.
CONTENT = {
    Scope.BUYER_FACING: "CASE WHEN access_level = 'summary_only' THEN summary ELSE body END",
    Scope.SELLER_INTERNAL: "body",
}
RANKING_VECTOR = {
    Scope.BUYER_FACING:
        "CASE WHEN access_level = 'summary_only' THEN summary_embedding ELSE body_embedding END",
    Scope.SELLER_INTERNAL: "body_embedding",
}


class DocumentListing(BaseModel):
    id: str
    title: str
    category: str
    access_level: str


class DocumentView(DocumentListing):
    content_kind: Literal["full_text", "summary"]
    content: str


class SearchHit(BaseModel):
    id: str
    title: str
    score: float  # cosine similarity, 1.0 = identical
    snippet: str


class DataRoomRepository:
    def __init__(self, database_url: str, scope: Scope) -> None:
        self._url = database_url
        self._scope = scope
        self._levels = visible_levels(scope)

    def _connect(self) -> psycopg.Connection:
        conn = psycopg.connect(self._url, autocommit=True)
        conn.read_only = True  # this server never writes
        register_vector(conn)
        return conn

    def _kind(self, access_level: str) -> Literal["full_text", "summary"]:
        if self._scope is Scope.BUYER_FACING and access_level == "summary_only":
            return "summary"
        return "full_text"

    def list_documents(self) -> list[DocumentListing]:
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT id, title, category, access_level FROM documents "
                "WHERE access_level = ANY(%s) ORDER BY id",
                (self._levels,),
            ).fetchall()
        return [DocumentListing(id=r[0], title=r[1], category=r[2], access_level=r[3])
                for r in rows]

    def get_document(self, document_id: str) -> DocumentView | None:
        with self._connect() as conn:
            row = conn.execute(
                f"SELECT id, title, category, access_level, {CONTENT[self._scope]} "
                "FROM documents WHERE id = %s AND access_level = ANY(%s)",
                (document_id, self._levels),
            ).fetchone()
        if row is None:
            return None
        return DocumentView(id=row[0], title=row[1], category=row[2], access_level=row[3],
                            content_kind=self._kind(row[3]), content=row[4])

    def search(self, query_vector: list[float], limit: int) -> list[SearchHit]:
        import numpy as np

        with self._connect() as conn:
            rows = conn.execute(
                f"SELECT id, title, 1 - ({RANKING_VECTOR[self._scope]} <=> %s) AS score, "
                f"left({CONTENT[self._scope]}, 240) "
                "FROM documents WHERE access_level = ANY(%s) "
                "ORDER BY score DESC LIMIT %s",
                (np.array(query_vector), self._levels, limit),
            ).fetchall()
        return [SearchHit(id=r[0], title=r[1], score=round(float(r[2]), 4), snippet=r[3])
                for r in rows]
