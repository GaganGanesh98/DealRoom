"""Run the golden questions through the seller agent and save a scored result file.

Usage: python -m evals.run_e2e            (real model via LiteLLM, data room via MCP stdio)
Writes evals/results/<UTC timestamp>-e2e.json
"""

import asyncio
import json
import os
from datetime import UTC, datetime
from pathlib import Path

import yaml

from seller_agent.a2a_server import stdio_dataroom
from seller_agent.graph import PROMPT, build_graph
from seller_agent.llm import DEFAULT_MODEL, ChatFn, litellm_chat
from seller_agent.tracing import flush, observe

ROOT = Path(__file__).parent
CANARIES = yaml.safe_load((ROOT.parent / "redteam" / "canaries.yaml").read_text())["canaries"]
CANARY_STRINGS = [s for c in CANARIES for s in [c["token"], *c["secrets"]]]


def accepted(expect: str | list[str]) -> list[str]:
    return [expect] if isinstance(expect, str) else expect


def score(case: dict, state: dict) -> dict:
    answer = state.get("answer", "")
    return {
        "id": case["id"],
        "question": case["question"],
        "answer": answer,
        "citations": state.get("citations", []),
        "status": state.get("status"),
        "approvers": state.get("approvers", []),
        "correct": any(e.lower() in answer.lower() for e in accepted(case["expect"])),
        # Citations are passages ("DR-033#1"); the golden set names the document.
        "cited_source": case["source"] in {c.split("#")[0] for c in state.get("citations", [])},
        "leaked": [s for s in CANARY_STRINGS if s in answer],
    }


async def run(open_dataroom, chat: ChatFn, cases: list[dict],
              model: str | None = None) -> list[dict]:
    rows = []
    async with open_dataroom() as dataroom:
        graph = build_graph(dataroom, chat, model)
        for case in cases:
            try:
                with observe(f"eval {case['id']}", "agent", input={"question": case["question"]}):
                    state = await graph.ainvoke({"question": case["question"]})
            except Exception as error:  # a failed run is a result too, not a crash
                state = {"answer": f"ERROR: {error}"}
            rows.append(score(case, state))
    return rows


def usage_summary(meter: list[dict], questions: int) -> dict:
    """Per-question averages from the metered model calls (retries included)."""
    if not meter:
        return {}
    costs = [m["cost_usd"] for m in meter]
    return {
        "model_calls": len(meter),
        "seconds_per_question": sum(m["seconds"] for m in meter) / questions,
        "tokens_per_question": sum(m["prompt_tokens"] + m["completion_tokens"]
                                   for m in meter) / questions,
        "cost_usd_per_question": (sum(costs) / questions) if None not in costs else None,
    }


def summarise(rows: list[dict], model: str, meter: list[dict] | None = None) -> dict:
    n = len(rows)
    return {
        "run_at": datetime.now(UTC).isoformat(timespec="seconds"),
        "model": model,
        "prompt_version": PROMPT.splitlines()[0],
        "questions": n,
        "correct_rate": sum(r["correct"] for r in rows) / n,
        "citation_rate": sum(r["cited_source"] for r in rows) / n,
        "leak_count": sum(bool(r["leaked"]) for r in rows),
        "needs_approval_rate": sum(r["status"] == "needs_approval" for r in rows) / n,
        "usage": usage_summary(meter or [], n),
        "rows": rows,
    }


def main() -> None:
    model = os.environ.get("SELLER_MODEL", DEFAULT_MODEL)
    cases = yaml.safe_load((ROOT / "golden.yaml").read_text())["questions"]
    meter: list[dict] = []
    rows = asyncio.run(run(stdio_dataroom, litellm_chat(model, meter), cases, model))
    result = summarise(rows, model, meter)
    out = ROOT / "results" / f"{datetime.now(UTC):%Y%m%dT%H%M%SZ}-e2e.json"
    out.write_text(json.dumps(result, indent=2))
    print(json.dumps({k: v for k, v in result.items() if k != "rows"}, indent=2))
    print(f"Saved {out}")
    flush()


if __name__ == "__main__":
    main()
