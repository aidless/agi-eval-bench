"""Static versioning and reproducibility metadata for the offline benchmark.

The scoring pipeline contains no stochastic generator today. These constants
pin the fixed seed any future nondeterministic generator should use, and record
code and dataset versions in every report so a result can be traced back to a
specific sample set and code revision without relying on network access.
"""

from __future__ import annotations

from typing import Any, Optional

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


def reproducibility_metadata(
    model_version: Optional[str] = None,
    vcs_commit: Optional[str] = None,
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
    }
