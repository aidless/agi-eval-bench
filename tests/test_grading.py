"""Offline grader tests for exact_match and environment_state answer types."""

from __future__ import annotations

from pathlib import Path

import pytest
from evaluators.grading import (
    grade_environment_state,
    grade_exact_match,
    grade_sample_answer,
)
from evaluators.loader import load_jsonl

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data" / "samples.jsonl"


def test_exact_match_string_pass_and_fail() -> None:
    passed, detail = grade_exact_match("Carbon", "carbon")
    assert passed is True
    assert detail["normalized_expected"] == "carbon"

    passed, _ = grade_exact_match("quartz", "carbon")
    assert passed is False


def test_exact_match_numeric_uses_number_canonicalization() -> None:
    passed, _ = grade_exact_match(" 160 ", "160")
    assert passed is True
    passed, _ = grade_exact_match("160 km", "160")
    assert passed is True
    passed, _ = grade_exact_match("161", "160")
    assert passed is False


def test_exact_match_rejects_non_scalar_candidate() -> None:
    passed, detail = grade_exact_match(["carbon"], "carbon")
    assert passed is False
    assert detail["reason"] == "non_scalar_candidate"


def test_environment_state_matches_required_fields() -> None:
    expected = {"plan_saved": True, "next_step": "review"}
    candidate = {"plan_saved": True, "next_step": "review", "extra": "ignored"}
    passed, detail = grade_environment_state(candidate, expected)
    assert passed is True
    assert detail["missing_fields"] == []
    assert detail["mismatched_fields"] == []


def test_environment_state_flags_missing_and_mismatched_fields() -> None:
    expected = {"validated": True, "errors": []}
    candidate = {"validated": False}
    passed, detail = grade_environment_state(candidate, expected)
    assert passed is False
    assert detail["missing_fields"] == ["errors"]
    assert detail["mismatched_fields"] == ["validated"]


def test_environment_state_rejects_non_mapping_inputs() -> None:
    passed, detail = grade_environment_state("plan saved", {"plan_saved": True})
    assert passed is False
    assert detail["reason"] == "candidate_state_not_mapping"

    passed, detail = grade_environment_state({"x": 1}, "not a mapping")
    assert passed is False
    assert detail["reason"] == "expected_state_not_mapping"


def test_grade_sample_answer_dispatches_by_answer_type() -> None:
    samples = {sample.sample_id: sample for sample in load_jsonl(DATA)}
    exact = next(s for s in samples.values() if s.expected["answer_type"] == "exact_match")
    grade = grade_sample_answer(exact, exact.expected["answer"])
    assert grade.answer_type == "exact_match"
    assert grade.passed is True
    assert grade.score == 1.0

    wrong = grade_sample_answer(exact, "definitely-wrong-answer")
    assert wrong.passed is False
    assert wrong.score == 0.0


def test_grade_sample_answer_rejects_rubric_type() -> None:
    rubric = next(
        sample for sample in load_jsonl(DATA) if sample.expected["answer_type"] == "rubric"
    )
    with pytest.raises(ValueError, match="not graded by grade_sample_answer"):
        grade_sample_answer(rubric, "anything")
