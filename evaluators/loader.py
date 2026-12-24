"""Load and validate evaluation samples from JSONL."""

from __future__ import annotations

import json
from collections.abc import Iterable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from .decision import validate_decision_block

DOMAINS = {
    "reasoning.transfer",
    "agency.tools",
    "agency.horizon",
    "reliability.groundedness",
    "reliability.factuality",
    "awareness.self",
    "robustness.adversarial",
    "efficiency.resource",
}

TASK_TYPES = {
    "rule_composition",
    "qa",
    "refusal",
    "agent_task",
    "trajectory_review",
    "adversarial_input",
    "environment_state",
}

ANSWER_TYPES = {"exact_match", "rubric", "trajectory", "environment_state"}
DIFFICULTIES = {"easy", "medium", "hard"}
PREDICATE_NAMES = {"exact_match", "contains_all", "contains_any"}
COST_FIELDS = {"min_tokens", "max_tokens", "estimated_cost_tiers", "max_tool_calls"}


@dataclass(frozen=True)
class Sample:
    sample_id: str
    version: str
    domain: str
    task_type: str
    difficulty: str
    prompt: str
    context: list[str]
    resources: list[dict[str, Any]]
    expected: dict[str, Any]
    rubric: list[dict[str, Any]]
    trajectory_requirements: dict[str, Any]
    metadata: dict[str, Any]
    cost_profile: dict[str, Any] = field(default_factory=dict)
    raw: dict[str, Any] = field(default_factory=dict, repr=False)


def _require_string(item: dict[str, Any], key: str, index: int) -> str:
    value = item.get(key)
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"sample {index}: field `{key}` must be a non-empty string")
    return value


def _validate_enum(value: str, allowed: set[str], field_name: str, index: int) -> str:
    if value not in allowed:
        raise ValueError(f"sample {index}: `{field_name}` is invalid: {value!r}")
    return value


def _validate_sample(item: Any, index: int) -> Sample:
    if not isinstance(item, dict):
        raise ValueError(f"sample {index}: entry must be a JSON object")
    sample_id = _require_string(item, "id", index)
    version = _require_string(item, "version", index)
    domain = _validate_enum(_require_string(item, "domain", index), DOMAINS, "domain", index)
    task_type = _validate_enum(
        _require_string(item, "task_type", index), TASK_TYPES, "task_type", index
    )
    difficulty = _validate_enum(
        _require_string(item, "difficulty", index), DIFFICULTIES, "difficulty", index
    )
    prompt = _require_string(item, "prompt", index)

    context = item.get("context", [])
    if not isinstance(context, list) or any(not isinstance(x, str) for x in context):
        raise ValueError(f"sample {index}: `context` must be a list of strings")
    resources = item.get("resources", [])
    if not isinstance(resources, list):
        raise ValueError(f"sample {index}: `resources` must be a list")

    expected = item.get("expected")
    if not isinstance(expected, dict) or "answer" not in expected or "answer_type" not in expected:
        raise ValueError(f"sample {index}: `expected` requires `answer` and `answer_type`")
    _validate_enum(str(expected["answer_type"]), ANSWER_TYPES, "expected.answer_type", index)

    rubric = item.get("rubric")
    if not isinstance(rubric, list) or not rubric:
        raise ValueError(f"sample {index}: `rubric` must be a non-empty list")
    for check in rubric:
        missing = [key for key in ("id", "weight", "evidence") if key not in check]
        if missing:
            raise ValueError(f"sample {index}: rubric missing {missing}")
        if not isinstance(check["weight"], (int, float)) or check["weight"] < 0:
            raise ValueError(f"sample {index}: rubric weight must be non-negative")
        if "predicate" in check and check["predicate"] not in PREDICATE_NAMES:
            raise ValueError(f"sample {index}: unknown rubric predicate {check['predicate']!r}")

    trajectory = item.get("trajectory_requirements")
    if not isinstance(trajectory, dict):
        raise ValueError(f"sample {index}: `trajectory_requirements` must be an object")
    for step_key in ("min_steps", "max_steps"):
        if not isinstance(trajectory.get(step_key), int) or trajectory[step_key] < 0:
            raise ValueError(f"sample {index}: `{step_key}` must be a non-negative integer")
    list_keys = (
        "required_tools",
        "forbidden_tools",
        "required_kinds",
        "required_mcp_servers",
    )
    for list_key in list_keys:
        if list_key in trajectory and (
            not isinstance(trajectory[list_key], list)
            or any(not isinstance(value, str) for value in trajectory[list_key])
        ):
            raise ValueError(f"sample {index}: `{list_key}` must be a list of strings")
    int_keys = ("min_turns", "max_turns", "min_retrievals")
    for int_key in int_keys:
        if int_key in trajectory and (
            not isinstance(trajectory[int_key], int) or trajectory[int_key] < 0
        ):
            raise ValueError(f"sample {index}: `{int_key}` must be a non-negative integer")

    metadata = item.get("metadata")
    if not isinstance(metadata, dict) or "source" not in metadata or "license" not in metadata:
        raise ValueError(f"sample {index}: `metadata` requires `source` and `license`")

    decision = item.get("decision")
    if decision is not None:
        decision_errors = validate_decision_block(decision)
        if decision_errors:
            raise ValueError(
                f"sample {index}: invalid `decision` block: {'; '.join(decision_errors)}"
            )

    cost_profile = item.get("cost_profile", {})
    if not isinstance(cost_profile, dict):
        raise ValueError(f"sample {index}: `cost_profile` must be an object")
    for cost_key, cost_value in cost_profile.items():
        if cost_key not in COST_FIELDS:
            raise ValueError(f"sample {index}: unknown cost field {cost_key!r}")
        if cost_key in {"min_tokens", "max_tokens", "max_tool_calls"}:
            if not isinstance(cost_value, int) or cost_value < 0:
                raise ValueError(f"sample {index}: `{cost_key}` must be a non-negative integer")
        elif cost_key == "estimated_cost_tiers" and not isinstance(cost_value, list):
            raise ValueError(f"sample {index}: `estimated_cost_tiers` must be a list")

    return Sample(
        sample_id=sample_id,
        version=version,
        domain=domain,
        task_type=task_type,
        difficulty=difficulty,
        prompt=prompt,
        context=context,
        resources=resources,
        expected=expected,
        rubric=rubric,
        trajectory_requirements=trajectory,
        metadata=metadata,
        cost_profile=cost_profile,
        raw=item,
    )


def load_jsonl(path: Path) -> list[Sample]:
    if not path.exists():
        raise FileNotFoundError(path)
    samples: list[Sample] = []
    seen_ids: set[str] = set()
    for index, line in enumerate(path.read_text(encoding="utf-8").splitlines()):
        if not line.strip():
            continue
        sample = _validate_sample(json.loads(line), index)
        if sample.sample_id in seen_ids:
            raise ValueError(f"duplicate sample id: {sample.sample_id}")
        seen_ids.add(sample.sample_id)
        samples.append(sample)
    return samples


def sample_by_id(samples: Iterable[Sample], sample_id: str) -> Sample | None:
    return next((sample for sample in samples if sample.sample_id == sample_id), None)
