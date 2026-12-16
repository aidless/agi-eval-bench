"""Reliability and cost summary tests."""

from __future__ import annotations

from evaluators.reliability import aggregate, summarize_runs


def test_pass_at_1_pass_at_k_and_stable_are_separated() -> None:
    runs = [
        {"passed": False, "trajectory": [{"tool": "search"}], "total_tokens": 120, "elapsed_ms": 10},
        {"passed": True, "trajectory": [{"tool": "search"}, {"tool": "search"}], "total_tokens": 180, "elapsed_ms": 12},
    ]
    summary = summarize_runs("S-001", runs)
    assert summary.pass_at_1 == 0.0
    assert summary.pass_at_k == 1.0
    assert summary.stable_at_k == 0.5
    assert summary.recovered_after_failure == 1
    assert summary.repeated_tool_calls == 1
    assert summary.total_tokens == 300


def test_empty_run_set_is_rejected() -> None:
    import pytest

    with pytest.raises(ValueError, match="no runs recorded"):
        summarize_runs("S-001", [])


def test_aggregate_counts_dataset_totals() -> None:
    summary = summarize_runs("S-001", [{"passed": True, "trajectory": [], "total_tokens": 40}])
    report = aggregate([summary])
    assert report["samples"] == 1
    assert report["runs"] == 1
    assert report["total_tokens"] == 40
