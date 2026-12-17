"""Offline sample-dataset audit: duplication, coverage, rubric and cost completeness.

Deterministic, dependency-free, no network and no model. Used by the pytest gate
and the CLI to catch repeated prompts, placeholder answers and coverage gaps
before a dataset is used for evaluation.

Severity:
- error:    blocks the dataset (exact duplicate prompts).
- warning:  should be cleaned up but does not block (near duplicates, placeholder
            answers, generic rubric, missing cost profile, coverage gaps).
"""

from __future__ import annotations

import re
from collections import Counter, defaultdict
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from typing import Any

from .contamination import compare_with_external_items
from .loader import DIFFICULTIES, DOMAINS, Sample
from .textnorm import (
    jaccard,
    normalize_answer,
    normalize_prompt,
    prompt_fingerprint,
    prompt_tokens,
)

_SNAKE_LABEL_RE = re.compile(r"^[a-z]+(?:_[a-z0-9]+)+$")
_BOILERPLATE_EXPECTED = {"context", "reference", "source"}


@dataclass(frozen=True)
class DuplicateGroup:
    fingerprint: str
    sample_ids: tuple[str, ...]
    prompt_preview: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "fingerprint": self.fingerprint,
            "sample_ids": list(self.sample_ids),
            "prompt_preview": self.prompt_preview,
        }


@dataclass(frozen=True)
class NearDuplicatePair:
    sample_a: str
    sample_b: str
    similarity: float

    def to_dict(self) -> dict[str, Any]:
        return {
            "sample_a": self.sample_a,
            "sample_b": self.sample_b,
            "similarity": round(self.similarity, 4),
        }


def find_exact_duplicates(samples: Iterable[Sample]) -> list[DuplicateGroup]:
    groups: dict[str, list[Sample]] = defaultdict(list)
    for sample in samples:
        groups[prompt_fingerprint(sample.prompt)].append(sample)
    result: list[DuplicateGroup] = []
    for fingerprint, members in groups.items():
        if len(members) > 1:
            preview = members[0].prompt.strip()
            if len(preview) > 120:
                preview = preview[:117] + "..."
            result.append(
                DuplicateGroup(
                    fingerprint=fingerprint,
                    sample_ids=tuple(s.sample_id for s in members),
                    prompt_preview=preview,
                )
            )
    return result


def find_near_duplicates(
    samples: Sequence[Sample], threshold: float = 0.85
) -> list[NearDuplicatePair]:
    tokens = {s.sample_id: prompt_tokens(s.prompt) for s in samples}
    pairs: list[NearDuplicatePair] = []
    for i in range(len(samples)):
        for j in range(i + 1, len(samples)):
            a, b = samples[i], samples[j]
            if prompt_fingerprint(a.prompt) == prompt_fingerprint(b.prompt):
                continue  # exact duplicates are reported separately
            sim = jaccard(tokens[a.sample_id], tokens[b.sample_id])
            if sim >= threshold:
                pairs.append(NearDuplicatePair(a.sample_id, b.sample_id, sim))
    pairs.sort(key=lambda p: p.similarity, reverse=True)
    return pairs


def is_placeholder_answer(sample: Sample) -> bool:
    answer = sample.expected.get("answer")
    if not isinstance(answer, str) or not answer.strip():
        return True
    return bool(_SNAKE_LABEL_RE.match(answer.strip()))


def has_generic_rubric(sample: Sample) -> bool:
    for check in sample.rubric:
        if check.get("predicate") == "contains_any":
            expected = set(check.get("expected", []))
            if expected == _BOILERPLATE_EXPECTED:
                return True
    return False


def has_vacuous_rubric(sample: Sample) -> bool:
    """A rubric check that cannot distinguish any answer: empty expected list
    for contains_* predicates, or an empty exact_match target."""
    for check in sample.rubric:
        predicate = check.get("predicate", "exact_match")
        expected = check.get("expected")
        if (
            predicate in {"contains_all", "contains_any"}
            and (not isinstance(expected, list) or not expected)
        ) or (
            predicate == "exact_match"
            and (expected is None or (isinstance(expected, str) and not expected.strip()))
        ):
            return True
    return False


def find_duplicate_answers(samples: Sequence[Sample]) -> list[tuple[str, tuple[str, ...]]]:
    """Groups of samples sharing the same normalized expected answer.

    Repeated answers across distinct prompts are a leakage / overfitting signal:
    the grader cannot tell whether the model solved the task or memorized a
    shared label. Short or non-string answers are excluded.
    """
    groups: dict[str, list[str]] = defaultdict(list)
    for sample in samples:
        answer = normalize_answer(sample.expected.get("answer"))
        if len(answer) >= 2:
            groups[answer].append(sample.sample_id)
    return [(answer, tuple(ids)) for answer, ids in groups.items() if len(ids) > 1]


def find_near_duplicate_answers(
    samples: Sequence[Sample], threshold: float = 0.8
) -> list[NearDuplicatePair]:
    """Token-overlap pairs of expected answers that are not exact duplicates.

    Near-identical answers across different prompts can indicate template
    reuse or label memorization; the warning keeps the signal separate from
    exact duplicate answer groups.
    """
    rows: list[tuple[str, list[str]]] = []
    for sample in samples:
        answer_tokens = normalize_answer(sample.expected.get("answer")).split()
        if len(answer_tokens) >= 2:
            rows.append((sample.sample_id, answer_tokens))

    pairs: list[NearDuplicatePair] = []
    for i in range(len(rows)):
        for j in range(i + 1, len(rows)):
            id_a, tokens_a = rows[i]
            id_b, tokens_b = rows[j]
            sim = jaccard(tokens_a, tokens_b)
            if sim >= threshold:
                pairs.append(NearDuplicatePair(id_a, id_b, sim))
    pairs.sort(key=lambda p: p.similarity, reverse=True)
    return pairs


def answer_leaks_in_prompt(sample: Sample) -> bool:
    """True when an exact-match answer appears verbatim in its own prompt.

    Review-style rubric / trajectory tasks legitimately mention allowed labels
    in the instruction (e.g. "Answer grounded or not grounded"), so the check
    applies to ``exact_match`` answers only.
    """
    if sample.expected.get("answer_type") != "exact_match":
        return False
    answer = normalize_answer(sample.expected.get("answer"))
    if len(answer) < 2:
        return False
    return answer in normalize_prompt(sample.prompt)


def invalid_held_out_flag(sample: Sample) -> bool:
    """A present ``metadata.held_out`` flag must be a real boolean; missing is OK."""
    if "held_out" not in sample.metadata:
        return False
    return not isinstance(sample.metadata["held_out"], bool)


def domain_balance(samples: Sequence[Sample], ratio_threshold: float = 5.0) -> dict[str, Any]:
    """Deterministic domain distribution summary.

    Reports per-domain counts, the max/min ratio, the mean count and domains
    below half the mean. ``balanced`` is False when the present-domain ratio
    exceeds ``ratio_threshold``; empty domains are reported separately as
    coverage gaps rather than balance warnings.
    """
    by_domain = Counter(s.domain for s in samples)
    present = [count for count in by_domain.values() if count > 0]
    min_count = min(present) if present else 0
    max_count = max(present) if present else 0
    mean_count = sum(present) / len(present) if present else 0.0
    ratio = round(max_count / min_count, 3) if min_count > 0 else None
    underrepresented = sorted(
        domain for domain, count in by_domain.items() if count < mean_count * 0.5
    )
    return {
        "counts": dict(sorted(by_domain.items())),
        "min": min_count,
        "max": max_count,
        "mean": round(mean_count, 3),
        "ratio": ratio,
        "underrepresented": underrepresented,
        "balanced": ratio is None or ratio <= ratio_threshold,
    }


def coverage(samples: Sequence[Sample]) -> dict[str, Any]:
    by_domain = Counter(s.domain for s in samples)
    by_difficulty = Counter(s.difficulty for s in samples)
    by_task_type = Counter(s.task_type for s in samples)
    by_answer_type = Counter(str(s.expected.get("answer_type")) for s in samples)
    return {
        "total": len(samples),
        "by_domain": dict(sorted(by_domain.items())),
        "by_difficulty": dict(sorted(by_difficulty.items())),
        "by_task_type": dict(sorted(by_task_type.items())),
        "by_answer_type": dict(sorted(by_answer_type.items())),
        "with_cost_profile": sum(1 for s in samples if s.cost_profile),
        "with_context": sum(1 for s in samples if s.context),
        "held_out_flagged": sum(1 for s in samples if s.metadata.get("held_out") is True),
        "agent_task_count": sum(1 for s in samples if s.task_type == "agent_task"),
        "rubric_weight_total": round(sum(float(c["weight"]) for s in samples for c in s.rubric), 3),
        "balance": domain_balance(samples),
    }


def audit_dataset(
    samples: Sequence[Sample],
    near_threshold: float = 0.85,
    external_items: Sequence[dict[str, Any]] | None = None,
    external_answer_threshold: float = 0.8,
) -> dict[str, Any]:
    issues: list[dict[str, Any]] = []
    external_items = list(external_items or [])

    exact_groups = find_exact_duplicates(samples)
    for group in exact_groups:
        issues.append(
            {
                "severity": "error",
                "code": "exact_duplicate_prompt",
                "message": f"同一 prompt 出现 {len(group.sample_ids)} 次: {', '.join(group.sample_ids)}",
                "sample_ids": list(group.sample_ids),
            }
        )

    near_pairs = find_near_duplicates(samples, near_threshold)
    for pair in near_pairs:
        issues.append(
            {
                "severity": "warning",
                "code": "near_duplicate_prompt",
                "message": f"近重复 prompt: {pair.sample_a} ~ {pair.sample_b} (Jaccard {pair.similarity:.2f})",
                "sample_ids": [pair.sample_a, pair.sample_b],
            }
        )

    for sample in samples:
        if is_placeholder_answer(sample):
            issues.append(
                {
                    "severity": "warning",
                    "code": "placeholder_answer",
                    "message": f"{sample.sample_id} 的 expected.answer 是占位标签，不是可判定答案",
                    "sample_ids": [sample.sample_id],
                }
            )
        if not sample.cost_profile:
            issues.append(
                {
                    "severity": "warning",
                    "code": "missing_cost_profile",
                    "message": f"{sample.sample_id} 缺少 cost_profile（token/工具调用/耗时预算）",
                    "sample_ids": [sample.sample_id],
                }
            )
        if has_generic_rubric(sample):
            issues.append(
                {
                    "severity": "warning",
                    "code": "generic_rubric",
                    "message": f"{sample.sample_id} 含通用占位 rubric（context/reference/source），需替换为可判定检查",
                    "sample_ids": [sample.sample_id],
                }
            )
        if has_vacuous_rubric(sample):
            issues.append(
                {
                    "severity": "warning",
                    "code": "vacuous_rubric",
                    "message": f"{sample.sample_id} 含空 expected 的 rubric 检查，无法区分答案，需补具体判定条件",
                    "sample_ids": [sample.sample_id],
                }
            )
        if answer_leaks_in_prompt(sample):
            issues.append(
                {
                    "severity": "warning",
                    "code": "answer_leak_in_prompt",
                    "message": f"{sample.sample_id} 的 exact_match 答案直接出现在 prompt 中，存在答案泄漏",
                    "sample_ids": [sample.sample_id],
                }
            )
        if invalid_held_out_flag(sample):
            issues.append(
                {
                    "severity": "warning",
                    "code": "held_out_flag_invalid",
                    "message": f"{sample.sample_id} 的 metadata.held_out 必须是布尔值，缺失则不标记",
                    "sample_ids": [sample.sample_id],
                }
            )

    near_answer_pairs = find_near_duplicate_answers(samples)
    for pair in near_answer_pairs:
        issues.append(
            {
                "severity": "warning",
                "code": "near_duplicate_answer",
                "message": f"近重复 expected 答案: {pair.sample_a} ~ {pair.sample_b} (Jaccard {pair.similarity:.2f})",
                "sample_ids": [pair.sample_a, pair.sample_b],
            }
        )

    duplicate_answers = find_duplicate_answers(samples)
    for answer, ids in duplicate_answers:
        issues.append(
            {
                "severity": "warning",
                "code": "duplicate_expected_answer",
                "message": f"相同答案 {answer!r} 出现在多个样本: {', '.join(ids)}",
                "sample_ids": list(ids),
            }
        )

    contamination_matches: list[dict[str, Any]] = []
    if external_items:
        contamination_results = compare_with_external_items(
            samples,
            external_items,
            prompt_threshold=near_threshold,
            answer_threshold=external_answer_threshold,
        )
        contamination_matches = [match.to_dict() for match in contamination_results]
        for match in contamination_results:
            exact = match.match_type.endswith("_exact")
            issues.append(
                {
                    "severity": "error" if exact else "warning",
                    "code": match.match_type,
                    "message": (
                        f"{match.local_id} 与外部基准 {match.benchmark}/{match.external_id} "
                        f"存在 {match.match_type} 重叠 (Jaccard {match.similarity:.2f})"
                    ),
                    "sample_ids": [match.local_id, match.external_id],
                }
            )

    cov = coverage(samples)
    for domain in DOMAINS:
        if cov["by_domain"].get(domain, 0) == 0:
            issues.append(
                {
                    "severity": "warning",
                    "code": "coverage_gap",
                    "message": f"领域 {domain} 没有样本",
                    "sample_ids": [],
                }
            )
    for difficulty in DIFFICULTIES:
        if cov["by_difficulty"].get(difficulty, 0) == 0:
            issues.append(
                {
                    "severity": "warning",
                    "code": "coverage_gap",
                    "message": f"难度 {difficulty} 没有样本",
                    "sample_ids": [],
                }
            )

    balance = cov["balance"]
    if not balance["balanced"]:
        issues.append(
            {
                "severity": "warning",
                "code": "domain_imbalance",
                "message": (
                    f"领域分布失衡: max/min 比例 {balance['ratio']} 超过阈值; "
                    f"偏少领域: {', '.join(balance['underrepresented']) or '无'}"
                ),
                "sample_ids": [],
            }
        )

    errors = [i for i in issues if i["severity"] == "error"]
    warnings = [i for i in issues if i["severity"] == "warning"]
    return {
        "total": len(samples),
        "passed": not errors,
        "error_count": len(errors),
        "warning_count": len(warnings),
        "exact_duplicate_groups": [g.to_dict() for g in exact_groups],
        "near_duplicate_pairs": [p.to_dict() for p in near_pairs],
        "duplicate_answer_groups": [
            {"answer": answer, "sample_ids": list(ids)} for answer, ids in duplicate_answers
        ],
        "near_duplicate_answer_pairs": [p.to_dict() for p in near_answer_pairs],
        "contamination_matches": contamination_matches,
        "contamination_exact_count": sum(
            1 for match in contamination_matches if match["match_type"].endswith("_exact")
        ),
        "contamination_near_count": sum(
            1 for match in contamination_matches if match["match_type"].endswith("_near")
        ),
        "coverage": cov,
        "issues": issues,
    }
