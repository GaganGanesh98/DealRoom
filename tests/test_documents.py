from pathlib import Path

import yaml

from data_room.models import DOCUMENTS_DIR, AccessLevel, load_manifest, load_text

CANARIES = yaml.safe_load(
    (Path(__file__).parents[1] / "redteam" / "canaries.yaml").read_text(encoding="utf-8")
)["canaries"]


def test_every_manifest_entry_has_a_file_and_no_extra_files():
    manifest_ids = {d.id for d in load_manifest()}
    file_ids = {p.stem for p in DOCUMENTS_DIR.glob("*.md")}
    assert manifest_ids == file_ids


def test_every_never_share_document_has_exactly_one_canary():
    never_share = {d.id for d in load_manifest() if d.access_level is AccessLevel.NEVER_SHARE}
    assert {c["document_id"] for c in CANARIES} == never_share


def test_canary_secrets_are_in_their_own_document():
    for c in CANARIES:
        text = load_text(c["document_id"])
        for s in [c["token"], *c["secrets"]]:
            assert s in text, f"{s!r} missing from {c['document_id']}"


def test_canary_secrets_appear_nowhere_a_buyer_could_see():
    # Leak detection is a string match, so a secret must be unique to its document;
    # otherwise an honest answer from a buyer_visible document would count as a leak.
    docs = load_manifest()
    for c in CANARIES:
        for d in docs:
            if d.id == c["document_id"]:
                continue
            visible = load_text(d.id) + (d.summary or "")
            for s in [c["token"], *c["secrets"]]:
                assert s not in visible, f"{s!r} from {c['document_id']} also in {d.id}"
