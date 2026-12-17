"""Cross-check the JSON Schema enums against the loader constants and data.

Keeps `schema/sample.schema.json` and `evaluators/loader.py` in lock step so a
new domain, task type, answer type or rubric predicate cannot be added to one
side without the other; also verifies every committed sample stays inside the
schema enum sets.
"""

from __future__ import annotations

import json
from pathlib import Path

from evaluators.loader import (
    ANSWER_TYPES,
    DIFFICULTIES,
    DOMAINS,
    PREDICATE_NAMES,
    TASK_TYPES,
    load_jsonl,
)

ROOT = Path(__file__).resolve().parent.parent
SCHEMA = json.loads((ROOT / "schema" / "sample.schema.json").read_text(encoding="utf-8"))
DATA_PATH = ROOT / "data" / "samples.jsonl"


def _enum(property_name: str) -> list[str]:
    return sorted(SCHEMA["properties"][property_name]["enum"])


def test_schema_enums_match_loader_constants() -> None:
    assert _enum("domain") == sorted(DOMAINS)
    assert _enum("task_type") == sorted(TASK_TYPES)
    assert _enum("difficulty") == sorted(DIFFICULTIES)
    expected = SCHEMA["properties"]["expected"]["properties"]["answer_type"]
    assert sorted(expected["enum"]) == sorted(ANSWER_TYPES)
    predicate = SCHEMA["properties"]["rubric"]["items"]["properties"]["predicate"]
    assert sorted(predicate["enum"]) == sorted(PREDICATE_NAMES)


def test_committed_samples_values_match_schema_enums() -> None:
    samples = load_jsonl(DATA_PATH)
    for sample in samples:
        assert sample.domain in DOMAINS
        assert sample.task_type in TASK_TYPES
        assert sample.difficulty in DIFFICULTIES
        assert sample.expected["answer_type"] in ANSWER_TYPES
        for check in sample.rubric:
            assert check["predicate"] in PREDICATE_NAMES


def test_schema_documents_trajectory_requirement_fields() -> None:
    properties = SCHEMA["properties"]["trajectory_requirements"]["properties"]
    for key in (
        "required_kinds",
        "required_mcp_servers",
        "min_turns",
        "max_turns",
        "min_retrievals",
    ):
        assert key in properties
