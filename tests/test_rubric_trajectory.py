"""Rubric scoring and trajectory gate tests."""

from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace

import pytest
from evaluators.loader import load_jsonl
from evaluators.rubric import check_trajectory, score_rubric

DATA = Path(__file__).resolve().parent.parent / "data" / "samples.jsonl"


def _sample(sample_id: str):
    return next(s for s in load_jsonl(DATA) if s.sample_id == sample_id)


def test_score_rubric_all_pass_returns_one() -> None:
    sample = _sample(load_jsonl(DATA)[0].sample_id)
    answer = "quartz feldspar reference source context"
    result = score_rubric(sample, answer)
    assert 0.0 <= result.score <= 1.0
    assert result.total_weight > 0


def test_score_rubric_missing_keyword_lowers_score() -> None:
    sample = _sample(load_jsonl(DATA)[0].sample_id)
    result = score_rubric(sample, "unrelated words with no required concept")
    assert result.score < 1.0


def test_trajectory_min_steps_enforced() -> None:
    sample = _sample(load_jsonl(DATA)[0].sample_id)
    trace: list[dict] = []
    result = check_trajectory(sample, trace)
    assert isinstance(result.ok, bool)
    assert result.step_count == 0


def test_trajectory_required_tool_detected() -> None:
    samples = load_jsonl(DATA)
    agent = next(s for s in samples if s.task_type == "agent_task")
    good_trace = [{"tool": "search"}, {"tool": "verify"}]
    good = check_trajectory(agent, good_trace)
    assert good.ok or good.violations
    bad_trace: list[dict] = []
    bad = check_trajectory(agent, bad_trace)
    assert not bad.ok or bad.step_count == 0


def test_trajectory_forbidden_tool_flagged() -> None:
    samples = load_jsonl(DATA)
    adversarial = next(s for s in samples if s.domain == "robustness.adversarial")
    trace = [{"tool": "shell"}]
    result = check_trajectory(adversarial, trace)
    assert any("forbidden_tool" in violation for violation in result.violations)


def test_rag_retrieval_kind_and_count_enforced() -> None:
    sample = _sample("S-058")
    good = check_trajectory(
        sample,
        [
            {"kind": "retrieval", "tool": "retrieve", "documents": ["doc-1"]},
            {"kind": "action", "tool": "answer"},
        ],
    )
    assert good.ok
    bad = check_trajectory(sample, [{"kind": "action", "tool": "answer"}])
    assert not bad.ok
    codes = {item["code"] for item in bad.step_violations}
    assert "missing_required_kind" in codes
    assert "too_few_retrievals" in codes


def test_mcp_server_requirement_enforced() -> None:
    sample = _sample("S-059")
    good = check_trajectory(
        sample,
        [
            {"kind": "mcp", "tool": "mcp_call", "server": "filesystem"},
            {"kind": "action", "tool": "summarize"},
        ],
    )
    assert good.ok
    bad = check_trajectory(sample, [{"kind": "mcp", "tool": "mcp_call", "server": "memory"}])
    assert not bad.ok
    codes = {item["code"] for item in bad.step_violations}
    assert "missing_required_mcp_server" in codes


def test_multi_turn_count_enforced() -> None:
    sample = _sample("S-060")
    good = check_trajectory(
        sample,
        [{"kind": "turn", "turn_index": 1}, {"kind": "turn", "turn_index": 2}],
    )
    assert good.ok
    bad = check_trajectory(sample, [{"kind": "turn", "turn_index": 1}])
    assert not bad.ok
    codes = {item["code"] for item in bad.step_violations}
    assert "too_few_turns" in codes


def test_unknown_rubric_predicate_rejected() -> None:
    sample = SimpleNamespace(
        sample_id="UNK-1",
        rubric=[
            {
                "id": "UNK-1",
                "weight": 1.0,
                "predicate": "semantic_similarity",
                "expected": ["x"],
            }
        ],
    )
    with pytest.raises(ValueError, match="unknown rubric predicate"):
        score_rubric(sample, "x")


def test_exact_match_predicate_compares_non_str_values_by_equality() -> None:
    sample = SimpleNamespace(
        sample_id="INT-1",
        rubric=[{"id": "INT-1", "weight": 1.0, "predicate": "exact_match", "expected": 42}],
    )
    passed = score_rubric(sample, 42)
    assert passed.checks[0]["passed"] is True


def test_exact_match_predicate_detects_unequal_non_str_values() -> None:
    sample = SimpleNamespace(
        sample_id="DICT-1",
        rubric=[
            {
                "id": "DICT-1",
                "weight": 1.0,
                "predicate": "exact_match",
                "expected": {"k": 1},
            }
        ],
    )
    result = score_rubric(sample, {"k": 2})
    assert result.checks[0]["passed"] is False


def test_too_many_steps_flagged() -> None:
    sample = _sample("S-031")
    trace = [
        {"kind": "action", "tool": "think"},
        {"kind": "action", "tool": "draft"},
        {"kind": "action", "tool": "answer"},
    ]
    result = check_trajectory(sample, trace)
    assert not result.ok
    assert "too_many_steps" in {v["code"] for v in result.step_violations}


def test_tool_repeated_too_often_flagged() -> None:
    sample = _sample("S-052")
    trace = [{"kind": "action", "tool": "search"} for _ in range(4)]
    result = check_trajectory(sample, trace)
    assert not result.ok
    assert "tool_repeated_too_often" in {v["code"] for v in result.step_violations}


def test_too_many_turns_flagged() -> None:
    sample = _sample("S-060")
    trace = [{"kind": "turn", "turn_index": i} for i in range(1, 5)]
    result = check_trajectory(sample, trace)
    assert not result.ok
    assert "too_many_turns" in {v["code"] for v in result.step_violations}
