"""Report-level tests for answer grading, repeated-run reliability and step attribution."""

from __future__ import annotations

from pathlib import Path

from evaluators.loader import load_jsonl
from evaluators.report import evaluate_offline

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data" / "samples.jsonl"


def _exact_match_sample():
    return next(
        sample for sample in load_jsonl(DATA) if sample.expected["answer_type"] == "exact_match"
    )


def test_exact_match_answer_grade_recorded_in_detail() -> None:
    samples = load_jsonl(DATA)
    exact = _exact_match_sample()
    answers = {sample.sample_id: "" for sample in samples}
    answers[exact.sample_id] = exact.expected["answer"]

    summary = evaluate_offline(samples, answers)
    detail = next(detail for detail in summary.details if detail["sample_id"] == exact.sample_id)
    assert detail["answer_type"] == "exact_match"
    assert detail["answer_pass"] is True
    assert detail["answer_score"] == 1.0

    wrong_answers = {sample.sample_id: "" for sample in samples}
    summary_wrong = evaluate_offline(samples, wrong_answers)
    detail_wrong = next(d for d in summary_wrong.details if d["sample_id"] == exact.sample_id)
    assert detail_wrong["answer_pass"] is False
    assert detail_wrong["answer_score"] == 0.0


def test_repeated_runs_populate_reliability_summary() -> None:
    samples = load_jsonl(DATA)[:2]
    repeated_runs = {
        samples[0].sample_id: [
            {"passed": False, "input_tokens": 100, "output_tokens": 40},
            {"passed": True, "input_tokens": 100, "output_tokens": 40},
        ],
        samples[1].sample_id: [
            {"passed": True, "input_tokens": 120, "output_tokens": 50},
            {"passed": True, "input_tokens": 120, "output_tokens": 50},
        ],
    }
    summary = evaluate_offline(samples, {}, repeated_runs=repeated_runs, k=2)
    assert summary.reliability is not None
    assert summary.reliability["samples"] == 2
    assert summary.reliability["runs"] == 4
    assert "pass_at_1_average" in summary.reliability
    assert "stable_at_k_average" in summary.reliability


def test_step_level_trajectory_violations_are_attributed() -> None:
    samples = load_jsonl(DATA)
    agent = next(s for s in samples if s.task_type == "agent_task")
    # Empty trace: required tools are absent; step violations carry missing-tool codes.
    summary = evaluate_offline(samples, {}, traces={agent.sample_id: []})
    detail = next(d for d in summary.details if d["sample_id"] == agent.sample_id)
    assert detail["trajectory_step_violations"]
    codes = {item["code"] for item in detail["trajectory_step_violations"]}
    assert "missing_required_tool" in codes or "too_few_steps" in codes
    assert "trajectory_step_violation_codes" in summary.attribution
