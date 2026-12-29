"""Command-line entry: load samples, registry and emit an offline JSON report.

Usage:
    python -m evaluators.cli --samples data/samples.jsonl \
        --registry registry/external_benchmarks.jsonl \
        --out reports/offline-report.json
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from .adapters import load_external_jsonl
from .audit import audit_dataset
from .cost import PriceTable
from .demo import DEMO_PRICE, build_demo_outputs
from .loader import load_jsonl_with_diagnostics
from .metadata import reproducibility_metadata
from .registry import load_registry
from .report import evaluate_offline, write_json_report
from .runs import load_runs_with_diagnostics


def _build_price(args: argparse.Namespace) -> PriceTable | None:
    if args.price_input is None and args.price_output is None and args.price_blended is None:
        return None
    return PriceTable(
        input_per_million=float(args.price_input or 0.0),
        output_per_million=float(args.price_output or 0.0),
        blended_per_million=float(args.price_blended or 0.0),
    )


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Offline agi-eval-bench report generator")
    parser.add_argument("--samples", type=Path, default=Path("data/samples.jsonl"))
    parser.add_argument("--registry", type=Path, default=Path("registry/external_benchmarks.jsonl"))
    parser.add_argument("--out", type=Path, default=Path("reports/offline-report.json"))
    parser.add_argument(
        "--audit-out",
        type=Path,
        default=None,
        help="Write the sample audit (duplication/coverage/placeholder) to this JSON path.",
    )
    parser.add_argument(
        "--external-benchmark",
        type=Path,
        default=None,
        help="Optional JSONL of permitted external benchmark items for offline contamination comparison.",  # noqa: E501
    )
    parser.add_argument(
        "--runs",
        type=Path,
        default=None,
        help="Optional JSONL of repeated run records grouped for reliability statistics.",
    )
    parser.add_argument(
        "--demo",
        action="store_true",
        help="Use deterministic offline stub outputs to demonstrate rubric, trajectory, "
        "failure-category and cost summaries without a real model.",
    )
    parser.add_argument(
        "--price-input",
        type=float,
        default=None,
        help="Optional input token price per million tokens for cost aggregation.",
    )
    parser.add_argument(
        "--price-output",
        type=float,
        default=None,
        help="Optional output token price per million tokens for cost aggregation.",
    )
    parser.add_argument(
        "--price-blended",
        type=float,
        default=None,
        help="Optional blended per-million price used when only total_tokens is recorded.",
    )
    parser.add_argument(
        "--prompt-threshold",
        type=float,
        default=None,
        help="Jaccard threshold for near-duplicate prompt audit (default 0.85).",
    )
    parser.add_argument(
        "--answer-threshold",
        type=float,
        default=None,
        help="Jaccard threshold for near-duplicate answer audit (default 0.80).",
    )
    parser.add_argument(
        "--k",
        type=int,
        default=1,
        help="k used for pass@k / unbiased pass@k reliability statistics.",
    )
    parser.add_argument(
        "--model-version",
        default=None,
        help="Identifier for the evaluated model; recorded in report metadata.",
    )
    parser.add_argument(
        "--vcs-commit",
        default=None,
        help="Code revision (VCS commit) recorded in report metadata.",
    )
    return parser


def parse_args() -> argparse.Namespace:
    return build_parser().parse_args()


def main() -> int:
    args = parse_args()
    sample_load = load_jsonl_with_diagnostics(args.samples)
    samples = sample_load.samples
    registry = load_registry(args.registry)
    run_load = (
        load_runs_with_diagnostics(
            args.runs,
            expected_sample_ids={sample.sample_id for sample in samples},
        )
        if args.runs is not None
        else None
    )
    repeated_runs = run_load.grouped if run_load is not None else None
    parse_diagnostics = {
        "samples": sample_load.report,
        "runs": run_load.report if run_load is not None else None,
    }
    price = DEMO_PRICE if args.demo else _build_price(args)

    # Offline dry run: answers and traces are placeholders; graders plug in real
    # model outputs before scoring. The report records coverage and structure.
    if args.demo:
        answers, traces, failures, runs = build_demo_outputs(samples)
        summary = evaluate_offline(
            samples,
            answers,
            traces,
            failures,
            runs,
            price,
            repeated_runs=repeated_runs,
            k=args.k,
            model_version=args.model_version,
            vcs_commit=args.vcs_commit,
            parse_diagnostics=parse_diagnostics,
        )
    else:
        answers = {sample.sample_id: "" for sample in samples}
        summary = evaluate_offline(
            samples,
            answers,
            price=price,
            repeated_runs=repeated_runs,
            k=args.k,
            model_version=args.model_version,
            vcs_commit=args.vcs_commit,
            parse_diagnostics=parse_diagnostics,
        )
    write_json_report(summary, args.out)
    payload = {
        "samples": len(samples),
        "registry_records": len(registry),
        "report": args.out.name,
        "metadata": reproducibility_metadata(
            model_version=args.model_version,
            vcs_commit=args.vcs_commit,
        ),
        "summary": summary.to_dict(),
    }
    if repeated_runs is not None:
        payload["reliability"] = summary.reliability
    payload["parse_diagnostics"] = parse_diagnostics
    if args.audit_out is not None:
        external_items = (
            load_external_jsonl(args.external_benchmark)
            if args.external_benchmark is not None
            else None
        )
        audit_kwargs: dict[str, object] = {"external_items": external_items}
        if args.prompt_threshold is not None:
            audit_kwargs["near_threshold"] = args.prompt_threshold
        if args.answer_threshold is not None:
            audit_kwargs["external_answer_threshold"] = args.answer_threshold
        audit = audit_dataset(samples, **audit_kwargs)
        args.audit_out.parent.mkdir(parents=True, exist_ok=True)
        args.audit_out.write_text(
            json.dumps(audit, ensure_ascii=False, indent=2, sort_keys=True),
            encoding="utf-8",
        )
        payload["audit"] = {
            "path": args.audit_out.name,
            "passed": audit["passed"],
            "error_count": audit["error_count"],
            "warning_count": audit["warning_count"],
            "exact_duplicate_groups": len(audit["exact_duplicate_groups"]),
            "near_duplicate_pairs": len(audit["near_duplicate_pairs"]),
            "near_duplicate_answer_pairs": len(audit["near_duplicate_answer_pairs"]),
            "contamination_exact_count": audit["contamination_exact_count"],
            "contamination_near_count": audit["contamination_near_count"],
        }
    print(json.dumps(payload, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
