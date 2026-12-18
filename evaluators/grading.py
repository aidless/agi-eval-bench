"""Offline deterministic grading for exact_match and environment_state answers.

The rubric/trajectory answer types are scored by :mod:`evaluators.rubric`. This
module covers the remaining answer types without an LLM judge or network access:

- ``exact_match``: canonical string (or numeric) equality between candidate and
  expected answer.
- ``environment_state``: a candidate state dictionary matched against the
  required fields recorded in the expected state.

All comparisons operate on plain Python data; normalization lives in
:mod:`evaluators.textnorm` and :mod:`transforms.normalize`.
"""

from __future__ import annotations

import re
from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any

from transforms.normalize import normalize_number, normalize_text

from .loader import Sample
from .textnorm import normalize_answer

_NUMERIC_RE = re.compile(r"^-?\d+(?:\.\d+)?$")


@dataclass(frozen=True)
class GradeResult:
    sample_id: str
    answer_type: str
    score: float
    passed: bool
    detail: dict[str, Any]


def _is_numeric(value: Any) -> bool:
    return isinstance(value, (int, float)) or (
        isinstance(value, str) and bool(_NUMERIC_RE.match(value.strip()))
    )


def _canonical_pair(answer: Any, expected: Any) -> tuple[str, str]:
    """Return comparable canonical strings; numeric answers use number form."""
    if _is_numeric(expected):
        return normalize_number(answer), normalize_number(expected)
    return normalize_text(str(answer)), normalize_text(str(expected))


def grade_exact_match(answer: Any, expected: Any) -> tuple[bool, dict[str, Any]]:
    if expected is None:
        return False, {"reason": "missing_expected_answer"}
    if not isinstance(answer, (str, int, float)):
        return False, {"reason": "non_scalar_candidate"}
    candidate_canonical, expected_canonical = _canonical_pair(answer, expected)
    passed = candidate_canonical == expected_canonical
    detail = {
        "candidate": normalize_answer(str(answer)),
        "expected": normalize_answer(str(expected)),
        "normalized_candidate": candidate_canonical,
        "normalized_expected": expected_canonical,
    }
    return passed, detail


def grade_environment_state(answer: Any, expected: Any) -> tuple[bool, dict[str, Any]]:
    """Match a candidate state dict against required expected state fields.

    A field passes when it exists in the candidate and its normalized value
    equals the expected value. Missing fields or mismatched values fail the
    state. Non-dict candidates and non-dict expected states are recorded as a
    deterministic miss rather than guessed at.
    """
    if not isinstance(expected, Mapping):
        return False, {"reason": "expected_state_not_mapping"}
    if not isinstance(answer, Mapping):
        return False, {"reason": "candidate_state_not_mapping"}

    missing: list[str] = []
    mismatched: list[str] = []
    field_diffs: list[dict[str, Any]] = []
    for key, expected_value in expected.items():
        field = str(key)
        if key not in answer:
            missing.append(field)
            field_diffs.append(
                {"field": field, "status": "missing", "expected": expected_value, "actual": None}
            )
            continue
        candidate_value = answer[key]
        if isinstance(expected_value, (str, int, float)) and isinstance(
            candidate_value, (str, int, float)
        ):
            same = normalize_text(str(candidate_value)) == normalize_text(str(expected_value))
        else:
            same = candidate_value == expected_value
        status = "matched" if same else "mismatched"
        if not same:
            mismatched.append(field)
        field_diffs.append(
            {
                "field": field,
                "status": status,
                "expected": expected_value,
                "actual": candidate_value,
            }
        )

    extra_fields = sorted(str(key) for key in answer if key not in expected)
    passed = not missing and not mismatched
    detail = {
        "required_fields": [str(key) for key in expected],
        "missing_fields": missing,
        "mismatched_fields": mismatched,
        "extra_fields": extra_fields,
        "field_diffs": field_diffs,
    }
    return passed, detail


def diff_state_snapshots(before: Any, after: Any) -> dict[str, Any]:
    """Compare two offline state snapshots and report added, removed and changed fields.

    The helper is deterministic and operates on plain Python mappings; it does not
    run any code, call a model or access the network. Non-mapping snapshots are
    recorded as a miss reason rather than coerced into a dict.
    """
    if not isinstance(before, Mapping):
        return {"reason": "before_state_not_mapping"}
    if not isinstance(after, Mapping):
        return {"reason": "after_state_not_mapping"}

    before_keys = {str(key): key for key in before}
    after_keys = {str(key): key for key in after}
    added = sorted(after_keys.keys() - before_keys.keys())
    removed = sorted(before_keys.keys() - after_keys.keys())
    common = sorted(before_keys.keys() & after_keys.keys())

    changed: list[str] = []
    unchanged: list[str] = []
    field_diffs: list[dict[str, Any]] = []
    for field in common:
        before_value = before[before_keys[field]]
        after_value = after[after_keys[field]]
        if before_value != after_value:
            changed.append(field)
            field_diffs.append({"field": field, "before": before_value, "after": after_value})
        else:
            unchanged.append(field)

    return {
        "added": added,
        "removed": removed,
        "changed": changed,
        "unchanged": unchanged,
        "field_diffs": field_diffs,
    }


def grade_sample_answer(sample: Sample, answer: Any) -> GradeResult:
    answer_type = str(sample.expected.get("answer_type", ""))
    expected = sample.expected.get("answer")

    if answer_type == "exact_match":
        passed, detail = grade_exact_match(answer, expected)
    elif answer_type == "environment_state":
        passed, detail = grade_environment_state(answer, expected)
    else:
        raise ValueError(
            f"answer_type {answer_type!r} is not graded by grade_sample_answer; "
            "use score_rubric for rubric/trajectory samples"
        )

    return GradeResult(
        sample_id=sample.sample_id,
        answer_type=answer_type,
        score=1.0 if passed else 0.0,
        passed=passed,
        detail=detail,
    )
