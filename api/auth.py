"""Roles, permissions and tokens. Permissions belong to roles; users only get a role.

Issue a token: python -m api.auth anna seller_cfo
"""

import os
import sys
from dataclasses import dataclass

import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

PERMISSIONS: dict[str, set[str]] = {
    "buyer_analyst": {"answers:read", "dashboard:read"},
    "buyer_partner": {"answers:read", "questions:approve_batch", "dashboard:read"},
    "seller_lawyer": {"approvals:read", "approvals:decide", "documents:set_access",
                      "dashboard:read"},
    "seller_cfo": {"approvals:read", "approvals:decide", "dashboard:read"},
    "admin": {"users:manage"},
}


@dataclass(frozen=True)
class User:
    name: str
    role: str


def _secret() -> str:
    return os.environ["API_SECRET"]  # long random string, from .env only


def issue_token(name: str, role: str) -> str:
    if role not in PERMISSIONS:
        raise ValueError(f"unknown role {role}")
    return jwt.encode({"sub": name, "role": role}, _secret(), algorithm="HS256")


bearer = HTTPBearer(auto_error=False)


def current_user(creds: HTTPAuthorizationCredentials | None = Depends(bearer)) -> User:
    if creds is None:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "missing token")
    try:
        claims = jwt.decode(creds.credentials, _secret(), algorithms=["HS256"])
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
    print(issue_token(sys.argv[1], sys.argv[2]))
