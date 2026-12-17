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
