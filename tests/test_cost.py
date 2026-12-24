"""Cost estimation and cost-per-correct tests."""

from __future__ import annotations

import pytest
from evaluators.cost import (
    EXTENSION_COST_FIELDS,
    PriceTable,
    cost_per_correct,
    estimate_cost,
    summarize_cost,
    summarize_extension_costs,
)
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


def test_extension_costs_are_absent_when_no_record_supplies_them() -> None:
    runs = [{"passed": True}]
    extension = summarize_extension_costs(runs)
    assert set(extension) == set(EXTENSION_COST_FIELDS)
    for field in EXTENSION_COST_FIELDS:
        entry = extension[field]
        assert entry["present"] is False
        assert entry["recorded"] == 0
        assert entry["missing"] == len(runs)
        assert entry["total"] is None
        assert entry["mean"] is None

    summary = summarize_cost(runs, PriceTable(input_per_million=3.0, output_per_million=15.0))
    assert summary["extension_cost_fields"] == list(EXTENSION_COST_FIELDS)
    assert summary["extension_cost_note"]
    # Token cost and cost-per-correct paths are unchanged by extension fields.
    assert summary["total_cost"] == 0.0


def test_extension_costs_sum_recorded_values_and_mark_missing_records() -> None:
    runs = [
        {"passed": True, "hardware_cost": 2.0, "human_review_cost": 5.0},
        {"passed": False, "hardware_cost": 4.0, "retry_wait_cost": "not-a-number"},
        {"passed": False},
    ]
    extension = summarize_extension_costs(runs)

    hardware = extension["hardware_cost"]
    assert hardware["present"] is True
    assert hardware["recorded"] == 2
    assert hardware["missing"] == 1
    assert hardware["total"] == 6.0
    assert hardware["mean"] == 3.0

    human = extension["human_review_cost"]
    assert human["recorded"] == 1
    assert human["missing"] == 2
    assert human["total"] == 5.0

    retry_wait = extension["retry_wait_cost"]
    # Non-numeric values are ignored; the field stays absent rather than guessed.
    assert retry_wait["present"] is False
    assert retry_wait["total"] is None
    assert retry_wait["mean"] is None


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


def test_price_table_rejects_negative_token_price() -> None:
    with pytest.raises(ValueError, match="prices must be non-negative"):
        PriceTable(input_per_million=-1.0, output_per_million=15.0)


def test_price_table_rejects_negative_blended_price() -> None:
    with pytest.raises(ValueError, match="blended price must be non-negative"):
        PriceTable(input_per_million=3.0, output_per_million=15.0, blended_per_million=-1.0)


def test_total_tokens_only_with_zero_blended_price_costs_zero() -> None:
    price = PriceTable(input_per_million=3.0, output_per_million=15.0, blended_per_million=0.0)
    assert estimate_cost({"total_tokens": 2_000_000}, price) == 0.0


def test_bool_extension_cost_value_is_skipped() -> None:
    extension = summarize_extension_costs([{"hardware_cost": True}])
    hardware = extension["hardware_cost"]
    assert hardware["present"] is False
    assert hardware["recorded"] == 0
    assert hardware["total"] is None
