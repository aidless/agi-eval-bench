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


def test_score_unknown_option_is_uncertain() -> None:
    result = score_decision(_decision(), "z")
    assert result["correct"] is None
    assert result["status"] == "uncertain"
    assert result["error_category"] == "invalid_enum"
    assert result["reason"] == "unknown_option"


def test_score_missing_choice_is_uncertain() -> None:
    result = score_decision(_decision(), None)
    assert result["correct"] is None
    assert result["status"] == "uncertain"
    assert result["error_category"] == "missing_field"
    assert result["reason"] == "missing_or_unparseable_choice"


def test_score_invalid_block_is_uncertain() -> None:
    result = score_decision({"decision_type": "choice", "options": []}, "a")
    assert result["correct"] is None
    assert result["status"] == "uncertain"
    assert result["error_category"] == "invalid_structure"
    assert result["reason"] == "invalid_decision_block"


# --- aggregate_decision_accuracy ---------------------------------------------


def test_aggregate_empty() -> None:
    summary = aggregate_decision_accuracy([])
    assert summary == {
        "total": 0,
        "decidable": 0,
        "correct": 0,
        "wrong": 0,
        "uncertain": 0,
        "accuracy": None,
        "by_type": {},
        "by_domain": {},
    }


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
    assert summary["by_type"]["choice"] == {
        "total": 2,
        "correct": 1,
        "wrong": 1,
        "uncertain": 0,
        "decidable": 2,
        "accuracy": 0.5,
    }
    assert summary["by_type"]["binary"] == {
        "total": 1,
        "correct": 1,
        "wrong": 0,
        "uncertain": 0,
        "decidable": 1,
        "accuracy": 1.0,
    }


def test_aggregate_keeps_uncertain_out_of_denominator() -> None:
    records = [
        {"correct": True, "status": "correct", "decision_type": "choice"},
        {"correct": None, "status": "uncertain", "decision_type": "choice"},
        {"correct": None, "status": "uncertain", "decision_type": "choice"},
    ]
    summary = aggregate_decision_accuracy(records)
    assert summary["total"] == 3
    assert summary["decidable"] == 1
    assert summary["correct"] == 1
    assert summary["uncertain"] == 2
    assert summary["accuracy"] == 1.0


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


# --- decision_domain (R13 后续) ----------------------------------------------


def _decision_with_domain(domain: object = "tool_selection") -> dict:
    block = _decision()
    if domain is not None:
        block["decision_domain"] = domain
    return block


def test_score_records_decision_domain() -> None:
    result = score_decision(_decision_with_domain(), "a")
    assert result["decision_domain"] == "tool_selection"


def test_score_domain_blank_and_non_string_are_uncertain_invalid_structure() -> None:
    for bad in ("   ", 123, ["x"]):
        errors = validate_decision_block(_decision_with_domain(bad))
        assert any("decision_domain" in e for e in errors), bad
        result = score_decision(_decision_with_domain(bad), "a")
        assert result["status"] == "uncertain"
        assert result["reason"] == "invalid_decision_block"


def test_score_domain_missing_is_none_and_valid() -> None:
    assert validate_decision_block(_decision()) == []
    result = score_decision(_decision(), "a")
    assert result["decision_domain"] is None


def test_aggregate_by_domain_counts_and_uncertain() -> None:
    records = [
        {"status": "correct", "decision_type": "choice", "decision_domain": "tool_selection"},
        {"status": "wrong", "decision_type": "binary", "decision_domain": "tool_selection"},
        {"status": "uncertain", "decision_type": "choice", "decision_domain": "tool_selection"},
        {"status": "correct", "decision_type": "choice", "decision_domain": "planning"},
        {"status": "correct", "decision_type": "choice"},
        {"status": "correct", "decision_type": "choice", "decision_domain": "  "},
    ]
    summary = aggregate_decision_accuracy(records)
    assert summary["by_domain"]["tool_selection"] == {
        "total": 3,
        "correct": 1,
        "wrong": 1,
        "uncertain": 1,
        "decidable": 2,
        "accuracy": 0.5,
    }
    assert summary["by_domain"]["planning"]["accuracy"] == 1.0
    assert summary["by_domain"]["unspecified"]["total"] == 2
    assert summary["by_domain"]["unspecified"]["accuracy"] == 1.0
    # by_type stays unchanged by domain bucketing
    assert sum(b["total"] for b in summary["by_type"].values()) == 6
    assert sum(b["total"] for b in summary["by_domain"].values()) == 6


def test_aggregate_domain_only_uncertain_has_none_accuracy() -> None:
    summary = aggregate_decision_accuracy(
        [{"status": "uncertain", "decision_type": "choice", "decision_domain": "safety"}]
    )
    assert summary["by_domain"]["safety"]["decidable"] == 0
    assert summary["by_domain"]["safety"]["accuracy"] is None


def test_report_groups_decision_by_domain() -> None:
    samples = load_jsonl(DATA)
    first, second = samples[0], samples[1]
    first.raw["decision"] = _decision_with_domain("tool_selection")
    second.raw["decision"] = _decision_with_domain("planning")
    summary = evaluate_offline(samples, {first.sample_id: "a", second.sample_id: "b"})
    assert summary.decision_summary["by_domain"]["tool_selection"]["accuracy"] == 1.0
    assert summary.decision_summary["by_domain"]["planning"]["accuracy"] == 0.0
    detail = next(d for d in summary.details if d["sample_id"] == first.sample_id)
    assert detail["decision"]["decision_domain"] == "tool_selection"


def test_loader_rejects_blank_decision_domain(tmp_path: Path) -> None:
    raw = json.loads((DATA).read_text(encoding="utf-8").splitlines()[0])
    raw["decision"] = _decision_with_domain("   ")
    path = tmp_path / "bad_domain.jsonl"
    path.write_text(json.dumps(raw, ensure_ascii=False) + "\n", encoding="utf-8")
    with pytest.raises(ValueError, match="decision"):
        load_jsonl(path)
