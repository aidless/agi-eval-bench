"""Registry metadata validation tests."""

from __future__ import annotations

from pathlib import Path

import pytest

from evaluators.registry import by_family, load_registry

REGISTRY = Path(__file__).resolve().parent.parent / "registry" / "external_benchmarks.jsonl"


def test_registry_loads_and_groups_by_family() -> None:
    records = load_registry(REGISTRY)
    assert len(records) == 12
    families = {record.family for record in records}
    assert "math-qa" in families
    math = by_family(records, "math-qa")
    assert {record.key for record in math} == {"gsm8k", "math"}


def test_registry_records_record_access_and_license() -> None:
    records = load_registry(REGISTRY)
    for record in records:
        assert record.access in {"bundled", "download-at-runtime", "external-service", "local-only"}
        assert record.license
