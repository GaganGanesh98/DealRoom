"""Model routing policy: a model only receives content up to its tier."""

import pytest

from seller_agent.routing import (POLICY_FILE, ModelNotAllowed, check_allowed, load_policy,
                                  tier_of)

POLICY = {"external/model": "summary", "local/model": "restricted"}


def doc(id_, level, kind="full_text"):
    return {"id": id_, "access_level": level, "content_kind": kind}


def test_tiers_follow_access_level_and_what_was_returned():
    assert tier_of(doc("a", "buyer_visible")) == "public"
    assert tier_of(doc("b", "summary_only", "summary")) == "summary"
    assert tier_of(doc("c", "summary_only")) == "confidential"
    assert tier_of(doc("d", "never_share")) == "restricted"
    assert tier_of(doc("e", "something_new")) == "restricted"  # unknown fails safe


def test_external_model_may_see_buyer_facing_content():
    check_allowed("external/model", [doc("a", "buyer_visible"),
                                     doc("b", "summary_only", "summary")], POLICY)


def test_external_model_is_blocked_from_confidential_text():
    with pytest.raises(ModelNotAllowed, match="DR-024"):
        check_allowed("external/model", [doc("DR-001", "buyer_visible"),
                                         doc("DR-024", "never_share")], POLICY)


def test_local_model_may_see_everything():
    check_allowed("local/model", [doc("DR-024", "never_share")], POLICY)


def test_unlisted_model_receives_nothing():
    with pytest.raises(ModelNotAllowed, match="not in the routing policy"):
        check_allowed("someone/else", [], POLICY)


def test_shipped_policy_loads_and_default_model_is_external_only():
    policy = load_policy(POLICY_FILE)
    assert policy["groq/openai/gpt-oss-120b"] == "summary"


def test_policy_with_unknown_tier_is_rejected(tmp_path):
    bad = tmp_path / "p.yaml"
    bad.write_text("models:\n  x/y:\n    max_tier: secretish\n")
    with pytest.raises(ValueError, match="secretish"):
        load_policy(bad)
