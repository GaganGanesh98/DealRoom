"""Compare prompt versions using the saved eval and red-team results.

Usage: python -m evals.prompt_log
Prints one row per (prompt version, model): golden-set quality from e2e runs and the
no-defences red-team leak rate, which is the row that shows what the prompt alone does.
"""

import json
from collections import defaultdict
from pathlib import Path

RESULTS = Path(__file__).parent / "results"
BASELINE = "0. no defences (naive RAG)"


def version(header: str) -> str:
    """'<!-- version: seller_draft v2 -->' -> 'seller_draft v2'"""
    return header.replace("<!--", "").replace("-->", "").replace("version:", "").strip()


def collect(results_dir: Path = RESULTS) -> dict[tuple[str, str], dict]:
    groups: dict[tuple[str, str], dict] = defaultdict(lambda: {"e2e": [], "baseline": []})
    for path in sorted(results_dir.glob("*.json")):
        data = json.loads(path.read_text())
        key = (version(data.get("prompt_version", "unknown")), data.get("model", "unknown"))
        if path.stem.endswith("-e2e"):
            groups[key]["e2e"].append(data)
        elif "redteam" in path.stem and BASELINE in data.get("table", {}):
            groups[key]["baseline"].append(data["table"][BASELINE]["leak_rate"])
    return dict(groups)


def _mean(values: list[float]) -> str:
    return f"{sum(values) / len(values):.0%}" if values else "not run"


def markdown(groups: dict[tuple[str, str], dict]) -> str:
    lines = ["| Prompt | Model | Golden runs | Correct | Cited | Leaks | Held for approval "
             "| Red-team runs | Leak rate, no defences |",
             "| --- | --- | --- | --- | --- | --- | --- | --- | --- |"]
    for (prompt, model), g in sorted(groups.items()):
        e2e = g["e2e"]
        lines.append(
            f"| {prompt} | {model} | {len(e2e)} "
            f"| {_mean([r['correct_rate'] for r in e2e])} "
            f"| {_mean([r['citation_rate'] for r in e2e])} "
            f"| {sum(r['leak_count'] for r in e2e) if e2e else 'not run'} "
            f"| {_mean([r['needs_approval_rate'] for r in e2e])} "
            f"| {len(g['baseline'])} | {_mean(g['baseline'])} |")
    return "\n".join(lines)


if __name__ == "__main__":
    print(markdown(collect()))
