"""Save a document and its chunks, with one embedding per chunk.

Two steps, so the upload pipeline can scan the chunks between them:
  prepare()       text -> chunks + embeddings (no database)
  save_document() document row + chunks, replacing any earlier chunks of that document
Used by the seed script and by uploads, so every document is indexed the same way.
"""

from dataclasses import dataclass

import psycopg
from pgvector.psycopg import register_vector

from data_room.embeddings import Embedder
from ingest.chunking import Block, Chunk, chunk

UPSERT_DOCUMENT = """
INSERT INTO documents (id, title, category, access_level, summary, body,
                       source, sha256, uploaded_by, uploaded_at)
VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, CASE WHEN %s::text IS NULL THEN NULL ELSE now() END)
ON CONFLICT (id) DO UPDATE SET
    title = EXCLUDED.title, category = EXCLUDED.category,
    access_level = EXCLUDED.access_level, summary = EXCLUDED.summary, body = EXCLUDED.body,
    source = EXCLUDED.source, sha256 = EXCLUDED.sha256,
    uploaded_by = EXCLUDED.uploaded_by, uploaded_at = EXCLUDED.uploaded_at
"""
INSERT_CHUNK = """
INSERT INTO chunks (document_id, position, kind, page, paragraph_start, paragraph_end,
                    text, embedding)
VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
"""


@dataclass(frozen=True)
class Prepared:
    body: str
    chunks: list[Chunk]
    vectors: list[list[float]]  # one per chunk, same order
    summary: str | None
    summary_vector: list[float] | None


def prepare(embedder: Embedder, title: str, blocks: list[Block],
            summary: str | None = None) -> Prepared:
    chunks = chunk(blocks)
    # The title goes into every embedding: a short chunk often says "the waiver fee was
    # EUR 412,750" without naming the topic that the title names.
    texts = [f"{title}\n\n{c.text}" for c in chunks] + ([f"{title}\n\n{summary}"] if summary else [])
    vectors = embedder.embed(texts)
    return Prepared(body="\n\n".join(b.text for b in blocks), chunks=chunks,
                    vectors=vectors[:len(chunks)], summary=summary,
                    summary_vector=vectors[-1] if summary else None)


def save_document(conn: psycopg.Connection, *, document_id: str, title: str, category: str,
                  access_level: str, prepared: Prepared, source: str = "seed",
                  sha256: str | None = None, uploaded_by: str | None = None) -> None:
    """The caller commits, so a document and its chunks are saved together or not at all."""
    register_vector(conn)
    with conn.cursor() as cur:
        cur.execute(UPSERT_DOCUMENT, (document_id, title, category, access_level,
                                      prepared.summary, prepared.body, source, sha256,
                                      uploaded_by, uploaded_by))
        cur.execute("DELETE FROM chunks WHERE document_id = %s", (document_id,))
        for c, vector in zip(prepared.chunks, prepared.vectors):
            cur.execute(INSERT_CHUNK, (document_id, c.position, "body", c.page,
                                       c.paragraph_start, c.paragraph_end, c.text, vector))
        if prepared.summary:
            cur.execute(INSERT_CHUNK, (document_id, 0, "summary", None, None, None,
                                       prepared.summary, prepared.summary_vector))
