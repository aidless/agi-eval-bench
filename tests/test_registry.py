"""Registry metadata validation tests."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from evaluators.registry import ALLOWED_ACCESS, by_family, load_registry

REGISTRY = Path(__file__).resolve().parent.parent / "registry" / "external_benchmarks.jsonl"


def _valid_row(key: str = "REG-1") -> dict:
    return {
        "key": key,
        "name": "Registry Benchmark One",
        "family": "knowledge-qa",
        "license": "MIT",
        "scoring": "multiple_choice",
        "domains": ["reliability.factuality"],
        "source_url": None,
        "paper_url": None,
        "item_count": 100,
        "risk_tags": ["none"],
        "access": "download-at-runtime",
        "notes": "Provenance metadata only; questions are not redistributed.",
    }


def _write(tmp_path: Path, row: dict | list[dict]) -> Path:
    rows = row if isinstance(row, list) else [row]
    path = tmp_path / "registry.jsonl"
    path.write_text(
        "\n".join(json.dumps(item, ensure_ascii=False) for item in rows) + "\n",
        encoding="utf-8",
    )
    return path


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


def test_missing_file_raises(tmp_path: Path) -> None:
    with pytest.raises(FileNotFoundError):
        load_registry(tmp_path / "absent.jsonl")


def test_non_object_entry_rejected(tmp_path: Path) -> None:
    path = tmp_path / "registry.jsonl"
    path.write_text(json.dumps("not-an-object") + "\n", encoding="utf-8")
    with pytest.raises(ValueError, match="entry must be a JSON object"):
        load_registry(path)


def test_missing_required_string_field_rejected(tmp_path: Path) -> None:
    row = _valid_row()
    del row["name"]
    with pytest.raises(ValueError, match="must be a non-empty string"):
        load_registry(_write(tmp_path, row))


def test_unknown_license_rejected(tmp_path: Path) -> None:
    row = _valid_row()
    row["license"] = "MIT-2.0"
    with pytest.raises(ValueError, match="unknown license"):
        load_registry(_write(tmp_path, row))


def test_unknown_scoring_rejected(tmp_path: Path) -> None:
    row = _valid_row()
    row["scoring"] = "llm_judge"
    with pytest.raises(ValueError, match="unknown scoring"):
        load_registry(_write(tmp_path, row))


def test_domains_must_be_list_of_strings(tmp_path: Path) -> None:
    row = _valid_row()
    row["domains"] = "reliability.factuality"
    with pytest.raises(ValueError, match="`domains` must be a list of strings"):
        load_registry(_write(tmp_path, row))


def test_invalid_risk_tag_rejected(tmp_path: Path) -> None:
    row = _valid_row()
    row["risk_tags"] = ["confidential"]
    with pytest.raises(ValueError, match="invalid risk tag"):
        load_registry(_write(tmp_path, row))


def test_optional_url_fields_must_be_string_or_null(tmp_path: Path) -> None:
    row = _valid_row()
    row["source_url"] = 12345
    with pytest.raises(ValueError, match="must be a string or null"):
        load_registry(_write(tmp_path, row))


def test_item_count_must_be_non_negative_integer_or_null(tmp_path: Path) -> None:
    row = _valid_row()
    row["item_count"] = -1
    with pytest.raises(ValueError, match="`item_count` must be a non-negative integer"):
        load_registry(_write(tmp_path, row))

    row2 = _valid_row("REG-2")
    row2["item_count"] = "many"
    with pytest.raises(ValueError, match="`item_count` must be a non-negative integer"):
        load_registry(_write(tmp_path, row2))


def test_unknown_access_rejected(tmp_path: Path) -> None:
    row = _valid_row()
    row["access"] = "public-cdn"
    assert row["access"] not in ALLOWED_ACCESS
    with pytest.raises(ValueError, match="unknown access"):
        load_registry(_write(tmp_path, row))


def test_duplicate_registry_key_rejected(tmp_path: Path) -> None:
    rows = [_valid_row("DUP-1"), _valid_row("DUP-1")]
    with pytest.raises(ValueError, match="duplicate registry key"):
        load_registry(_write(tmp_path, rows))


def test_blank_lines_are_skipped(tmp_path: Path) -> None:
    path = tmp_path / "registry.jsonl"
    path.write_text(
        json.dumps(_valid_row("BLANK-1")) + "\n\n\n" + json.dumps(_valid_row("BLANK-2")) + "\n",
        encoding="utf-8",
    )
    records = load_registry(path)
    assert [record.key for record in records] == ["BLANK-1", "BLANK-2"]
