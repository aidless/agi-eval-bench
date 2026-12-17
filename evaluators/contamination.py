"""Offline contamination comparison against permitted external benchmark copies.

The registry stores benchmark provenance, license and scoring metadata only. This
module compares local evaluation samples with an external benchmark item list that
the caller supplies from a permitted local copy or runtime record. It never
downloads questions, redistributes restricted benchmark items, or calls a model.

Match signals:
- exact prompt / answer overlap: likely copied benchmark item or memorized answer;
- near prompt / answer overlap: high token reuse that should be reviewed before
  the local sample set is treated as held-out.

Comparison boundary: token-overlap signals are review heuristics only; they do
not determine license compliance, memorization, or benchmark validity. Restricted
benchmark questions must never be copied into `registry/` or `data/`; the
registry stores provenance, license and scoring metadata only.

Extension notes (future offline similarity hooks, keep deterministic and
network-free): local BM25 or locally generated embeddings may rank candidates
before the deterministic Jaccard/fingerprint score; new normalization layers
belong in `textnorm.py`; embeddings must run locally and must not call an
external model service. Overlap matches remain review signals, not legal or
validity determinations.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any

from .loader import Sample
from .textnorm import (
    jaccard,
    normalize_answer,
    prompt_fingerprint,
    prompt_tokens,
)


@dataclass(frozen=True)
class ContaminationMatch:
    local_id: str
    external_id: str
    benchmark: str
    match_type: str
    similarity: float
    local_preview: str
    external_preview: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "local_id": self.local_id,
            "external_id": self.external_id,
            "benchmark": self.benchmark,
            "match_type": self.match_type,
            "similarity": round(self.similarity, 4),
            "local_preview": self.local_preview,
            "external_preview": self.external_preview,
        }


def _preview(text: str, limit: int = 120) -> str:
    value = " ".join(text.strip().split())
    if len(value) > limit:
        value = value[: limit - 3] + "..."
    return value


def _external_row(record: dict[str, Any], index: int) -> dict[str, Any]:
    if not isinstance(record, dict):
        raise ValueError(f"external benchmark record {index}: entry must be an object")
    external_id = str(record.get("id") or record.get("item_id") or f"EXT-{index:05d}")
    prompt = record.get("prompt") or record.get("question")
    if not isinstance(prompt, str) or not prompt.strip():
        raise ValueError(
            f"external benchmark record {external_id}: missing non-empty `prompt` or `question`"
        )
    benchmark = str(record.get("benchmark") or record.get("family") or "external")
    answer = record.get("answer")
    return {
        "id": external_id,
        "benchmark": benchmark,
        "prompt": prompt,
        "answer": normalize_answer(answer),
        "prompt_tokens": prompt_tokens(prompt),
        "prompt_fingerprint": prompt_fingerprint(prompt),
    }


def compare_with_external_items(
    samples: Sequence[Sample],
    external_items: Sequence[dict[str, Any]],
    *,
    prompt_threshold: float = 0.85,
    answer_threshold: float = 0.8,
) -> list[ContaminationMatch]:
    """Compare local samples with external benchmark records.

    ``external_items`` may use generic adapter fields: ``id``, ``benchmark`` or
    ``family``, ``prompt``/``question`` and ``answer``.
    """
    external_rows = [_external_row(record, index) for index, record in enumerate(external_items)]
    matches: list[ContaminationMatch] = []

    for sample in samples:
        local_prompt_tokens = prompt_tokens(sample.prompt)
        local_prompt_fingerprint = prompt_fingerprint(sample.prompt)
        local_answer = normalize_answer(sample.expected.get("answer"))
        local_preview = _preview(sample.prompt)

        for external in external_rows:
            if local_prompt_fingerprint == external["prompt_fingerprint"]:
                matches.append(
                    ContaminationMatch(
                        local_id=sample.sample_id,
                        external_id=external["id"],
                        benchmark=external["benchmark"],
                        match_type="external_prompt_exact",
                        similarity=1.0,
                        local_preview=local_preview,
                        external_preview=_preview(external["prompt"]),
                    )
                )
            else:
                prompt_sim = jaccard(local_prompt_tokens, external["prompt_tokens"])
                if prompt_sim >= prompt_threshold:
                    matches.append(
                        ContaminationMatch(
                            local_id=sample.sample_id,
                            external_id=external["id"],
                            benchmark=external["benchmark"],
                            match_type="external_prompt_near",
                            similarity=prompt_sim,
                            local_preview=local_preview,
                            external_preview=_preview(external["prompt"]),
                        )
                    )

            if local_answer and external["answer"]:
                if local_answer == external["answer"]:
                    matches.append(
                        ContaminationMatch(
                            local_id=sample.sample_id,
                            external_id=external["id"],
                            benchmark=external["benchmark"],
                            match_type="external_answer_exact",
                            similarity=1.0,
                            local_preview=local_preview,
                            external_preview=_preview(external["prompt"]),
                        )
                    )
                else:
                    answer_sim = jaccard(local_answer.split(), external["answer"].split())
                    if answer_sim >= answer_threshold:
                        matches.append(
                            ContaminationMatch(
                                local_id=sample.sample_id,
                                external_id=external["id"],
                                benchmark=external["benchmark"],
                                match_type="external_answer_near",
                                similarity=answer_sim,
                                local_preview=local_preview,
                                external_preview=_preview(external["prompt"]),
                            )
                        )

    matches.sort(
        key=lambda match: (
            match.match_type,
            -match.similarity,
            match.local_id,
            match.external_id,
        )
    )
    return matches
