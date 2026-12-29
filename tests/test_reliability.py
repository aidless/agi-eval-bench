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


def test_aggregate_empty_dataset_reports_zero_samples() -> None:
    payload = aggregate([])
    assert payload["samples"] == 0
    note = payload["sample_size_note"]
    assert note["runs"] == 0
    assert note["small_sample"] is True
    assert note["threshold"] == 30
    assert set(note) == {"runs", "small_sample", "threshold", "note"}


def _summary(sample_id: str, runs: list[dict[str, object]]) -> object:
    return summarize_runs(sample_id, runs)


def test_aggregate_attaches_small_sample_note_below_threshold() -> None:
    summary = _summary("S-SMALL", [{"passed": True}, {"passed": False}])
    payload = aggregate([summary])
    note = payload["sample_size_note"]
    assert note["runs"] == 2
    assert note["small_sample"] is True
    assert note["threshold"] == 30
    assert set(note) == {"runs", "small_sample", "threshold", "note"}


def test_aggregate_note_marks_sample_at_or_above_threshold_large() -> None:
    runs = [{"passed": index % 2 == 0} for index in range(30)]
    summary = _summary("S-LARGE", runs)
    payload = aggregate([summary])
    note = payload["sample_size_note"]
    assert note["runs"] == 30
    assert note["small_sample"] is False

    larger = [{"passed": True} for _ in range(31)]
    payload = aggregate([_summary("S-LARGER", larger)])
    assert payload["sample_size_note"]["runs"] == 31
    assert payload["sample_size_note"]["small_sample"] is False


def test_aggregate_existing_metrics_unchanged_with_note_attached() -> None:
    summary_a = _summary("S-A", [{"passed": False, "total_tokens": 10}, {"passed": True}])
    summary_b = _summary("S-B", [{"passed": True, "total_tokens": 12}])
    payload = aggregate([summary_a, summary_b])

    # Pre-existing keys and formulas must be untouched by the new note key.
    assert payload["samples"] == 2
    assert payload["runs"] == 3
    assert payload["pass_at_1_average"] == (0.0 + 1.0) / 2
    assert payload["pass_at_k_average"] == 1.0
    assert payload["stable_at_k_average"] == (0.5 + 1.0) / 2
    assert payload["total_tokens"] == 22
    assert payload["recovered_after_failure"] == 1
    assert "sample_size_note" in payload
    assert payload["sample_size_note"]["runs"] == 3


def test_none_numeric_fields_default_to_zero_without_crashing() -> None:
    runs = [{"passed": True, "total_tokens": None, "elapsed_ms": None}]
    summary = summarize_runs("S-RELIABILITY-6", runs)
    assert summary.total_tokens == 0
    assert summary.elapsed_ms is None


def test_aggregate_reports_runs_per_sample_range() -> None:
    rows = []
    for idx, times in enumerate((2, 5)):
        runs = [{"passed": True} for _ in range(times)]
        rows.append(summarize_runs(f"S-RANGE-{idx}", runs))
    payload = aggregate(rows)
    assert payload["runs"] == 7
    assert payload["runs_per_sample_range"] == {"min": 2, "max": 5}
    assert payload["sample_size_note"]["runs"] == 7


def test_aggregate_empty_has_no_runs_range() -> None:
    payload = aggregate([])
    assert payload["samples"] == 0
    assert "runs_per_sample_range" not in payload
    note = payload["sample_size_note"]
    assert note["runs"] == 0
    assert note["small_sample"] is True
    assert note["threshold"] == 30
