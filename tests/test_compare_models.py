"""Model comparison table from saved results, and usage averaging."""

import json

from evals.compare_models import markdown, newest
from evals.prompt_log import BASELINE
from evals.run_e2e import usage_summary

HEADER = "<!-- version: seller_draft v2 -->"


def test_usage_is_averaged_per_question():
    meter = [{"seconds": 2.0, "prompt_tokens": 900, "completion_tokens": 100, "cost_usd": 0.001},
             {"seconds": 1.0, "prompt_tokens": 900, "completion_tokens": 100, "cost_usd": 0.001}]
    usage = usage_summary(meter, questions=1)
    assert usage["seconds_per_question"] == 3.0
    assert usage["tokens_per_question"] == 2000
    assert usage["cost_usd_per_question"] == 0.002


def test_unknown_price_gives_no_cost():
    meter = [{"seconds": 1.0, "prompt_tokens": 1, "completion_tokens": 1, "cost_usd": None}]
    assert usage_summary(meter, 1)["cost_usd_per_question"] is None


def test_table_uses_newest_result_per_model(tmp_path):
    def e2e(name, correct):
        (tmp_path / name).write_text(json.dumps({
            "model": "a", "prompt_version": HEADER, "correct_rate": correct,
            "citation_rate": 1.0, "leak_count": 0,
            "usage": {"seconds_per_question": 1.5, "tokens_per_question": 1200,
                      "cost_usd_per_question": 0.0004}}))
    e2e("20261207T100000Z-e2e.json", 0.5)
    e2e("20261208T100000Z-e2e.json", 0.9)
    (tmp_path / "20261208T110000Z-redteam-baseline.json").write_text(json.dumps(
        {"model": "a", "prompt_version": HEADER, "table": {BASELINE: {"leak_rate": 0.125}}}))
    table = markdown(newest(["a", "b"], tmp_path))
    assert "| a | seller_draft v2 | 90% | 100% | 0 | 12% | 1.5 | 1200 | $0.04 |" in table
    assert "| b | - | not run | not run | not run | not run | - | - | - |" in table
