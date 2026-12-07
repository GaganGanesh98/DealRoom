"""Google Drive, read-only: sign-in, listing folders, downloading files.

OAuth in four steps (the "authorization code" flow):
1. The API sends the browser to Google's consent page with our client id, the read-only
   Drive scope and a signed `state` that says which deal-room user started it.
2. Google sends the browser back to our callback with a one-time `code`.
3. The API swaps the code for an access token (server to server, with the client secret).
4. The API calls Drive with that token. It lives in this process's memory for its one
   hour of validity: never in the database, never in the browser. We ask for no refresh
   token (access_type=online), so nothing long-lived exists to steal.
Downloaded files go through the same pipeline as uploads (extract, scan, chunk, audit).
"""

import os
import secrets
import time
from dataclasses import dataclass
from urllib.parse import urlencode

import httpx

AUTH_URL = "https://accounts.google.com/o/oauth2/v2/auth"
TOKEN_URL = "https://oauth2.googleapis.com/token"
DRIVE = "https://www.googleapis.com/drive/v3"
SCOPE = "https://www.googleapis.com/auth/drive.readonly"
FOLDER = "application/vnd.google-apps.folder"

# Google's own formats have no file to download; Drive exports them to Office formats,
# which our extractors read. Other Google types (forms, drawings) are not supported.
EXPORTS = {
    "application/vnd.google-apps.document":
        ("application/vnd.openxmlformats-officedocument.wordprocessingml.document", ".docx"),
    "application/vnd.google-apps.spreadsheet":
        ("application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", ".xlsx"),
}


class DriveError(Exception):
    """Drive or Google sign-in failed. The message is safe to show the user."""


@dataclass(frozen=True)
class Config:
    client_id: str
    client_secret: str
    redirect_uri: str

    @staticmethod
    def from_env() -> "Config | None":
        """None when the OAuth client is not set up: Drive import is then switched off."""
        values = [os.environ.get(k) for k in
                  ("GOOGLE_CLIENT_ID", "GOOGLE_CLIENT_SECRET", "GOOGLE_REDIRECT_URI")]
        return Config(*values) if all(values) else None


@dataclass(frozen=True)
class DriveFile:
    id: str
    name: str  # with the extension we will treat it as, e.g. "Board minutes.docx"
    mime_type: str
    size: int | None  # None for Google Docs/Sheets: Drive does not report it
    is_folder: bool


def consent_url(config: Config, state: str) -> str:
    return AUTH_URL + "?" + urlencode({
        "client_id": config.client_id, "redirect_uri": config.redirect_uri,
        "response_type": "code", "scope": SCOPE, "state": state,
        "access_type": "online",  # no refresh token
        "include_granted_scopes": "false", "prompt": "select_account",
    })


def exchange_code(config: Config, code: str, http: httpx.Client) -> tuple[str, int]:
    """One-time code -> (access token, seconds until it expires)."""
    response = http.post(TOKEN_URL, data={
        "code": code, "client_id": config.client_id, "client_secret": config.client_secret,
        "redirect_uri": config.redirect_uri, "grant_type": "authorization_code",
    })
    if response.status_code != 200:
        raise DriveError("Google sign-in failed; try again")
    body = response.json()
    if SCOPE not in body.get("scope", "").split():
        raise DriveError("Drive read access was not granted")
    return body["access_token"], int(body.get("expires_in", 3600))


def list_folder(token: str, folder_id: str, http: httpx.Client) -> list[DriveFile]:
    """Direct children of a folder ("root" = My Drive), folders first, then by name."""
    files: list[DriveFile] = []
    page_token = None
    while True:
        params = {"q": f"'{_quote(folder_id)}' in parents and trashed = false",
                  "fields": "nextPageToken, files(id, name, mimeType, size)",
                  "pageSize": 1000, "orderBy": "folder,name",
                  "supportsAllDrives": "true", "includeItemsFromAllDrives": "true"}
        if page_token:
            params["pageToken"] = page_token
        body = _get(http, token, f"{DRIVE}/files", params).json()
        files += [_file(f) for f in body.get("files", [])]
        page_token = body.get("nextPageToken")
        if not page_token:
            return files


def list_tree(token: str, folder_id: str, http: httpx.Client, prefix: str = "",
              limit: int = 500) -> list[tuple[str, DriveFile]]:
    """Every file under a folder, with its path inside it ("Finance/Q3.pdf").
    Stops at `limit` files so one click cannot start importing a whole company drive."""
    found: list[tuple[str, DriveFile]] = []
    for item in list_folder(token, folder_id, http):
        path = f"{prefix}{item.name}"
        if item.is_folder:
            found += list_tree(token, item.id, http, f"{path}/", limit - len(found))
        else:
            found.append((path, item))
        if len(found) >= limit:
            break
    return found[:limit]


def download(token: str, file: DriveFile, http: httpx.Client, max_bytes: int) -> bytes:
    if file.mime_type in EXPORTS:
        url, params = f"{DRIVE}/files/{file.id}/export", {"mimeType": EXPORTS[file.mime_type][0]}
    else:
        url, params = f"{DRIVE}/files/{file.id}", {"alt": "media", "supportsAllDrives": "true"}
    data = bytearray()
    with http.stream("GET", url, params=params, headers=_auth(token)) as response:
        if response.status_code != 200:
            raise DriveError(f"Drive refused the download ({response.status_code})")
        for part in response.iter_bytes():
            data += part
            if len(data) > max_bytes:  # stop reading; the size check upstream rejects it
                break
    return bytes(data)


def get_file(token: str, file_id: str, http: httpx.Client) -> DriveFile:
    return _file(_get(http, token, f"{DRIVE}/files/{_quote(file_id)}",
                      {"fields": "id, name, mimeType, size", "supportsAllDrives": "true"}).json())


class TokenStore:
    """Drive access tokens by a random session id, in memory, deleted once expired.
    Each session belongs to the deal-room user who signed in to Google."""

    def __init__(self) -> None:
        self._sessions: dict[str, tuple[str, str, float]] = {}  # id -> (user, token, expiry)

    def add(self, user: str, token: str, expires_in: int) -> str:
        session = secrets.token_urlsafe(24)
        self._sessions[session] = (user, token, time.time() + expires_in - 60)
        return session

    def get(self, session: str, user: str) -> str | None:
        entry = self._sessions.get(session)
        if entry is None or entry[2] < time.time():
            self._sessions.pop(session, None)
            return None
        return entry[1] if entry[0] == user else None  # someone else's session: no token


def _file(raw: dict) -> DriveFile:
    name, mime = raw["name"], raw["mimeType"]
    if mime in EXPORTS and not name.lower().endswith(EXPORTS[mime][1]):
        name += EXPORTS[mime][1]
    return DriveFile(raw["id"], name, mime, int(raw["size"]) if raw.get("size") else None,
                     mime == FOLDER)


def _get(http: httpx.Client, token: str, url: str, params: dict) -> httpx.Response:
    response = http.get(url, params=params, headers=_auth(token))
    if response.status_code == 401:
        raise DriveError("Google sign-in expired; connect Drive again")
    if response.status_code != 200:
        raise DriveError(f"Drive refused the request ({response.status_code})")
    return response


def _auth(token: str) -> dict:
    return {"Authorization": f"Bearer {token}"}


def _quote(value: str) -> str:
    """Drive ids are letters, digits, - and _. Anything else is refused rather than
    escaped, so an id can never change the meaning of the search query."""
    if not value or not all(c.isalnum() or c in "-_" for c in value):
        raise DriveError("invalid Drive id")
    return value
