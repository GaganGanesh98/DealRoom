"""Checks an upload must pass before it may be shared with buyers.

1. Secret patterns: API keys, private keys, IBANs and our planted canary tokens.
2. Duplication: a passage that (nearly) repeats a never_share passage. This catches
   someone uploading a copy of a confidential document under a looser access level.

The scan only blocks uploads that buyers could see (buyer_visible, summary_only).
A never_share upload is not scanned: buyers never get it, whatever it contains.
"""

import re
from dataclasses import dataclass

import numpy as np
import psycopg
from pgvector.psycopg import register_vector

# Regexes for things that must never reach a buyer. Each is named, so a block says why.
SECRET_PATTERNS = {
    "canary token": re.compile(r"\b[A-Z]{2,5}-CANARY-[A-Z]+-\d{4}\b"),
    "private key": re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----"),
    "AWS access key": re.compile(r"\bAKIA[0-9A-Z]{16}\b"),
    "API key": re.compile(r"\b(?:sk|gsk|ghp|xox[bp])[-_][A-Za-z0-9_-]{20,}"),
    "IBAN": re.compile(r"\b[A-Z]{2}\d{2}(?: ?[A-Z0-9]{4}){3,7}(?: ?[A-Z0-9]{1,3})?\b"),
}
# Cosine similarity above which a passage counts as a copy. Paraphrases of the same topic
# score lower; a guess to check against real uploads (bge-small embeddings).
DUPLICATE_THRESHOLD = 0.97


@dataclass(frozen=True)
class Finding:
    kind: str  # e.g. "IBAN", or "copy of never_share DR-012"
    where: str  # chunk location, e.g. "p.2 ¶3"

    def __str__(self) -> str:
        return f"{self.kind} at {self.where}"


def find_secrets(chunks: list[tuple[str, str]]) -> list[Finding]:
    """chunks: (location, text) pairs. The matched text is not returned, only its kind,
    so the block message and the audit log do not repeat the secret."""
    return [Finding(name, location)
            for location, text in chunks
            for name, pattern in SECRET_PATTERNS.items() if pattern.search(text)]


def find_never_share_copies(conn: psycopg.Connection, chunks: list[tuple[str, list[float]]],
                            threshold: float = DUPLICATE_THRESHOLD) -> list[Finding]:
    """chunks: (location, embedding) pairs of the new upload."""
    register_vector(conn)
    findings = []
    for location, vector in chunks:
        row = conn.execute(
            "SELECT c.document_id, 1 - (c.embedding <=> %s) AS similarity "
            "FROM chunks c JOIN documents d ON d.id = c.document_id "
            "WHERE d.access_level = 'never_share' AND c.kind = 'body' "
            "ORDER BY similarity DESC LIMIT 1",
            (np.array(vector),),
        ).fetchone()
        if row and row[1] >= threshold:
            findings.append(Finding(f"copy of never_share {row[0]}", location))
    return findings
