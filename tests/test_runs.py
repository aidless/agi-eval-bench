"""Offline repeated-run record loader and grouping tests."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from evaluators.runs import group_runs, load_runs_jsonl


def test_group_runs_preserves_order_within_each_sample() -> None:
    records = [
        {"sample_id": "A", "passed": False, "run": 1},
        {"sample_id": "B", "passed": True, "run": 1},
        {"sample_id": "A", "passed": True, "run": 2},
        {"sample_id": "A", "passed": True, "run": 3},
    ]
    grouped = group_runs(records)
    assert [record["run"] for record in grouped["A"]] == [1, 2, 3]
    assert [record["run"] for record in grouped["B"]] == [1]


def test_group_runs_accepts_id_alias() -> None:
    grouped = group_runs([{"id": "X", "passed": True}])
    assert "X" in grouped


def test_group_runs_rejects_non_object_record() -> None:
    with pytest.raises(ValueError, match="entry must be an object"):
        group_runs(["not-an-object"])


def test_group_runs_rejects_missing_sample_id() -> None:
    with pytest.raises(ValueError, match="missing non-empty `sample_id`"):
        group_runs([{"passed": True}])


def test_load_runs_jsonl_reads_and_groups_records(tmp_path: Path) -> None:
    records = [
        {"sample_id": "S-1", "passed": True, "input_tokens": 120, "output_tokens": 40},
        {"sample_id": "S-1", "passed": False, "input_tokens": 130, "output_tokens": 42},
        {"sample_id": "S-2", "passed": True, "input_tokens": 90, "output_tokens": 30},
    ]
    path = tmp_path / "runs.jsonl"
    path.write_text(
        "\n".join(json.dumps(record, ensure_ascii=False) for record in records) + "\n",
        encoding="utf-8",
    )
    grouped = load_runs_jsonl(path)
    assert len(grouped["S-1"]) == 2
    assert len(grouped["S-2"]) == 1


def test_load_runs_jsonl_missing_file_raises(tmp_path: Path) -> None:
    with pytest.raises(FileNotFoundError):
        load_runs_jsonl(tmp_path / "absent.jsonl")


def test_group_runs_accepts_record_with_optional_fields_omitted() -> None:
    grouped = group_runs([{"sample_id": "A"}])
    assert grouped["A"] == [{"sample_id": "A"}]


def test_group_runs_rejects_non_boolean_passed() -> None:
    with pytest.raises(ValueError, match="`passed` must be a boolean"):
        group_runs([{"sample_id": "A", "passed": "yes"}])


def test_group_runs_rejects_invalid_run_index() -> None:
    with pytest.raises(ValueError, match="`run` must be a positive run index"):
        group_runs([{"sample_id": "A", "run": 0}])
    with pytest.raises(ValueError, match="`run` must be a positive run index"):
        group_runs([{"sample_id": "A", "run": "first"}])


def test_group_runs_rejects_non_numeric_token_and_elapsed() -> None:
    with pytest.raises(ValueError, match="`total_tokens` must be a non-negative number"):
        group_runs([{"sample_id": "A", "total_tokens": -3}])
    with pytest.raises(ValueError, match="`elapsed_ms` must be a non-negative number"):
        group_runs([{"sample_id": "A", "elapsed_ms": "120"}])


def test_group_runs_rejects_non_list_trajectory() -> None:
    with pytest.raises(ValueError, match="`trajectory` must be a list"):
        group_runs([{"sample_id": "A", "trajectory": {"tool": "search"}}])
