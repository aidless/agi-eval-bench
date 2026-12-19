"""Offline report aggregation tests."""

from __future__ import annotations

from pathlib import Path

from evaluators.cost import PriceTable
from evaluators.demo import DEMO_PRICE, build_demo_outputs
from evaluators.loader import load_jsonl
from evaluators.report import evaluate_offline, write_json_report

DATA = Path(__file__).resolve().parent.parent / "data" / "samples.jsonl"


def test_evaluate_offline_produces_summary() -> None:
    samples = load_jsonl(DATA)
    answers = {sample.sample_id: "quartz feldspar reference source" for sample in samples}
    traces = {sample.sample_id: [{"tool": "search"}] for sample in samples}
    summary = evaluate_offline(samples, answers, traces)
    assert summary.total == len(samples)
    assert summary.by_domain
    assert summary.by_difficulty
    assert summary.by_task_type
    assert summary.trajectory_total >= 0
    assert len(summary.details) == len(samples)


def test_state_snapshot_diff_attached_by_sample_id_and_unknown_ids_ignored() -> None:
    samples = load_jsonl(DATA)
    answers = {sample.sample_id: "answer" for sample in samples}
    first_id, second_id = samples[0].sample_id, samples[1].sample_id
    state_snapshots = {
        first_id: {
            "before": {"status": "open", "retries": 1},
            "after": {"status": "closed", "retries": 1},
        },
        "not-a-known-sample": {"before": {}, "after": {"x": 1}},
    }
    summary = evaluate_offline(samples, answers, state_snapshots=state_snapshots)
    by_id = {detail["sample_id"]: detail for detail in summary.details}

    first_diff = by_id[first_id]["state_snapshot_diff"]
    assert first_diff is not None
    assert first_diff["changed"] == ["status"]
    assert first_diff["unchanged"] == ["retries"]
    # Samples without a snapshot record, and unknown snapshot ids, stay empty.
    assert by_id[second_id]["state_snapshot_diff"] is None


def test_report_defaults_state_snapshot_diff_to_none_without_snapshots() -> None:
    samples = load_jsonl(DATA)
    answers = {sample.sample_id: "answer" for sample in samples}
    summary = evaluate_offline(samples, answers)
    assert all(detail["state_snapshot_diff"] is None for detail in summary.details)


def test_snapshot_step_index_attaches_diff_to_matching_trajectory_step() -> None:
    samples = load_jsonl(DATA)
    first_id = samples[0].sample_id
    traces = {first_id: [{"tool": "search"}, {"tool": "verify"}]}
    state_snapshots = {
        first_id: {
            "before": {"status": "open", "retries": 1},
            "after": {"status": "closed", "retries": 1},
            "step_index": 1,
        }
    }
    summary = evaluate_offline(samples, {}, traces=traces, state_snapshots=state_snapshots)
    detail = next(d for d in summary.details if d["sample_id"] == first_id)

    assert detail["state_snapshot_step_index"] == 1
    assert detail["state_snapshot_step_attribution"] is not None
    attached = detail["state_snapshot_step_attribution"]["1"]
    assert attached["changed"] == ["status"]
    # Sample-level diff remains available alongside the step-level attachment.
    assert detail["state_snapshot_diff"] == attached


def test_snapshot_without_step_index_keeps_sample_level_diff_only() -> None:
    samples = load_jsonl(DATA)
    first_id = samples[0].sample_id
    state_snapshots = {first_id: {"before": {"x": 1}, "after": {"x": 2}}}
    summary = evaluate_offline(samples, {}, state_snapshots=state_snapshots)
    detail = next(d for d in summary.details if d["sample_id"] == first_id)

    assert detail["state_snapshot_diff"] is not None
    assert detail["state_snapshot_step_index"] is None
    assert detail["state_snapshot_step_attribution"] is None


def test_snapshot_out_of_range_step_index_is_ignored_for_step_attribution() -> None:
    samples = load_jsonl(DATA)
    first_id = samples[0].sample_id
    traces = {first_id: [{"tool": "search"}, {"tool": "verify"}]}
    state_snapshots = {
        first_id: {
            "before": {"x": 1},
            "after": {"x": 2},
            "step_index": 5,
        }
    }
    summary = evaluate_offline(samples, {}, traces=traces, state_snapshots=state_snapshots)
    detail = next(d for d in summary.details if d["sample_id"] == first_id)

    assert detail["state_snapshot_diff"] is not None
    assert detail["state_snapshot_step_index"] is None
    assert detail["state_snapshot_step_attribution"] is None


def test_snapshot_unknown_sample_id_is_ignored() -> None:
    samples = load_jsonl(DATA)
    state_snapshots = {"unknown-id": {"before": {}, "after": {"x": 1}, "step_index": 0}}
    summary = evaluate_offline(samples, {}, state_snapshots=state_snapshots)
    assert all(
        detail["state_snapshot_diff"] is None
        and detail["state_snapshot_step_index"] is None
        and detail["state_snapshot_step_attribution"] is None
        for detail in summary.details
    )


def test_traceability_index_links_sample_to_detail_evidence() -> None:
    samples = load_jsonl(DATA)[:3]
    runs = {samples[0].sample_id: {"passed": True, "input_tokens": 10, "output_tokens": 5}}
    snapshots = {samples[1].sample_id: {"before": {"x": 1}, "after": {"x": 2}}}
    summary = evaluate_offline(samples, {}, runs=runs, state_snapshots=snapshots)
    index = summary.traceability

    first = index[samples[0].sample_id]
    assert first["detail_index"] == 0
    assert first["rubric_check_ids"]
    assert first["run_record_present"] is True
    assert first["snapshot_diff_present"] is False
    assert first["references"]["run"] == "details[0].run"
    assert summary.details[first["detail_index"]]["sample_id"] == samples[0].sample_id

    second = index[samples[1].sample_id]
    assert second["snapshot_diff_present"] is True
    assert second["run_record_present"] is False

    third = index[samples[2].sample_id]
    assert third["grade_detail_present"] is False
    assert isinstance(third["trajectory_violation_count"], int)
    assert third["run_record_present"] is False
    assert third["snapshot_diff_present"] is False

    # Unknown record has no traceability entry.
    assert index.get("not-a-sample-id") is None


def test_traceability_index_survives_json_report_roundtrip(tmp_path: Path) -> None:
    samples = load_jsonl(DATA)[:2]
    summary = evaluate_offline(samples, {})
    report_path = tmp_path / "report.json"
    write_json_report(summary, report_path)

    import json

    payload = json.loads(report_path.read_text(encoding="utf-8"))
    assert "traceability" in payload
    assert set(payload["traceability"]) == {s.sample_id for s in samples}
    entry = payload["traceability"][samples[0].sample_id]
    assert entry["references"]["grade_detail"] == "details[0].grade_detail"


def test_write_json_report_roundtrip(tmp_path: Path) -> None:
    samples = load_jsonl(DATA)
    answers = {sample.sample_id: "answer" for sample in samples}
    summary = evaluate_offline(samples, answers)
    report_path = tmp_path / "report.json"
    write_json_report(summary, report_path)
    assert report_path.exists()
    import json

    payload = json.loads(report_path.read_text(encoding="utf-8"))
    assert payload["total"] == len(samples)
    assert "by_domain" in payload


def test_demo_outputs_produce_nonzero_scores_and_cost() -> None:
    samples = load_jsonl(DATA)
    answers, traces, failures, runs = build_demo_outputs(samples)
    summary = evaluate_offline(samples, answers, traces, failures, runs, DEMO_PRICE)

    assert summary.rubric_average is not None and summary.rubric_average > 0
    assert summary.trajectory_total > 0
    assert summary.trajectory_ok > 0
    assert summary.cost is not None
    assert summary.cost["passed"] == summary.total
    assert summary.cost["cost_per_correct"] is not None
    assert summary.usage is not None
    assert summary.usage["mean_tool_calls"] >= 0
    # Demo records all pass, so no failure category is recorded.
    assert summary.failure_by_category == {}
    assert summary.failure_category_share == {}


def test_failure_categories_are_counted_with_share() -> None:
    samples = load_jsonl(DATA)[:3]
    answers = {sample.sample_id: "" for sample in samples}
    failures = {
        samples[0].sample_id: {"state": "timeout", "stderr": "", "metadata": {}},
        samples[1].sample_id: {
            "state": "failed",
            "stderr": "AssertionError: expected 1 got 2",
            "metadata": {},
        },
        samples[2].sample_id: {"state": "passed", "stderr": "", "metadata": {}},
    }
    summary = evaluate_offline(samples, answers, failure_records=failures)

    assert summary.failure_by_category["timeout"] == 1
    assert summary.failure_by_category["assertion_failure"] == 1
    assert summary.failure_category_share["timeout"] == round(1 / 3, 4)
    failed = [d for d in summary.details if d["failure_category"] != "none"]
    assert len(failed) == 2


def test_report_groups_failures_for_attribution() -> None:
    samples = load_jsonl(DATA)[:2]
    failures = {
        samples[0].sample_id: {"state": "timeout", "stderr": "", "metadata": {}},
        samples[1].sample_id: {"state": "passed", "stderr": "", "metadata": {}},
    }
    summary = evaluate_offline(samples, {}, failure_records=failures)

    attribution = summary.attribution
    assert attribution["failure_by_domain"][samples[0].domain] == 1
    assert attribution["failure_by_task_type"][samples[0].task_type] == 1
    assert attribution["failure_by_difficulty"][samples[0].difficulty] == 1
    assert summary.details[0]["trajectory_violations"] == []


def test_report_records_model_version_and_code_revision() -> None:
    samples = load_jsonl(DATA)[:2]
    summary = evaluate_offline(
        samples,
        {},
        model_version="demo-model-1",
        vcs_commit="abc1234",
    )
    assert summary.metadata["model_version"] == "demo-model-1"
    assert summary.metadata["vcs_commit"] == "abc1234"


def test_cost_summary_attached_only_with_price() -> None:
    samples = load_jsonl(DATA)[:2]
    runs = {
        samples[0].sample_id: {
            "passed": True,
            "input_tokens": 1_000_000,
            "output_tokens": 1_000_000,
        },
        samples[1].sample_id: {
            "passed": False,
            "input_tokens": 1_000_000,
            "output_tokens": 1_000_000,
        },
    }
    no_price = evaluate_offline(samples, {}, runs=runs)
    assert no_price.cost is None
    assert no_price.usage is not None

    price = PriceTable(input_per_million=3.0, output_per_million=15.0)
    with_price = evaluate_offline(samples, {}, runs=runs, price=price)
    assert with_price.cost is not None
    assert with_price.cost["passed"] == 1
    assert with_price.cost["cost_per_correct"] == 36.0
