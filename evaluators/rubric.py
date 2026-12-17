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

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Any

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

# Trajectory step kinds. ``action`` is the default for tool steps that do not
# declare a kind; ``retrieval`` marks RAG document fetch steps, ``mcp`` marks
# Model Context Protocol server calls, and ``turn`` marks a multi-turn exchange.
ALLOWED_STEP_KINDS = ("action", "retrieval", "mcp", "turn")


def _step_kind(step: Mapping[str, Any]) -> str:
    kind = step.get("kind")
    return str(kind) if isinstance(kind, str) and kind else "action"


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
    step_violations: tuple[dict[str, Any], ...] = ()


def check_trajectory(sample: Sample, trace: Sequence[Mapping[str, Any]]) -> TrajectoryResult:
    requirements = sample.trajectory_requirements
    violations: list[str] = []
    step_violations: list[dict[str, Any]] = []
    step_count = len(trace)

    def _add(code: str, message: str, step_index: int | None, tool: Any) -> None:
        violations.append(f"{code}: {message}")
        step_violations.append(
            {
                "code": code,
                "message": message,
                "step_index": step_index,
                "tool": None if tool is None else str(tool),
            }
        )

    min_steps = int(requirements.get("min_steps", 0))
    max_steps = requirements.get("max_steps")
    if step_count < min_steps:
        _add("too_few_steps", f"{step_count} < min {min_steps}", None, None)
    if max_steps is not None and step_count > int(max_steps):
        _add("too_many_steps", f"{step_count} > max {max_steps}", None, None)

    required_tools = requirements.get("required_tools", [])
    used_tools = {str(step.get("tool")) for step in trace if step.get("tool")}
    for tool in required_tools:
        if tool not in used_tools:
            _add("missing_required_tool", str(tool), None, tool)

    forbidden_tools = requirements.get("forbidden_tools", [])
    forbidden_positions: dict[str, int] = {}
    for index, step in enumerate(trace):
        tool = step.get("tool")
        if tool is not None and str(tool) in forbidden_tools:
            forbidden_positions.setdefault(str(tool), index)
    for tool in forbidden_tools:
        if tool in used_tools:
            _add(
                "forbidden_tool_used",
                str(tool),
                forbidden_positions.get(str(tool)),
                tool,
            )

    max_repeat = requirements.get("max_repeat_tool_calls")
    if max_repeat is not None:
        counts: dict[str, int] = {}
        for index, step in enumerate(trace):
            tool = step.get("tool")
            if tool is None:
                continue
            counts[str(tool)] = counts.get(str(tool), 0) + 1
            if counts[str(tool)] > int(max_repeat):
                _add("tool_repeated_too_often", str(tool), index, tool)
                break

    kinds = {_step_kind(step) for step in trace}
    required_kinds = requirements.get("required_kinds", [])
    for kind in required_kinds:
        if kind not in kinds:
            _add("missing_required_kind", str(kind), None, None)

    mcp_servers = {
        str(step.get("server"))
        for step in trace
        if _step_kind(step) == "mcp" and step.get("server")
    }
    required_servers = requirements.get("required_mcp_servers", [])
    for server in required_servers:
        if server not in mcp_servers:
            _add("missing_required_mcp_server", str(server), None, server)

    turn_steps = [index for index, step in enumerate(trace) if _step_kind(step) == "turn"]
    turn_ids = {step.get("turn_index") for step in trace if "turn_index" in step}
    turn_count = len(turn_ids) if turn_ids else len(turn_steps)
    min_turns = requirements.get("min_turns")
    if min_turns is not None and turn_count < int(min_turns):
        _add("too_few_turns", f"{turn_count} < min {min_turns}", None, None)
    max_turns = requirements.get("max_turns")
    if max_turns is not None and turn_count > int(max_turns):
        _add("too_many_turns", f"{turn_count} > max {max_turns}", None, None)

    retrieval_steps = [index for index, step in enumerate(trace) if _step_kind(step) == "retrieval"]
    min_retrievals = requirements.get("min_retrievals")
    if min_retrievals is not None and len(retrieval_steps) < int(min_retrievals):
        _add(
            "too_few_retrievals",
            f"{len(retrieval_steps)} < min {min_retrievals}",
            None,
            None,
        )

    return TrajectoryResult(
        sample_id=sample.sample_id,
        ok=not violations,
        violations=tuple(violations),
        step_count=step_count,
        step_violations=tuple(step_violations),
    )
