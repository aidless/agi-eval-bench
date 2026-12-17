"""Registry metadata validation tests."""

from __future__ import annotations

from pathlib import Path

import pytest

from evaluators.registry import by_family, load_registry

REGISTRY = Path(__file__).resolve().parent.parent / "registry" / "external_benchmarks.jsonl"


def test_registry_loads_and_keys_unique() -> None:
    records = load_registry(REGISTRY)
    assert records
    keys = [record.key for record in records]
    assert len(set(keys)) == len(keys)


def test_registry_records_have_allowed_license_and_scoring() -> None:
    for record in load_registry(REGISTRY):
        assert record.license
        assert record.scoring
        assert record.domains
        assert record.notes


def test_by_family_groups_records() -> None:
    records = load_registry(REGISTRY)
    families = {record.family for record in records}
    assert families
    for family in families:
        subset = by_family(records, family)
        assert subset
        assert all(record.family == family for record in subset)
