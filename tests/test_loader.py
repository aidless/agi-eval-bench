"""Loader schema and validation tests."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from evaluators.loader import load_jsonl, sample_by_id

DATA = Path(__file__).resolve().parent.parent / "data" / "samples.jsonl"


def _valid_row(sample_id: str = "L-1") -> dict:
    return {
        "id": sample_id,
        "version": "1.0.0",
        "domain": "agency.tools",
        "task_type": "qa",
        "difficulty": "easy",
        "prompt": "p",
        "context": [],
        "resources": [],
        "expected": {"answer": "x", "answer_type": "exact_match"},
        "rubric": [{"id": "r1", "weight": 1.0, "evidence": "e", "predicate": "exact_match"}],
        "trajectory_requirements": {"min_steps": 0, "max_steps": 2},
        "metadata": {"source": "test", "license": "CC-BY-4.0"},
        "cost_profile": {"min_tokens": 10, "max_tokens": 100, "max_tool_calls": 2},
    }


def _write(tmp_path: Path, row: dict | list[dict]) -> Path:
    rows = row if isinstance(row, list) else [row]
    path = tmp_path / "samples.jsonl"
    path.write_text(
        "\n".join(json.dumps(item, ensure_ascii=False) for item in rows) + "\n",
        encoding="utf-8",
    )
    return path


def test_samples_load_with_unique_ids() -> None:
    samples = load_jsonl(DATA)
    assert len(samples) > 0
    ids = [sample.sample_id for sample in samples]
    assert len(set(ids)) == len(ids)


def test_sample_by_id_finds_record() -> None:
    samples = load_jsonl(DATA)
    found = sample_by_id(samples, samples[0].sample_id)
    assert found is not None
    assert found.sample_id == samples[0].sample_id
    assert sample_by_id(samples, "does-not-exist") is None


def test_every_sample_has_required_metadata() -> None:
    for sample in load_jsonl(DATA):
        assert sample.metadata["source"]
        assert sample.metadata["license"]
        assert sample.expected["answer"]
        assert sample.expected["answer_type"] in {
            "exact_match",
            "rubric",
            "trajectory",
            "environment_state",
        }


def test_duplicate_id_rejected(tmp_path: Path) -> None:
    row = _valid_row("DUP-1")
    path = _write(tmp_path, [row, row])
    with pytest.raises(ValueError, match="duplicate sample id"):
        load_jsonl(path)


def test_invalid_domain_rejected(tmp_path: Path) -> None:
    row = _valid_row("BAD-1")
    row["domain"] = "unknown.domain"
    path = _write(tmp_path, row)
    with pytest.raises(ValueError, match="domain"):
        load_jsonl(path)


def test_missing_file_raises(tmp_path: Path) -> None:
    with pytest.raises(FileNotFoundError):
        load_jsonl(tmp_path / "absent.jsonl")


def test_empty_string_required_field_rejected(tmp_path: Path) -> None:
    row = _valid_row("L-EMPTY-1")
    row["prompt"] = "   "
    with pytest.raises(ValueError, match="must be a non-empty string"):
        load_jsonl(_write(tmp_path, row))


def test_non_object_entry_rejected(tmp_path: Path) -> None:
    path = tmp_path / "samples.jsonl"
    path.write_text(json.dumps(["not", "an", "object"]) + "\n", encoding="utf-8")
    with pytest.raises(ValueError, match="entry must be a JSON object"):
        load_jsonl(path)


def test_context_must_be_list_of_strings(tmp_path: Path) -> None:
    row = _valid_row("L-CTX-1")
    row["context"] = ["ok", 5]
    with pytest.raises(ValueError, match="`context` must be a list of strings"):
        load_jsonl(_write(tmp_path, row))

    row2 = _valid_row("L-CTX-2")
    row2["context"] = "not-a-list"
    with pytest.raises(ValueError, match="`context` must be a list of strings"):
        load_jsonl(_write(tmp_path, row2))


def test_resources_must_be_a_list(tmp_path: Path) -> None:
    row = _valid_row("L-RES-1")
    row["resources"] = {"kind": "reference_solution"}
    with pytest.raises(ValueError, match="`resources` must be a list"):
        load_jsonl(_write(tmp_path, row))


def test_expected_requires_answer_and_answer_type(tmp_path: Path) -> None:
    row = _valid_row("L-EXP-1")
    row["expected"] = {"answer": "x"}
    with pytest.raises(ValueError, match="`expected` requires `answer` and `answer_type`"):
        load_jsonl(_write(tmp_path, row))


def test_invalid_answer_type_rejected(tmp_path: Path) -> None:
    row = _valid_row("L-AT-1")
    row["expected"]["answer_type"] = "llm_judge"
    with pytest.raises(ValueError, match=r"`expected\.answer_type` is invalid"):
        load_jsonl(_write(tmp_path, row))


def test_rubric_must_be_non_empty_list(tmp_path: Path) -> None:
    row = _valid_row("L-RB-1")
    row["rubric"] = []
    with pytest.raises(ValueError, match="`rubric` must be a non-empty list"):
        load_jsonl(_write(tmp_path, row))


def test_rubric_check_missing_required_key(tmp_path: Path) -> None:
    row = _valid_row("L-RB-2")
    row["rubric"] = [{"weight": 1.0, "evidence": "e"}]
    with pytest.raises(ValueError, match="rubric missing"):
        load_jsonl(_write(tmp_path, row))


def test_rubric_weight_must_be_non_negative(tmp_path: Path) -> None:
    row = _valid_row("L-RB-3")
    row["rubric"][0]["weight"] = -1.0
    with pytest.raises(ValueError, match="rubric weight must be non-negative"):
        load_jsonl(_write(tmp_path, row))


def test_unknown_rubric_predicate_rejected(tmp_path: Path) -> None:
    row = _valid_row("L-RB-4")
    row["rubric"][0]["predicate"] = "semantic_similarity"
    with pytest.raises(ValueError, match="unknown rubric predicate"):
        load_jsonl(_write(tmp_path, row))


def test_trajectory_requirements_must_be_object(tmp_path: Path) -> None:
    row = _valid_row("L-TR-1")
    row["trajectory_requirements"] = ["min_steps", 0]
    with pytest.raises(ValueError, match="`trajectory_requirements` must be an object"):
        load_jsonl(_write(tmp_path, row))


def test_step_counts_must_be_non_negative_integers(tmp_path: Path) -> None:
    row = _valid_row("L-TR-2")
    row["trajectory_requirements"]["min_steps"] = -1
    with pytest.raises(ValueError, match="`min_steps` must be a non-negative integer"):
        load_jsonl(_write(tmp_path, row))

    row2 = _valid_row("L-TR-3")
    row2["trajectory_requirements"]["max_steps"] = "two"
    with pytest.raises(ValueError, match="`max_steps` must be a non-negative integer"):
        load_jsonl(_write(tmp_path, row2))


def test_trajectory_list_keys_must_be_list_of_strings(tmp_path: Path) -> None:
    row = _valid_row("L-TR-4")
    row["trajectory_requirements"]["required_tools"] = ["search", 5]
    with pytest.raises(ValueError, match="`required_tools` must be a list of strings"):
        load_jsonl(_write(tmp_path, row))


def test_trajectory_int_keys_must_be_non_negative_integers(tmp_path: Path) -> None:
    row = _valid_row("L-TR-5")
    row["trajectory_requirements"]["min_turns"] = -2
    with pytest.raises(ValueError, match="`min_turns` must be a non-negative integer"):
        load_jsonl(_write(tmp_path, row))


def test_metadata_requires_source_and_license(tmp_path: Path) -> None:
    row = _valid_row("L-MD-1")
    row["metadata"] = {"source": "test"}
    with pytest.raises(ValueError, match="`metadata` requires `source` and `license`"):
        load_jsonl(_write(tmp_path, row))


def test_cost_profile_must_be_object(tmp_path: Path) -> None:
    row = _valid_row("L-CP-1")
    row["cost_profile"] = ["token", 10]
    with pytest.raises(ValueError, match="`cost_profile` must be an object"):
        load_jsonl(_write(tmp_path, row))


def test_unknown_cost_field_rejected(tmp_path: Path) -> None:
    row = _valid_row("L-CP-2")
    row["cost_profile"]["hardware_cost"] = 1.0
    with pytest.raises(ValueError, match="unknown cost field"):
        load_jsonl(_write(tmp_path, row))


def test_cost_token_fields_must_be_non_negative_integers(tmp_path: Path) -> None:
    row = _valid_row("L-CP-3")
    row["cost_profile"]["min_tokens"] = -3
    with pytest.raises(ValueError, match="`min_tokens` must be a non-negative integer"):
        load_jsonl(_write(tmp_path, row))

    row2 = _valid_row("L-CP-4")
    row2["cost_profile"]["max_tool_calls"] = "many"
    with pytest.raises(ValueError, match="`max_tool_calls` must be a non-negative integer"):
        load_jsonl(_write(tmp_path, row2))


def test_cost_tiers_must_be_list(tmp_path: Path) -> None:
    row = _valid_row("L-CP-5")
    row["cost_profile"]["estimated_cost_tiers"] = "medium"
    with pytest.raises(ValueError, match="`estimated_cost_tiers` must be a list"):
        load_jsonl(_write(tmp_path, row))


def test_loader_preserves_held_out_metadata_flag(tmp_path: Path) -> None:
    held_out_row = _valid_row("L-HO-1")
    held_out_row["metadata"]["held_out"] = True
    train_row = _valid_row("L-HO-2")
    train_row["metadata"]["held_out"] = False
    missing_row = _valid_row("L-HO-3")

    samples = load_jsonl(_write(tmp_path, [held_out_row, train_row, missing_row]))
    by_id = {sample.sample_id: sample for sample in samples}
    assert by_id["L-HO-1"].metadata["held_out"] is True
    assert by_id["L-HO-2"].metadata["held_out"] is False
    assert "held_out" not in by_id["L-HO-3"].metadata
