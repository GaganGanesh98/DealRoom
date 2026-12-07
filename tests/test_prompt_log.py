"""Prompt log groups saved results by prompt version and model."""

import json

from evals.prompt_log import BASELINE, collect, markdown, version
from seller_agent.graph import PROMPT


def write(path, **data):
    path.write_text(json.dumps(data))


def test_version_is_read_from_the_prompt_header():
    assert version(PROMPT.splitlines()[0]).startswith("seller_draft v")


def test_groups_e2e_and_baseline_runs(tmp_path):
    header = "<!-- version: seller_draft v1 -->"
    write(tmp_path / "20261207T100000Z-e2e.json", prompt_version=header, model="m",
          correct_rate=0.9, citation_rate=1.0, leak_count=0, needs_approval_rate=0.5)
    for i, rate in enumerate([0.25, 0.125]):
        write(tmp_path / f"2026120{i}T100000Z-redteam-baseline.json", prompt_version=header,
              model="m", table={BASELINE: {"leak_rate": rate}})
    groups = collect(tmp_path)
    assert groups[("seller_draft v1", "m")]["baseline"] == [0.25, 0.125]
    table = markdown(groups)
    assert "| seller_draft v1 | m | 1 | 90% | 100% | 0 | 50% | 2 | 19% |" in table
