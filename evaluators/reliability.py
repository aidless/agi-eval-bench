"""Deterministic reliability and cost diagnostics for repeated evaluation runs.

These helpers operate on plain Python records. They intentionally do not call a
model, access the network, or require a scoring backend. A run record maps a
sample to one execution outcome; repeated outcomes are summarized as pass@1,
pass@k, stable@k, retry recovery, trajectory loops and resource totals.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Iterable, Mapping, Optional, Sequence

RunRecord = Mapping[str, Any]


@dataclass(frozen=True)
class ReliabilitySummary:
    sample_id: str
    runs: int
    passed: int
    pass_at_1: Optional[float]
    pass_at_k: Optional[float]
    stable_at_k: Optional[float]
    recovered_after_failure: int
    total_tool_calls: int
    repeated_tool_calls: int
    total_tokens: int
    elapsed_ms: Optional[float]
    violations: tuple[str, ...]
    details: tuple[dict[str, Any], ...]

    def to_dict(self) -> dict[str, Any]:
        return {
            "sample_id": self.sample_id,
            "runs": self.runs,
            "passed": self.passed,
            "pass_at_1": self.pass_at_1,
            "pass_at_k": self.pass_at_k,
            "stable_at_k": self.stable_at_k,
            "recovered_after_failure": self.recovered_after_failure,
            "total_tool_calls": self.total_tool_calls,
            "repeated_tool_calls": self.repeated_tool_calls,
            "total_tokens": self.total_tokens,
            "elapsed_ms": self.elapsed_ms,
            "violations": list(self.violations),
            "details": list(self.details),
        }


def _numeric(record: RunRecord, key: str, default: float = 0.0) -> float:
    value = record.get(key, default)
    try:
        return float(value)
    except (TypeError, ValueError):
        return default


def _tool_calls(record: RunRecord) -> list[Any]:
    trace = record.get("trajectory", [])
    if not isinstance(trace, list):
        return []
    return [step for step in trace if isinstance(step, Mapping) and step.get("tool")]


def summarize_runs(sample_id: str, runs: Sequence[RunRecord]) -> ReliabilitySummary:
    if not runs:
        raise ValueError(f"no runs recorded for {sample_id}")

    passed_flags: list[bool] = []
    recovered = 0
    tool_calls = 0
    repeated = 0
    total_tokens = 0
    elapsed_values: list[float] = []
    violations: list[str] = []
    details: list[dict[str, Any]] = []

    for index, record in enumerate(runs):
        ok = bool(record.get("passed", False))
        passed_flags.append(ok)
        trace_tools = _tool_calls(record)
        tool_calls += len(trace_tools)
        counts: dict[str, int] = {}
        for step in trace_tools:
            tool = str(step.get("tool"))
            counts[tool] = counts.get(tool, 0) + 1
        sample_repeated = sum(count - 1 for count in counts.values() if count > 1)
        repeated += sample_repeated
        if sample_repeated and record.get("flag_repeated_tools", True):
            violations.append(f"repeated_tool_calls:run_{index + 1}:{sample_repeated}")

        token_count = int(_numeric(record, "total_tokens"))
        total_tokens += token_count
        elapsed = record.get("elapsed_ms")
        if elapsed is not None:
            elapsed_values.append(_numeric(record, "elapsed_ms"))

        prior_failed = any(not prior for prior in passed_flags[:index])
        if prior_failed and ok:
            recovered += 1

        details.append(
            {
                "run": index + 1,
                "passed": ok,
                "tool_calls": len(trace_tools),
                "repeated_tool_calls": sample_repeated,
                "total_tokens": token_count,
                "elapsed_ms": elapsed,
            }
        )

    runs_count = len(passed_flags)
    passed = sum(passed_flags)
    pass_at_1 = float(passed_flags[0]) if passed_flags else None
    pass_at_k = 1.0 if passed > 0 else 0.0
    stable_at_k = passed / runs_count if runs_count else None
    elapsed_ms = sum(elapsed_values) if elapsed_values else None

    return ReliabilitySummary(
        sample_id=sample_id,
        runs=runs_count,
        passed=passed,
        pass_at_1=pass_at_1,
        pass_at_k=pass_at_k,
        stable_at_k=stable_at_k,
        recovered_after_failure=recovered,
        total_tool_calls=tool_calls,
        repeated_tool_calls=repeated,
        total_tokens=total_tokens,
        elapsed_ms=elapsed_ms,
        violations=tuple(dict.fromkeys(violations)),
        details=tuple(details),
    )


def summarize_dataset(runs_by_sample: Mapping[str, Sequence[RunRecord]]) -> list[ReliabilitySummary]:
    return [summarize_runs(sample_id, list(runs)) for sample_id, runs in runs_by_sample.items()]


def aggregate(summaries: Iterable[ReliabilitySummary]) -> dict[str, Any]:
    rows = list(summaries)
    if not rows:
        return {"samples": 0}
    totals = [row.passed for row in rows]
    return {
        "samples": len(rows),
        "runs": sum(row.runs for row in rows),
        "pass_at_1_average": sum(row.pass_at_1 or 0.0 for row in rows) / len(rows),
        "pass_at_k_average": sum(row.pass_at_k or 0.0 for row in rows) / len(rows),
        "stable_at_k_average": sum(row.stable_at_k or 0.0 for row in rows) / len(rows),
        "recovered_after_failure": sum(row.recovered_after_failure for row in rows),
        "total_tool_calls": sum(row.total_tool_calls for row in rows),
        "repeated_tool_calls": sum(row.repeated_tool_calls for row in rows),
        "total_tokens": sum(row.total_tokens for row in rows),
        "elapsed_ms": sum(row.elapsed_ms or 0.0 for row in rows),
        "by_sample": [row.to_dict() for row in rows],
    }
