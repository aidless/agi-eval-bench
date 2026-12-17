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


def _record_sample_id(record: RunRecord, index: int) -> str:
    sample_id = record.get("sample_id") or record.get("id")
    if not isinstance(sample_id, str) or not sample_id.strip():
        raise ValueError(f"run record {index}: missing non-empty `sample_id`")
    return sample_id.strip()


def group_runs(records: Sequence[RunRecord]) -> dict[str, list[dict[str, Any]]]:
    """Group run records by sample id, preserving input order within each group."""
    grouped: dict[str, list[dict[str, Any]]] = {}
    for index, record in enumerate(records):
        if not isinstance(record, Mapping):
            raise ValueError(f"run record {index}: entry must be an object")
        sample_id = _record_sample_id(record, index)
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
