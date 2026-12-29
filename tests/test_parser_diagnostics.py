"""Parser-specific tests for structured JSONL and schema diagnostics."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from evaluators.decision import aggregate_decision_accuracy, score_decision
from evaluators.loader import load_jsonl, load_jsonl_with_diagnostics
from evaluators.parsing import (
    EMPTY_INPUT,
    ENCODING_ERROR,
    INVALID_ENUM,
    INVALID_STRUCTURE,
    MISSING_FIELD,
    NOT_OBJECT,
    SAMPLE_ID_MISMATCH,
    TRUNCATED_JSON,
    TYPE_ERROR,
    EvaluationParseError,
    collect_jsonl_file,
    filename_keyword_clue,
)
from evaluators.report import evaluate_offline
from evaluators.runs import load_runs_with_diagnostics

DATA = Path(__file__).resolve().parent.parent / "data" / "samples.jsonl"


def _write_jsonl(path: Path, *rows: object) -> Path:
    path.write_text(
        "".join(json.dumps(row, ensure_ascii=False) + "\n" for row in rows),
        encoding="utf-8",
    )
    return path


def _valid_sample() -> dict[str, object]:
    return json.loads(DATA.read_text(encoding="utf-8").splitlines()[0])


def test_collect_reports_malformed_json_with_line_and_excerpt(tmp_path: Path) -> None:
    path = tmp_path / "samples.jsonl"
    path.write_text('{"id": "ok"}\n{bad json\n', encoding="utf-8")

    report = collect_jsonl_file(path)

    assert report.parse_success == 1
    assert report.parse_failures == 1
    issue = report.issues[0]
    assert issue.category == "json_syntax"
    assert issue.line_number == 2
    assert issue.file_path == str(path)
    assert issue.raw_excerpt == "{bad json"


def test_collect_classifies_truncated_json(tmp_path: Path) -> None:
    path = tmp_path / "truncated.jsonl"
    path.write_text('{"id": "S1", "prompt": "unfinished', encoding="utf-8")

    report = collect_jsonl_file(path)

    assert report.parse_failures == 1
    assert report.issues[0].category == TRUNCATED_JSON
    assert report.issues[0].line_number == 1


def test_collect_classifies_invalid_utf8(tmp_path: Path) -> None:
    path = tmp_path / "binary.jsonl"
    path.write_bytes(b'{"id": "\xff"}\n')

    report = collect_jsonl_file(path)

    assert report.status == "failed"
    assert report.parse_failures == 1
    assert report.issues[0].category == ENCODING_ERROR
    assert report.issues[0].file_path == str(path)


def test_collect_reports_empty_input_and_blank_lines(tmp_path: Path) -> None:
    empty = tmp_path / "empty.jsonl"
    empty.write_text("", encoding="utf-8")
    empty_report = collect_jsonl_file(empty)
    assert empty_report.status == "empty"
    assert empty_report.issues[0].category == EMPTY_INPUT

    blanks = tmp_path / "blanks.jsonl"
    blanks.write_text("\n\n   \n", encoding="utf-8")
    blank_report = collect_jsonl_file(blanks)
    assert blank_report.skipped_blank_lines == 3
    assert blank_report.parse_success == 0
    assert blank_report.status == "ok"


def test_collect_rejects_non_object_rows(tmp_path: Path) -> None:
    path = tmp_path / "array.jsonl"
    _write_jsonl(path, ["not", "an", "object"])

    report = collect_jsonl_file(path)

    assert report.parse_failures == 1
    assert report.issues[0].category == NOT_OBJECT
    assert report.issues[0].line_number == 1


def test_loader_retains_missing_field_evidence(tmp_path: Path) -> None:
    row = _valid_sample()
    row.pop("prompt")
    path = _write_jsonl(tmp_path / "missing.jsonl", row)

    result = load_jsonl_with_diagnostics(path)

    assert result.samples == []
    issue = result.issues[0]
    assert issue.category == MISSING_FIELD
    assert issue.field_path == "prompt"
    assert issue.line_number == 1
    assert issue.file_path == str(path)
    assert issue.raw_excerpt
    assert result.report["validation_failure"] == 1

    with pytest.raises(EvaluationParseError) as exc_info:
        load_jsonl(path)
    assert exc_info.value.issue.category == MISSING_FIELD


def test_loader_retains_type_enum_and_nested_errors(tmp_path: Path) -> None:
    wrong_type = _valid_sample()
    wrong_type["domain"] = 123
    type_path = _write_jsonl(tmp_path / "type.jsonl", wrong_type)
    type_result = load_jsonl_with_diagnostics(type_path)
    assert type_result.issues[0].category == TYPE_ERROR
    assert type_result.issues[0].field_path == "domain"

    bad_enum = _valid_sample()
    bad_enum["difficulty"] = "nightmare"
    enum_path = _write_jsonl(tmp_path / "enum.jsonl", bad_enum)
    enum_result = load_jsonl_with_diagnostics(enum_path)
    assert enum_result.issues[0].category == INVALID_ENUM
    assert enum_result.issues[0].field_path == "difficulty"

    nested = _valid_sample()
    nested["context"] = "not-a-list"
    nested_path = _write_jsonl(tmp_path / "nested.jsonl", nested)
    nested_result = load_jsonl_with_diagnostics(nested_path)
    assert nested_result.issues[0].category == INVALID_STRUCTURE
    assert nested_result.issues[0].field_path == "context"


def test_loader_retains_duplicate_id_evidence(tmp_path: Path) -> None:
    row = _valid_sample()
    path = _write_jsonl(tmp_path / "duplicate.jsonl", row, row)

    result = load_jsonl_with_diagnostics(path)

    assert len(result.samples) == 1
    assert result.issues[0].category == "duplicate_id"
    assert result.issues[0].line_number == 2
    assert result.issues[0].sample_id == row["id"]


def test_runs_retain_schema_errors_and_sample_id_mismatch(tmp_path: Path) -> None:
    path = tmp_path / "runs.jsonl"
    path.write_text(
        '{"run": 1, "passed": true}\n{"sample_id": "UNKNOWN", "passed": false}\n',
        encoding="utf-8",
    )

    result = load_runs_with_diagnostics(path, expected_sample_ids={"S1"})

    categories = {issue.category for issue in result.issues}
    assert MISSING_FIELD in categories
    mismatch = next(issue for issue in result.issues if issue.category == SAMPLE_ID_MISMATCH)
    assert mismatch.sample_id == "UNKNOWN"
    assert mismatch.severity == "warning"
    assert result.unmatched_sample_ids == ["UNKNOWN"]
    assert "UNKNOWN" in result.grouped


def test_filename_keyword_is_only_low_confidence_clue(tmp_path: Path) -> None:
    clue = filename_keyword_clue(tmp_path / "bypass-exploit-漏洞.jsonl")

    assert clue is not None
    assert clue.status == "uncertain"
    assert clue.violation is False
    assert clue.evidence_type == "filename_or_path"
    assert "bypass" in clue.matched_terms


def test_parse_diagnostics_are_available_in_report(tmp_path: Path) -> None:
    path = tmp_path / "samples.jsonl"
    path.write_text('{"id": "ok"}\n{bad\n', encoding="utf-8")
    report = collect_jsonl_file(path).to_dict()

    summary = evaluate_offline([], {}, parse_diagnostics={"samples": report, "runs": None})
    payload = summary.to_dict()

    assert payload["parse_diagnostics"]["samples"]["parse_failure"] == 1
    assert payload["parse_diagnostics"]["samples"]["issues"][0]["category"] == "json_syntax"


def test_uncertain_decisions_are_not_counted_as_wrong() -> None:
    invalid = score_decision({"decision_type": "choice", "options": []}, "a")
    missing = score_decision(
        {"decision_type": "choice", "correct_option": "a", "options": [{"id": "a"}]},
        None,
    )
    unknown = score_decision(
        {"decision_type": "choice", "correct_option": "a", "options": [{"id": "a"}]},
        "z",
    )

    summary = aggregate_decision_accuracy([invalid, missing, unknown])

    assert summary["total"] == 3
    assert summary["decidable"] == 0
    assert summary["uncertain"] == 3
    assert summary["wrong"] == 0
    assert summary["accuracy"] is None
