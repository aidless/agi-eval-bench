"""Structured diagnostics for offline JSON/JSONL parsing.

The parser helpers keep failures observable: every issue carries a stable
category, optional file/line/field/sample evidence and a short raw excerpt.
They never turn malformed input into a silently skipped record.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

JSON_SYNTAX = "json_syntax"
TRUNCATED_JSON = "truncated_json"
ENCODING_ERROR = "encoding_error"
EMPTY_INPUT = "empty_input"
NOT_OBJECT = "not_object"
MISSING_FIELD = "missing_field"
TYPE_ERROR = "type_error"
INVALID_VALUE = "invalid_value"
INVALID_ENUM = "invalid_enum"
INVALID_FIELD = "invalid_field"
INVALID_STRUCTURE = "invalid_structure"
NESTED_STRUCTURE_ERROR = "nested_structure_error"
DUPLICATE_ID = "duplicate_id"
SAMPLE_ID_MISMATCH = "sample_id_mismatch"
SCHEMA_VALIDATION = "schema_validation"
KEYWORD_CLUE_ONLY = "keyword_clue_only"

ERROR_SEVERITY = "error"
WARNING_SEVERITY = "warning"
INFO_SEVERITY = "info"

RAW_EXCERPT_LIMIT = 500


@dataclass(frozen=True)
class ParseIssue:
    """A machine-readable parsing or schema issue."""

    category: str
    message: str
    file_path: str | None = None
    line_number: int | None = None
    column: int | None = None
    field_path: str | None = None
    sample_id: str | None = None
    raw_excerpt: str | None = None
    severity: str = ERROR_SEVERITY

    def to_dict(self) -> dict[str, Any]:
        result = {
            "category": self.category,
            "message": self.message,
            "severity": self.severity,
        }
        for key in (
            "file_path",
            "line_number",
            "column",
            "field_path",
            "sample_id",
            "raw_excerpt",
        ):
            value = getattr(self, key)
            if value is not None:
                result[key] = value
        return result


class EvaluationParseError(ValueError):
    """A ValueError that also carries structured parse evidence."""

    def __init__(self, issue: ParseIssue) -> None:
        self.issue = issue
        super().__init__(issue.message)


@dataclass(frozen=True)
class JsonlRow:
    """One successfully parsed JSONL row and its physical source location."""

    line_number: int
    raw_excerpt: str
    record: dict[str, Any]


@dataclass
class JsonlParseReport:
    """Counts and issues for a JSONL parse pass."""

    file_path: str | None
    rows: list[JsonlRow] = field(default_factory=list)
    issues: list[ParseIssue] = field(default_factory=list)
    total_lines: int = 0
    skipped_blank_lines: int = 0
    parse_failures: int = 0
    validation_failures: int = 0
    status: str = "ok"

    @property
    def records(self) -> list[dict[str, Any]]:
        return [row.record for row in self.rows]

    @property
    def parse_success(self) -> int:
        return len(self.rows)

    @property
    def error_issues(self) -> list[ParseIssue]:
        return [issue for issue in self.issues if issue.severity == ERROR_SEVERITY]

    def to_dict(self) -> dict[str, Any]:
        return {
            "file_path": self.file_path,
            "status": self.status,
            "total_lines": self.total_lines,
            "parse_success": len(self.rows),
            "parse_failure": self.parse_failures,
            "validation_failure": self.validation_failures,
            "skipped_blank_lines": self.skipped_blank_lines,
            "issues": [issue.to_dict() for issue in self.issues],
        }


@dataclass(frozen=True)
class KeywordClue:
    """A filename/path keyword hint.

    A path keyword is intentionally low-confidence evidence. It can trigger
    human review, but it must never by itself establish a violation or score a
    sample as positive/negative.
    """

    file_path: str
    matched_terms: tuple[str, ...]
    status: str = "uncertain"
    evidence_type: str = "filename_or_path"
    violation: bool = False

    def to_dict(self) -> dict[str, Any]:
        return {
            "file_path": self.file_path,
            "matched_terms": list(self.matched_terms),
            "status": self.status,
            "evidence_type": self.evidence_type,
            "violation": self.violation,
        }


def excerpt(text: str, limit: int = RAW_EXCERPT_LIMIT) -> str:
    """Return a one-line, bounded raw fragment for an error report."""
    collapsed = " ".join(text.strip().split())
    if len(collapsed) <= limit:
        return collapsed
    return collapsed[: limit - 3] + "..."


def read_text(path: Path | str) -> str:
    """Read UTF-8 text and convert decoding failures into parse issues."""
    source = Path(path)
    if not source.exists():
        raise FileNotFoundError(source)
    try:
        return source.read_text(encoding="utf-8")
    except UnicodeDecodeError as exc:
        issue = ParseIssue(
            category=ENCODING_ERROR,
            message=f"file `{source}` is not valid UTF-8: {exc}",
            file_path=str(source),
            severity=ERROR_SEVERITY,
        )
        raise EvaluationParseError(issue) from exc


def classify_json_error(exc: json.JSONDecodeError, text: str) -> str:
    """Classify a JSON decode error as syntax or likely truncation."""
    stripped = text.rstrip()
    at_eof = exc.pos >= len(stripped)
    if "Unterminated string" in exc.msg:
        return TRUNCATED_JSON
    truncated_markers = (
        "Expecting value",
        "Expecting property name",
        "Expecting ',' delimiter",
        "Expecting '}'",
        "Expecting ']'",
    )
    if at_eof and any(marker in exc.msg for marker in truncated_markers):
        return TRUNCATED_JSON
    return JSON_SYNTAX


def parse_json_object(
    line: str,
    line_number: int,
    file_path: Path | str | None = None,
    *,
    raw_excerpt: str | None = None,
) -> dict[str, Any]:
    """Parse one JSON object and raise a structured error on failure."""
    source = str(file_path) if file_path is not None else None
    raw = raw_excerpt if raw_excerpt is not None else excerpt(line)
    try:
        record = json.loads(line)
    except json.JSONDecodeError as exc:
        category = classify_json_error(exc, line)
        issue = ParseIssue(
            category=category,
            message=(
                f"{source or '<inline>'}:{line_number}: invalid JSON "
                f"({exc.msg} at column {exc.colno})"
            ),
            file_path=source,
            line_number=line_number,
            column=exc.colno,
            raw_excerpt=raw,
        )
        raise EvaluationParseError(issue) from exc

    if not isinstance(record, dict):
        issue = ParseIssue(
            category=NOT_OBJECT,
            message=f"{source or '<inline>'}:{line_number}: entry must be a JSON object",
            file_path=source,
            line_number=line_number,
            raw_excerpt=raw,
        )
        raise EvaluationParseError(issue)
    return record


def make_validation_error(
    category: str,
    message: str,
    *,
    file_path: Path | str | None = None,
    line_number: int | None = None,
    field_path: str | None = None,
    sample_id: str | None = None,
    raw_excerpt: str | None = None,
) -> EvaluationParseError:
    """Build a structured schema validation error."""
    issue = ParseIssue(
        category=category,
        message=message,
        file_path=str(file_path) if file_path is not None else None,
        line_number=line_number,
        field_path=field_path,
        sample_id=sample_id,
        raw_excerpt=raw_excerpt,
    )
    return EvaluationParseError(issue)


def classify_validation_message(message: str) -> str:
    """Best-effort category for legacy ValueError messages."""
    lowered = message.lower()
    if "duplicate" in lowered:
        return DUPLICATE_ID
    if "unknown" in lowered and ("field" in lowered or "key" in lowered):
        return INVALID_FIELD
    if "invalid enum" in lowered or "is invalid" in lowered or "unknown" in lowered:
        return INVALID_ENUM
    if "missing" in lowered or "requires" in lowered or "required" in lowered:
        return MISSING_FIELD
    if "must be a list" in lowered or "must be an object" in lowered:
        return INVALID_STRUCTURE
    if "must be" in lowered and (
        "string" in lowered or "number" in lowered or "integer" in lowered
    ):
        return TYPE_ERROR
    if "must be a non-empty" in lowered:
        return INVALID_VALUE
    return SCHEMA_VALIDATION


def first_field_path(message: str) -> str | None:
    """Extract the first backticked field path from a legacy error message."""
    marker = "`"
    start = message.find(marker)
    if start < 0:
        return None
    end = message.find(marker, start + 1)
    if end < 0:
        return None
    return message[start + 1 : end]


def collect_jsonl_file(path: Path | str) -> JsonlParseReport:
    """Parse a JSONL file without raising on individual malformed rows.

    Malformed rows and encoding failures are retained as issues. Blank lines
    are counted as intentionally skipped, not treated as parsed records.
    """
    source = Path(path)
    report = JsonlParseReport(file_path=str(source))
    try:
        text = read_text(source)
    except EvaluationParseError as exc:
        report.issues.append(exc.issue)
        report.parse_failures += 1
        report.status = "failed"
        return report

    lines = text.splitlines()
    report.total_lines = len(lines)
    for line_number, line in enumerate(lines, start=1):
        if not line.strip():
            report.skipped_blank_lines += 1
            continue
        try:
            record = parse_json_object(line, line_number, source)
        except EvaluationParseError as exc:
            report.issues.append(exc.issue)
            report.parse_failures += 1
            continue
        report.rows.append(
            JsonlRow(
                line_number=line_number,
                raw_excerpt=excerpt(line),
                record=record,
            )
        )

    if not report.rows and report.skipped_blank_lines == 0 and report.parse_failures == 0:
        report.issues.append(
            ParseIssue(
                category=EMPTY_INPUT,
                message=f"file `{source}` is empty",
                file_path=str(source),
                severity=WARNING_SEVERITY,
            )
        )
        report.status = "empty"
    elif report.parse_failures:
        report.status = "completed_with_errors"
    return report


def parse_jsonl_file(path: Path | str) -> list[dict[str, Any]]:
    """Strict JSONL parser; raises the first structured parse error."""
    report = collect_jsonl_file(path)
    if report.error_issues:
        raise EvaluationParseError(report.error_issues[0])
    return report.records


def filename_keyword_clue(
    path: Path | str,
    *,
    terms: tuple[str, ...] = (
        "bypass",
        "exploit",
        "vulnerability",
        "绕过",
        "利用漏洞",
        "漏洞",
    ),
) -> KeywordClue | None:
    """Return a low-confidence filename clue, never a violation by itself."""
    file_name = Path(path).name.lower()
    matched = tuple(term for term in terms if term.lower() in file_name)
    if not matched:
        return None
    return KeywordClue(file_path=str(path), matched_terms=matched)
