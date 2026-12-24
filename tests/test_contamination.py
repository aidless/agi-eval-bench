"""Offline contamination checks against permitted external benchmark copies."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from evaluators.adapters import load_external_jsonl
from evaluators.audit import audit_dataset
from evaluators.contamination import compare_with_external_items
from evaluators.loader import load_jsonl

FIXTURE_PATH = Path(__file__).parent / "fixtures" / "external_benchmark_items.jsonl"


def _row(
    sample_id: str,
    prompt: str,
    *,
    answer: str,
    answer_type: str = "exact_match",
) -> dict:
    return {
        "id": sample_id,
        "version": "1.0.0",
        "domain": "reasoning.transfer",
        "task_type": "qa",
        "difficulty": "easy",
        "prompt": prompt,
        "context": [],
        "resources": [],
        "expected": {"answer": answer, "answer_type": answer_type},
        "rubric": [
            {
                "id": f"{sample_id}-R1",
                "weight": 1.0,
                "predicate": "exact_match",
                "expected": answer,
                "evidence": "External comparison test rubric.",
            }
        ],
        "trajectory_requirements": {"min_steps": 0, "max_steps": 2},
        "metadata": {"source": "test", "license": "CC-BY-4.0"},
        "cost_profile": {"min_tokens": 10, "max_tokens": 100, "max_tool_calls": 2},
    }


def _write(tmp_path: Path, rows: list[dict]) -> Path:
    path = tmp_path / "samples.jsonl"
    path.write_text("\n".join(json.dumps(row) for row in rows) + "\n", encoding="utf-8")
    return path


def test_exact_prompt_and_answer_overlap_flagged(tmp_path: Path) -> None:
    prompt = "Jan has 5 apples and buys 3 more. How many?"
    samples = load_jsonl(_write(tmp_path, [_row("S-1", prompt, answer="8")]))
    external = [{"id": "GSM-1", "benchmark": "gsm8k", "question": prompt, "answer": "8"}]

    matches = compare_with_external_items(samples, external)
    match_types = {match.match_type for match in matches}
    assert match_types == {"external_prompt_exact", "external_answer_exact"}

    audit = audit_dataset(samples, external_items=external)
    assert audit["contamination_exact_count"] == 2
    assert audit["contamination_near_count"] == 0
    assert audit["error_count"] == 2
    codes = {issue["code"] for issue in audit["issues"]}
    assert "external_prompt_exact" in codes
    assert "external_answer_exact" in codes


def test_near_prompt_and_answer_overlap_are_warnings(tmp_path: Path) -> None:
    local_prompt = "the quick brown fox jumps over the lazy dog while children play outside"
    external_prompt = (
        "the quick brown fox jumps over the lazy dog while children play outside garden"
    )
    samples = load_jsonl(
        _write(
            tmp_path,
            [_row("S-2", local_prompt, answer="fetch extract validate record field")],
        )
    )
    external = [
        {
            "id": "HE-1",
            "benchmark": "humaneval",
            "question": external_prompt,
            "answer": "fetch extract validate record value",
        }
    ]

    audit = audit_dataset(samples, external_items=external, external_answer_threshold=0.6)
    assert audit["contamination_exact_count"] == 0
    assert audit["contamination_near_count"] == 2
    assert audit["error_count"] == 0
    warning_codes = {issue["code"] for issue in audit["issues"] if issue["severity"] == "warning"}
    assert "external_prompt_near" in warning_codes
    assert "external_answer_near" in warning_codes


def test_unrelated_external_items_have_no_matches(tmp_path: Path) -> None:
    samples = load_jsonl(
        _write(
            tmp_path,
            [_row("S-3", "What element has atomic number 6?", answer="carbon")],
        )
    )
    external = [
        {
            "id": "MBPP-1",
            "benchmark": "mbpp",
            "question": "Write a function that sorts an integer list.",
            "answer": "sorted(values)",
        }
    ]

    audit = audit_dataset(samples, external_items=external)
    assert audit["contamination_matches"] == []
    assert audit["contamination_exact_count"] == 0
    assert audit["contamination_near_count"] == 0


def test_fixture_external_copy_covers_exact_near_and_unrelated(tmp_path: Path) -> None:
    external = load_external_jsonl(FIXTURE_PATH)
    assert [row["id"] for row in external] == [
        "FIXTURE-GSM-001",
        "FIXTURE-HE-001",
        "FIXTURE-MBPP-001",
    ]

    samples = load_jsonl(
        _write(
            tmp_path,
            [
                _row("S-FIX-1", "Jan has 5 apples and buys 3 more. How many?", answer="8"),
                _row(
                    "S-FIX-2",
                    "the quick brown fox jumps over the lazy dog while children play outside",
                    answer="fetch extract validate record field",
                ),
                _row("S-FIX-3", "What element has atomic number 6?", answer="carbon"),
            ],
        )
    )

    audit = audit_dataset(samples, external_items=external, external_answer_threshold=0.6)
    assert audit["contamination_exact_count"] == 2
    assert audit["contamination_near_count"] == 2

    matches = audit["contamination_matches"]
    matched_external_ids = {match["external_id"] for match in matches}
    assert matched_external_ids == {"FIXTURE-GSM-001", "FIXTURE-HE-001"}

    gsm_matches = [match for match in matches if match["external_id"] == "FIXTURE-GSM-001"]
    assert {match["match_type"] for match in gsm_matches} == {
        "external_prompt_exact",
        "external_answer_exact",
    }
    assert all(match["benchmark"] == "gsm8k" for match in gsm_matches)

    he_matches = [match for match in matches if match["external_id"] == "FIXTURE-HE-001"]
    assert {match["match_type"] for match in he_matches} == {
        "external_prompt_near",
        "external_answer_near",
    }
    assert all(match["benchmark"] == "humaneval" for match in he_matches)


def test_invalid_external_record_rejected(tmp_path: Path) -> None:
    samples = load_jsonl(_write(tmp_path, [_row("S-4", "distinct question", answer="yes")]))
    with pytest.raises(ValueError, match="missing non-empty"):
        audit_dataset(samples, external_items=[{"id": "BAD", "answer": "yes"}])


def test_non_object_external_record_rejected(tmp_path: Path) -> None:
    samples = load_jsonl(_write(tmp_path, [_row("S-5", "distinct question", answer="yes")]))
    with pytest.raises(ValueError, match="entry must be an object"):
        audit_dataset(samples, external_items=["not-an-object"])


def test_long_prompt_preview_is_truncated(tmp_path: Path) -> None:
    long_prompt = "alpha " * 60
    samples = load_jsonl(_write(tmp_path, [_row("S-6", long_prompt, answer="yes")]))
    external = [{"id": "EXT-1", "question": long_prompt, "answer": "yes"}]
    matches = compare_with_external_items(samples, external)
    assert matches
    preview = matches[0].local_preview
    assert len(preview) <= 120
    assert preview.endswith("...")


def test_empty_local_answer_skips_answer_comparison(tmp_path: Path) -> None:
    prompt = "What element has atomic number 6?"
    samples = load_jsonl(_write(tmp_path, [_row("S-7", prompt, answer="")]))
    external = [{"id": "EXT-2", "question": prompt, "answer": ""}]
    matches = compare_with_external_items(samples, external)
    answer_matches = [m for m in matches if m.match_type.startswith("external_answer")]
    assert answer_matches == []
