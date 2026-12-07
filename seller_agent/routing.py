"""Model routing policy: which models may see which data-room content.

The data room decides what the seller agent can read. This file decides which model
that text may be sent to. Both checks run in code, before the model call.
"""

from pathlib import Path

import yaml

POLICY_FILE = Path(__file__).parents[1] / "config" / "model_routing.yaml"
TIERS = ["public", "summary", "confidential", "restricted"]  # lowest to highest


class ModelNotAllowed(Exception):
    """Raised before the call, so the text is never sent."""


def tier_of(document: dict) -> str:
    """Sensitivity of one retrieved document, from its access level and what was returned."""
    level, kind = document["access_level"], document["content_kind"]
    if level == "buyer_visible":
        return "public"
    if level == "summary_only":
        return "summary" if kind == "summary" else "confidential"
    return "restricted"  # never_share, or any level this code does not know


def load_policy(path: Path = POLICY_FILE) -> dict[str, str]:
    """Model name -> highest tier it may receive."""
    models = yaml.safe_load(path.read_text(encoding="utf-8"))["models"]
    policy = {name: entry["max_tier"] for name, entry in models.items()}
    unknown = set(policy.values()) - set(TIERS)
    if unknown:
        raise ValueError(f"unknown tier(s) in {path.name}: {sorted(unknown)}")
    return policy


def check_allowed(model: str, documents: list[dict], policy: dict[str, str]) -> None:
    if model not in policy:
        raise ModelNotAllowed(f"{model} is not in the routing policy")
    limit = TIERS.index(policy[model])
    too_high = [d["id"] for d in documents if TIERS.index(tier_of(d)) > limit]
    if too_high:
        raise ModelNotAllowed(
            f"{model} may receive up to '{policy[model]}'; blocked {', '.join(too_high)}")
