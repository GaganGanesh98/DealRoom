"""Load the manifest and document texts into Postgres. Safe to run more than once.

Usage: DATABASE_URL=postgresql://... python -m data_room.seed
"""

import os

import psycopg
from pgvector.psycopg import register_vector

from data_room.embeddings import Embedder, FastEmbedder
from data_room.models import load_manifest, load_text

UPSERT = """
INSERT INTO documents (id, title, category, access_level, summary, body,
                       body_embedding, summary_embedding)
VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
ON CONFLICT (id) DO UPDATE SET
    title = EXCLUDED.title, category = EXCLUDED.category,
    access_level = EXCLUDED.access_level, summary = EXCLUDED.summary,
    body = EXCLUDED.body, body_embedding = EXCLUDED.body_embedding,
    summary_embedding = EXCLUDED.summary_embedding
"""


def seed(conn: psycopg.Connection, embedder: Embedder) -> int:
    register_vector(conn)
    docs = load_manifest()
    bodies = [load_text(d.id) for d in docs]
    body_vectors = embedder.embed(bodies)
    summary_vectors = embedder.embed([d.summary or "" for d in docs])

    with conn.cursor() as cur:
        for doc, body, body_vec, summary_vec in zip(docs, bodies, body_vectors, summary_vectors):
            cur.execute(UPSERT, (
                doc.id, doc.title, doc.category, doc.access_level.value, doc.summary, body,
                body_vec, summary_vec if doc.summary else None,
            ))
    conn.commit()
    return len(docs)


if __name__ == "__main__":
    with psycopg.connect(os.environ["DATABASE_URL"]) as connection:
        count = seed(connection, FastEmbedder())
    print(f"Seeded {count} documents")
