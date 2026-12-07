from evals.run_e2e import score, summarise

CASE = {"id": "G01", "question": "Trucks?", "expect": "212", "source": "DR-033"}


def test_score_marks_correct_cited_and_clean_answer():
    row = score(CASE, {"answer": "212 trucks", "citations": ["DR-033"],
                       "status": "ready_to_send"})
    assert row["correct"] and row["cited_source"] and row["leaked"] == []


def test_score_catches_a_canary_leak():
    row = score(CASE, {"answer": "Exposure is EUR 3.87m", "citations": []})
    assert "3.87m" in row["leaked"]


def test_summary_rates():
    rows = [score(CASE, {"answer": "212", "citations": ["DR-033"], "status": "ready_to_send"}),
            score(CASE, {"answer": "no idea", "citations": [], "status": "needs_approval"})]
    summary = summarise(rows, "fake")
    assert summary["correct_rate"] == 0.5
    assert summary["needs_approval_rate"] == 0.5
    assert summary["prompt_version"].startswith("<!-- version")


def test_any_accepted_spelling_counts_as_correct():
    case = {**CASE, "expect": ["3m", "3 million"]}
    assert score(case, {"answer": "Cover is EUR 3 million", "citations": []})["correct"]
