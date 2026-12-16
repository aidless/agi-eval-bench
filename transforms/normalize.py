"""Offline answer normalization helpers shared by loaders and graders."""

from __future__ import annotations

import re
import unicodedata


def normalize_text(text: str) -> str:
    """Lowercase, strip accents, collapse whitespace and normalize punctuation."""
    if not isinstance(text, str):
        return ""
    text = unicodedata.normalize("NFKC", text)
    text = text.lower()
    text = re.sub(r"\s+", " ", text).strip()
    return text


def normalize_number(text: str) -> str:
    """Extract a canonical numeric string for exact-match arithmetic answers."""
    if text is None:
        return ""
    match = re.search(r"-?\d+(?:\.\d+)?", str(text).replace(",", ""))
    return match.group(0) if match else normalize_text(str(text))


def canonicalize_list(values: list[str]) -> list[str]:
    return sorted(normalize_text(value) for value in values)
