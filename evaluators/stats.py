"""Offline deterministic summary statistics for evaluation run records.

These helpers operate on plain Python records only: no model call, no network
access, no stochastic sampling. They provide pass rates, Wilson score
confidence intervals for a binomial pass rate, per-model comparison summaries
and an explicit sample-size note so a report can state how narrow (or wide)
its estimate is. Confidence intervals are descriptive offline estimates; they
are not a statistical claim about any online leaderboard.
"""

from __future__ import annotations

import math
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Any

# Common two-sided normal quantiles: 1.96 ~ 95%, 1.645 ~ 90%.
Z_95 = 1.96
SMALL_SAMPLE_THRESHOLD = 30


@dataclass(frozen=True)
class ModelStat:
    model: str
    runs: int
    passed: int
    pass_rate: float | None
    score_mean: float | None
    ci_lower: float | None
    ci_upper: float | None

    def to_dict(self) -> dict[str, Any]:
        return {
            "model": self.model,
            "runs": self.runs,
            "passed": self.passed,
            "pass_rate": self.pass_rate,
            "score_mean": self.score_mean,
            "ci_lower": self.ci_lower,
            "ci_upper": self.ci_upper,
        }


def pass_rate(passed: int, total: int) -> float | None:
    """Pass rate in [0, 1]; None when there are no runs."""
    if total <= 0:
        return None
    if passed < 0:
        raise ValueError("passed count cannot be negative")
    if passed > total:
        raise ValueError("passed count cannot exceed total")
    return passed / total


def wilson_interval(
    passed: int,
    total: int,
    z: float = Z_95,
) -> tuple[float, float] | None:
    """Wilson score interval for a binomial proportion.

    Returns ``(lower, upper)`` in [0, 1], or None when ``total`` is zero. The
    interval stays non-degenerate for all-pass and all-fail results, unlike a
    normal-approximation interval.
    """
    if total <= 0:
        return None
    rate = pass_rate(passed, total)
    assert rate is not None
    z_sq = z * z
    denom = 1 + z_sq / total
    center = (rate + z_sq / (2 * total)) / denom
    margin = z * math.sqrt(rate * (1 - rate) / total + z_sq / (4 * total * total)) / denom
    lower = max(0.0, center - margin)
    upper = min(1.0, center + margin)
    return round(lower, 6), round(upper, 6)


def mean(values: Sequence[float]) -> float | None:
    """Arithmetic mean; None for an empty sequence."""
    if not values:
        return None
    return sum(values) / len(values)


def sample_size_note(total: int) -> dict[str, Any]:
    """Report the run count and whether the sample is too small for a narrow estimate.

    ``small_sample`` flags counts below :data:`SMALL_SAMPLE_THRESHOLD`; the note
    text is deterministic and must be attached to any report that quotes a
    pass rate without further repeated runs.
    """
    if total < 0:
        raise ValueError("run count cannot be negative")
    small = total < SMALL_SAMPLE_THRESHOLD
    return {
        "runs": total,
        "small_sample": small,
        "threshold": SMALL_SAMPLE_THRESHOLD,
        "note": (
            "Sample size below 30 runs; the pass-rate estimate has a wide "
            "confidence interval and should be read as a local offline signal only."
            if small
            else "Sample size at or above 30 runs; report the Wilson interval "
            "alongside the point estimate when comparing models."
        ),
    }


def summarize_model(
    model: str,
    records: Sequence[Mapping[str, Any]],
) -> ModelStat:
    """Aggregate one model's run records into pass rate, score mean and CI."""
    total = len(records)
    passed = sum(1 for record in records if bool(record.get("passed", False)))
    rate = pass_rate(passed, total)
    scores = [float(record["score"]) for record in records if "score" in record]
    interval = wilson_interval(passed, total)
    return ModelStat(
        model=model,
        runs=total,
        passed=passed,
        pass_rate=rate,
        score_mean=mean(scores),
        ci_lower=interval[0] if interval else None,
        ci_upper=interval[1] if interval else None,
    )


def compare_models(
    model_runs: Mapping[str, Sequence[Mapping[str, Any]]],
) -> list[dict[str, Any]]:
    """Compare offline run records across models, sorted by pass rate desc.

    Input maps a model name to its run records. Each record may carry a boolean
    ``passed`` and a numeric ``score``; missing fields are treated as absent
    rather than imputed from the clock or an external source.
    """
    stats = [summarize_model(model, records) for model, records in model_runs.items()]
    stats.sort(
        key=lambda stat: (
            -(stat.pass_rate if stat.pass_rate is not None else -1.0),
            stat.model,
        )
    )
    return [stat.to_dict() for stat in stats]
