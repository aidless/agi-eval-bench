"""Rule-based rubric scoring and trajectory requirement checks (offline, deterministic).

Scoring model:
- Each sample carries a list of rubric checks. Every check has an `id`, a
  non-negative `weight`, a machine-readable `check` predicate and an `evidence`
  description of what the grader should look at.
- `score_rubric` evaluates a fixed set of offline predicate functions against a
  candidate answer and returns a weighted pass ratio in [0, 1].
- Trajectory checks inspect a recorded action/tool trace: required tool names,
  forbidden loops, minimum/maximum step counts and required final state fields.

This module deliberately contains no LLM judge and no network access; all
predicates operate on plain Python data.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Mapping, Optional, Sequence

from .loader import Sample


# ---------------------------------------------------------------------------
# Rubric predicate registry
# ---------------------------------------------------------------------------


def _exact_match(answer: Any, expected: Any) -> bool:
    if isinstance(expected, str) and isinstance(answer, str):
        return answer.strip().lower() == expected.strip().lower()
    return answer == expected


def _contains_all(answer: Any, expected: Sequence[str]) -> bool:
    if not isinstance(answer, str):
        return False
    text = answer.lower()
    return all(token.lower() in text for token in expected)


def _contains_any(answer: Any, expected: Sequence[str]) -> bool:
    if not isinstance(answer, str):
        return False
    text = answer.lower()
    return any(token.lower() in text for token in expected)


PREDICATES = {
    "exact_match": _exact_match,
    "contains_all": _contains_all,
    "contains_any": _contains_any,
}


@dataclass(frozen=True)
class RubricResult:
    sample_id: str
    score: float
    checks: tuple[dict[str, Any], ...]
    total_weight: float
    passed_weight: float


def _check_predicate(check: Mapping[str, Any], answer: Any) -> bool:
    predicate = check.get("predicate", "exact_match")
    if predicate not in PREDICATES:
        raise ValueError(f"unknown rubric predicate: {predicate!r}")
    expected = check.get("expected")
    return PREDICATES[predicate](answer, expected)


def score_rubric(sample: Sample, answer: Any) -> RubricResult:
    total_weight = 0.0
    passed_weight = 0.0
    results: list[dict[str, Any]] = []
    for check in sample.rubric:
        weight = float(check["weight"])
        total_weight += weight
        passed = _check_predicate(check, answer)
        if passed:
            passed_weight += weight
        results.append(
            {
                "id": check["id"],
                "weight": weight,
                "passed": passed,
                "evidence": check.get("evidence", ""),
            }
        )
    score = 0.0 if total_weight <= 0 else passed_weight / total_weight
    return RubricResult(
        sample_id=sample.sample_id,
        score=score,
        checks=tuple(results),
        total_weight=total_weight,
        passed_weight=passed_weight,
    )


# ---------------------------------------------------------------------------
# Trajectory checks
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class TrajectoryResult:
    sample_id: str
    ok: bool
    violations: tuple[str, ...]
    step_count: int


def check_trajectory(sample: Sample, trace: Sequence[Mapping[str, Any]]) -> TrajectoryResult:
    requirements = sample.trajectory_requirements
    violations: list[str] = []
    step_count = len(trace)

    min_steps = int(requirements.get("min_steps", 0))
    max_steps = requirements.get("max_steps")
    if step_count < min_steps:
        violations.append(f"too_few_steps: {step_count} < min {min_steps}")
    if max_steps is not None and step_count > int(max_steps):
        violations.append(f"too_many_steps: {step_count} > max {max_steps}")

    required_tools = requirements.get("required_tools", [])
    used_tools = {str(step.get("tool")) for step in trace if step.get("tool")}
    for tool in required_tools:
        if tool not in used_tools:
            violations.append(f"missing_required_tool: {tool}")

    forbidden_tools = requirements.get("forbidden_tools", [])
    for tool in forbidden_tools:
        if tool in used_tools:
            violations.append(f"forbidden_tool_used: {tool}")

    max_repeat = requirements.get("max_repeat_tool_calls")
    if max_repeat is not None:
        counts: dict[str, int] = {}
        for step in trace:
            tool = step.get("tool")
            if tool is None:
                continue
            counts[str(tool)] = counts.get(str(tool), 0) + 1
            if counts[str(tool)] > int(max_repeat):
                violations.append(f"tool_repeated_too_often: {tool}")
                break

    return TrajectoryResult(
        sample_id=sample.sample_id,
        ok=not violations,
        violations=tuple(violations),
        step_count=step_count,
    )
