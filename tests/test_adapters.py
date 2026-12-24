"""Tests for public benchmark record adapters."""

from __future__ import annotations

from pathlib import Path

import pytest
from evaluators.adapters import external_item_to_sample, load_external_jsonl
from evaluators.loader import load_jsonl

DATA = Path(__file__).resolve().parent.parent / "data" / "samples.jsonl"


def test_external_code_record_maps_to_local_sample_schema() -> None:
    record = {
        "id": "EXT-HE-001",
        "family": "code-generation",
        "question": "Write a function that adds two integers.",
        "answer": "def add(a, b): return a + b",
        "scoring": "rubric",
        "difficulty": "medium",
        "metadata": {"license": "MIT", "tags": ["humaneval-like"]},
    }
    sample = external_item_to_sample(record, "humaneval")
    loaded = load_jsonl(DATA)
    existing_ids = {item.sample_id for item in loaded}
    assert sample["id"] not in existing_ids
    assert sample["domain"] == "agency.tools"
    assert sample["task_type"] == "agent_task"
    assert sample["expected"]["answer_type"] == "rubric"
    assert sample["trajectory_requirements"]["min_steps"] >= 0
    assert sample["cost_profile"]["max_tool_calls"] >= 0


def test_multiple_choice_record_keeps_choice_label_as_answer() -> None:
    record = {
        "id": "EXT-GSM-001",
        "family": "math-qa",
        "question": "What is 2 + 2?",
        "answer": "B",
        "choices": [{"label": "A", "text": "3"}, {"label": "B", "text": "4"}],
        "scoring": "exact_match",
    }
    sample = external_item_to_sample(record, "gsm8k")
    assert sample["expected"]["answer"] == "B"
    assert sample["expected"]["answer_type"] == "exact_match"


def test_unsupported_family_rejected() -> None:
    record = {"id": "BAD", "family": "unknown", "question": "x", "answer": "y"}
    with pytest.raises(ValueError, match="unsupported benchmark family"):
        external_item_to_sample(record, "bad")


def test_load_external_jsonl(tmp_path: Path) -> None:
    source = tmp_path / "records.jsonl"
    source.write_text(
        '{"id":"R-1","family":"rag","question":"cite chunk","answer":"supported"}\n',
        encoding="utf-8",
    )
    records = load_external_jsonl(source)
    assert len(records) == 1
    sample = external_item_to_sample(records[0], "local-rag")
    assert sample["domain"] == "reliability.groundedness"


def _base_record(**overrides: object) -> dict:
    record: dict = {
        "id": "EXT-1",
        "family": "knowledge-qa",
        "question": "What element has atomic number 6?",
        "answer": "carbon",
        "scoring": "exact_match",
    }
    record.update(overrides)
    return record


def test_missing_required_id_rejected() -> None:
    record = _base_record()
    del record["id"]
    with pytest.raises(ValueError, match="adapter record missing `id`"):
        external_item_to_sample(record, "local")


def test_missing_answer_rejected() -> None:
    record = _base_record()
    del record["answer"]
    with pytest.raises(ValueError, match="adapter record missing `answer`"):
        external_item_to_sample(record, "local")


def test_empty_prompt_rejected() -> None:
    record = _base_record(question="   ")
    with pytest.raises(ValueError, match="requires non-empty `prompt`"):
        external_item_to_sample(record, "local")


def test_supplied_rubric_is_preserved() -> None:
    rubric = [
        {
            "id": "EXT-1-R1",
            "weight": 1.0,
            "predicate": "contains_all",
            "expected": ["carbon"],
            "evidence": "Adapter preserves a caller-supplied rubric.",
        }
    ]
    sample = external_item_to_sample(_base_record(rubric=rubric), "local")
    assert sample["rubric"] == rubric


def test_choice_label_unmatched_keeps_raw_answer() -> None:
    record = _base_record(
        choices=[{"label": "A", "text": "3"}],
        answer="B",
    )
    sample = external_item_to_sample(record, "local")
    assert sample["expected"]["answer"] == "B"


def test_choice_label_matched_returns_label() -> None:
    record = _base_record(
        choices=[{"label": "A", "text": "three"}],
        answer="A",
    )
    sample = external_item_to_sample(record, "local")
    assert sample["expected"]["answer"] == "A"


def test_benchmark_key_fallback_when_record_has_no_benchmark_field() -> None:
    sample = external_item_to_sample(_base_record(), "fallback-suite")
    assert sample["metadata"]["tags"] == ["knowledge-qa", "fallback-suite"]


def test_load_external_jsonl_missing_file_raises(tmp_path: Path) -> None:
    with pytest.raises(FileNotFoundError):
        load_external_jsonl(tmp_path / "absent.jsonl")
