"""End-to-end CLI tests for the offline report and external audit output."""

from __future__ import annotations

import json
import sys
from pathlib import Path

from evaluators.cli import main

ROOT = Path(__file__).resolve().parent.parent
REGISTRY_PATH = ROOT / "registry" / "external_benchmarks.jsonl"
FIXTURE_PATH = ROOT / "tests" / "fixtures" / "external_benchmark_items.jsonl"


def _sample(sample_id: str, prompt: str, answer: str) -> dict:
    return {
        "id": sample_id,
        "version": "1.0.0",
        "domain": "reasoning.transfer",
        "task_type": "qa",
        "difficulty": "easy",
        "prompt": prompt,
        "context": [],
        "resources": [],
        "expected": {"answer": answer, "answer_type": "exact_match"},
        "rubric": [
            {
                "id": f"{sample_id}-R1",
                "weight": 1.0,
                "predicate": "exact_match",
                "expected": answer,
                "evidence": "CLI fixture test rubric.",
            }
        ],
        "trajectory_requirements": {"min_steps": 0, "max_steps": 2},
        "metadata": {"source": "test", "license": "CC-BY-4.0"},
        "cost_profile": {"min_tokens": 10, "max_tokens": 100, "max_tool_calls": 2},
    }


def test_cli_writes_report_and_external_contamination_audit(
    tmp_path: Path, monkeypatch: object
) -> None:
    samples_path = tmp_path / "samples.jsonl"
    report_path = tmp_path / "report.json"
    audit_path = tmp_path / "audit.json"

    samples = [
        _sample("S-CLI-1", "Jan has 5 apples and buys 3 more. How many?", "8"),
        _sample(
            "S-CLI-2",
            "the quick brown fox jumps over the lazy dog while children play outside",
            "fetch extract validate record field",
        ),
        _sample("S-CLI-3", "What element has atomic number 6?", "carbon"),
    ]
    samples_path.write_text(
        "\n".join(json.dumps(row, ensure_ascii=False) for row in samples) + "\n",
        encoding="utf-8",
    )

    argv = [
        "evaluators.cli",
        "--samples",
        str(samples_path),
        "--registry",
        str(REGISTRY_PATH),
        "--out",
        str(report_path),
        "--audit-out",
        str(audit_path),
        "--external-benchmark",
        str(FIXTURE_PATH),
    ]
    monkeypatch.setattr(sys, "argv", argv)

    assert main() == 0

    report = json.loads(report_path.read_text(encoding="utf-8"))
    audit = json.loads(audit_path.read_text(encoding="utf-8"))

    assert report["total"] == 3
    assert audit["contamination_exact_count"] == 2
    assert audit["contamination_near_count"] == 1

    matches = audit["contamination_matches"]
    matched_external_ids = {match["external_id"] for match in matches}
    assert matched_external_ids == {"FIXTURE-GSM-001", "FIXTURE-HE-001"}

    gsm_matches = [match for match in matches if match["external_id"] == "FIXTURE-GSM-001"]
    assert {match["match_type"] for match in gsm_matches} == {
        "external_prompt_exact",
        "external_answer_exact",
    }

    he_matches = [match for match in matches if match["external_id"] == "FIXTURE-HE-001"]
    assert {match["match_type"] for match in he_matches} == {"external_prompt_near"}


def test_cli_loads_repeated_runs_and_price_flags(tmp_path: Path, monkeypatch: object) -> None:
    samples_path = tmp_path / "samples.jsonl"
    report_path = tmp_path / "report.json"
    runs_path = tmp_path / "runs.jsonl"

    samples = [_sample("S-CLI-R1", "How many roads must a man walk down?", "42")]
    samples_path.write_text(
        "\n".join(json.dumps(row, ensure_ascii=False) for row in samples) + "\n",
        encoding="utf-8",
    )
    runs_path.write_text(
        json.dumps(
            {
                "sample_id": "S-CLI-R1",
                "passed": True,
                "input_tokens": 100,
                "output_tokens": 40,
                "tool_calls": 1,
            }
        )
        + "\n",
        encoding="utf-8",
    )

    argv = [
        "evaluators.cli",
        "--samples",
        str(samples_path),
        "--out",
        str(report_path),
        "--runs",
        str(runs_path),
        "--price-input",
        "3.0",
        "--price-output",
        "15.0",
        "--prompt-threshold",
        "0.85",
        "--answer-threshold",
        "0.8",
    ]
    monkeypatch.setattr(sys, "argv", argv)
    assert main() == 0

    report = json.loads(report_path.read_text(encoding="utf-8"))
    assert report["reliability"] is not None
    assert report["reliability"]["samples"] == 1
