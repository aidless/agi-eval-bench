"""Offline summary statistics: pass rate, Wilson interval, model comparison."""

from __future__ import annotations

import pytest
from evaluators.stats import (
    compare_models,
    mean,
    pass_rate,
    sample_size_note,
    wilson_interval,
)


def test_pass_rate_basic_and_empty() -> None:
    assert pass_rate(3, 4) == pytest.approx(0.75)
    assert pass_rate(0, 0) is None


def test_pass_rate_rejects_invalid_counts() -> None:
    with pytest.raises(ValueError):
        pass_rate(-1, 4)
    with pytest.raises(ValueError):
        pass_rate(5, 4)


def test_wilson_interval_within_bounds_and_empty() -> None:
    interval = wilson_interval(7, 10)
    assert interval is not None
    lower, upper = interval
    assert 0.0 <= lower <= 0.7 <= upper <= 1.0
    assert wilson_interval(0, 0) is None


def test_wilson_interval_narrows_with_sample_size() -> None:
    small = wilson_interval(5, 10)
    large = wilson_interval(50, 100)
    assert small is not None and large is not None
    assert small[1] - small[0] > large[1] - large[0]


def test_wilson_perfect_and_zero_pass_are_non_degenerate() -> None:
    perfect = wilson_interval(10, 10)
    zero = wilson_interval(0, 10)
    assert perfect is not None and zero is not None
    assert perfect[0] > 0.0
    assert zero[1] < 1.0


def test_mean_empty_and_average() -> None:
    assert mean([]) is None
    assert mean([2.0, 4.0]) == pytest.approx(3.0)


def test_compare_models_groups_records_with_ci_and_score_mean() -> None:
    model_runs = {
        "alpha": [
            {"passed": True, "score": 0.9},
            {"passed": False, "score": 0.5},
        ],
        "beta": [{"passed": True, "score": 0.8}],
    }
    summary = compare_models(model_runs)
    assert summary[0]["model"] == "beta"
    beta, alpha = summary
    assert beta["runs"] == 1 and beta["passed"] == 1
    assert beta["pass_rate"] == pytest.approx(1.0)
    assert beta["ci_lower"] is not None and beta["ci_upper"] is not None
    assert alpha["score_mean"] == pytest.approx(0.7)


def test_sample_size_note_flags_small_sample() -> None:
    small = sample_size_note(12)
    assert small["small_sample"] is True
    large = sample_size_note(40)
    assert large["small_sample"] is False
    assert large["runs"] == 40


def test_sample_size_note_rejects_negative_count() -> None:
    with pytest.raises(ValueError, match="run count cannot be negative"):
        sample_size_note(-1)
