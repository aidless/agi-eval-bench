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

from .parsing import INVALID_ENUM, MISSING_FIELD, TYPE_ERROR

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

    domain = decision.get("decision_domain")
    if domain is not None and (not isinstance(domain, str) or not domain.strip()):
        errors.append("decision.decision_domain must be a non-empty string when provided")

    return errors


def normalize_choice(candidate: Any) -> str | None:
    """Extract the chosen option id from a candidate answer.

    Accepts a plain string id, or a mapping with one of ``choice`` / ``option``
    / ``selected`` / ``selected_option``. Returns None when no usable id.
    """
    choice, _ = extract_choice(candidate)
    return choice


def extract_choice(candidate: Any) -> tuple[str | None, str | None]:
    """Return ``(choice, error_category)`` for a candidate answer."""
    if isinstance(candidate, str):
        if candidate.strip():
            return candidate.strip(), None
        return None, MISSING_FIELD
    if isinstance(candidate, Mapping):
        for key in _CHOICE_KEYS:
            if key not in candidate or candidate.get(key) is None:
                continue
            value = candidate.get(key)
            if isinstance(value, str) and value.strip():
                return value.strip(), None
            return None, TYPE_ERROR
        return None, MISSING_FIELD
    if candidate is None:
        return None, MISSING_FIELD
    return None, TYPE_ERROR


def score_decision(decision: Mapping[str, Any], candidate: Any) -> dict[str, Any]:
    """Score one candidate choice against the decision block.

    Valid, parseable choices produce ``status`` ``correct`` or ``wrong``.
    Invalid blocks, missing/type-invalid candidates and out-of-enum choices
    are low-confidence parser/contract failures and are marked
    ``uncertain`` rather than forced to a binary verdict. They never raise.
    """
    errors = validate_decision_block(decision)
    decision_type = decision.get("decision_type") if isinstance(decision, Mapping) else None
    decision_domain = _decision_domain(decision)
    if errors:
        return {
            "correct": None,
            "status": "uncertain",
            "chosen": None,
            "expected": None,
            "decision_type": decision_type,
            "decision_domain": decision_domain,
            "reason": "invalid_decision_block",
            "error_category": "invalid_structure",
            "errors": errors,
        }

    expected = decision["correct_option"]
    chosen, error_category = extract_choice(candidate)
    if chosen is None:
        return {
            "correct": None,
            "status": "uncertain",
            "chosen": None,
            "expected": expected,
            "decision_type": decision_type,
            "decision_domain": decision_domain,
            "reason": "missing_or_unparseable_choice",
            "error_category": error_category or MISSING_FIELD,
        }

    option_ids = {option["id"] for option in decision["options"]}
    if chosen not in option_ids:
        return {
            "correct": None,
            "status": "uncertain",
            "chosen": chosen,
            "expected": expected,
            "decision_type": decision_type,
            "decision_domain": decision_domain,
            "reason": "unknown_option",
            "error_category": INVALID_ENUM,
        }

    correct = chosen == expected
    return {
        "correct": correct,
        "status": "correct" if correct else "wrong",
        "chosen": chosen,
        "expected": expected,
        "decision_type": decision_type,
        "decision_domain": decision_domain,
        "reason": "correct" if correct else "wrong",
    }


def _decision_domain(decision: Any) -> str | None:
    """Return the free-form decision domain label, or None when absent/blank."""
    if not isinstance(decision, Mapping):
        return None
    domain = decision.get("decision_domain")
    if isinstance(domain, str) and domain.strip():
        return domain.strip()
    return None


def _bucket() -> dict[str, int]:
    return {"total": 0, "correct": 0, "wrong": 0, "uncertain": 0}


def _summarize_buckets(buckets: Mapping[str, Mapping[str, int]]) -> dict[str, dict[str, Any]]:
    summary: dict[str, dict[str, Any]] = {}
    for key in sorted(buckets):
        bucket = buckets[key]
        decidable = bucket["correct"] + bucket["wrong"]
        summary[key] = {
            "total": bucket["total"],
            "correct": bucket["correct"],
            "wrong": bucket["wrong"],
            "uncertain": bucket["uncertain"],
            "decidable": decidable,
            "accuracy": (round(bucket["correct"] / decidable, 4) if decidable else None),
        }
    return summary


def _record_status(record: Mapping[str, Any]) -> str:
    status = record.get("status")
    if status in {"correct", "wrong", "uncertain"}:
        return status
    correct = record.get("correct")
    if correct is True:
        return "correct"
    if correct is False:
        return "wrong"
    return "uncertain"


def aggregate_decision_accuracy(records: Sequence[Mapping[str, Any]]) -> dict[str, Any]:
    """Aggregate decision scores while keeping uncertain parser failures separate.

    Accuracy is computed over decidable records only. ``uncertain`` records are
    still counted in ``total`` and reported explicitly so malformed contracts
    or unparseable candidates do not silently become false negatives.
    """
    total = 0
    correct = 0
    wrong = 0
    uncertain = 0
    by_type: dict[str, dict[str, int]] = {}
    by_domain: dict[str, dict[str, int]] = {}

    for record in records:
        total += 1
        status = _record_status(record)
        if status == "correct":
            correct += 1
        elif status == "wrong":
            wrong += 1
        else:
            uncertain += 1

        decision_type = record.get("decision_type") or "unspecified"
        bucket = by_type.setdefault(decision_type, _bucket())
        bucket["total"] += 1
        bucket[status] += 1

        domain = record.get("decision_domain")
        domain_key = domain if isinstance(domain, str) and domain.strip() else "unspecified"
        domain_bucket = by_domain.setdefault(domain_key, _bucket())
        domain_bucket["total"] += 1
        domain_bucket[status] += 1

    decidable = correct + wrong
    return {
        "total": total,
        "decidable": decidable,
        "correct": correct,
        "wrong": wrong,
        "uncertain": uncertain,
        "accuracy": round(correct / decidable, 4) if decidable else None,
        "by_type": _summarize_buckets(by_type),
        "by_domain": _summarize_buckets(by_domain),
    }
