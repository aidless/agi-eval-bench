"""Offline aggregate report: coverage, rubric, trajectory, failure and cost summaries.

The report is deterministic and network-free. Per-sample model outputs are passed
in as plain mappings (answers, traces, sandbox results, run records); graders
plug real outputs in before scoring. Cost aggregation reuses :mod:`evaluators.cost`.
"""

from __future__ import annotations

import json
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Iterable, Mapping, Optional, Sequence

from .cost import PriceTable, summarize_cost
from .loader import Sample
from .metadata import reproducibility_metadata
from .rubric import RubricResult, TrajectoryResult, check_trajectory, score_rubric
from .sandbox import classify_failure


@dataclass
class RunSummary:
    total: int = 0
    by_domain: dict[str, int] = field(default_factory=lambda: defaultdict(int))
    by_difficulty: dict[str, int] = field(default_factory=lambda: defaultdict(int))
    by_task_type: dict[str, int] = field(default_factory=lambda: defaultdict(int))
    rubric_average: Optional[float] = None
    trajectory_ok: int = 0
    trajectory_total: int = 0
    failure_by_category: dict[str, int] = field(default_factory=lambda: defaultdict(int))
    failure_category_share: dict[str, float] = field(default_factory=dict)
    cost: Optional[dict[str, Any]] = None
    usage: Optional[dict[str, Any]] = None
    details: list[dict[str, Any]] = field(default_factory=list)
    metadata: dict[str, Any] = field(default_factory=dict)
    attribution: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "metadata": self.metadata,
            "total": self.total,
            "by_domain": dict(self.by_domain),
            "by_difficulty": dict(self.by_difficulty),
            "by_task_type": dict(self.by_task_type),
            "rubric_average": self.rubric_average,
            "trajectory_ok": self.trajectory_ok,
            "trajectory_total": self.trajectory_total,
            "failure_by_category": dict(self.failure_by_category),
            "failure_category_share": dict(self.failure_category_share),
            "cost": self.cost,
            "usage": self.usage,
            "details": self.details,
            "attribution": self.attribution,
        }


def _usage_summary(runs: Sequence[Mapping[str, Any]]) -> dict[str, Any]:
    """Mean token counts and tool calls across run records (None when no runs)."""
    if not runs:
        return {}
    input_tokens = [float(r.get("input_tokens", 0) or 0) for r in runs]
    output_tokens = [float(r.get("output_tokens", 0) or 0) for r in runs]
    tool_calls = [float(r.get("tool_calls", 0) or 0) for r in runs]
    n = len(runs)
    return {
        "mean_input_tokens": round(sum(input_tokens) / n, 3),
        "mean_output_tokens": round(sum(output_tokens) / n, 3),
        "mean_tool_calls": round(sum(tool_calls) / n, 3),
    }


def evaluate_offline(
    samples: Iterable[Sample],
    answers: Mapping[str, Any],
    traces: Optional[Mapping[str, Sequence[Mapping[str, Any]]]] = None,
    failure_records: Optional[Mapping[str, Mapping[str, Any]]] = None,
    runs: Optional[Mapping[str, Mapping[str, Any]]] = None,
    price: Optional[PriceTable] = None,
    model_version: Optional[str] = None,
    vcs_commit: Optional[str] = None,
) -> RunSummary:
    summary = RunSummary()
    summary.metadata = reproducibility_metadata(
        model_version=model_version,
        vcs_commit=vcs_commit,
    )
    rubric_scores: list[float] = []
    traces = traces or {}
    failure_records = failure_records or {}
    runs = runs or {}

    for sample in samples:
        summary.total += 1
        summary.by_domain[sample.domain] += 1
        summary.by_difficulty[sample.difficulty] += 1
        summary.by_task_type[sample.task_type] += 1

        answer = answers.get(sample.sample_id)
        rubric_result: Optional[RubricResult] = None
        if sample.expected["answer_type"] in {"rubric", "trajectory"}:
            rubric_result = score_rubric(sample, answer)
            rubric_scores.append(rubric_result.score)

        trajectory_result: Optional[TrajectoryResult] = None
        if sample.task_type == "agent_task" or sample.trajectory_requirements:
            trajectory_result = check_trajectory(sample, traces.get(sample.sample_id, []))
            summary.trajectory_total += 1
            if trajectory_result.ok:
                summary.trajectory_ok += 1

        failure_category = "none"
        record = failure_records.get(sample.sample_id)
        if record is not None:
            failure_category = classify_failure(
                str(record.get("state", "unexecuted")),
                str(record.get("stderr", "")),
                dict(record.get("metadata") or {}),
            )
        if failure_category != "none":
            summary.failure_by_category[failure_category] += 1

        run_record = runs.get(sample.sample_id)
        detail: dict[str, Any] = {
            "sample_id": sample.sample_id,
            "domain": sample.domain,
            "difficulty": sample.difficulty,
            "task_type": sample.task_type,
            "rubric_score": rubric_result.score if rubric_result else None,
            "trajectory_ok": trajectory_result.ok if trajectory_result else None,
            "trajectory_violations": list(trajectory_result.violations) if trajectory_result else [],
            "failure_category": failure_category,
        }
        if run_record is not None:
            detail["run"] = {
                "passed": bool(run_record.get("passed", False)),
                "input_tokens": run_record.get("input_tokens"),
                "output_tokens": run_record.get("output_tokens"),
                "tool_calls": run_record.get("tool_calls"),
            }
        summary.details.append(detail)

    if rubric_scores:
        summary.rubric_average = sum(rubric_scores) / len(rubric_scores)

    if summary.total:
        for category, count in summary.failure_by_category.items():
            summary.failure_category_share[category] = round(count / summary.total, 4)

    if runs:
        run_list = [runs[sid] for sid in runs]
        summary.usage = _usage_summary(run_list)
        if price is not None:
            summary.cost = summarize_cost(run_list, price)

    failure_by_domain: dict[str, int] = defaultdict(int)
    failure_by_task_type: dict[str, int] = defaultdict(int)
    failure_by_difficulty: dict[str, int] = defaultdict(int)
    trajectory_violations: Counter[str] = Counter()
    for detail in summary.details:
        if detail["failure_category"] != "none":
            failure_by_domain[detail["domain"]] += 1
            failure_by_task_type[detail["task_type"]] += 1
            failure_by_difficulty[detail["difficulty"]] += 1
        for violation in detail["trajectory_violations"]:
            trajectory_violations[violation] += 1
    summary.attribution = {
        "failure_by_domain": dict(sorted(failure_by_domain.items())),
        "failure_by_task_type": dict(sorted(failure_by_task_type.items())),
        "failure_by_difficulty": dict(sorted(failure_by_difficulty.items())),
        "trajectory_violations": dict(sorted(trajectory_violations.items())),
    }

    return summary


def write_json_report(summary: RunSummary, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(summary.to_dict(), ensure_ascii=False, indent=2, sort_keys=True),
        encoding="utf-8",
    )
