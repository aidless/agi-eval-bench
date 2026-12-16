"""Offline aggregate report: per-domain coverage, rubric and trajectory summaries."""

from __future__ import annotations

import json
from collections import defaultdict
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Iterable, Optional

from .loader import Sample
from .rubric import RubricResult, TrajectoryResult, score_rubric, check_trajectory


@dataclass
class RunSummary:
    total: int = 0
    by_domain: dict[str, int] = field(default_factory=lambda: defaultdict(int))
    by_difficulty: dict[str, int] = field(default_factory=lambda: defaultdict(int))
    by_task_type: dict[str, int] = field(default_factory=lambda: defaultdict(int))
    rubric_average: Optional[float] = None
    trajectory_ok: int = 0
    trajectory_total: int = 0
    details: list[dict[str, Any]] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "total": self.total,
            "by_domain": dict(self.by_domain),
            "by_difficulty": dict(self.by_difficulty),
            "by_task_type": dict(self.by_task_type),
            "rubric_average": self.rubric_average,
            "trajectory_ok": self.trajectory_ok,
            "trajectory_total": self.trajectory_total,
            "details": self.details,
        }


def evaluate_offline(
    samples: Iterable[Sample],
    answers: Mapping[str, Any],
    traces: Optional[Mapping[str, Sequence[Mapping[str, Any]]]] = None,
) -> RunSummary:
    summary = RunSummary()
    rubric_scores: list[float] = []
    traces = traces or {}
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

        summary.details.append(
            {
                "sample_id": sample.sample_id,
                "domain": sample.domain,
                "difficulty": sample.difficulty,
                "task_type": sample.task_type,
                "rubric_score": rubric_result.score if rubric_result else None,
                "trajectory_ok": trajectory_result.ok if trajectory_result else None,
            }
        )

    if rubric_scores:
        summary.rubric_average = sum(rubric_scores) / len(rubric_scores)
    return summary


def write_json_report(summary: RunSummary, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(summary.to_dict(), ensure_ascii=False, indent=2, sort_keys=True),
        encoding="utf-8",
    )
