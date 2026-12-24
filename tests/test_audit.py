"""Sample audit: exact/near duplication, coverage, placeholder and rubric checks."""

from __future__ import annotations

import json
from pathlib import Path

from evaluators.audit import (
    audit_dataset,
    find_exact_duplicates,
    find_near_duplicate_answers,
    find_near_duplicates,
    jaccard,
    normalize_prompt,
    prompt_fingerprint,
)
from evaluators.loader import DOMAINS, load_jsonl

DATA = Path(__file__).resolve().parent.parent / "data" / "samples.jsonl"


def _row(
    sample_id: str,
    prompt: str,
    *,
    domain: str = "agency.tools",
    task_type: str = "qa",
    difficulty: str = "easy",
    answer: str = "x",
    answer_type: str = "exact_match",
    rubric: list[dict] | None = None,
    cost_profile: dict | None = None,
    trajectory: dict | None = None,
    context: list[str] | None = None,
    metadata: dict | None = None,
) -> dict:
    base_metadata = {"source": "test", "license": "CC-BY-4.0"}
    if metadata:
        base_metadata.update(metadata)
    return {
        "id": sample_id,
        "version": "1.0.0",
        "domain": domain,
        "task_type": task_type,
        "difficulty": difficulty,
        "prompt": prompt,
        "context": context or [],
        "resources": [],
        "expected": {"answer": answer, "answer_type": answer_type},
        "rubric": rubric
        or [
            {
                "id": f"{sample_id}-R1",
                "weight": 1.0,
                "predicate": "contains_all",
                "expected": [],
                "evidence": "Core concept appears in the answer.",
            }
        ],
        "trajectory_requirements": trajectory or {"min_steps": 0, "max_steps": 2},
        "metadata": base_metadata,
        "cost_profile": cost_profile or {"min_tokens": 10, "max_tokens": 100, "max_tool_calls": 2},
    }


def _write(tmp_path: Path, rows: list[dict]) -> Path:
    path = tmp_path / "samples.jsonl"
    path.write_text("\n".join(json.dumps(r) for r in rows) + "\n", encoding="utf-8")
    return path


def test_normalize_ignores_case_punctuation_and_whitespace() -> None:
    assert normalize_prompt("Hello, World!  A  B.") == "hello world a b"
    assert prompt_fingerprint("Hello, World!") == prompt_fingerprint("hello world")


def test_jaccard_basic() -> None:
    assert jaccard(["a", "b"], ["a", "b"]) == 1.0
    assert jaccard(["a"], ["b"]) == 0.0


def test_exact_duplicate_prompt_flagged(tmp_path: Path) -> None:
    rows = [
        _row("D-1", "Three trains depart station A at 09:00."),
        _row("D-2", "three trains depart station A at 09:00!"),
    ]
    samples = load_jsonl(_write(tmp_path, rows))
    groups = find_exact_duplicates(samples)
    assert len(groups) == 1
    assert set(groups[0].sample_ids) == {"D-1", "D-2"}
    audit = audit_dataset(samples)
    assert audit["error_count"] == 1
    assert any(i["code"] == "exact_duplicate_prompt" for i in audit["issues"])
    assert audit["passed"] is False


def test_near_duplicate_detected(tmp_path: Path) -> None:
    base = "the quick brown fox jumps over the lazy dog while the children play in the park"
    rows = [
        _row("N-1", base),
        _row("N-2", base.replace("park", "garden")),
    ]
    samples = load_jsonl(_write(tmp_path, rows))
    pairs = find_near_duplicates(samples, threshold=0.85)
    assert len(pairs) == 1
    assert pairs[0].sample_a == "N-1"
    assert pairs[0].sample_b == "N-2"
    audit = audit_dataset(samples)
    assert any(i["code"] == "near_duplicate_prompt" for i in audit["issues"])


def test_coverage_counts(tmp_path: Path) -> None:
    rows = [
        _row("C-1", "first distinct question", domain="reasoning.transfer", difficulty="easy"),
        _row("C-2", "second distinct question", domain="reasoning.transfer", difficulty="hard"),
        _row("C-3", "third distinct question", domain="agency.tools", difficulty="medium"),
    ]
    samples = load_jsonl(_write(tmp_path, rows))
    audit = audit_dataset(samples)
    cov = audit["coverage"]
    assert cov["total"] == 3
    assert cov["by_domain"]["reasoning.transfer"] == 2
    assert cov["by_difficulty"]["easy"] == 1
    assert cov["by_difficulty"]["hard"] == 1
    assert cov["by_difficulty"]["medium"] == 1


def test_placeholder_answer_flagged(tmp_path: Path) -> None:
    rows = [_row("P-1", "a distinct question", answer="kept_items", answer_type="rubric")]
    samples = load_jsonl(_write(tmp_path, rows))
    audit = audit_dataset(samples)
    assert any(i["code"] == "placeholder_answer" for i in audit["issues"])


def test_clean_dataset_passes_without_errors(tmp_path: Path) -> None:
    rows = [
        _row("Q-1", "What element has atomic number 6?", answer="carbon"),
        _row("Q-2", "Compute 12 plus 7.", answer="19"),
    ]
    samples = load_jsonl(_write(tmp_path, rows))
    audit = audit_dataset(samples)
    assert audit["error_count"] == 0
    assert audit["passed"] is True


def test_real_dataset_passes_audit_clean() -> None:
    samples = load_jsonl(DATA)
    audit = audit_dataset(samples)
    assert audit["error_count"] == 0, audit["issues"]
    assert audit["warning_count"] == 0, audit["issues"]
    assert audit["exact_duplicate_groups"] == []
    assert audit["near_duplicate_pairs"] == []


def test_duplicate_expected_answer_flagged(tmp_path: Path) -> None:
    rows = [
        _row("DA-1", "first distinct reasoning question", answer="supported"),
        _row("DA-2", "second distinct reasoning question", answer="supported"),
    ]
    samples = load_jsonl(_write(tmp_path, rows))
    audit = audit_dataset(samples)
    assert any(i["code"] == "duplicate_expected_answer" for i in audit["issues"])
    assert audit["duplicate_answer_groups"]


def test_near_duplicate_answer_detected(tmp_path: Path) -> None:
    rows = [
        _row(
            "NA-1",
            "first distinct validation question",
            answer="fetch extract validate record field",
        ),
        _row(
            "NA-2",
            "second distinct validation question",
            answer="fetch extract validate record value",
        ),
    ]
    samples = load_jsonl(_write(tmp_path, rows))
    pairs = find_near_duplicate_answers(samples, threshold=0.6)
    assert len(pairs) == 1
    assert {pairs[0].sample_a, pairs[0].sample_b} == {"NA-1", "NA-2"}


def test_exact_match_answer_leak_flagged_but_review_label_not(tmp_path: Path) -> None:
    rows = [
        _row("LK-1", "Which element has atomic number 6? The answer is carbon.", answer="carbon"),
        _row(
            "LK-2",
            "Review the recorded answer: Answer grounded or not grounded.",
            answer="grounded",
            answer_type="trajectory",
        ),
    ]
    samples = load_jsonl(_write(tmp_path, rows))
    audit = audit_dataset(samples)
    leak_ids = {
        sid
        for issue in audit["issues"]
        if issue["code"] == "answer_leak_in_prompt"
        for sid in issue["sample_ids"]
    }
    assert "LK-1" in leak_ids
    assert "LK-2" not in leak_ids


def test_invalid_held_out_flag_flagged(tmp_path: Path) -> None:
    rows = [
        _row(
            "HO-1",
            "a distinct held-out question",
            metadata={"held_out": "yes"},
        )
    ]
    samples = load_jsonl(_write(tmp_path, rows))
    audit = audit_dataset(samples)
    assert any(i["code"] == "held_out_flag_invalid" for i in audit["issues"])


def test_vacuous_rubric_flagged(tmp_path: Path) -> None:
    rows = [
        _row(
            "V-1",
            "a distinct question with a vacuous rubric",
            rubric=[
                {
                    "id": "V-1-R1",
                    "weight": 1.0,
                    "predicate": "contains_all",
                    "expected": [],
                    "evidence": "empty expected cannot judge anything",
                }
            ],
        )
    ]
    samples = load_jsonl(_write(tmp_path, rows))
    audit = audit_dataset(samples)
    assert any(i["code"] == "vacuous_rubric" for i in audit["issues"])


def test_committed_dataset_domain_balance_is_reported() -> None:
    samples = load_jsonl(DATA)
    audit = audit_dataset(samples)
    balance = audit["coverage"]["balance"]
    assert set(balance["counts"]) == set(DOMAINS)
    assert balance["balanced"] is True
    assert balance["ratio"] is not None
    assert balance["min"] >= 1


def test_non_string_answer_is_flagged_as_placeholder(tmp_path: Path) -> None:
    row = _row("P-NS-1", "a distinct question", answer=None)  # type: ignore[arg-type]
    samples = load_jsonl(_write(tmp_path, [row]))
    audit = audit_dataset(samples)
    assert any(i["code"] == "placeholder_answer" for i in audit["issues"])


def test_generic_boilerplate_rubric_flagged(tmp_path: Path) -> None:
    row = _row(
        "GR-1",
        "a distinct question with a generic rubric",
        rubric=[
            {
                "id": "GR-1-R1",
                "weight": 1.0,
                "predicate": "contains_any",
                "expected": ["context", "reference", "source"],
                "evidence": "Boilerplate rubric that cannot distinguish an answer.",
            }
        ],
    )
    samples = load_jsonl(_write(tmp_path, [row]))
    audit = audit_dataset(samples)
    assert any(i["code"] == "generic_rubric" for i in audit["issues"])


def test_missing_cost_profile_flagged(tmp_path: Path) -> None:
    row = _row("CP-1", "a distinct question without a cost profile")
    del row["cost_profile"]
    samples = load_jsonl(_write(tmp_path, [row]))
    audit = audit_dataset(samples)
    assert any(i["code"] == "missing_cost_profile" for i in audit["issues"])


def test_near_duplicate_answer_issue_emitted_by_audit(tmp_path: Path) -> None:
    rows = [
        _row(
            "NA-A",
            "first distinct validation question",
            answer="alpha beta gamma delta epsilon",
        ),
        _row(
            "NA-B",
            "second distinct validation question",
            answer="alpha beta gamma delta",
        ),
    ]
    samples = load_jsonl(_write(tmp_path, rows))
    audit = audit_dataset(samples)
    assert any(i["code"] == "near_duplicate_answer" for i in audit["issues"])


def test_empty_domain_emits_coverage_gap_warning(tmp_path: Path) -> None:
    rows = [
        _row("CG-1", "first agency tools question", domain="agency.tools"),
        _row("CG-2", "second agency tools question", domain="agency.tools"),
    ]
    samples = load_jsonl(_write(tmp_path, rows))
    audit = audit_dataset(samples)
    gap_codes = {i["code"] for i in audit["issues"]}
    assert "coverage_gap" in gap_codes


def test_skewed_domain_distribution_emits_imbalance_warning(tmp_path: Path) -> None:
    rows = [
        _row(f"IMB-{i}", f"distinct agency tools question number {i}", domain="agency.tools")
        for i in range(10)
    ]
    rows.append(_row("IMB-10", "single reasoning transfer question", domain="reasoning.transfer"))
    samples = load_jsonl(_write(tmp_path, rows))
    audit = audit_dataset(samples)
    assert any(i["code"] == "domain_imbalance" for i in audit["issues"])
