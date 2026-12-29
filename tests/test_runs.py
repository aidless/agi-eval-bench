"""Offline repeated-run record loader and grouping tests."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from evaluators.runs import _NUMERIC_KEYS, group_runs, load_runs_jsonl, validate_run_record

ROOT = Path(__file__).resolve().parent.parent
RUN_RECORD_SCHEMA = json.loads(
    (ROOT / "schema" / "run_record.schema.json").read_text(encoding="utf-8")
)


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


def test_load_runs_jsonl_skips_blank_lines(tmp_path: Path) -> None:
    path = tmp_path / "runs.jsonl"
    path.write_text(
        json.dumps({"sample_id": "S-1", "passed": True})
        + "\n\n\n"
        + json.dumps({"sample_id": "S-2", "passed": False})
        + "\n",
        encoding="utf-8",
    )
    grouped = load_runs_jsonl(path)
    assert set(grouped) == {"S-1", "S-2"}


def test_load_runs_jsonl_rejects_non_object_record(tmp_path: Path) -> None:
    path = tmp_path / "runs.jsonl"
    path.write_text(json.dumps(["not", "an", "object"]) + "\n", encoding="utf-8")
    with pytest.raises(ValueError, match="entry must be a JSON object"):
        load_runs_jsonl(path)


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


def test_run_record_schema_numeric_keys_match_validator() -> None:
    properties = RUN_RECORD_SCHEMA["properties"]
    assert sorted(properties.keys()) == sorted(
        [
            "sample_id",
            "id",
            "passed",
            "run",
            *_NUMERIC_KEYS,
            "trajectory",
        ]
    )
    for key in _NUMERIC_KEYS:
        assert properties[key]["type"] == "number"
        assert properties[key]["minimum"] == 0


def test_run_record_schema_declares_boolean_passed() -> None:
    passed = RUN_RECORD_SCHEMA["properties"]["passed"]
    assert passed["type"] == "boolean"


def test_run_record_schema_run_has_minimum_one() -> None:
    run = RUN_RECORD_SCHEMA["properties"]["run"]
    assert run["type"] == "integer"
    assert run["minimum"] == 1


def test_run_record_schema_trajectory_is_array() -> None:
    trajectory = RUN_RECORD_SCHEMA["properties"]["trajectory"]
    assert trajectory["type"] == "array"


def test_run_record_schema_documents_id_alias_for_sample_id() -> None:
    properties = RUN_RECORD_SCHEMA["properties"]
    assert "id" in properties
    assert "sample_id" in properties
    assert "alias" in properties["id"]["description"].lower()


def test_run_record_schema_property_types_cover_validator_rules() -> None:
    """Reverse direction: every typed schema property is enforced by the Python validator."""
    properties = RUN_RECORD_SCHEMA["properties"]
    outcome = {
        "sample_id": lambda v: {"sample_id": v},
        "id": lambda v: {"id": v},
        "passed": lambda v: {"sample_id": "A", "passed": v},
        "run": lambda v: {"sample_id": "A", "run": v},
        "trajectory": lambda v: {"sample_id": "A", "trajectory": v},
    }
    bad_value = {"string": 7, "boolean": "yes", "integer": "x", "number": "x", "array": {}}
    for key, spec in properties.items():
        if key in _NUMERIC_KEYS:
            rejects = [bad_value[spec["type"]], -(spec.get("minimum", 0) + 1)]
            for value in rejects:
                with pytest.raises(ValueError):
                    validate_run_record({"sample_id": "A", key: value}, 0)
            continue
        else:
            assert key in outcome, f"schema property `{key}` has no validator rejection case"
            record = outcome[key]
            rejects = [bad_value[spec["type"]]]
            if isinstance(v := spec.get("minLength"), int):
                rejects.append(" " * v)
            if isinstance(v := spec.get("minimum"), int):
                rejects.append(v - 1)
        for value in rejects:
            with pytest.raises(ValueError):
                validate_run_record(record(value), 0)
    assert RUN_RECORD_SCHEMA.get("additionalProperties") is True
    assert validate_run_record({"sample_id": "A", "unknown_field": 1}, 0) == "A"


def test_validator_still_rejects_missing_sample_id_or_alias() -> None:
    with pytest.raises(ValueError, match="missing non-empty `sample_id`"):
        validate_run_record({"passed": True}, 0)
    with pytest.raises(ValueError, match="missing non-empty `sample_id`"):
        validate_run_record({"sample_id": "   "}, 0)
    with pytest.raises(ValueError, match="missing non-empty `sample_id`"):
        validate_run_record({"id": ""}, 0)


def test_validator_still_rejects_non_boolean_passed() -> None:
    with pytest.raises(ValueError, match="`passed` must be a boolean"):
        validate_run_record({"sample_id": "A", "passed": 1}, 0)
    with pytest.raises(ValueError, match="`passed` must be a boolean"):
        validate_run_record({"sample_id": "A", "passed": None}, 0)


def test_validator_still_rejects_negative_token_and_elapsed_values() -> None:
    with pytest.raises(ValueError, match="`total_tokens` must be a non-negative number"):
        validate_run_record({"sample_id": "A", "total_tokens": -1}, 0)
    with pytest.raises(ValueError, match="`elapsed_ms` must be a non-negative number"):
        validate_run_record({"sample_id": "A", "elapsed_ms": -0.5}, 0)


def test_validator_still_rejects_non_list_trajectory() -> None:
    with pytest.raises(ValueError, match="`trajectory` must be a list"):
        validate_run_record({"sample_id": "A", "trajectory": "not-a-list"}, 0)
