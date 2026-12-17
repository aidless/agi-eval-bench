"""Cost estimation and cost-per-correct tests."""

from __future__ import annotations

from evaluators.cost import PriceTable, cost_per_correct, estimate_cost, summarize_cost
from evaluators.reliability import aggregate, summarize_runs


def test_estimate_cost_uses_input_output_split() -> None:
    price = PriceTable(input_per_million=3.0, output_per_million=15.0)
    record = {"input_tokens": 1_000_000, "output_tokens": 1_000_000}
    assert estimate_cost(record, price) == 18.0


def test_estimate_cost_falls_back_to_blended() -> None:
    price = PriceTable(input_per_million=3.0, output_per_million=15.0, blended_per_million=5.0)
    record = {"total_tokens": 2_000_000}
    assert estimate_cost(record, price) == 10.0


def test_estimate_cost_zero_when_no_tokens() -> None:
    price = PriceTable(input_per_million=3.0, output_per_million=15.0)
    assert estimate_cost({}, price) == 0.0


def test_cost_per_correct_undefined_when_none_passed() -> None:
    assert cost_per_correct(10.0, 0) is None
    assert cost_per_correct(10.0, 2) == 5.0


def test_summarize_cost_aggregates() -> None:
    price = PriceTable(input_per_million=3.0, output_per_million=15.0)
    runs = [
        {"passed": True, "input_tokens": 1_000_000, "output_tokens": 1_000_000},
        {"passed": False, "input_tokens": 1_000_000, "output_tokens": 1_000_000},
    ]
    summary = summarize_cost(runs, price)
    assert summary["total_cost"] == 36.0
    assert summary["passed"] == 1
    assert summary["cost_per_correct"] == 36.0


def test_reliability_summary_includes_cost_when_price_given() -> None:
    price = PriceTable(input_per_million=3.0, output_per_million=15.0)
    runs = [
        {"passed": False, "input_tokens": 1_000_000, "output_tokens": 1_000_000},
        {"passed": True, "input_tokens": 1_000_000, "output_tokens": 1_000_000},
    ]
    summary = summarize_runs("S-COST-1", runs, price=price)
    assert summary.total_cost == 36.0
    assert summary.cost_per_correct == 36.0
    payload = aggregate([summary])
    assert payload["total_cost"] == 36.0
    assert payload["cost_per_correct"] == 36.0


def test_reliability_summary_without_price_keeps_cost_none() -> None:
    runs = [{"passed": True, "total_tokens": 100}]
    summary = summarize_runs("S-COST-2", runs)
    assert summary.total_cost is None
    assert summary.cost_per_correct is None
