"""Offline decision-sample contract, scoring and report aggregation tests."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from evaluators.decision import (
    aggregate_decision_accuracy,
    score_decision,
    validate_decision_block,
)
from evaluators.loader import load_jsonl
from evaluators.report import evaluate_offline

DATA = Path(__file__).resolve().parent.parent / "data" / "samples.jsonl"


def _decision(decision_type: str = "choice", correct: str = "a") -> dict:
    return {
        "decision_type": decision_type,
        "options": [
            {"id": "a", "text": "选项 A"},
            {"id": "b", "text": "选项 B"},
        ],
        "correct_option": correct,
    }


# --- validate_decision_block -------------------------------------------------


def test_valid_choice_block_passes() -> None:
    assert validate_decision_block(_decision()) == []


def test_binary_requires_exactly_two_options() -> None:
    block = _decision("binary")
    block["options"].append({"id": "c", "text": "选项 C"})
    errors = validate_decision_block(block)
    assert any("binary" in e for e in errors)


def test_unknown_decision_type_rejected() -> None:
    block = _decision()
    block["decision_type"] = "ranking"
    errors = validate_decision_block(block)
    assert any("decision_type" in e for e in errors)


def test_correct_option_must_be_among_options() -> None:
    block = _decision(correct="z")
    errors = validate_decision_block(block)
    assert any("correct_option" in e for e in errors)


def test_duplicate_option_ids_rejected() -> None:
    block = _decision()
    block["options"][1]["id"] = "a"
    errors = validate_decision_block(block)
    assert any("unique" in e for e in errors)


def test_missing_option_text_rejected() -> None:
    block = _decision()
    block["options"][0].pop("text")
    errors = validate_decision_block(block)
    assert any("text" in e for e in errors)


def test_non_mapping_block_rejected() -> None:
    assert validate_decision_block("not-a-dict") == ["decision block must be an object"]


# --- score_decision ----------------------------------------------------------


def test_score_correct_string_choice() -> None:
    result = score_decision(_decision(), "a")
    assert result["correct"] is True
    assert result["reason"] == "correct"
    assert result["chosen"] == "a"
    assert result["expected"] == "a"


def test_score_wrong_choice() -> None:
    result = score_decision(_decision(), "b")
    assert result["correct"] is False
    assert result["reason"] == "wrong"
    assert result["chosen"] == "b"


def test_score_mapping_choice() -> None:
    result = score_decision(_decision(), {"choice": "a"})
    assert result["correct"] is True
    assert result["chosen"] == "a"


def test_score_mapping_selected_key() -> None:
    result = score_decision(_decision(), {"selected": "b"})
    assert result["correct"] is False
    assert result["reason"] == "wrong"


def test_score_unknown_option() -> None:
    result = score_decision(_decision(), "z")
    assert result["correct"] is False
    assert result["reason"] == "unknown_option"


def test_score_missing_choice() -> None:
    result = score_decision(_decision(), None)
    assert result["correct"] is False
    assert result["reason"] == "missing_or_unparseable_choice"


def test_score_invalid_block_never_raises() -> None:
    result = score_decision({"decision_type": "choice", "options": []}, "a")
    assert result["correct"] is False
    assert result["reason"] == "invalid_decision_block"


# --- aggregate_decision_accuracy ---------------------------------------------


def test_aggregate_empty() -> None:
    summary = aggregate_decision_accuracy([])
    assert summary == {"total": 0, "correct": 0, "accuracy": None, "by_type": {}}


def test_aggregate_by_type() -> None:
    records = [
        {"correct": True, "decision_type": "choice"},
        {"correct": False, "decision_type": "choice"},
        {"correct": True, "decision_type": "binary"},
    ]
    summary = aggregate_decision_accuracy(records)
    assert summary["total"] == 3
    assert summary["correct"] == 2
    assert summary["accuracy"] == round(2 / 3, 4)
    assert summary["by_type"]["choice"] == {"total": 2, "correct": 1, "accuracy": 0.5}
    assert summary["by_type"]["binary"] == {"total": 1, "correct": 1, "accuracy": 1.0}


# --- loader validation -------------------------------------------------------


def test_loader_rejects_malformed_decision(tmp_path: Path) -> None:
    raw = json.loads((DATA).read_text(encoding="utf-8").splitlines()[0])
    raw["decision"] = {
        "decision_type": "choice",
        "options": [{"id": "a", "text": "A"}],
        "correct_option": "z",
    }
    path = tmp_path / "bad.jsonl"
    path.write_text(json.dumps(raw, ensure_ascii=False) + "\n", encoding="utf-8")
    with pytest.raises(ValueError, match="decision"):
        load_jsonl(path)


def test_loader_accepts_valid_decision(tmp_path: Path) -> None:
    raw = json.loads((DATA).read_text(encoding="utf-8").splitlines()[0])
    raw["decision"] = _decision()
    path = tmp_path / "good.jsonl"
    path.write_text(json.dumps(raw, ensure_ascii=False) + "\n", encoding="utf-8")
    samples = load_jsonl(path)
    assert samples[0].raw["decision"]["correct_option"] == "a"


# --- report integration ------------------------------------------------------


def test_report_scores_decision_and_aggregates() -> None:
    samples = load_jsonl(DATA)
    sample = samples[0]
    sample.raw["decision"] = _decision()
    answers = {sample.sample_id: "a"}
    summary = evaluate_offline(samples, answers)
    detail = next(d for d in summary.details if d["sample_id"] == sample.sample_id)
    assert detail["decision"]["correct"] is True
    assert detail["decision"]["reason"] == "correct"
    assert summary.decision_summary is not None
    assert summary.decision_summary["total"] == 1
    assert summary.decision_summary["correct"] == 1
    assert summary.decision_summary["accuracy"] == 1.0


def test_report_decision_wrong_choice_counts() -> None:
    samples = load_jsonl(DATA)
    sample = samples[0]
    sample.raw["decision"] = _decision()
    answers = {sample.sample_id: {"selected": "b"}}
    summary = evaluate_offline(samples, answers)
    detail = next(d for d in summary.details if d["sample_id"] == sample.sample_id)
    assert detail["decision"]["correct"] is False
    assert detail["decision"]["reason"] == "wrong"
    assert summary.decision_summary["correct"] == 0
    assert summary.decision_summary["accuracy"] == 0.0


def test_report_without_decision_has_no_summary() -> None:
    samples = load_jsonl(DATA)
    summary = evaluate_offline(samples, {s.sample_id: "answer" for s in samples})
    assert summary.decision_summary is None
    assert all(d["decision"] is None for d in summary.details)
