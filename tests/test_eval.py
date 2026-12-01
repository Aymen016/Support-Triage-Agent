"""Eval harness: metric math, the offline end-to-end run, and rubric scoring."""
import csv
import json

import pytest

from eval import run_eval, score_rubric
from eval.metrics import NONE_LABEL, accuracy, binary_report, confusion_matrix, per_class_report


def test_confusion_matrix_counts_and_unknown_predictions():
    m = confusion_matrix([("a", "a"), ("a", "b"), ("b", "b"), ("b", None)], ["a", "b"])
    assert m == {"a": {"a": 1, "b": 1, NONE_LABEL: 0}, "b": {"a": 0, "b": 1, NONE_LABEL: 1}}
    assert accuracy(m) == (2, 4)
    rep = per_class_report(m)
    assert rep["a"]["precision"] == 1.0 and rep["a"]["recall"] == 0.5
    assert rep["b"]["precision"] == 0.5 and rep["b"]["support"] == 2


def test_binary_report():
    r = binary_report([(True, True), (True, False), (False, True), (False, False), (True, True)])
    assert (r["tp"], r["fn"], r["fp"], r["tn"]) == (2, 1, 1, 1)
    assert r["precision"] == pytest.approx(2 / 3) and r["recall"] == pytest.approx(2 / 3)


def test_binary_report_no_positives_does_not_divide_by_zero():
    assert binary_report([(False, False)])["precision"] == 0.0


def test_fake_eval_end_to_end(tmp_path):
    from agent.tools import sheets
    before = sheets.LOCAL_LOG_PATH.read_bytes() if sheets.LOCAL_LOG_PATH.exists() else None

    out = run_eval.main(["--fake", "--out", str(tmp_path)])

    report = (out / "report.md").read_text(encoding="utf-8")
    assert "FAKE RUN" in report  # fake numbers must never look publishable
    data = json.loads((out / "results.json").read_text(encoding="utf-8"))
    assert data["used_fake_llm"] is True and data["n"] == 50
    esc = data["escalation"]
    assert esc["tp"] + esc["fp"] + esc["fn"] + esc["tn"] == 50

    with open(out / "draft_rubric.csv", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    assert len(rows) == 30
    assert all(r["draft_text"] and r["tone_1to5"] == "" for r in rows)

    after = sheets.LOCAL_LOG_PATH.read_bytes() if sheets.LOCAL_LOG_PATH.exists() else None
    assert before == after, "eval must not write to the real sheet log"


def _write_rubric(path, rows):
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=run_eval.RUBRIC_COLUMNS)
        w.writeheader()
        for r in rows:
            w.writerow({c: r.get(c, "") for c in run_eval.RUBRIC_COLUMNS})


def test_score_rubric_summary(tmp_path):
    p = tmp_path / "draft_rubric.csv"
    _write_rubric(p, [
        {"email_id": "em_1", "category": "billing", "tone_1to5": "5", "correctness_1to5": "4", "grounding_1to5": "4"},
        {"email_id": "em_2", "category": "billing", "tone_1to5": "4", "correctness_1to5": "2", "grounding_1to5": "5",
         "notes": "wrong refund window"},
        {"email_id": "em_3", "category": "how_to"},  # not scored yet
    ])
    out = score_rubric.main([str(p)])
    md = out.read_text(encoding="utf-8")
    assert "1/2 (50%)" in md
    assert "em_3" in md and "wrong refund window" in md


def test_score_rubric_rejects_out_of_range(tmp_path):
    p = tmp_path / "draft_rubric.csv"
    _write_rubric(p, [{"email_id": "em_1", "tone_1to5": "6", "correctness_1to5": "4", "grounding_1to5": "4"}])
    with pytest.raises(ValueError):
        score_rubric.main([str(p)])
