"""Tests for public benchmark offline readers."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from evaluators.benchmark_readers import (
    load_benchmark_jsonl,
    load_gsm8k_jsonl,
    load_humaneval_jsonl,
)


def _write(tmp_path: Path, record: dict, name: str) -> Path:
    source = tmp_path / name
    source.write_text(json.dumps(record) + "\n", encoding="utf-8")
    return source


def test_gsm8k_reader_extracts_final_numeric_answer(tmp_path: Path) -> None:
    source = _write(
        tmp_path,
        {
            "question": "Jan has 5 apples and buys 3 more. How many?",
            "answer": "5 + 3 = 8\n#### 8",
        },
        "gsm8k.jsonl",
    )
    samples = load_gsm8k_jsonl(source)
    assert len(samples) == 1
    assert samples[0]["expected"]["answer"] == "8"
    assert samples[0]["expected"]["answer_type"] == "exact_match"
    assert samples[0]["metadata"]["tags"] == ["gsm8k", "math", "numeric-final-answer"]


def test_humaneval_reader_keeps_reference_solution_and_entry_point(tmp_path: Path) -> None:
    source = _write(
        tmp_path,
        {
            "task_id": "HumanEval/1",
            "prompt": 'def add(a, b):\n    """Return a + b."""\n',
            "canonical_solution": "return a + b",
            "entry_point": "add",
            "test": "assert add(1, 2) == 3",
        },
        "humaneval.jsonl",
    )
    samples = load_humaneval_jsonl(source)
    assert len(samples) == 1
    assert samples[0]["metadata"]["entry_point"] == "add"
    assert samples[0]["resources"][0]["kind"] == "reference_solution"
    assert samples[0]["expected"]["answer_type"] == "rubric"


def test_dispatch_reader_falls_back_to_generic_adapter(tmp_path: Path) -> None:
    source = _write(
        tmp_path,
        {
            "id": "GEN-1",
            "family": "rag",
            "question": "cite the chunk",
            "answer": "supported",
        },
        "generic.jsonl",
    )
    samples = load_benchmark_jsonl(source, "local-rag")
    assert samples[0]["domain"] == "reliability.groundedness"


def test_missing_file_raises(tmp_path: Path) -> None:
    with pytest.raises(FileNotFoundError):
        load_gsm8k_jsonl(tmp_path / "absent.jsonl")
    with pytest.raises(FileNotFoundError):
        load_humaneval_jsonl(tmp_path / "absent.jsonl")


def test_gsm8k_record_missing_question_rejected(tmp_path: Path) -> None:
    source = _write(tmp_path, {"answer": "#### 8"}, "gsm8k.jsonl")
    with pytest.raises(ValueError, match="missing non-empty `question`"):
        load_gsm8k_jsonl(source)


def test_gsm8k_record_missing_answer_rejected(tmp_path: Path) -> None:
    source = _write(tmp_path, {"question": "How many apples?"}, "gsm8k.jsonl")
    with pytest.raises(ValueError, match="missing non-empty `answer`"):
        load_gsm8k_jsonl(source)


def test_humaneval_record_missing_prompt_rejected(tmp_path: Path) -> None:
    source = _write(
        tmp_path,
        {"task_id": "HE-1", "canonical_solution": "return a + b"},
        "humaneval.jsonl",
    )
    with pytest.raises(ValueError, match="missing non-empty `prompt`"):
        load_humaneval_jsonl(source)


def test_humaneval_record_missing_solution_rejected(tmp_path: Path) -> None:
    source = _write(
        tmp_path,
        {"task_id": "HE-2", "prompt": "def add(a, b):"},
        "humaneval.jsonl",
    )
    with pytest.raises(ValueError, match="missing canonical solution"):
        load_humaneval_jsonl(source)


def test_dispatch_selects_named_readers(tmp_path: Path) -> None:
    gsm = _write(
        tmp_path,
        {"question": "Jan has 5 apples and buys 3 more. How many?", "answer": "#### 8"},
        "gsm8k.jsonl",
    )
    gsm_samples = load_benchmark_jsonl(gsm, "gsm8k")
    assert gsm_samples[0]["expected"]["answer_type"] == "exact_match"

    he = _write(
        tmp_path,
        {
            "task_id": "HE-3",
            "prompt": "def multiply(a, b):",
            "canonical_solution": "return a * b",
            "entry_point": "multiply",
        },
        "humaneval.jsonl",
    )
    he_samples = load_benchmark_jsonl(he, "humaneval")
    assert he_samples[0]["metadata"]["entry_point"] == "multiply"
