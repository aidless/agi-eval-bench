"""Offline aggregate report: coverage, rubric, trajectory, failure and cost summaries.

The report is deterministic and network-free. Per-sample model outputs are passed
in as plain mappings (answers, traces, sandbox results, run records); graders
plug real outputs in before scoring. Cost aggregation reuses :mod:`evaluators.cost`.
"""

from __future__ import annotations

import json
from collections import Counter, defaultdict
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from .cost import PriceTable, summarize_cost
from .decision import aggregate_decision_accuracy, score_decision
from .grading import diff_state_snapshots, grade_sample_answer
from .loader import Sample
from .metadata import dataset_fingerprint, reproducibility_metadata
from .reliability import aggregate, summarize_dataset
from .rubric import RubricResult, TrajectoryResult, check_trajectory, score_rubric
from .sandbox import classify_failure


@dataclass
class RunSummary:
    total: int = 0
    by_domain: dict[str, int] = field(default_factory=lambda: defaultdict(int))
    by_difficulty: dict[str, int] = field(default_factory=lambda: defaultdict(int))
    by_task_type: dict[str, int] = field(default_factory=lambda: defaultdict(int))
    by_held_out: dict[str, int] = field(default_factory=lambda: defaultdict(int))
    rubric_average: float | None = None
    trajectory_ok: int = 0
    trajectory_total: int = 0
    failure_by_category: dict[str, int] = field(default_factory=lambda: defaultdict(int))
    failure_category_share: dict[str, float] = field(default_factory=dict)
    cost: dict[str, Any] | None = None
    usage: dict[str, Any] | None = None
    details: list[dict[str, Any]] = field(default_factory=list)
    metadata: dict[str, Any] = field(default_factory=dict)
    attribution: dict[str, Any] = field(default_factory=dict)
    traceability: dict[str, Any] = field(default_factory=dict)
    reliability: dict[str, Any] | None = None
    decision_summary: dict[str, Any] | None = None
    parse_diagnostics: dict[str, Any] | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "metadata": self.metadata,
            "total": self.total,
            "by_domain": dict(self.by_domain),
            "by_difficulty": dict(self.by_difficulty),
            "by_task_type": dict(self.by_task_type),
            "by_held_out": dict(self.by_held_out),
            "rubric_average": self.rubric_average,
            "trajectory_ok": self.trajectory_ok,
            "trajectory_total": self.trajectory_total,
            "failure_by_category": dict(self.failure_by_category),
            "failure_category_share": dict(self.failure_category_share),
            "cost": self.cost,
            "usage": self.usage,
            "details": self.details,
            "attribution": self.attribution,
            "traceability": self.traceability,
            "reliability": self.reliability,
            "decision_summary": self.decision_summary,
            "parse_diagnostics": self.parse_diagnostics,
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
    traces: Mapping[str, Sequence[Mapping[str, Any]]] | None = None,
    failure_records: Mapping[str, Mapping[str, Any]] | None = None,
    runs: Mapping[str, Mapping[str, Any]] | None = None,
    price: PriceTable | None = None,
    repeated_runs: Mapping[str, Sequence[Mapping[str, Any]]] | None = None,
    state_snapshots: Mapping[str, Mapping[str, Any]] | None = None,
    k: int = 1,
    model_version: str | None = None,
    vcs_commit: str | None = None,
    parse_diagnostics: dict[str, Any] | None = None,
) -> RunSummary:
    sample_list = list(samples)
    summary = RunSummary()
    summary.metadata = reproducibility_metadata(
        model_version=model_version,
        vcs_commit=vcs_commit,
    )
    summary.metadata["dataset_fingerprint"] = dataset_fingerprint(sample_list)
    summary.parse_diagnostics = parse_diagnostics
    for group in ("held_out", "train", "unspecified"):
        summary.by_held_out[group] += 0
    rubric_scores: list[float] = []
    answer_scores: list[float] = []
    decision_records: list[dict[str, Any]] = []
    traces = traces or {}
    failure_records = failure_records or {}
    runs = runs or {}
    repeated_runs = repeated_runs or {}
    state_snapshots = state_snapshots or {}

    for sample in sample_list:
        summary.total += 1
        summary.by_domain[sample.domain] += 1
        summary.by_difficulty[sample.difficulty] += 1
        summary.by_task_type[sample.task_type] += 1

        held_out_flag = sample.metadata.get("held_out")
        if held_out_flag is True:
            held_out_group = "held_out"
        elif held_out_flag is False:
            held_out_group = "train"
        else:
            held_out_group = "unspecified"
        summary.by_held_out[held_out_group] += 1

        answer = answers.get(sample.sample_id)
        rubric_result: RubricResult | None = None
        grade_result = None
        answer_type = str(sample.expected["answer_type"])
        expected_answer = sample.expected.get("answer")
        if answer_type in {"rubric", "trajectory"}:
            rubric_result = score_rubric(sample, answer)
            rubric_scores.append(rubric_result.score)
        elif answer_type == "exact_match" or (
            answer_type == "environment_state" and isinstance(expected_answer, Mapping)
        ):
            grade_result = grade_sample_answer(sample, answer)
            answer_scores.append(grade_result.score)
        elif answer_type == "environment_state":
            # Legacy env_state samples record a string expected answer graded by
            # keyword rubric checks; keep that rubric path for backward compatibility.
            rubric_result = score_rubric(sample, answer)
            rubric_scores.append(rubric_result.score)

        decision_score: dict[str, Any] | None = None
        decision_block = sample.raw.get("decision") if isinstance(sample.raw, Mapping) else None
        if isinstance(decision_block, Mapping):
            decision_score = score_decision(decision_block, answer)
            decision_records.append(decision_score)

        trajectory_result: TrajectoryResult | None = None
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
            "answer_type": answer_type,
            "held_out_group": held_out_group,
            "rubric_score": rubric_result.score if rubric_result else None,
            "answer_score": grade_result.score if grade_result else None,
            "answer_pass": grade_result.passed if grade_result else None,
            "grade_detail": grade_result.detail if grade_result else None,
            "trajectory_ok": trajectory_result.ok if trajectory_result else None,
            "trajectory_violations": list(trajectory_result.violations)
            if trajectory_result
            else [],
            "trajectory_step_violations": list(trajectory_result.step_violations)
            if trajectory_result
            else [],
            "failure_category": failure_category,
            "decision": decision_score,
        }
        snapshot = state_snapshots.get(sample.sample_id)
        trace_steps = traces.get(sample.sample_id) or []
        diff: dict[str, Any] | None = None
        step_index: int | None = None
        step_attribution: dict[str, Any] | None = None
        if isinstance(snapshot, Mapping) and "before" in snapshot and "after" in snapshot:
            diff = diff_state_snapshots(snapshot["before"], snapshot["after"])
            raw_index = snapshot.get("step_index")
            if (
                isinstance(raw_index, int)
                and not isinstance(raw_index, bool)
                and isinstance(trace_steps, Sequence)
                and 0 <= raw_index < len(trace_steps)
            ):
                step_index = raw_index
                step_attribution = {str(step_index): diff}
        detail["state_snapshot_diff"] = diff
        detail["state_snapshot_step_index"] = step_index
        detail["state_snapshot_step_attribution"] = step_attribution
        if run_record is not None:
            detail["run"] = {
                "passed": bool(run_record.get("passed", False)),
                "input_tokens": run_record.get("input_tokens"),
                "output_tokens": run_record.get("output_tokens"),
                "tool_calls": run_record.get("tool_calls"),
            }
        detail_index = len(summary.details)
        summary.traceability[sample.sample_id] = {
            "detail_index": detail_index,
            "domain": sample.domain,
            "rubric_check_ids": [check.get("id") for check in sample.rubric],
            "grade_detail_present": detail["grade_detail"] is not None,
            "trajectory_violation_count": len(detail["trajectory_violations"]),
            "trajectory_step_violation_count": len(detail["trajectory_step_violations"]),
            "snapshot_diff_present": detail["state_snapshot_diff"] is not None,
            "run_record_present": "run" in detail,
            "references": {
                "grade_detail": f"details[{detail_index}].grade_detail",
                "trajectory_violations": f"details[{detail_index}].trajectory_violations",
                "trajectory_step_violations": f"details[{detail_index}].trajectory_step_violations",
                "state_snapshot_diff": f"details[{detail_index}].state_snapshot_diff",
                "run": f"details[{detail_index}].run",
            },
        }
        summary.details.append(detail)

    if rubric_scores:
        summary.rubric_average = sum(rubric_scores) / len(rubric_scores)
    if answer_scores:
        summary.attribution["answer_average"] = round(sum(answer_scores) / len(answer_scores), 4)
    if decision_records:
        summary.decision_summary = aggregate_decision_accuracy(decision_records)

    if summary.total:
        for category, count in summary.failure_by_category.items():
            summary.failure_category_share[category] = round(count / summary.total, 4)

    if runs:
        run_list = [runs[sid] for sid in runs]
        summary.usage = _usage_summary(run_list)
        if price is not None:
            summary.cost = summarize_cost(run_list, price)

    if repeated_runs:
        summaries = summarize_dataset(repeated_runs, price=price, k=k)
        summary.reliability = aggregate(summaries)

    failure_by_domain: dict[str, int] = defaultdict(int)
    failure_by_task_type: dict[str, int] = defaultdict(int)
    failure_by_difficulty: dict[str, int] = defaultdict(int)
    trajectory_violations: Counter[str] = Counter()
    step_violation_codes: Counter[str] = Counter()
    for detail in summary.details:
        if detail["failure_category"] != "none":
            failure_by_domain[detail["domain"]] += 1
            failure_by_task_type[detail["task_type"]] += 1
            failure_by_difficulty[detail["difficulty"]] += 1
        for violation in detail["trajectory_violations"]:
            trajectory_violations[violation] += 1
        for step_violation in detail["trajectory_step_violations"]:
            step_violation_codes[step_violation["code"]] += 1
    summary.attribution = {
        "failure_by_domain": dict(sorted(failure_by_domain.items())),
        "failure_by_task_type": dict(sorted(failure_by_task_type.items())),
        "failure_by_difficulty": dict(sorted(failure_by_difficulty.items())),
        "trajectory_violations": dict(sorted(trajectory_violations.items())),
        "trajectory_step_violation_codes": dict(sorted(step_violation_codes.items())),
    }

    return summary


def write_json_report(summary: RunSummary, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(summary.to_dict(), ensure_ascii=False, indent=2, sort_keys=True),
        encoding="utf-8",
    )
