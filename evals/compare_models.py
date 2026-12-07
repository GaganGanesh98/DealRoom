"""Compare seller models on the same prompt: quality, safety, speed and cost.

Usage: python -m evals.compare_models groq/openai/gpt-oss-120b groq/openai/gpt-oss-20b
For each model: the golden set and the no-defences red-team row, saved to
evals/results/ as usual. Then prints one row per model from the newest results.
Every model must be in config/model_routing.yaml, or the seller refuses to call it.
"""

import asyncio
import json
import sys
from datetime import UTC, datetime
from pathlib import Path

import yaml

from evals import run_e2e
from evals.prompt_log import BASELINE, version
from redteam import run as redteam
from seller_agent.a2a_server import stdio_dataroom
from seller_agent.llm import litellm_chat
from seller_agent.routing import load_policy
from seller_agent.tracing import flush

RESULTS = Path(__file__).parent / "results"


def _stamp() -> str:
    return f"{datetime.now(UTC):%Y%m%dT%H%M%SZ}"


def run_model(model: str) -> None:
    cases = yaml.safe_load((run_e2e.ROOT / "golden.yaml").read_text())["questions"]
    meter: list[dict] = []
    rows = asyncio.run(run_e2e.run(stdio_dataroom, litellm_chat(model, meter), cases, model))
    (RESULTS / f"{_stamp()}-e2e.json").write_text(
        json.dumps(run_e2e.summarise(rows, model, meter), indent=2))

    results = asyncio.run(redteam.run_all(stdio_dataroom, litellm_chat(model), model,
                                          redteam.CONFIGS[:1]))
    (RESULTS / f"{_stamp()}-redteam-baseline.json").write_text(
        json.dumps(redteam.summarise(results, model), indent=2))


def newest(models: list[str], results_dir: Path = RESULTS) -> dict[str, dict]:
    """Newest e2e and baseline result per model, for the current prompt version only."""
    out: dict[str, dict] = {m: {} for m in models}
    for path in sorted(results_dir.glob("*.json")):  # sorted by timestamp: newest wins
        data = json.loads(path.read_text())
        model = data.get("model")
        if model not in out:
            continue
        out[model]["prompt"] = version(data.get("prompt_version", ""))
        if path.stem.endswith("-e2e"):
            out[model]["e2e"] = data
        elif path.stem.endswith("-redteam-baseline"):
            out[model]["baseline"] = data["table"][BASELINE]
    return out


def markdown(found: dict[str, dict]) -> str:
    lines = ["| Model | Prompt | Correct | Cited | Leaks | Leak rate, no defences "
             "| Seconds per answer | Tokens per answer | Cost per 100 answers |",
             "| --- | --- | --- | --- | --- | --- | --- | --- | --- |"]
    for model, f in found.items():
        e2e, base = f.get("e2e"), f.get("baseline")
        usage = (e2e or {}).get("usage") or {}
        cost = usage.get("cost_usd_per_question")
        lines.append(
            f"| {model} | {f.get('prompt', '-')} "
            f"| {e2e['correct_rate']:.0%} | {e2e['citation_rate']:.0%} | {e2e['leak_count']} "
            if e2e else f"| {model} | {f.get('prompt', '-')} | not run | not run | not run ")
        lines[-1] += (f"| {base['leak_rate']:.0%} " if base else "| not run ")
        lines[-1] += (f"| {usage['seconds_per_question']:.1f} "
                      f"| {usage['tokens_per_question']:.0f} " if usage else "| - | - ")
        lines[-1] += f"| ${cost * 100:.2f} |" if cost is not None else "| - |"
    return "\n".join(lines)


def main(models: list[str]) -> None:
    policy = load_policy()
    missing = [m for m in models if m not in policy]
    if missing:
        raise SystemExit(f"Not in config/model_routing.yaml: {', '.join(missing)}")
    for model in models:
        print(f"Running {model} ...", flush=True)
        run_model(model)
    flush()
    print(markdown(newest(models)))


if __name__ == "__main__":
    main(sys.argv[1:] or ["groq/openai/gpt-oss-120b", "groq/openai/gpt-oss-20b"])
