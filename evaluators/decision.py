"""Offline candidate-decision scoring for choice / binary / score samples.

A decision sample carries an optional ``decision`` block on the sample:

    {
      "decision_type": "choice" | "binary" | "score",
      "options": [{"id": "a", "text": "..."}, ...],
      "correct_option": "a",
      "decision_domain": "tool_selection"   # optional, free-form label
    }

The candidate answer is the selected option id (string) or a mapping carrying
the choice under ``choice`` / ``option`` / ``selected``. All comparisons are
deterministic plain-Python; there is no LLM judge and no network access.

This module only scores the explicit decision block. It does not infer a
decision from free-form text and does not run any candidate code.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any

DECISION_TYPES = {"choice", "binary", "score"}

# Accepted keys for the chosen option id when the candidate is a mapping.
_CHOICE_KEYS = ("choice", "option", "selected", "selected_option")


def validate_decision_block(decision: Any) -> list[str]:
    """Return a list of validation errors; empty list means valid.

    Checks: dict shape, known decision_type, non-empty options with unique
    string ids, correct_option present in options, and binary has exactly two
    options. Does not raise so callers can collect all problems.
    """
    errors: list[str] = []
    if not isinstance(decision, Mapping):
        return ["decision block must be an object"]

    decision_type = decision.get("decision_type")
    if decision_type not in DECISION_TYPES:
        errors.append(
            f"decision_type must be one of {sorted(DECISION_TYPES)}, got {decision_type!r}"
        )

    options = decision.get("options")
    if not isinstance(options, list) or not options:
        errors.append("decision.options must be a non-empty list")
        return errors

    option_ids: list[str] = []
    for index, option in enumerate(options):
        if not isinstance(option, Mapping):
            errors.append(f"decision.options[{index}] must be an object")
            continue
        option_id = option.get("id")
        text = option.get("text")
        if not isinstance(option_id, str) or not option_id.strip():
            errors.append(f"decision.options[{index}].id must be a non-empty string")
        else:
            option_ids.append(option_id)
        if not isinstance(text, str) or not text.strip():
            errors.append(f"decision.options[{index}].text must be a non-empty string")

    if len(option_ids) != len(set(option_ids)):
        errors.append("decision.options ids must be unique")

    correct_option = decision.get("correct_option")
    if not isinstance(correct_option, str) or not correct_option.strip():
        errors.append("decision.correct_option must be a non-empty string")
    elif option_ids and correct_option not in option_ids:
        errors.append(
            f"decision.correct_option {correct_option!r} is not among option ids {option_ids}"
        )

    if decision_type == "binary" and len(options) != 2:
        errors.append("binary decision must have exactly 2 options")

    return errors


def normalize_choice(candidate: Any) -> str | None:
    """Extract the chosen option id from a candidate answer.

    Accepts a plain string id, or a mapping with one of ``choice`` / ``option``
    / ``selected`` / ``selected_option``. Returns None when no usable id.
    """
    if isinstance(candidate, str) and candidate.strip():
        return candidate.strip()
    if isinstance(candidate, Mapping):
        for key in _CHOICE_KEYS:
            value = candidate.get(key)
            if isinstance(value, str) and value.strip():
                return value.strip()
    return None


def score_decision(decision: Mapping[str, Any], candidate: Any) -> dict[str, Any]:
    """Score one candidate choice against the decision block.

    Returns a deterministic detail dict with ``correct``, ``chosen``,
    ``expected``, ``decision_type`` and ``reason``. Invalid blocks and
    unparseable candidates are scored as incorrect with an explicit reason;
    they never raise.
    """
    errors = validate_decision_block(decision)
    decision_type = decision.get("decision_type") if isinstance(decision, Mapping) else None
    if errors:
        return {
            "correct": False,
            "chosen": None,
            "expected": None,
            "decision_type": decision_type,
            "reason": "invalid_decision_block",
            "errors": errors,
        }

    expected = decision["correct_option"]
    chosen = normalize_choice(candidate)
    if chosen is None:
        return {
            "correct": False,
            "chosen": None,
            "expected": expected,
            "decision_type": decision_type,
            "reason": "missing_or_unparseable_choice",
        }

    option_ids = {option["id"] for option in decision["options"]}
    if chosen not in option_ids:
        return {
            "correct": False,
            "chosen": chosen,
            "expected": expected,
            "decision_type": decision_type,
            "reason": "unknown_option",
        }

    correct = chosen == expected
    return {
        "correct": correct,
        "chosen": chosen,
        "expected": expected,
        "decision_type": decision_type,
        "reason": "correct" if correct else "wrong",
    }


def aggregate_decision_accuracy(records: Sequence[Mapping[str, Any]]) -> dict[str, Any]:
    """Aggregate per-sample decision scores into overall and per-type accuracy.

    ``records`` are the score dicts returned by :func:`score_decision` (or any
    mapping with ``correct`` and ``decision_type``). Empty input returns
    ``accuracy = None``; per-type buckets only include types that appear.
    """
    total = 0
    correct = 0
    by_type: dict[str, dict[str, int]] = {}
    for record in records:
        total += 1
        is_correct = bool(record.get("correct"))
        if is_correct:
            correct += 1
        decision_type = record.get("decision_type") or "unspecified"
        bucket = by_type.setdefault(decision_type, {"total": 0, "correct": 0})
        bucket["total"] += 1
        if is_correct:
            bucket["correct"] += 1

    by_type_summary: dict[str, dict[str, Any]] = {}
    for decision_type, bucket in sorted(by_type.items()):
        by_type_summary[decision_type] = {
            "total": bucket["total"],
            "correct": bucket["correct"],
            "accuracy": round(bucket["correct"] / bucket["total"], 4) if bucket["total"] else None,
        }

    return {
        "total": total,
        "correct": correct,
        "accuracy": round(correct / total, 4) if total else None,
        "by_type": by_type_summary,
    }
