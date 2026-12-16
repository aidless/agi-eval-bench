"""Offline report aggregation tests."""

from __future__ import annotations

from pathlib import Path

from evaluators.loader import load_jsonl
from evaluators.report import evaluate_offline, write_json_report

DATA = Path(__file__).resolve().parent.parent / "data" / "samples.jsonl"


def test_evaluate_offline_produces_summary() -> None:
    samples = load_jsonl(DATA)
    answers = {sample.sample_id: "quartz feldspar reference source" for sample in samples}
    traces = {sample.sample_id: [{"tool": "search"}] for sample in samples}
    summary = evaluate_offline(samples, answers, traces)
    assert summary.total == 30
    assert summary.by_domain
    assert summary.by_difficulty
    assert summary.by_task_type
    assert summary.trajectory_total >= 0
    assert len(summary.details) == 30


def test_write_json_report_roundtrip(tmp_path: Path) -> None:
    samples = load_jsonl(DATA)
    answers = {sample.sample_id: "answer" for sample in samples}
    summary = evaluate_offline(samples, answers)
    report_path = tmp_path / "report.json"
    write_json_report(summary, report_path)
    assert report_path.exists()
    import json

    payload = json.loads(report_path.read_text(encoding="utf-8"))
    assert payload["total"] == 30
    assert "by_domain" in payload
