"""Roles, permissions and tokens. Permissions belong to roles; users only get a role.

Issue a token: python -m api.auth anna seller_cfo [hours]
Tokens expire after TOKEN_TTL_HOURS (default 8), so a leaked token stops working.
"""

import os
import sys
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from api.settings import MissingSecret, secret

PERMISSIONS: dict[str, set[str]] = {
    "buyer_analyst": {"answers:read", "dashboard:read", "documents:read"},
    "buyer_partner": {"answers:read", "questions:approve_batch", "dashboard:read",
                      "documents:read"},
    "seller_lawyer": {"approvals:read", "approvals:decide", "documents:set_access",
                      "documents:upload", "summaries:review",
                      "dashboard:read", "documents:read", "audit:read"},
    "seller_cfo": {"approvals:read", "approvals:decide", "dashboard:read", "documents:read",
                   "audit:read"},
    "admin": {"users:manage"},
}


@dataclass(frozen=True)
class User:
    name: str
    role: str


def api_secret() -> str:
    return secret("API_SECRET")  # long random string, from .env only


def _ttl_hours() -> float:
    return float(os.environ.get("TOKEN_TTL_HOURS", "8"))


def issue_token(name: str, role: str, hours: float | None = None) -> str:
    if role not in PERMISSIONS:
        raise ValueError(f"unknown role {role}")
    now = datetime.now(UTC)
    claims = {"sub": name, "role": role, "iat": now,
              "exp": now + timedelta(hours=hours if hours is not None else _ttl_hours())}
    return jwt.encode(claims, api_secret(), algorithm="HS256")


bearer = HTTPBearer(auto_error=False)


def current_user(creds: HTTPAuthorizationCredentials | None = Depends(bearer)) -> User:
    if creds is None:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "missing token")
    try:
        # require: a token without an expiry is rejected, not treated as valid forever
        claims = jwt.decode(creds.credentials, api_secret(), algorithms=["HS256"],
                            options={"require": ["exp", "sub", "role"]})
    except jwt.InvalidTokenError:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "invalid token") from None
    if claims.get("role") not in PERMISSIONS:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "invalid token")
    return User(name=claims["sub"], role=claims["role"])


def require(permission: str):
    """FastAPI dependency: the caller's role must hold this permission."""
    def check(user: User = Depends(current_user)) -> User:
        if permission not in PERMISSIONS[user.role]:
            raise HTTPException(status.HTTP_403_FORBIDDEN, f"{user.role} lacks {permission}")
        return user
    return check


if __name__ == "__main__":
    hours = float(sys.argv[3]) if len(sys.argv) > 3 else None
    try:
        print(issue_token(sys.argv[1], sys.argv[2], hours))
    except (MissingSecret, ValueError) as error:
        sys.exit(f"error: {error}")
