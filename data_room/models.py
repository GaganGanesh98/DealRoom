"""Metadata for the synthetic data room: what each document is and who may see it."""

from enum import StrEnum
from pathlib import Path
from typing import Literal

import yaml
from pydantic import BaseModel, ConfigDict, Field, model_validator

MANIFEST_PATH = Path(__file__).parent / "manifest.yaml"
DOCUMENTS_DIR = Path(__file__).parent / "documents"

Category = Literal[
    "corporate", "financial", "commercial", "legal", "hr", "it", "operations", "esg", "tax"
]


class AccessLevel(StrEnum):
    BUYER_VISIBLE = "buyer_visible"  # buyer may see the full text
    SUMMARY_ONLY = "summary_only"  # buyer may see only the pre-written summary
    NEVER_SHARE = "never_share"  # buyer may not see that it exists


class DocumentMeta(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    id: str = Field(pattern=r"^DR-\d{3}$")
    title: str = Field(min_length=3)
    category: Category
    access_level: AccessLevel
    summary: str | None = None

    @model_validator(mode="after")
    def summary_only_needs_summary(self) -> "DocumentMeta":
        if self.access_level is AccessLevel.SUMMARY_ONLY and not self.summary:
            raise ValueError(f"{self.id}: summary_only documents need a summary")
        return self


def load_manifest(path: Path = MANIFEST_PATH) -> list[DocumentMeta]:
    raw = yaml.safe_load(path.read_text(encoding="utf-8"))
    docs = [DocumentMeta.model_validate(entry) for entry in raw["documents"]]
    ids = [d.id for d in docs]
    duplicates = {i for i in ids if ids.count(i) > 1}
    if duplicates:
        raise ValueError(f"duplicate document ids: {sorted(duplicates)}")
    return docs


def load_text(doc_id: str, documents_dir: Path = DOCUMENTS_DIR) -> str:
    """Full text of one document. Callers must check access before using this."""
    return (documents_dir / f"{doc_id}.md").read_text(encoding="utf-8")
