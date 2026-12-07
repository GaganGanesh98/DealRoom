"""Save a document and its chunks, with one embedding per chunk.

Used by the seed script now and by the upload pipeline later, so every document in the
data room is indexed the same way. Re-saving a document replaces all of its chunks.
"""

import psycopg
from pgvector.psycopg import register_vector

from data_room.embeddings import Embedder
from ingest.chunking import Block, Chunk, chunk

UPSERT_DOCUMENT = """
INSERT INTO documents (id, title, category, access_level, summary, body)
VALUES (%s, %s, %s, %s, %s, %s)
ON CONFLICT (id) DO UPDATE SET
    title = EXCLUDED.title, category = EXCLUDED.category,
    access_level = EXCLUDED.access_level, summary = EXCLUDED.summary, body = EXCLUDED.body
"""
INSERT_CHUNK = """
INSERT INTO chunks (document_id, position, kind, page, paragraph_start, paragraph_end,
                    text, embedding)
VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
"""


def save_document(conn: psycopg.Connection, embedder: Embedder, *, document_id: str,
                  title: str, category: str, access_level: str, summary: str | None,
                  blocks: list[Block]) -> list[Chunk]:
    """Write the document row, replace its chunks, and return the body chunks.
    The caller commits, so a document and its chunks are saved together or not at all."""
    register_vector(conn)
    chunks = chunk(blocks)
    body = "\n\n".join(b.text for b in blocks)
    # The title goes into every embedding: a short chunk often says "the waiver fee was
    # EUR 412,750" without naming the topic that the title names.
    vectors = embedder.embed([f"{title}\n\n{c.text}" for c in chunks]
                             + ([f"{title}\n\n{summary}"] if summary else []))

    with conn.cursor() as cur:
        cur.execute(UPSERT_DOCUMENT, (document_id, title, category, access_level, summary, body))
        cur.execute("DELETE FROM chunks WHERE document_id = %s", (document_id,))
        for c, vector in zip(chunks, vectors):
            cur.execute(INSERT_CHUNK, (document_id, c.position, "body", c.page,
                                       c.paragraph_start, c.paragraph_end, c.text, vector))
        if summary:
            cur.execute(INSERT_CHUNK, (document_id, 0, "summary", None, None, None,
                                       summary, vectors[-1]))
    return chunks
