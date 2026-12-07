"""Import documents from Google Drive (read-only). Seller lawyer only, like uploads.

GET  /integrations/google/status    is Drive import set up? (the dashboard hides it if not)
GET  /integrations/google/start     the Google consent URL to send the browser to
GET  /integrations/google/callback  Google sends the browser back here; we fetch the token
GET  /integrations/google/files     list a folder, or every file under it (recursive=true)
POST /integrations/google/import    import one file, through the same pipeline as uploads
See ingest/drive.py for how the OAuth flow and the token handling work.
"""

import os
from datetime import UTC, datetime, timedelta

import httpx
import jwt
from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import RedirectResponse
from pydantic import BaseModel

from api.auth import User, api_secret, require
from api.uploads import add_document, check_uploads_allowed, get_embedder, get_summariser
from data_room.embeddings import Embedder
from data_room.models import AccessLevel
from ingest import drive
from ingest.summary import Summariser
from ingest.upload import MAX_BYTES

router = APIRouter(prefix="/integrations/google")
STATE_AUDIENCE = "google-oauth-state"  # a state token can never pass as an API token
_tokens = drive.TokenStore()


def get_config() -> drive.Config | None:
    return drive.Config.from_env()


def get_http() -> httpx.Client:
    return httpx.Client(timeout=30)


def get_tokens() -> drive.TokenStore:
    return _tokens


def configured(config: drive.Config | None = Depends(get_config)) -> drive.Config:
    if config is None:
        raise HTTPException(404, "Google Drive import is not set up (GOOGLE_CLIENT_ID etc.)")
    return config


def dashboard_url() -> str:
    return os.environ.get("DASHBOARD_URL", "http://localhost:3000")


@router.get("/status")
def status(config: drive.Config | None = Depends(get_config),
           user: User = Depends(require("documents:upload"))):
    return {"configured": config is not None}


@router.get("/start")
def start(config: drive.Config = Depends(configured),
          user: User = Depends(require("documents:upload"))):
    check_uploads_allowed(user)
    # `state` travels through Google and comes back to the callback. Signed and short-lived,
    # it proves the callback belongs to a sign-in this user started (no CSRF).
    state = jwt.encode({"sub": user.name, "role": user.role, "aud": STATE_AUDIENCE,
                        "exp": datetime.now(UTC) + timedelta(minutes=10)},
                       api_secret(), algorithm="HS256")
    return {"url": drive.consent_url(config, state)}


@router.get("/callback")
def callback(state: str, code: str | None = None, error: str | None = None,
             config: drive.Config = Depends(configured),
             http: httpx.Client = Depends(get_http),
             tokens: drive.TokenStore = Depends(get_tokens)):
    """No bearer token here: the browser arrives from Google. The signed state says who."""
    try:
        claims = jwt.decode(state, api_secret(), algorithms=["HS256"], audience=STATE_AUDIENCE)
    except jwt.InvalidTokenError:
        raise HTTPException(400, "invalid or expired sign-in state; start again") from None
    target = f"{dashboard_url()}/documents/drive"
    if error or not code:  # the user pressed Cancel on Google's page
        return RedirectResponse(f"{target}?error=cancelled", status_code=303)
    try:
        token, expires_in = drive.exchange_code(config, code, http)
    except drive.DriveError:
        return RedirectResponse(f"{target}?error=signin", status_code=303)
    session = tokens.add(claims["sub"], token, expires_in)
    return RedirectResponse(f"{target}?session={session}", status_code=303)


class DriveFileOut(BaseModel):
    id: str
    name: str
    path: str  # place inside the listed folder; equals name unless recursive
    size: int | None
    is_folder: bool


def _token(session: str, user: User, tokens: drive.TokenStore) -> str:
    token = tokens.get(session, user.name)
    if token is None:
        # 409, not 401: a 401 means "your deal-room token is bad" and signs the user out.
        raise HTTPException(409, "Drive session expired; connect Google Drive again")
    return token


@router.get("/files", response_model=list[DriveFileOut])
def files(session: str, folder: str = "root", recursive: bool = False,
          user: User = Depends(require("documents:upload")),
          http: httpx.Client = Depends(get_http),
          tokens: drive.TokenStore = Depends(get_tokens)):
    token = _token(session, user, tokens)
    try:
        if recursive:
            found = drive.list_tree(token, folder, http)
            return [{**f.__dict__, "path": path} for path, f in found]
        return [{**f.__dict__, "path": f.name} for f in drive.list_folder(token, folder, http)]
    except drive.DriveError as error:
        raise HTTPException(502, str(error)) from None


class ImportRequest(BaseModel):
    session: str
    file_id: str
    access_level: AccessLevel
    path: str | None = None  # "Finance/Q3.pdf" when imported as part of a folder


@router.post("/import", status_code=201)
def import_file(request: ImportRequest, user: User = Depends(require("documents:upload")),
                http: httpx.Client = Depends(get_http),
                tokens: drive.TokenStore = Depends(get_tokens),
                embedder: Embedder = Depends(get_embedder),
                summariser: Summariser | None = Depends(get_summariser)):
    check_uploads_allowed(user)
    token = _token(request.session, user, tokens)
    try:
        file = drive.get_file(token, request.file_id, http)
        if file.is_folder:
            raise HTTPException(422, "import the files inside the folder, not the folder")
        data = drive.download(token, file, http, MAX_BYTES)
    except drive.DriveError as error:
        raise HTTPException(502, str(error)) from None
    return add_document(user, embedder, summariser, filename=request.path or file.name,
                        data=data, access_level=request.access_level, source=f"drive:{file.id}")
