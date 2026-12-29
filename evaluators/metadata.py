"""Static versioning and reproducibility metadata for the offline benchmark.

The scoring pipeline contains no stochastic generator today. These constants
pin the fixed seed any future nondeterministic generator should use, and record
code and dataset versions in every report so a result can be traced back to a
specific sample set and code revision without relying on network access.
"""

from __future__ import annotations

import hashlib
import json
from collections.abc import Sequence
from typing import Any

from .loader import Sample

# Evaluation code version; keep in sync with ``pyproject.toml``.
APP_VERSION = "0.1.0"

# Sample dataset version; recorded on every sample and in the report metadata.
SAMPLE_SET_VERSION = "1.1.0"

SOURCE = "benchmark-local-synthetic"
LICENSE = "CC-BY-4.0"

# Fixed seed for any generator added to the pipeline later. The current builder
# and demo outputs are already deterministic; the seed makes that choice
# explicit and keeps regeneration reproducible.
RANDOM_SEED = 20261217

# How to read the Wilson confidence intervals attached to offline reports.
# Kept as metadata (not a claim about runtime stability): intervals are local
# descriptive estimates computed from repeated run records, not production
# guarantees and not comparable across different sampling units.
INTERVAL_READING_RULE = (
    "Wilson intervals are descriptive offline estimates over repeated run records; "
    "do not read them as production stability. Compare two models only when the "
    "runs <= sample_size_note threshold, report the interval next to the point "
    "estimate, and treat overlapping or small-sample intervals as inconclusive."
)


def reproducibility_metadata(
    model_version: str | None = None,
    vcs_commit: str | None = None,
) -> dict[str, Any]:
    """Return the version/seed block attached to offline reports.

    ``model_version`` and ``vcs_commit`` identify the evaluated model and code
    revision. They are optional so the offline pipeline stays deterministic;
    missing values are recorded as ``None`` rather than inferred from a clock or
    runtime directory scan.
    """
    return {
        "code_version": APP_VERSION,
        "sample_set_version": SAMPLE_SET_VERSION,
        "source": SOURCE,
        "license": LICENSE,
        "seed": RANDOM_SEED,
        "model_version": model_version,
        "vcs_commit": vcs_commit,
        "interval_reading": INTERVAL_READING_RULE,
    }


def sample_fingerprint(sample: Sample) -> str:
    """Stable SHA-256 prefix for one sample, based on its substantive fields.

    The fingerprint excludes runtime-only metadata and the raw record copy so
    two serialized copies of the same sample hash identically.
    """
    payload = {
        "id": sample.sample_id,
        "version": sample.version,
        "domain": sample.domain,
        "task_type": sample.task_type,
        "difficulty": sample.difficulty,
        "prompt": sample.prompt,
        "context": sample.context,
        "expected": sample.expected,
        "rubric": sample.rubric,
        "trajectory_requirements": sample.trajectory_requirements,
        "cost_profile": sample.cost_profile,
    }
    encoded = json.dumps(payload, sort_keys=True, ensure_ascii=False).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()[:16]


def dataset_fingerprint(samples: Sequence[Sample]) -> str:
    """Order-independent dataset hash over per-sample fingerprints.

    Sorting by sample id makes the digest independent of file order, so a
    report can record which exact sample set produced a result without relying
    on a network lookup or a VCS scan.
    """
    digest = hashlib.sha256()
    for sample in sorted(samples, key=lambda item: item.sample_id):
        digest.update(sample_fingerprint(sample).encode("utf-8"))
    return digest.hexdigest()[:16]
