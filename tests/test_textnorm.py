"""Direct offline tests for deterministic text normalization and overlap tools."""

from __future__ import annotations

from evaluators import textnorm


def test_normalize_prompt_lowercases_drops_punctuation_and_collapses_space() -> None:
    assert (
        textnorm.normalize_prompt("  Hello,  WORLD!!  Granit  Rocks  ")
        == "hello world granit rocks"
    )


def test_normalize_prompt_keeps_cjk_characters() -> None:
    normalized = textnorm.normalize_prompt("样本 A，匹配！")
    assert "样本" in normalized
    assert "匹配" in normalized
    # Fullwidth punctuation is removed while CJK tokens survive.
    assert "，" not in normalized


def test_prompt_tokens_split_nonempty_words() -> None:
    assert textnorm.prompt_tokens("The quick brown fox") == ["the", "quick", "brown", "fox"]
    assert textnorm.prompt_tokens("") == []


def test_prompt_fingerprint_is_stable_and_order_independent_of_case() -> None:
    a = textnorm.prompt_fingerprint("Granite is composed of quartz")
    b = textnorm.prompt_fingerprint("granite IS composed OF quartz")
    assert a == b
    assert len(a) == 16
    assert a != textnorm.prompt_fingerprint("A different question")


def test_jaccard_overlap_between_token_sequences() -> None:
    a = ["search", "verify", "calculate"]
    b = ["search", "verify", "lookup"]
    assert textnorm.jaccard(a, b) == 2 / 4
    assert textnorm.jaccard([], b) == 0.0
    assert textnorm.jaccard(a, []) == 0.0


def test_jaccard_identical_sequence_is_one() -> None:
    tokens = ["retrieve", "format"]
    assert textnorm.jaccard(tokens, list(tokens)) == 1.0


def test_normalize_answer_collapses_whitespace_and_lowercases() -> None:
    assert textnorm.normalize_answer("  Baking   Soda  ") == "baking soda"


def test_normalize_answer_handles_non_string_values() -> None:
    assert textnorm.normalize_answer(None) == ""
    assert textnorm.normalize_answer(42) == ""
    assert textnorm.normalize_answer(["list"]) == ""
