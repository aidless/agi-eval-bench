"""Direct offline tests for shared answer/list normalization transforms."""

from __future__ import annotations

from transforms.normalize import canonicalize_list, normalize_number, normalize_text


def test_normalize_text_nfkc_lowercases_and_collapses_whitespace() -> None:
    assert normalize_text("  Café   au  Lait  ") == "café au lait"
    # Non-string input falls back to empty string rather than raising.
    assert normalize_text(None) == ""


def test_normalize_number_strips_commas_and_extracts_canonical_numeric_string() -> None:
    assert normalize_number("1,234.50") == "1234.50"
    assert normalize_number("Answer: 42 km") == "42"
    assert normalize_number("-7.5 units") == "-7.5"


def test_normalize_number_falls_back_to_text_when_no_number() -> None:
    assert normalize_number("carbon") == "carbon"
    assert normalize_number(None) == ""


def test_canonicalize_list_normalizes_and_sorts_values() -> None:
    values = ["Beta", "alpha", "Beta", "  Gamma "]
    assert canonicalize_list(values) == ["alpha", "beta", "beta", "gamma"]
