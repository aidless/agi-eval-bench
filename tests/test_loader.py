"""Loader schema and validation tests."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from evaluators.loader import load_jsonl, sample_by_id

DATA = Path(__file__).resolve().parent.parent / "data" / "samples.jsonl"


def test_samples_load_with_unique_ids() -> None:
    samples = load_jsonl(DATA)
    assert len(samples) == 65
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
    row = {
        "id": "DUP-1",
        "version": "1.0.0",
        "domain": "agency.tools",
        "task_type": "qa",
        "difficulty": "easy",
        "prompt": "p",
        "context": [],
        "resources": [],
        "expected": {"answer": "x", "answer_type": "exact_match"},
        "rubric": [{"id": "r1", "weight": 1.0, "evidence": "e"}],
        "trajectory_requirements": {"min_steps": 0, "max_steps": 2},
        "metadata": {"source": "test", "license": "CC-BY-4.0"},
    }
    path = tmp_path / "dup.jsonl"
    path.write_text(json.dumps(row) + "\n" + json.dumps(row) + "\n", encoding="utf-8")
    with pytest.raises(ValueError, match="duplicate sample id"):
        load_jsonl(path)


def test_invalid_domain_rejected(tmp_path: Path) -> None:
    row = {
        "id": "BAD-1",
        "version": "1.0.0",
        "domain": "unknown.domain",
        "task_type": "qa",
        "difficulty": "easy",
        "prompt": "p",
        "context": [],
        "resources": [],
        "expected": {"answer": "x", "answer_type": "exact_match"},
        "rubric": [{"id": "r1", "weight": 1.0, "evidence": "e"}],
        "trajectory_requirements": {"min_steps": 0, "max_steps": 2},
        "metadata": {"source": "test", "license": "CC-BY-4.0"},
    }
    path = tmp_path / "bad.jsonl"
    path.write_text(json.dumps(row), encoding="utf-8")
    with pytest.raises(ValueError, match="domain"):
        load_jsonl(path)
