"""Load and validate evaluation samples from JSONL."""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from .decision import validate_decision_block
from .parsing import (
    DUPLICATE_ID,
    INVALID_ENUM,
    INVALID_VALUE,
    MISSING_FIELD,
    TYPE_ERROR,
    EvaluationParseError,
    ParseIssue,
    classify_validation_message,
    collect_jsonl_file,
    first_field_path,
    make_validation_error,
)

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


@dataclass(frozen=True)
class SampleLoadResult:
    """Loaded samples plus structured parse/validation diagnostics."""

    samples: list[Sample]
    report: dict[str, Any]
    issues: list[ParseIssue]


def _validation_error(
    category: str,
    message: str,
    *,
    index: int,
    source_path: Path | None,
    line_number: int | None,
    field_path: str | None,
    raw_excerpt: str | None,
) -> EvaluationParseError:
    return make_validation_error(
        category,
        message,
        file_path=source_path,
        line_number=line_number,
        field_path=field_path,
        raw_excerpt=raw_excerpt,
    )


def _require_string(
    item: dict[str, Any],
    key: str,
    index: int,
    *,
    source_path: Path | None = None,
    line_number: int | None = None,
    raw_excerpt: str | None = None,
) -> str:
    value = item.get(key)
    if key not in item or value is None:
        category = MISSING_FIELD
    elif not isinstance(value, str):
        category = TYPE_ERROR
    elif not value.strip():
        category = INVALID_VALUE
    else:
        return value
    message = f"sample {index}: field `{key}` must be a non-empty string"
    raise _validation_error(
        category,
        message,
        index=index,
        source_path=source_path,
        line_number=line_number,
        field_path=key,
        raw_excerpt=raw_excerpt,
    )


def _validate_enum(
    value: str,
    allowed: set[str],
    field_name: str,
    index: int,
    *,
    source_path: Path | None = None,
    line_number: int | None = None,
    raw_excerpt: str | None = None,
) -> str:
    if value not in allowed:
        message = f"sample {index}: `{field_name}` is invalid: {value!r}"
        raise _validation_error(
            INVALID_ENUM,
            message,
            index=index,
            source_path=source_path,
            line_number=line_number,
            field_path=field_name,
            raw_excerpt=raw_excerpt,
        )
    return value


def _validate_sample(
    item: Any,
    index: int,
    *,
    source_path: Path | None = None,
    line_number: int | None = None,
    raw_excerpt: str | None = None,
) -> Sample:
    if not isinstance(item, dict):
        raise _validation_error(
            "not_object",
            f"sample {index}: entry must be a JSON object",
            index=index,
            source_path=source_path,
            line_number=line_number,
            field_path=None,
            raw_excerpt=raw_excerpt,
        )
    sample_id = _require_string(
        item,
        "id",
        index,
        source_path=source_path,
        line_number=line_number,
        raw_excerpt=raw_excerpt,
    )
    version = _require_string(
        item,
        "version",
        index,
        source_path=source_path,
        line_number=line_number,
        raw_excerpt=raw_excerpt,
    )
    domain = _validate_enum(
        _require_string(
            item,
            "domain",
            index,
            source_path=source_path,
            line_number=line_number,
            raw_excerpt=raw_excerpt,
        ),
        DOMAINS,
        "domain",
        index,
        source_path=source_path,
        line_number=line_number,
        raw_excerpt=raw_excerpt,
    )
    task_type = _validate_enum(
        _require_string(
            item,
            "task_type",
            index,
            source_path=source_path,
            line_number=line_number,
            raw_excerpt=raw_excerpt,
        ),
        TASK_TYPES,
        "task_type",
        index,
        source_path=source_path,
        line_number=line_number,
        raw_excerpt=raw_excerpt,
    )
    difficulty = _validate_enum(
        _require_string(
            item,
            "difficulty",
            index,
            source_path=source_path,
            line_number=line_number,
            raw_excerpt=raw_excerpt,
        ),
        DIFFICULTIES,
        "difficulty",
        index,
        source_path=source_path,
        line_number=line_number,
        raw_excerpt=raw_excerpt,
    )
    prompt = _require_string(
        item,
        "prompt",
        index,
        source_path=source_path,
        line_number=line_number,
        raw_excerpt=raw_excerpt,
    )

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


def load_jsonl_with_diagnostics(path: Path | str) -> SampleLoadResult:
    """Load samples and retain parse/schema failures instead of silently skip."""
    source = Path(path)
    report = collect_jsonl_file(source)
    samples: list[Sample] = []
    issues = list(report.issues)
    seen_ids: set[str] = set()

    for row in report.rows:
        index = row.line_number - 1
        try:
            sample = _validate_sample(
                row.record,
                index,
                source_path=source,
                line_number=row.line_number,
                raw_excerpt=row.raw_excerpt,
            )
        except EvaluationParseError as exc:
            issues.append(exc.issue)
            report.validation_failures += 1
            continue
        except ValueError as exc:
            issues.append(
                ParseIssue(
                    category=classify_validation_message(str(exc)),
                    message=str(exc),
                    file_path=str(source),
                    line_number=row.line_number,
                    field_path=first_field_path(str(exc)),
                    raw_excerpt=row.raw_excerpt,
                )
            )
            report.validation_failures += 1
            continue

        if sample.sample_id in seen_ids:
            issues.append(
                ParseIssue(
                    category=DUPLICATE_ID,
                    message=f"duplicate sample id: {sample.sample_id}",
                    file_path=str(source),
                    line_number=row.line_number,
                    field_path="id",
                    sample_id=sample.sample_id,
                    raw_excerpt=row.raw_excerpt,
                )
            )
            report.validation_failures += 1
            continue

        seen_ids.add(sample.sample_id)
        samples.append(sample)

    report.issues = issues
    if report.parse_failures or report.validation_failures:
        report.status = "completed_with_errors"
    elif report.status != "empty":
        report.status = "ok"
    return SampleLoadResult(samples, report.to_dict(), issues)


def load_jsonl(path: Path | str) -> list[Sample]:
    """Strictly load and validate a sample JSONL file."""
    result = load_jsonl_with_diagnostics(path)
    error_issues = [issue for issue in result.issues if issue.severity == "error"]
    if error_issues:
        raise EvaluationParseError(error_issues[0])
    return result.samples


def sample_by_id(samples: Iterable[Sample], sample_id: str) -> Sample | None:
    return next((sample for sample in samples if sample.sample_id == sample_id), None)
