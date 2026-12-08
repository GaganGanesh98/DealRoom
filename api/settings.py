"""Secrets the API needs, read from the environment with a clear error if missing."""
import os

MIN_LENGTH = 32
HOW_TO = 'python -c "import secrets; print(secrets.token_hex(32))"'


class MissingSecret(RuntimeError):
    pass


def secret(name: str) -> str:
    """Return the named secret, or fail with a message that says how to fix it.

    An empty or short value counts as missing: an HMAC key of "" would still sign,
    so a blank line in .env would otherwise switch security off without warning.
    """
    value = os.environ.get(name, "")
    if len(value) < MIN_LENGTH:
        problem = "is not set" if not value else f"is shorter than {MIN_LENGTH} characters"
        raise MissingSecret(
            f"{name} {problem}. Generate one with:\n  {HOW_TO}\n"
            f"put it in .env as {name}=..., then reload it: set -a; source .env; set +a")
    return value
