"""Demo sign-in: hands out a short-lived token for any deal role, so a visitor can try
the dashboard from each side without running python -m api.auth.

Off unless DEMO_MODE=true. When off, the route answers 404 as if it did not exist.
Never turn it on for a deployment with real data: anyone who can reach the API can
then act as any role. That is fine here, because the data room is synthetic.
"""

import os
from typing import Literal

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from api.auth import issue_token

DEMO_TOKEN_HOURS = 1
router = APIRouter()

# admin is left out on purpose: it manages users, which a demo visitor has no need for.
DemoRole = Literal["buyer_analyst", "buyer_partner", "seller_lawyer", "seller_cfo"]


def demo_enabled() -> bool:
    return os.environ.get("DEMO_MODE", "").lower() == "true"


class DemoRequest(BaseModel):
    role: DemoRole


@router.post("/demo/token")
def demo_token(request: DemoRequest):
    if not demo_enabled():
        raise HTTPException(404, "Not Found")
    token = issue_token(f"demo_{request.role}", request.role, hours=DEMO_TOKEN_HOURS)
    return {"token": token, "role": request.role}
