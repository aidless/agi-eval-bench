"""Offline loading of repeated evaluation run records (JSONL).

A run record describes one execution of a sample: whether it passed, token
usage, tool calls, trajectory, elapsed time and optional flags. Repeated
records for the same sample id are grouped in file order so the reliability
module can compute pass@1, pass@k, stable@k and recovery statistics.

This module reads plain local JSONL only; it never calls a model, fetches a
network resource, or infers missing timestamps from the clock.
"""

from __future__ import annotations

import json
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

RunRecord = Mapping[str, Any]

_NUMERIC_KEYS = ("total_tokens", "input_tokens", "output_tokens", "elapsed_ms")


def validate_run_fields(record: RunRecord, index: int) -> None:
    """Validate optional field types of a run record.

    Required sample-id validation lives in :func:`validate_run_record`; summaries
    receive the sample id as a separate argument, so this helper only checks
    present optional fields strictly instead of silently coercing bad values.
    """
    if "passed" in record and not isinstance(record["passed"], bool):
        raise ValueError(f"run record {index}: `passed` must be a boolean")

    if "run" in record:
        run = record["run"]
        if isinstance(run, bool) or not isinstance(run, int) or run < 1:
            raise ValueError(f"run record {index}: `run` must be a positive run index")

    for key in _NUMERIC_KEYS:
        if key in record and record[key] is not None:
            value = record[key]
            if isinstance(value, bool) or not isinstance(value, (int, float)) or value < 0:
                raise ValueError(f"run record {index}: `{key}` must be a non-negative number")

    if (
        "trajectory" in record
        and record["trajectory"] is not None
        and not isinstance(record["trajectory"], list)
    ):
        raise ValueError(f"run record {index}: `trajectory` must be a list")


def validate_run_record(record: RunRecord, index: int) -> str:
    """Validate a grouped run record and return its trimmed sample id.

    Required: a non-empty ``sample_id`` (or ``id`` alias). Optional fields are
    checked by :func:`validate_run_fields`; malformed records fail here instead
    of being silently coerced downstream.
    """
    if not isinstance(record, Mapping):
        raise ValueError(f"run record {index}: entry must be an object")
    sample_id = record.get("sample_id") or record.get("id")
    if not isinstance(sample_id, str) or not sample_id.strip():
        raise ValueError(f"run record {index}: missing non-empty `sample_id`")
    validate_run_fields(record, index)
    return sample_id.strip()


def group_runs(records: Sequence[RunRecord]) -> dict[str, list[dict[str, Any]]]:
    """Group run records by sample id, preserving input order within each group."""
    grouped: dict[str, list[dict[str, Any]]] = {}
    for index, record in enumerate(records):
        sample_id = validate_run_record(record, index)
        grouped.setdefault(sample_id, []).append(dict(record))
    return grouped


def load_runs_jsonl(path: Path | str) -> dict[str, list[dict[str, Any]]]:
    """Load a JSONL file of repeated run records and group by sample id."""
    source = Path(path)
    if not source.exists():
        raise FileNotFoundError(source)
    records: list[dict[str, Any]] = []
    for index, line in enumerate(source.read_text(encoding="utf-8").splitlines()):
        if not line.strip():
            continue
        record = json.loads(line)
        if not isinstance(record, dict):
            raise ValueError(f"run record {index}: entry must be a JSON object")
        records.append(record)
    return group_runs(records)
