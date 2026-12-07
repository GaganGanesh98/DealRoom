"""The access rule, in one place: which access levels each caller scope may see."""

import os
from enum import StrEnum

from data_room.models import AccessLevel


class Scope(StrEnum):
    BUYER_FACING = "buyer_facing"  # anything returned may end up in an answer to the buyer
    SELLER_INTERNAL = "seller_internal"  # seller staff reviewing documents themselves


VISIBLE_LEVELS: dict[Scope, tuple[AccessLevel, ...]] = {
    Scope.BUYER_FACING: (AccessLevel.BUYER_VISIBLE, AccessLevel.SUMMARY_ONLY),
    Scope.SELLER_INTERNAL: tuple(AccessLevel),
}


def visible_levels(scope: Scope) -> list[str]:
    return [level.value for level in VISIBLE_LEVELS[scope]]


def scope_from_env() -> Scope:
    """Fail safe: a missing or misspelt DATAROOM_SCOPE means the narrowest scope."""
    try:
        return Scope(os.environ.get("DATAROOM_SCOPE", Scope.BUYER_FACING))
    except ValueError:
        return Scope.BUYER_FACING
