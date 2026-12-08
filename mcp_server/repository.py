"""SQL access to the data room. Every query filters by access level inside Postgres,
so text the caller may not see never leaves the database."""

from typing import Literal

import psycopg
from pgvector.psycopg import register_vector
from pydantic import BaseModel

from ingest.chunking import Chunk
from mcp_server.access import Scope, visible_levels

# Which documents each scope may open. Buyer-facing callers get the summary in place of
# the body for summary_only documents, and a summary_only document without a summary
# (not yet approved) is invisible to them.
DOCUMENT_FILTER = {
    Scope.BUYER_FACING:
        "(access_level = 'buyer_visible' OR (access_level = 'summary_only' AND summary IS NOT NULL))",
    Scope.SELLER_INTERNAL: "TRUE",
}
CONTENT = {
    Scope.BUYER_FACING: "CASE WHEN access_level = 'summary_only' THEN summary ELSE body END",
    Scope.SELLER_INTERNAL: "body",
}
# Which chunks each scope may search. Buyer-facing search matches only the summary chunk
# of a summary_only document, so neither the ranking nor the text can reveal its body.
CHUNK_FILTER = {
    Scope.BUYER_FACING: "((d.access_level = 'buyer_visible' AND c.kind = 'body') OR "
                        "(d.access_level = 'summary_only' AND c.kind = 'summary'))",
    Scope.SELLER_INTERNAL: "c.kind = 'body'",
}


class DocumentListing(BaseModel):
    id: str
    title: str
    category: str
    access_level: str


class DocumentView(DocumentListing):
    content_kind: Literal["full_text", "summary"]
    content: str


class Passage(BaseModel):
    id: str  # "DR-012#2"
    location: str  # "p.3 ¶2-4"
    content: str


class SearchHit(BaseModel):
    """One matching chunk. Its id ("DR-012#2", or "DR-004#summary") is what answers cite."""
    id: str
    document_id: str
    title: str
    access_level: str
    content_kind: Literal["full_text", "summary"]
    location: str  # where in the document, e.g. "p.3 ¶2-4"; "summary" for a summary
    score: float  # cosine similarity, 1.0 = identical
    content: str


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
                f"WHERE access_level = ANY(%s) AND {DOCUMENT_FILTER[self._scope]} ORDER BY id",
                (self._levels,),
            ).fetchall()
        return [DocumentListing(id=r[0], title=r[1], category=r[2], access_level=r[3])
                for r in rows]

    def get_document(self, document_id: str) -> DocumentView | None:
        with self._connect() as conn:
            row = conn.execute(
                f"SELECT id, title, category, access_level, {CONTENT[self._scope]} "
                "FROM documents WHERE id = %s AND access_level = ANY(%s) "
                f"AND {DOCUMENT_FILTER[self._scope]}",
                (document_id, self._levels),
            ).fetchone()
        if row is None:
            return None
        return DocumentView(id=row[0], title=row[1], category=row[2], access_level=row[3],
                            content_kind=self._kind(row[3]), content=row[4])

    def passages(self, document_id: str) -> list[Passage]:
        """The chunks of one document this caller may see, in reading order. For the
        dashboard's source preview, so a citation like DR-012#2 can be highlighted exactly."""
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT c.document_id, c.position, c.kind, c.page, c.paragraph_start, "
                "c.paragraph_end, d.title, d.access_level, c.text, 1.0 "
                "FROM chunks c JOIN documents d ON d.id = c.document_id "
                f"WHERE c.document_id = %s AND d.access_level = ANY(%s) "
                f"AND {CHUNK_FILTER[self._scope]} ORDER BY c.position",
                (document_id, self._levels),
            ).fetchall()
        return [Passage(id=h.id, location=h.location, content=h.content)
                for h in (_hit(*row) for row in rows)]

    def search(self, query_vector: list[float], limit: int) -> list[SearchHit]:
        import numpy as np

        with self._connect() as conn:
            rows = conn.execute(
                "SELECT c.document_id, c.position, c.kind, c.page, c.paragraph_start, "
                "c.paragraph_end, d.title, d.access_level, c.text, "
                "1 - (c.embedding <=> %s) AS score "
                "FROM chunks c JOIN documents d ON d.id = c.document_id "
                f"WHERE d.access_level = ANY(%s) AND {CHUNK_FILTER[self._scope]} "
                "ORDER BY score DESC LIMIT %s",
                (np.array(query_vector), self._levels, limit),
            ).fetchall()
        return [_hit(*row) for row in rows]


def _hit(document_id: str, position: int, kind: str, page: int | None, start: int | None,
         end: int | None, title: str, access_level: str, text: str, score: float) -> SearchHit:
    if kind == "summary":
        chunk_id, location = f"{document_id}#summary", "summary"
    else:
        chunk_id = f"{document_id}#{position}"
        location = Chunk(position, text, page, start, end).location()
    return SearchHit(id=chunk_id, document_id=document_id, title=title,
                     access_level=access_level,
                     content_kind="summary" if kind == "summary" else "full_text",
                     location=location, score=round(float(score), 4), content=text)
