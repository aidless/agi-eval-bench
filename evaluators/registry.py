"""External benchmark registry: metadata, license, scoring口径 and risk tags.

The registry never copies restricted benchmark items into this repository. It
stores only provenance, license, scoring method, domain tags and risk labels so
that an offline report can describe which public/external suites a run relates
to, without redistributing their questions.
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from .parsing import (
    DUPLICATE_ID,
    EvaluationParseError,
    classify_validation_message,
    first_field_path,
    make_validation_error,
    parse_jsonl_file,
)

ALLOWED_LICENSES = {
    "MIT",
    "Apache-2.0",
    "BSD-2-Clause",
    "BSD-3-Clause",
    "CC-BY-4.0",
    "CC-BY-SA-4.0",
    "CC0-1.0",
    "OpenRAIL",
    "research-only",
    "proprietary",
    "unknown",
}

ALLOWED_SCORING = {
    "exact_match",
    "multiple_choice",
    "rubric",
    "trajectory",
    "code_execution",
    "environment_state",
}

ALLOWED_RISK_TAGS = {
    "restricted-access",
    "human-subjects",
    "safety-sensitive",
    "non-commercial",
    "none",
}
ALLOWED_ACCESS = {"bundled", "download-at-runtime", "external-service", "local-only"}


@dataclass(frozen=True)
class BenchmarkRecord:
    key: str
    name: str
    family: str
    license: str
    scoring: str
    domains: tuple[str, ...]
    source_url: str | None
    paper_url: str | None
    item_count: int | None
    risk_tags: tuple[str, ...]
    access: str
    notes: str
    raw: dict[str, Any] = field(default_factory=dict, repr=False)


def _require_str(item: dict[str, Any], key: str, index: int) -> str:
    value = item.get(key)
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"registry entry {index}: `{key}` must be a non-empty string")
    return value


def _validate_record(item: Any, index: int) -> BenchmarkRecord:
    if not isinstance(item, dict):
        raise ValueError(f"registry entry {index}: entry must be a JSON object")
    key = _require_str(item, "key", index)
    name = _require_str(item, "name", index)
    family = _require_str(item, "family", index)
    license_ = _require_str(item, "license", index)
    if license_ not in ALLOWED_LICENSES:
        raise ValueError(f"registry entry {key}: unknown license {license_!r}")
    scoring = _require_str(item, "scoring", index)
    if scoring not in ALLOWED_SCORING:
        raise ValueError(f"registry entry {key}: unknown scoring {scoring!r}")

    domains = item.get("domains", [])
    if not isinstance(domains, list) or any(not isinstance(d, str) for d in domains):
        raise ValueError(f"registry entry {key}: `domains` must be a list of strings")

    risk_tags = item.get("risk_tags", [])
    if not isinstance(risk_tags, list) or any(tag not in ALLOWED_RISK_TAGS for tag in risk_tags):
        raise ValueError(f"registry entry {key}: invalid risk tag in {risk_tags!r}")

    def _opt_str(name: str) -> str | None:
        value = item.get(name)
        if value is None:
            return None
        if not isinstance(value, str):
            raise ValueError(f"registry entry {key}: `{name}` must be a string or null")
        return value

    item_count = item.get("item_count")
    if item_count is not None and (not isinstance(item_count, int) or item_count < 0):
        raise ValueError(
            f"registry entry {key}: `item_count` must be a non-negative integer or null"
        )

    access = _opt_str("access") or "download-at-runtime"
    if access not in ALLOWED_ACCESS:
        raise ValueError(f"registry entry {key}: unknown access {access!r}")

    return BenchmarkRecord(
        key=key,
        name=name,
        family=family,
        license=license_,
        scoring=scoring,
        domains=tuple(domains),
        source_url=_opt_str("source_url"),
        paper_url=_opt_str("paper_url"),
        item_count=item_count,
        risk_tags=tuple(risk_tags),
        access=access,
        notes=_require_str(item, "notes", index),
        raw=item,
    )


def load_registry(path: Path | str) -> list[BenchmarkRecord]:
    source = Path(path)
    rows = parse_jsonl_file(source)
    records: list[BenchmarkRecord] = []
    seen: set[str] = set()
    for index, row in enumerate(rows):
        try:
            record = _validate_record(row, index)
        except EvaluationParseError:
            raise
        except ValueError as exc:
            message = str(exc)
            raise make_validation_error(
                classify_validation_message(message),
                message,
                file_path=source,
                line_number=index + 1,
                field_path=first_field_path(message),
                raw_excerpt=str(row)[:500],
            ) from exc
        if record.key in seen:
            raise make_validation_error(
                DUPLICATE_ID,
                f"duplicate registry key: {record.key}",
                file_path=source,
                line_number=index + 1,
                field_path="key",
                sample_id=record.key,
                raw_excerpt=str(row)[:500],
            )
        seen.add(record.key)
        records.append(record)
    return records


def by_family(records: Iterable[BenchmarkRecord], family: str) -> list[BenchmarkRecord]:
    return [record for record in records if record.family == family]
