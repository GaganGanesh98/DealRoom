"""Tracing: one trace per question, document ids but never document text, trace id in
the audit log. Uses an in-memory span exporter, so no Langfuse account is needed."""

import json
import os

import psycopg
import pytest
from langfuse import Langfuse
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter

from seller_agent import tracing
from seller_agent.tracing import observe
from tests.test_seller_agent import DATABASE_URL, fake_model, needs_db, run, seeded  # noqa: F401
from workflow.migrate import migrate
from workflow.store import WorkflowStore


@pytest.fixture
def anyio_backend():
    return "asyncio"


@pytest.fixture
def spans():
    exporter = InMemorySpanExporter()
    tracing.use_client(Langfuse(public_key="pk-test", secret_key="sk-test",
                                base_url="http://127.0.0.1:9", span_exporter=exporter))
    yield exporter
    tracing.use_client(None)


def test_tracing_is_off_without_keys(monkeypatch):
    monkeypatch.delenv("LANGFUSE_PUBLIC_KEY", raising=False)
    tracing.use_client(None)
    with observe("anything") as span:
        span.update(output="ignored")
    assert span.trace_id is None


@needs_db
@pytest.mark.anyio
async def test_one_trace_per_question_with_ids_not_text(seeded, spans):
    chat = fake_model("Revenue was 184.6 million.", ["DR-007"], financial=True)
    with observe("seller_answer", "agent") as root:
        await run("What was revenue in the audited financial statements FY2025?", chat)
    tracing._client.flush()

    finished = {s.name: s for s in spans.get_finished_spans()}
    assert {"seller_answer", "retrieve", "draft", "risk_check"} <= finished.keys()
    trace_ids = {format(s.context.trace_id, "032x") for s in finished.values()}
    assert trace_ids == {root.trace_id}

    draft = finished["draft"].attributes
    assert draft["langfuse.observation.model.name"] == "groq/openai/gpt-oss-120b"
    traced_input = json.loads(draft["langfuse.observation.input"])
    assert any(c.startswith("DR-007#") for c in traced_input["chunk_ids"])
    shown = chat.seen[0][1]["content"]  # what the model actually received
    assert "<document" in shown and "<document" not in draft["langfuse.observation.input"]


@needs_db
def test_audit_rows_carry_the_trace_id():
    with psycopg.connect(DATABASE_URL) as conn:
        migrate(conn)
    store = WorkflowStore(DATABASE_URL)
    qid = store.record_question("Trace me", "buyer_agent", trace_id="abc123")
    with psycopg.connect(DATABASE_URL) as conn:
        row = conn.execute("SELECT trace_id FROM audit_log WHERE question_id = %s",
                           (qid,)).fetchone()
    assert row == ("abc123",)
