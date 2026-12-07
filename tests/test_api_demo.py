"""Demo tokens exist only when DEMO_MODE=true. No database needed."""

import jwt
import pytest
from fastapi.testclient import TestClient

SECRET = "test-secret-not-for-production-0123456789abcdef"


@pytest.fixture
def client(monkeypatch):
    monkeypatch.setenv("API_SECRET", SECRET)
    from api.main import app
    return TestClient(app)


def test_demo_token_is_404_when_demo_mode_is_off(client, monkeypatch):
    monkeypatch.delenv("DEMO_MODE", raising=False)
    assert client.post("/demo/token", json={"role": "seller_cfo"}).status_code == 404


def test_demo_token_carries_the_role_and_expires_within_an_hour(client, monkeypatch):
    monkeypatch.setenv("DEMO_MODE", "true")
    body = client.post("/demo/token", json={"role": "seller_cfo"}).json()
    claims = jwt.decode(body["token"], SECRET, algorithms=["HS256"])
    assert claims["role"] == "seller_cfo"
    assert claims["exp"] - claims["iat"] <= 3600


def test_demo_mode_never_hands_out_admin(client, monkeypatch):
    monkeypatch.setenv("DEMO_MODE", "true")
    assert client.post("/demo/token", json={"role": "admin"}).status_code == 422
