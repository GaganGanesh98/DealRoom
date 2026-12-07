"""Load the manifest and document texts into Postgres, chunked and embedded.
Safe to run more than once.

Usage: DATABASE_URL=postgresql://... python -m data_room.seed
"""

import os

import psycopg

from data_room.embeddings import Embedder, FastEmbedder
from data_room.models import load_manifest, load_text
from ingest.chunking import paragraphs
from ingest.index import prepare, save_document


def seed(conn: psycopg.Connection, embedder: Embedder) -> int:
    docs = load_manifest()
    for doc in docs:
        prepared = prepare(embedder, doc.title, paragraphs(load_text(doc.id)), doc.summary)
        save_document(conn, document_id=doc.id, title=doc.title, category=doc.category,
                      access_level=doc.access_level.value, prepared=prepared)
    conn.commit()
    return len(docs)


if __name__ == "__main__":
    with psycopg.connect(os.environ["DATABASE_URL"]) as connection:
        count = seed(connection, FastEmbedder())
    print(f"Seeded {count} documents")
