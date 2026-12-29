"""Offline loading of repeated evaluation run records (JSONL).

A run record describes one execution of a sample: whether it passed, token
usage, tool calls, trajectory, elapsed time and optional flags. Repeated
records for the same sample id are grouped in file order so the reliability
module can compute pass@1, pass@k, stable@k and recovery statistics.

This module reads plain local JSONL only; it never calls a model, fetches a
network resource, or infers missing timestamps from the clock.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from .parsing import (
    INVALID_VALUE,
    MISSING_FIELD,
    NOT_OBJECT,
    SAMPLE_ID_MISMATCH,
    TYPE_ERROR,
    EvaluationParseError,
    ParseIssue,
    collect_jsonl_file,
    make_validation_error,
)

RunRecord = Mapping[str, Any]

_NUMERIC_KEYS = ("total_tokens", "input_tokens", "output_tokens", "elapsed_ms")


@dataclass(frozen=True)
class RunLoadResult:
    grouped: dict[str, list[dict[str, Any]]]
    report: dict[str, Any]
    issues: list[ParseIssue]
    unmatched_sample_ids: list[str]


def _raise_run_error(
    category: str,
    message: str,
    index: int,
    *,
    source_path: Path | str | None,
    line_number: int | None,
    field_path: str | None,
    raw_excerpt: str | None,
) -> None:
    raise make_validation_error(
        category,
        message,
        file_path=source_path,
        line_number=line_number,
        field_path=field_path,
        raw_excerpt=raw_excerpt,
    )


def validate_run_fields(
    record: RunRecord,
    index: int,
    *,
    source_path: Path | str | None = None,
    line_number: int | None = None,
    raw_excerpt: str | None = None,
) -> None:
    """Validate optional field types of a run record.

    Required sample-id validation lives in :func:`validate_run_record`; summaries
    receive the sample id as a separate argument, so this helper only checks
    present optional fields strictly instead of silently coercing bad values.
    """
    if "passed" in record and not isinstance(record["passed"], bool):
        _raise_run_error(
            TYPE_ERROR,
            f"run record {index}: `passed` must be a boolean",
            index,
            source_path=source_path,
            line_number=line_number,
            field_path="passed",
            raw_excerpt=raw_excerpt,
        )

    if "run" in record:
        run = record["run"]
        if isinstance(run, bool) or not isinstance(run, int):
            _raise_run_error(
                TYPE_ERROR,
                f"run record {index}: `run` must be a positive run index",
                index,
                source_path=source_path,
                line_number=line_number,
                field_path="run",
                raw_excerpt=raw_excerpt,
            )
        if run < 1:
            _raise_run_error(
                INVALID_VALUE,
                f"run record {index}: `run` must be a positive run index",
                index,
                source_path=source_path,
                line_number=line_number,
                field_path="run",
                raw_excerpt=raw_excerpt,
            )

    for key in _NUMERIC_KEYS:
        if key in record and record[key] is not None:
            value = record[key]
            if isinstance(value, bool) or not isinstance(value, (int, float)):
                _raise_run_error(
                    TYPE_ERROR,
                    f"run record {index}: `{key}` must be a non-negative number",
                    index,
                    source_path=source_path,
                    line_number=line_number,
                    field_path=key,
                    raw_excerpt=raw_excerpt,
                )
            if value < 0:
                _raise_run_error(
                    INVALID_VALUE,
                    f"run record {index}: `{key}` must be a non-negative number",
                    index,
                    source_path=source_path,
                    line_number=line_number,
                    field_path=key,
                    raw_excerpt=raw_excerpt,
                )

    if (
        "trajectory" in record
        and record["trajectory"] is not None
        and not isinstance(record["trajectory"], list)
    ):
        _raise_run_error(
            TYPE_ERROR,
            f"run record {index}: `trajectory` must be a list",
            index,
            source_path=source_path,
            line_number=line_number,
            field_path="trajectory",
            raw_excerpt=raw_excerpt,
        )


def validate_run_record(
    record: RunRecord,
    index: int,
    *,
    source_path: Path | str | None = None,
    line_number: int | None = None,
    raw_excerpt: str | None = None,
) -> str:
    """Validate a grouped run record and return its trimmed sample id.

    Required: a non-empty ``sample_id`` (or ``id`` alias). Optional fields are
    checked by :func:`validate_run_fields`; malformed records fail here instead
    of being silently coerced downstream.
    """
    if not isinstance(record, Mapping):
        _raise_run_error(
            NOT_OBJECT,
            f"run record {index}: entry must be an object",
            index,
            source_path=source_path,
            line_number=line_number,
            field_path=None,
            raw_excerpt=raw_excerpt,
        )
    sample_id = record.get("sample_id") or record.get("id")
    if not isinstance(sample_id, str) or not sample_id.strip():
        _raise_run_error(
            MISSING_FIELD,
            f"run record {index}: missing non-empty `sample_id`",
            index,
            source_path=source_path,
            line_number=line_number,
            field_path="sample_id",
            raw_excerpt=raw_excerpt,
        )
    validate_run_fields(
        record,
        index,
        source_path=source_path,
        line_number=line_number,
        raw_excerpt=raw_excerpt,
    )
    return sample_id.strip()


def group_runs(
    records: Sequence[RunRecord],
    *,
    source_path: Path | str | None = None,
) -> dict[str, list[dict[str, Any]]]:
    """Group run records by sample id, preserving input order within each group."""
    grouped: dict[str, list[dict[str, Any]]] = {}
    for index, record in enumerate(records):
        line_number = index + 1 if source_path is not None else None
        sample_id = validate_run_record(
            record,
            index,
            source_path=source_path,
            line_number=line_number,
        )
        grouped.setdefault(sample_id, []).append(dict(record))
    return grouped


def load_runs_with_diagnostics(
    path: Path | str,
    *,
    expected_sample_ids: set[str] | None = None,
) -> RunLoadResult:
    """Load run records while retaining parse/schema/mismatch evidence."""
    source = Path(path)
    report = collect_jsonl_file(source)
    grouped: dict[str, list[dict[str, Any]]] = {}
    issues = list(report.issues)
    unmatched: list[str] = []
    expected = expected_sample_ids if expected_sample_ids is not None else set()

    for row in report.rows:
        index = row.line_number - 1
        try:
            sample_id = validate_run_record(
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

        grouped.setdefault(sample_id, []).append(dict(row.record))
        if expected and sample_id not in expected and sample_id not in unmatched:
            unmatched.append(sample_id)
            issues.append(
                ParseIssue(
                    category=SAMPLE_ID_MISMATCH,
                    message=(
                        f"run record {index}: sample_id `{sample_id}` is not in "
                        "the loaded sample set"
                    ),
                    file_path=str(source),
                    line_number=row.line_number,
                    field_path="sample_id",
                    sample_id=sample_id,
                    severity="warning",
                )
            )

    report.issues = issues
    if report.parse_failures or report.validation_failures:
        report.status = "completed_with_errors"
    elif report.status != "empty":
        report.status = "ok"
    return RunLoadResult(grouped, report.to_dict(), issues, unmatched)


def load_runs_jsonl(path: Path | str) -> dict[str, list[dict[str, Any]]]:
    """Load a JSONL file of repeated run records and group by sample id."""
    result = load_runs_with_diagnostics(path)
    error_issues = [issue for issue in result.issues if issue.severity == "error"]
    if error_issues:
        raise EvaluationParseError(error_issues[0])
    return result.grouped
