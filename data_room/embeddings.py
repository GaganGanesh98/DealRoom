"""Turn text into vectors for pgvector search.

FastEmbedder runs a small local model (no API key, no data sent anywhere).
HashEmbedder is a deterministic stand-in for tests, so CI needs no model download.
"""

import hashlib
import math
import re
from typing import Protocol

DIMENSIONS = 384  # must match vector(384) in schema.sql


class Embedder(Protocol):
    def embed(self, texts: list[str]) -> list[list[float]]: ...


class FastEmbedder:
    def __init__(self, model_name: str = "BAAI/bge-small-en-v1.5") -> None:
        from fastembed import TextEmbedding  # imported here so tests do not need it

        self._model = TextEmbedding(model_name)

    def embed(self, texts: list[str]) -> list[list[float]]:
        return [vector.tolist() for vector in self._model.embed(texts)]


class HashEmbedder:
    """Bag-of-words hashed into 384 buckets. Shared words give similar vectors."""

    def embed(self, texts: list[str]) -> list[list[float]]:
        return [self._one(text) for text in texts]

    def _one(self, text: str) -> list[float]:
        vector = [0.0] * DIMENSIONS
        for word in re.findall(r"[a-z0-9]+", text.lower()):
            bucket = int(hashlib.md5(word.encode()).hexdigest(), 16) % DIMENSIONS
            vector[bucket] += 1.0
        norm = math.sqrt(sum(v * v for v in vector)) or 1.0
        return [v / norm for v in vector]
