"""Shape validation for the offline multimodal resource descriptor fixture."""

from __future__ import annotations

import json
from pathlib import Path

from evaluators.multimodal import sample_modalities, validate_multimodal_resources

FIXTURE = Path(__file__).resolve().parent / "fixtures" / "media_resources.jsonl"


def test_multimodal_fixture_descriptors_validate() -> None:
    records = [
        json.loads(line)
        for line in FIXTURE.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    resources = validate_multimodal_resources(records)
    assert len(resources) == 3
    assert sample_modalities(records) == {"image", "audio", "document"}
    assert all(resource.metadata.get("placeholder") for resource in resources)
