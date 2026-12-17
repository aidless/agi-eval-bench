"""Offline token-cost estimation and cost-per-correct aggregation.

Prices are explicit, configurable per-million-token rates; this module never
calls a model or the network. A run record may carry ``input_tokens`` and
``output_tokens``; when only ``total_tokens`` is present, a blended rate is
used as a fallback. Cost-per-correct = total cost / successful runs, which
turns accuracy into a cost-aware frontier metric for model comparison.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class PriceTable:
    """Per-million-token prices in the chosen currency unit."""

    input_per_million: float
    output_per_million: float
    blended_per_million: float = 0.0

    def __post_init__(self) -> None:
        if self.input_per_million < 0 or self.output_per_million < 0:
            raise ValueError("prices must be non-negative")
        if self.blended_per_million < 0:
            raise ValueError("blended price must be non-negative")


def estimate_cost(record: Mapping[str, Any], price: PriceTable) -> float:
    """Estimate the cost of one run record from token counts."""
    input_tokens = float(record.get("input_tokens", 0) or 0)
    output_tokens = float(record.get("output_tokens", 0) or 0)
    total_tokens = float(record.get("total_tokens", 0) or 0)
    if input_tokens > 0 or output_tokens > 0:
        return (
            input_tokens * price.input_per_million / 1_000_000
            + output_tokens * price.output_per_million / 1_000_000
        )
    if total_tokens > 0 and price.blended_per_million > 0:
        return total_tokens * price.blended_per_million / 1_000_000
    return 0.0


def cost_per_correct(total_cost: float, passed: int) -> float | None:
    """Cost per successful run; None when nothing passed (undefined)."""
    if passed <= 0:
        return None
    return total_cost / passed


def summarize_cost(runs: Sequence[Mapping[str, Any]], price: PriceTable) -> dict[str, Any]:
    """Aggregate cost across runs: total cost, per-run mean, cost-per-correct."""
    costs = [estimate_cost(run, price) for run in runs]
    total_cost = sum(costs)
    passed = sum(1 for run in runs if bool(run.get("passed", False)))
    return {
        "total_cost": round(total_cost, 6),
        "mean_cost_per_run": round(total_cost / len(runs), 6) if runs else None,
        "passed": passed,
        "cost_per_correct": (
            round(cost_per_correct(total_cost, passed), 6)
            if cost_per_correct(total_cost, passed) is not None
            else None
        ),
    }
