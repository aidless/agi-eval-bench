"""Offline grader tests for exact_match and environment_state answer types."""

from __future__ import annotations

from pathlib import Path

import pytest
from evaluators.grading import (
    diff_state_snapshots,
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


def test_environment_state_reports_extra_fields_and_per_field_diff() -> None:
    expected = {"plan_saved": True, "next_step": "review"}
    candidate = {"plan_saved": True, "next_step": "review", "extra": "ignored"}
    passed, detail = grade_environment_state(candidate, expected)
    assert passed is True
    assert detail["extra_fields"] == ["extra"]
    by_field = {item["field"]: item for item in detail["field_diffs"]}
    assert by_field["plan_saved"]["status"] == "matched"
    assert by_field["plan_saved"]["expected"] is True
    assert by_field["next_step"]["actual"] == "review"


def test_environment_state_mismatch_diff_carries_expected_and_actual() -> None:
    expected = {"validated": True, "errors": []}
    candidate = {"validated": False}
    passed, detail = grade_environment_state(candidate, expected)
    assert passed is False
    by_field = {item["field"]: item for item in detail["field_diffs"]}
    assert by_field["validated"]["status"] == "mismatched"
    assert by_field["validated"]["expected"] is True
    assert by_field["validated"]["actual"] is False
    assert by_field["errors"]["status"] == "missing"
    assert by_field["errors"]["actual"] is None


def test_state_snapshot_diff_reports_added_removed_changed_unchanged() -> None:
    before = {"draft": "v1", "status": "open", "retry_count": 1}
    after = {"draft": "v2", "status": "open", "retry_count": 1, "note": "locked"}
    diff = diff_state_snapshots(before, after)
    assert diff["added"] == ["note"]
    assert diff["removed"] == []
    assert diff["changed"] == ["draft"]
    assert diff["unchanged"] == ["retry_count", "status"]
    assert diff["field_diffs"] == [{"field": "draft", "before": "v1", "after": "v2"}]


def test_state_snapshot_diff_handles_removed_fields_and_non_mapping_inputs() -> None:
    diff = diff_state_snapshots({"draft": "v1"}, {})
    assert diff["removed"] == ["draft"]
    assert diff["added"] == []
    assert diff["changed"] == []

    assert diff_state_snapshots("not-a-dict", {})["reason"] == "before_state_not_mapping"
    assert diff_state_snapshots({}, "not-a-dict")["reason"] == "after_state_not_mapping"


def test_snapshot_diff_expands_nested_mapping_to_leaf_paths() -> None:
    before = {"config": {"timeout": 10, "retries": 2}, "status": "open"}
    after = {"config": {"timeout": 10, "retries": 3}, "status": "open"}
    diff = diff_state_snapshots(before, after)
    assert diff["changed"] == ["config"]
    assert diff["unchanged"] == ["status"]
    leaves = {leaf["path"]: leaf for leaf in diff["nested_diffs"]}
    assert leaves["config.retries"]["status"] == "changed"
    assert leaves["config.retries"]["before"] == 2
    assert leaves["config.retries"]["after"] == 3
    assert "config.timeout" not in leaves


def test_snapshot_diff_reports_list_order_and_length_changes() -> None:
    before = {"tags": ["x", "y"]}
    after = {"tags": ["y", "x", "z"]}
    diff = diff_state_snapshots(before, after)
    assert diff["changed"] == ["tags"]
    leaves = {leaf["path"]: leaf for leaf in diff["nested_diffs"]}
    assert leaves["tags[0]"]["status"] == "changed"
    assert leaves["tags[1]"]["status"] == "changed"
    assert leaves["tags[2]"]["status"] == "added"
    assert leaves["tags[2]"]["before"] is None


def test_snapshot_diff_flags_type_mismatch_leaf() -> None:
    diff = diff_state_snapshots({"count": 1}, {"count": "1"})
    leaf = diff["nested_diffs"][0]
    assert leaf["path"] == "count"
    assert leaf["status"] == "type_mismatch"
    assert leaf["before"] == 1
    assert leaf["after"] == "1"


def test_snapshot_diff_treats_equal_empty_containers_as_unchanged() -> None:
    before = {"items": [], "meta": {}}
    after = {"items": [], "meta": {}}
    diff = diff_state_snapshots(before, after)
    assert diff["unchanged"] == ["items", "meta"]
    assert diff["changed"] == []
    assert diff["nested_diffs"] == []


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
