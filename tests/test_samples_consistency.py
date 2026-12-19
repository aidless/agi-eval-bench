"""Builder determinism, version/seed consistency and dataset fingerprint tests.

These tests pin the committed ``data/samples.jsonl`` to the reproducible builder
so a regeneration cannot silently drift from the checked-in sample set, and
verify every sample records the same dataset version and generation seed.
"""

from __future__ import annotations

import hashlib
import importlib.util
import json
import re
from pathlib import Path

from evaluators.loader import load_jsonl
from evaluators.metadata import (
    LICENSE,
    RANDOM_SEED,
    SAMPLE_SET_VERSION,
    SOURCE,
    dataset_fingerprint,
    sample_fingerprint,
)

ROOT = Path(__file__).resolve().parent.parent
DATA_PATH = ROOT / "data" / "samples.jsonl"
BUILDER_PATH = ROOT / "scripts" / "build_samples.py"

SAMPLE_ID_RE = re.compile(r"^S-[0-9]{3}$")


def _load_builder_module():
    spec = importlib.util.spec_from_file_location("build_samples", BUILDER_PATH)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


def test_committed_samples_match_builder_serialization_byte_for_byte() -> None:
    builder = _load_builder_module()
    rebuilt = "\n".join(json.dumps(sample, ensure_ascii=False) for sample in builder.SAMPLES) + "\n"
    committed = DATA_PATH.read_text(encoding="utf-8")
    assert (
        hashlib.sha256(committed.encode("utf-8")).hexdigest()
        == hashlib.sha256(rebuilt.encode("utf-8")).hexdigest()
    )
    assert len(builder.SAMPLES) == len(load_jsonl(DATA_PATH))


def test_sample_ids_are_unique_and_match_identifier_pattern() -> None:
    samples = load_jsonl(DATA_PATH)
    ids = [sample.sample_id for sample in samples]
    assert len(set(ids)) == len(ids)
    assert all(SAMPLE_ID_RE.match(sample_id) for sample_id in ids)


def test_every_sample_records_dataset_version_seed_and_provenance() -> None:
    samples = load_jsonl(DATA_PATH)
    for sample in samples:
        assert sample.version == SAMPLE_SET_VERSION
        assert sample.metadata["source"] == SOURCE
        assert sample.metadata["license"] == LICENSE
        assert sample.metadata["generation_seed"] == RANDOM_SEED


def test_dataset_fingerprint_is_stable_and_order_independent() -> None:
    samples = load_jsonl(DATA_PATH)
    first = dataset_fingerprint(samples)
    second = dataset_fingerprint(list(reversed(samples)))
    assert first == second
    assert len(first) == 16


def test_dataset_fingerprint_changes_when_a_sample_changes() -> None:
    samples = load_jsonl(DATA_PATH)
    baseline = dataset_fingerprint(samples)
    mutated = [sample for sample in samples if sample.sample_id != samples[0].sample_id]
    # Removing one sample must change the digest; fingerprints are not content
    # additive hashes that could collide across set size in practice.
    assert dataset_fingerprint(mutated) != baseline


def test_sample_fingerprint_is_stable_for_the_same_record() -> None:
    samples = load_jsonl(DATA_PATH)
    sample = samples[0]
    assert sample_fingerprint(sample) == sample_fingerprint(sample)
    other = samples[1]
    assert sample_fingerprint(sample) != sample_fingerprint(other)
