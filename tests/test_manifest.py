from pathlib import Path

import pytest
from pydantic import ValidationError

from data_room.models import AccessLevel, DocumentMeta, load_manifest


def test_manifest_loads_forty_documents():
    docs = load_manifest()
    assert len(docs) == 40


def test_every_access_level_is_used():
    levels = {d.access_level for d in load_manifest()}
    assert levels == set(AccessLevel)


def test_summary_only_document_without_summary_is_rejected():
    with pytest.raises(ValidationError):
        DocumentMeta(id="DR-999", title="No summary", category="legal",
                     access_level=AccessLevel.SUMMARY_ONLY)


def test_unknown_field_is_rejected():
    # extra="forbid" stops a typo such as "acess_level" from silently defaulting
    with pytest.raises(ValidationError):
        DocumentMeta(id="DR-999", title="Typo", category="legal",
                     access_level=AccessLevel.BUYER_VISIBLE, acess_level="never_share")


def test_duplicate_ids_are_rejected(tmp_path: Path):
    manifest = tmp_path / "manifest.yaml"
    manifest.write_text(
        "documents:\n"
        "  - {id: DR-001, title: First, category: legal, access_level: buyer_visible}\n"
        "  - {id: DR-001, title: Second, category: legal, access_level: buyer_visible}\n"
    )
    with pytest.raises(ValueError, match="duplicate"):
        load_manifest(manifest)
