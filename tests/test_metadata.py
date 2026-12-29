"""Reproducibility metadata: version constants, fixed seed and report block."""

from __future__ import annotations

from pathlib import Path

from evaluators.loader import load_jsonl
from evaluators.metadata import (
    APP_VERSION,
    INTERVAL_READING_RULE,
    RANDOM_SEED,
    SAMPLE_SET_VERSION,
    reproducibility_metadata,
)
from evaluators.report import evaluate_offline

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data" / "samples.jsonl"
PYPROJECT = ROOT / "pyproject.toml"


def test_metadata_block_has_expected_keys_and_types() -> None:
    meta = reproducibility_metadata()
    assert meta == {
        "code_version": APP_VERSION,
        "sample_set_version": SAMPLE_SET_VERSION,
        "source": "benchmark-local-synthetic",
        "license": "CC-BY-4.0",
        "seed": RANDOM_SEED,
        "model_version": None,
        "vcs_commit": None,
        "interval_reading": INTERVAL_READING_RULE,
    }
    assert isinstance(meta["seed"], int)
    assert RANDOM_SEED >= 0


def test_metadata_records_model_version_and_code_revision() -> None:
    meta = reproducibility_metadata(model_version="demo-model-1", vcs_commit="abc1234")
    assert meta["model_version"] == "demo-model-1"
    assert meta["vcs_commit"] == "abc1234"


def test_app_version_matches_pyproject() -> None:
    text = PYPROJECT.read_text(encoding="utf-8")
    assert f'version = "{APP_VERSION}"' in text


def test_report_carries_reproducibility_metadata() -> None:
    samples = load_jsonl(DATA)
    summary = evaluate_offline(samples, {sample.sample_id: "" for sample in samples})
    assert summary.metadata["code_version"] == APP_VERSION
    assert summary.metadata["sample_set_version"] == SAMPLE_SET_VERSION
    assert summary.metadata["seed"] == RANDOM_SEED
    report = summary.to_dict()
    assert report["metadata"] == summary.metadata


def test_samples_record_version_and_generation_seed() -> None:
    samples = load_jsonl(DATA)
    for sample in samples:
        assert sample.version == SAMPLE_SET_VERSION
        assert sample.metadata["generation_seed"] == RANDOM_SEED



def test_interval_reading_rule_is_attached_to_reports() -> None:
    assert "descriptive offline estimate" in INTERVAL_READING_RULE
    assert "not read them as production stability" in INTERVAL_READING_RULE
    assert "sample_size_note" in INTERVAL_READING_RULE
    meta = reproducibility_metadata()
    assert meta["interval_reading"] == INTERVAL_READING_RULE
