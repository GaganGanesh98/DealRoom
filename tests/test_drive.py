"""Google Drive import against a fake Google (httpx.MockTransport): no network, no account.
The upload pipeline behind it is the real one, so it needs Postgres."""

import os
from io import BytesIO
from urllib.parse import parse_qs, urlparse

import httpx
import psycopg
import pytest
from fastapi.testclient import TestClient

from data_room.embeddings import HashEmbedder
from data_room.seed import seed
from ingest import drive

DATABASE_URL = os.environ.get("DATABASE_URL")
needs_db = pytest.mark.skipif(not DATABASE_URL, reason="DATABASE_URL not set")
CONFIG = drive.Config("client-id", "client-secret", "http://localhost:8000/integrations/google/callback")


def docx_bytes(text: str) -> bytes:
    from docx import Document
    doc, buffer = Document(), BytesIO()
    doc.add_paragraph(text)
    doc.save(buffer)
    return buffer.getvalue()


# A tiny Drive: root has a folder "Finance" and a Google Doc; Finance has a text file.
FILES = {
    "fold1": {"id": "fold1", "name": "Finance", "mimeType": drive.FOLDER, "parent": "root"},
    "gdoc1": {"id": "gdoc1", "name": "Board minutes", "parent": "root",
              "mimeType": "application/vnd.google-apps.document"},
    "txt1": {"id": "txt1", "name": "Kiwi depot lease.txt", "mimeType": "text/plain",
             "size": "40", "parent": "fold1"},
}
CONTENT = {"txt1": b"The kiwi depot lease runs until 2032.",
           "gdoc1": docx_bytes("Board approved the tapir warehouse.")}


def fake_google(request: httpx.Request) -> httpx.Response:
    url = request.url
    if str(url) == drive.TOKEN_URL:
        form = parse_qs(request.content.decode())
        if form["code"] != ["good-code"] or form["client_secret"] != ["client-secret"]:
            return httpx.Response(400, json={"error": "invalid_grant"})
        return httpx.Response(200, json={"access_token": "ya29.fake", "expires_in": 3599,
                                         "scope": drive.SCOPE, "token_type": "Bearer"})
    if request.headers.get("Authorization") != "Bearer ya29.fake":
        return httpx.Response(401)
    path = url.path.removeprefix("/drive/v3/files")
    if path == "":  # files.list
        parent = url.params["q"].split("'")[1]
        children = [{k: v for k, v in f.items() if k != "parent"}
                    for f in FILES.values() if f["parent"] == parent]
        return httpx.Response(200, json={"files": children})
    file_id, _, action = path.strip("/").partition("/")
    if action == "export":
        assert "wordprocessingml" in url.params["mimeType"]
        return httpx.Response(200, content=CONTENT[file_id])
    if url.params.get("alt") == "media":
        return httpx.Response(200, content=CONTENT[file_id])
    raw = FILES[file_id]
    return httpx.Response(200, json={k: v for k, v in raw.items() if k != "parent"})


def http() -> httpx.Client:
    return httpx.Client(transport=httpx.MockTransport(fake_google))


def test_consent_url_asks_for_read_only_and_no_refresh_token():
    query = parse_qs(urlparse(drive.consent_url(CONFIG, "s")).query)
    assert query["scope"] == [drive.SCOPE]
    assert query["access_type"] == ["online"]
    assert query["state"] == ["s"]


def test_google_docs_are_exported_and_named_as_office_files():
    files = drive.list_folder("ya29.fake", "root", http())
    assert [(f.name, f.is_folder) for f in files] == [("Finance", True), ("Board minutes.docx", False)]


def test_tree_gives_paths_inside_the_folder():
    paths = [p for p, _ in drive.list_tree("ya29.fake", "root", http())]
    assert paths == ["Finance/Kiwi depot lease.txt", "Board minutes.docx"]


def test_ids_cannot_inject_into_the_drive_query():
    with pytest.raises(drive.DriveError):
        drive.list_folder("ya29.fake", "root' or name contains 'x", http())


def test_token_store_keeps_sessions_per_user_and_expires_them():
    store = drive.TokenStore()
    session = store.add("maria", "tok", expires_in=3600)
    assert store.get(session, "maria") == "tok"
    assert store.get(session, "someone_else") is None
    assert store.get(store.add("maria", "old", expires_in=30), "maria") is None  # 60 s margin


@pytest.fixture
def client():
    os.environ.setdefault("API_SECRET", "test-secret-not-for-production-0123456789abcdef")
    from api.drive import get_config, get_http
    from api.main import app
    from api.uploads import get_embedder, get_summariser

    with psycopg.connect(DATABASE_URL) as conn:
        seed(conn, HashEmbedder())
    app.dependency_overrides.update({get_config: lambda: CONFIG, get_http: http,
                                     get_embedder: HashEmbedder, get_summariser: lambda: None})
    yield TestClient(app)
    app.dependency_overrides.clear()
    with psycopg.connect(DATABASE_URL) as conn:
        conn.execute("DELETE FROM documents WHERE source <> 'seed'")


def headers(role="seller_lawyer", name="maria"):
    from api.auth import issue_token
    return {"Authorization": f"Bearer {issue_token(name, role)}"}


def connect(client) -> str:
    """Start -> (Google consent, skipped) -> callback -> session id."""
    url = client.get("/integrations/google/start", headers=headers()).json()["url"]
    state = parse_qs(urlparse(url).query)["state"][0]
    response = client.get("/integrations/google/callback", params={"state": state, "code": "good-code"},
                          follow_redirects=False)
    assert response.status_code == 303
    target = urlparse(response.headers["location"])
    assert target.path == "/documents/drive"
    return parse_qs(target.query)["session"][0]


@needs_db
def test_folder_import_end_to_end(client):
    session = connect(client)
    listing = client.get("/integrations/google/files", headers=headers(),
                         params={"session": session, "folder": "root", "recursive": "true"}).json()
    assert [f["path"] for f in listing] == ["Finance/Kiwi depot lease.txt", "Board minutes.docx"]

    results = [client.post("/integrations/google/import", headers=headers(), json={
        "session": session, "file_id": f["id"], "access_level": "buyer_visible", "path": f["path"]})
        for f in listing]
    assert [r.status_code for r in results] == [201, 201]
    assert [r.json()["title"] for r in results] == ["Finance/Kiwi depot lease", "Board minutes"]
    with psycopg.connect(DATABASE_URL) as conn:
        rows = conn.execute("SELECT source, body FROM documents WHERE source LIKE 'drive:%' "
                            "ORDER BY id").fetchall()
        audit = conn.execute("SELECT detail FROM audit_log WHERE action = 'document_uploaded' "
                             "ORDER BY id DESC LIMIT 1").fetchone()[0]
    assert rows == [("drive:txt1", "The kiwi depot lease runs until 2032."),
                    ("drive:gdoc1", "Board approved the tapir warehouse.")]
    assert audit["source"] == "drive:gdoc1"


@needs_db
def test_session_belongs_to_the_user_who_connected(client):
    session = connect(client)
    response = client.get("/integrations/google/files", params={"session": session},
                          headers=headers(name="someone_else"))
    assert response.status_code == 409


@needs_db
def test_forged_or_reused_state_is_refused(client):
    from api.auth import issue_token
    api_token = issue_token("maria", "seller_lawyer")  # a valid API token is not a valid state
    response = client.get("/integrations/google/callback", params={"state": api_token, "code": "good-code"})
    assert response.status_code == 400


@needs_db
def test_state_is_not_accepted_as_an_api_token(client):
    url = client.get("/integrations/google/start", headers=headers()).json()["url"]
    state = parse_qs(urlparse(url).query)["state"][0]
    response = client.get("/dashboard", headers={"Authorization": f"Bearer {state}"})
    assert response.status_code == 401


@needs_db
def test_bad_code_and_cancel_go_back_to_the_dashboard_with_an_error(client):
    url = client.get("/integrations/google/start", headers=headers()).json()["url"]
    state = parse_qs(urlparse(url).query)["state"][0]
    bad = client.get("/integrations/google/callback", params={"state": state, "code": "bad"},
                     follow_redirects=False)
    cancel = client.get("/integrations/google/callback", params={"state": state, "error": "access_denied"},
                        follow_redirects=False)
    assert bad.headers["location"].endswith("?error=signin")
    assert cancel.headers["location"].endswith("?error=cancelled")


@needs_db
def test_only_the_lawyer_can_use_drive(client):
    assert client.get("/integrations/google/start", headers=headers("seller_cfo")).status_code == 403


@needs_db
def test_not_set_up_means_not_found(client):
    from api.drive import get_config
    from api.main import app
    app.dependency_overrides[get_config] = lambda: None
    assert client.get("/integrations/google/start", headers=headers()).status_code == 404
    assert client.get("/integrations/google/status", headers=headers()).json() == {"configured": False}
