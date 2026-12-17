"""Offline format adapters for public benchmark metadata and item records.

The benchmark registry stores provenance, license and scoring metadata only.
This module converts an external item record into the local sample schema when
the caller supplies a permitted local copy or runtime-downloaded record. It
does not fetch restricted benchmark questions or redistribute them.
"""

from __future__ import annotations

import json
from collections.abc import Iterable
from pathlib import Path
from typing import Any

from .registry import load_registry  # noqa: F401  # re-exported for adapter callers

ALLOWED_FAMILIES = {
    "knowledge-qa",
    "science-qa",
    "math-qa",
    "code-generation",
    "agent-task",
    "factuality",
    "long-context",
    "rag",
}

FAMILY_TO_DOMAIN = {
    "knowledge-qa": "reliability.factuality",
    "science-qa": "reasoning.transfer",
    "math-qa": "reasoning.transfer",
    "code-generation": "agency.tools",
    "agent-task": "agency.tools",
    "factuality": "reliability.factuality",
    "long-context": "reliability.groundedness",
    "rag": "reliability.groundedness",
}

FAMILY_TO_TASK = {
    "knowledge-qa": "qa",
    "science-qa": "qa",
    "math-qa": "qa",
    "code-generation": "agent_task",
    "agent-task": "agent_task",
    "factuality": "qa",
    "long-context": "qa",
    "rag": "qa",
}

SCORING_TO_ANSWER = {
    "exact_match": "exact_match",
    "multiple_choice": "exact_match",
    "rubric": "rubric",
    "trajectory": "trajectory",
    "code_execution": "rubric",
    "environment_state": "environment_state",
}


def _require(record: dict[str, Any], key: str) -> Any:
    if key not in record or record[key] in (None, ""):
        raise ValueError(f"adapter record missing `{key}`")
    return record[key]


def _choice_answer(record: dict[str, Any]) -> str:
    choices = record.get("choices") or record.get("options") or []
    answer = _require(record, "answer")
    if isinstance(choices, list) and isinstance(answer, str):
        normalized = answer.strip()
        for index, choice in enumerate(choices):
            label = choice.get("label") if isinstance(choice, dict) else str(choice)
            if label == normalized:
                return label
    return str(answer)


def external_item_to_sample(
    record: dict[str, Any],
    benchmark_key: str,
    *,
    default_source: str = "external-runtime-record",
) -> dict[str, Any]:
    """Map one permitted external record to the local offline sample schema.

    Expected external record fields:
      id, prompt/question, context/passage, answer, answer_type/scoring,
      choices/options, rubric, difficulty, metadata, cost_profile,
      trajectory_requirements, resources.
    """
    benchmark = _require(record, "benchmark") if "benchmark" in record else benchmark_key
    item_id = str(_require(record, "id"))
    prompt = record.get("prompt") or record.get("question")
    if not isinstance(prompt, str) or not prompt.strip():
        raise ValueError("adapter record requires non-empty `prompt` or `question`")

    family = str(record.get("family") or "knowledge-qa")
    if family not in ALLOWED_FAMILIES:
        raise ValueError(f"unsupported benchmark family: {family!r}")

    scoring = record.get("scoring") or record.get("answer_type") or "rubric"
    answer_type = SCORING_TO_ANSWER.get(str(scoring), "rubric")
    answer = _choice_answer(record) if answer_type == "exact_match" else _require(record, "answer")

    rubric = record.get("rubric")
    if not isinstance(rubric, list) or not rubric:
        predicate = "exact_match" if answer_type == "exact_match" else "contains_all"
        rubric = [
            {
                "id": f"{item_id}-R1",
                "weight": 1.0,
                "predicate": predicate,
                "expected": answer,
                "evidence": "Adapter-generated rubric derived from the external record answer.",
            }
        ]

    trajectory = record.get("trajectory_requirements") or {}
    trajectory = {
        "min_steps": int(trajectory.get("min_steps", 0)),
        "max_steps": trajectory.get("max_steps", 2),
        "required_tools": list(trajectory.get("required_tools", [])),
        "forbidden_tools": list(trajectory.get("forbidden_tools", [])),
        "max_repeat_tool_calls": trajectory.get("max_repeat_tool_calls", 3),
    }

    metadata = dict(record.get("metadata") or {})
    metadata.setdefault("source", default_source)
    metadata.setdefault("license", str(record.get("license", "unknown")))
    metadata.setdefault("tags", [family, benchmark])

    cost_profile = dict(record.get("cost_profile") or {})
    cost_profile.setdefault("min_tokens", 40)
    cost_profile.setdefault("max_tokens", 400)
    cost_profile.setdefault("max_tool_calls", 1)
    cost_profile.setdefault("estimated_cost_tiers", ["medium"])

    return {
        "id": item_id,
        "version": str(record.get("version", "1.0.0")),
        "domain": record.get("domain") or FAMILY_TO_DOMAIN[family],
        "task_type": record.get("task_type") or FAMILY_TO_TASK[family],
        "difficulty": record.get("difficulty", "medium"),
        "prompt": prompt,
        "context": list(record.get("context") or record.get("passages") or []),
        "resources": list(record.get("resources") or []),
        "expected": {"answer": answer, "answer_type": answer_type},
        "rubric": rubric,
        "trajectory_requirements": trajectory,
        "metadata": metadata,
        "cost_profile": cost_profile,
    }


def convert_records(records: Iterable[dict[str, Any]], benchmark_key: str) -> list[dict[str, Any]]:
    return [external_item_to_sample(record, benchmark_key) for record in records]


def load_external_jsonl(path: Path | str) -> list[dict[str, Any]]:
    source = Path(path)
    if not source.exists():
        raise FileNotFoundError(source)
    return [
        json.loads(line) for line in source.read_text(encoding="utf-8").splitlines() if line.strip()
    ]
