"""Deterministic text normalization shared by duplication and contamination checks.

The normalizer is dependency-free and offline: lowercasing, punctuation removal,
whitespace collapse and token overlap only. It does not stem, translate or call a
model, so results are reproducible in CI.
"""

from __future__ import annotations

import hashlib
import re
from collections.abc import Sequence
from typing import Any

_PUNCT_RE = re.compile(r"[^a-z0-9\u4e00-\u9fff]+")


def normalize_prompt(text: str) -> str:
    """Lowercase, drop punctuation, collapse whitespace; keep CJK characters."""
    return _PUNCT_RE.sub(" ", text.lower()).strip()


def prompt_tokens(text: str) -> list[str]:
    return [tok for tok in normalize_prompt(text).split() if tok]


def prompt_fingerprint(text: str) -> str:
    return hashlib.sha1(normalize_prompt(text).encode("utf-8")).hexdigest()[:16]


def jaccard(a: Sequence[str], b: Sequence[str]) -> float:
    sa, sb = set(a), set(b)
    if not sa or not sb:
        return 0.0
    return len(sa & sb) / len(sa | sb)


def normalize_answer(value: Any) -> str:
    """Normalize a string expected answer for repetition / leakage comparison."""
    if not isinstance(value, str):
        return ""
    return " ".join(value.lower().split())
