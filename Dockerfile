# syntax=docker/dockerfile:1
# Minimal offline test-runner image for agi-eval-bench.
#
# The container only runs the existing pytest gate, ruff checks and the local
# CLI on committed fixtures. It does not serve a network API, run a model,
# fetch benchmark datasets or store secrets. Boundaries and commands are
# documented in docs/container-boundary.md.

FROM python:3.10-slim

WORKDIR /app

# Copy project metadata first, then the source trees needed by the offline gate.
COPY pyproject.toml ./
COPY evaluators ./evaluators
COPY transforms ./transforms
COPY schema ./schema
COPY registry ./registry
COPY data ./data
COPY scripts ./scripts
COPY tests ./tests

# Install the project together with the dev extras (pytest, ruff, pytest-cov,
# mypy). Dependency installation happens at image build time; the pytest run
# itself reads only local files and makes no network calls.
RUN pip install --no-cache-dir -e ".[dev]"

# Default command: run the offline test gate.
CMD ["pytest", "-q"]
