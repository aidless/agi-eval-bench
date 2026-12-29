"""Offline readers for public benchmark JSONL records.

Readers parse a permitted local copy of a public benchmark and convert each
record into the generic external record shape accepted by `adapters`. They do
not download questions, enforce benchmark redistribution terms, or execute code.
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

from .adapters import convert_records, external_item_to_sample
from .parsing import (
    EvaluationParseError,
    classify_validation_message,
    first_field_path,
    make_validation_error,
    parse_jsonl_file,
)


def _jsonl(path: Path | str) -> list[dict[str, Any]]:
    return parse_jsonl_file(path)


def _wrap_record_error(
    exc: ValueError,
    path: Path | str,
    index: int,
    record: dict[str, Any],
) -> EvaluationParseError:
    message = str(exc)
    return make_validation_error(
        classify_validation_message(message),
        message,
        file_path=path,
        line_number=index + 1,
        field_path=first_field_path(message),
        raw_excerpt=str(record)[:500],
    )


def parse_gsm8k_record(record: dict[str, Any], *, index: int) -> dict[str, Any]:
    question = record.get("question")
    if not isinstance(question, str) or not question.strip():
        raise ValueError(f"GSM8K record {index}: missing non-empty `question`")
    answer = record.get("answer")
    if not isinstance(answer, str) or not answer.strip():
        raise ValueError(f"GSM8K record {index}: missing non-empty `answer`")
    match = re.search(r"####\s*([-+]?\d+(?:,\d{3})*(?:\.\d+)?)", answer)
    final_answer = match.group(1).replace(",", "") if match else answer.strip().split()[-1]
    return {
        "id": f"GSM8K-{index:05d}",
        "family": "math-qa",
        "question": question,
        "answer": final_answer,
        "scoring": "exact_match",
        "difficulty": record.get("difficulty", "medium"),
        "metadata": {
            "source": "gsm8k-local-copy",
            "license": record.get("license", "Apache-2.0"),
            "tags": ["gsm8k", "math", "numeric-final-answer"],
            "full_answer": answer,
        },
        "cost_profile": {
            "min_tokens": int(record.get("min_tokens", 40)),
            "max_tokens": int(record.get("max_tokens", 320)),
            "max_tool_calls": 0,
            "estimated_cost_tiers": ["medium"],
        },
        "trajectory_requirements": {
            "min_steps": 0,
            "max_steps": 2,
            "required_tools": [],
            "forbidden_tools": [],
            "max_repeat_tool_calls": 3,
        },
    }


def load_gsm8k_jsonl(path: Path | str) -> list[dict[str, Any]]:
    records = _jsonl(path)
    parsed: list[dict[str, Any]] = []
    for i, record in enumerate(records):
        try:
            parsed.append(parse_gsm8k_record(record, index=i))
        except EvaluationParseError:
            raise
        except ValueError as exc:
            raise _wrap_record_error(exc, path, i, record) from exc
    return convert_records(parsed, "gsm8k")


def parse_humaneval_record(record: dict[str, Any], *, index: int) -> dict[str, Any]:
    task_id = record.get("task_id") or f"HE-{index:05d}"
    prompt = record.get("prompt")
    if not isinstance(prompt, str) or not prompt.strip():
        raise ValueError(f"HumanEval record {index}: missing non-empty `prompt`")
    solution = record.get("canonical_solution") or record.get("solution")
    if solution is None:
        raise ValueError(f"HumanEval record {task_id}: missing canonical solution")
    entry_point = record.get("entry_point", "")
    return {
        "id": str(task_id),
        "family": "code-generation",
        "question": prompt,
        "answer": solution,
        "scoring": "code_execution",
        "difficulty": record.get("difficulty", "medium"),
        "metadata": {
            "source": "humaneval-local-copy",
            "license": record.get("license", "MIT"),
            "tags": ["humaneval", "code-generation", "reference-solution"],
            "entry_point": entry_point,
            "test": record.get("test", ""),
        },
        "resources": [{"kind": "reference_solution", "content": solution}],
        "cost_profile": {
            "min_tokens": int(record.get("min_tokens", 120)),
            "max_tokens": int(record.get("max_tokens", 600)),
            "max_tool_calls": 1,
            "estimated_cost_tiers": ["high"],
        },
        "trajectory_requirements": {
            "min_steps": 1,
            "max_steps": 3,
            "required_tools": ["code_review"],
            "forbidden_tools": [],
            "max_repeat_tool_calls": 1,
        },
    }


def load_humaneval_jsonl(path: Path | str) -> list[dict[str, Any]]:
    records = _jsonl(path)
    parsed: list[dict[str, Any]] = []
    for i, record in enumerate(records):
        try:
            parsed.append(parse_humaneval_record(record, index=i))
        except EvaluationParseError:
            raise
        except ValueError as exc:
            raise _wrap_record_error(exc, path, i, record) from exc
    return convert_records(parsed, "humaneval")


def load_benchmark_jsonl(path: Path | str, benchmark_key: str) -> list[dict[str, Any]]:
    if benchmark_key == "gsm8k":
        return load_gsm8k_jsonl(path)
    if benchmark_key == "humaneval":
        return load_humaneval_jsonl(path)
    records = _jsonl(path)
    samples: list[dict[str, Any]] = []
    for i, record in enumerate(records):
        try:
            samples.append(external_item_to_sample(record, benchmark_key))
        except EvaluationParseError:
            raise
        except ValueError as exc:
            raise _wrap_record_error(exc, path, i, record) from exc
    return samples
