"""Reliability and cost summary tests."""

from __future__ import annotations

from evaluators.reliability import aggregate, pass_at_k_unbiased, summarize_runs


def test_pass_at_1_pass_at_k_and_stable_are_separated() -> None:
    runs = [
        {
            "passed": False,
            "trajectory": [{"tool": "search"}],
            "total_tokens": 12,
            "elapsed_ms": 30.0,
        },
        {
            "passed": True,
            "trajectory": [{"tool": "search"}, {"tool": "verify"}],
            "total_tokens": 18,
            "elapsed_ms": 25.0,
        },
    ]
    summary = summarize_runs("S-RELIABILITY-1", runs)
    assert summary.pass_at_1 == 0.0
    assert summary.pass_at_k == 1.0
    assert summary.stable_at_k == 0.5
    assert summary.recovered_after_failure == 1
    assert summary.total_tool_calls == 3
    assert summary.total_tokens == 30
    assert summary.elapsed_ms == 55.0


def test_repeated_tool_calls_are_recorded_as_violation() -> None:
    runs = [
        {
            "passed": True,
            "trajectory": [{"tool": "search"}, {"tool": "search"}, {"tool": "search"}],
            "total_tokens": 10,
        }
    ]
    summary = summarize_runs("S-RELIABILITY-2", runs)
    assert summary.repeated_tool_calls == 2
    assert summary.violations
    payload = aggregate([summary])
    assert payload["repeated_tool_calls"] == 2
    assert payload["samples"] == 1


def test_empty_run_set_rejected() -> None:
    import pytest

    with pytest.raises(ValueError, match="no runs"):
        summarize_runs("S-RELIABILITY-3", [])


def test_summarize_runs_rejects_malformed_record_field_types() -> None:
    import pytest

    malformed = [{"passed": True, "total_tokens": "not-a-number"}]
    with pytest.raises(ValueError, match="`total_tokens` must be a non-negative number"):
        summarize_runs("S-RELIABILITY-4", malformed)


def test_pass_at_k_unbiased_estimator() -> None:
    # n=5, c=2, k=2: 1 - C(3,2)/C(5,2) = 1 - 3/10 = 0.7
    assert pass_at_k_unbiased(5, 2, 2) == 0.7
    assert pass_at_k_unbiased(5, 0, 2) == 0.0
    assert pass_at_k_unbiased(5, 5, 2) == 1.0
    # n < k is undefined
    assert pass_at_k_unbiased(2, 1, 3) is None
    assert pass_at_k_unbiased(5, 2, 0) is None


def test_unbiased_pass_at_k_recorded_in_summary() -> None:
    runs = [
        {"passed": False, "total_tokens": 10},
        {"passed": True, "total_tokens": 10},
        {"passed": False, "total_tokens": 10},
        {"passed": True, "total_tokens": 10},
        {"passed": False, "total_tokens": 10},
    ]
    summary = summarize_runs("S-RELIABILITY-4", runs, k=2)
    assert summary.pass_at_k_unbiased == 0.7
