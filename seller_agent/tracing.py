"""Langfuse tracing for the seller agent.

Off unless LANGFUSE_PUBLIC_KEY and LANGFUSE_SECRET_KEY are set, so tests and local runs
need no account. Traces carry the question, document ids, model and answer, never
document text: the tracing service is one more place data goes, so it gets the minimum.

Langfuse is for debugging and cost. The audit trail of record is the append-only
audit_log table; each audit row stores the trace id so the two can be joined.
"""

import os
from collections.abc import Iterator
from contextlib import contextmanager
from typing import Any

_client = None  # set by use_client() in tests, otherwise created on first use


class _NoSpan:
    """Stands in for a Langfuse span when tracing is off."""
    trace_id = None

    def update(self, **_: Any) -> None:
        pass


def use_client(client) -> None:
    """Inject a Langfuse client (tests pass one with an in-memory exporter)."""
    global _client
    _client = client


def _get_client():
    global _client
    if _client is None and os.environ.get("LANGFUSE_PUBLIC_KEY") and \
            os.environ.get("LANGFUSE_SECRET_KEY"):
        from langfuse import get_client  # reads LANGFUSE_* from the environment
        _client = get_client()
    return _client


@contextmanager
def observe(name: str, as_type: str = "span", **fields: Any) -> Iterator[Any]:
    """One step of the work. The first call opens a trace; calls inside it nest."""
    client = _get_client()
    if client is None:
        yield _NoSpan()
        return
    with client.start_as_current_observation(name=name, as_type=as_type, **fields) as span:
        yield span


def flush() -> None:
    """Send buffered spans; call before a short-lived process exits."""
    if _get_client() is not None:
        _client.flush()
