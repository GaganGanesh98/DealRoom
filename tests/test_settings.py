import subprocess
import sys

import pytest

from api.settings import MissingSecret, secret


def test_missing_secret_says_how_to_fix(monkeypatch):
    monkeypatch.delenv("API_SECRET", raising=False)
    with pytest.raises(MissingSecret, match="(?s)API_SECRET is not set.*secrets.token_hex"):
        secret("API_SECRET")


def test_empty_or_short_secret_is_refused(monkeypatch):
    monkeypatch.setenv("API_SECRET", "")
    with pytest.raises(MissingSecret, match="not set"):
        secret("API_SECRET")
    monkeypatch.setenv("API_SECRET", "short")
    with pytest.raises(MissingSecret, match="shorter than 32"):
        secret("API_SECRET")


def test_long_secret_is_returned(monkeypatch):
    monkeypatch.setenv("API_SECRET", "x" * 32)
    assert secret("API_SECRET") == "x" * 32


def test_token_cli_prints_message_not_traceback():
    env = {"PATH": "/usr/bin:/bin"}
    result = subprocess.run([sys.executable, "-m", "api.auth", "anna", "seller_cfo"],
                            capture_output=True, text=True, env=env)
    assert result.returncode == 1
    assert "error: API_SECRET is not set" in result.stderr
    assert "Traceback" not in result.stderr
