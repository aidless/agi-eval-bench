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

from .loader import load_jsonl
from .registry import load_registry
from .report import evaluate_offline, write_json_report


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Offline agi-eval-bench report generator")
    parser.add_argument("--samples", type=Path, default=Path("data/samples.jsonl"))
    parser.add_argument("--registry", type=Path, default=Path("registry/external_benchmarks.jsonl"))
    parser.add_argument("--out", type=Path, default=Path("reports/offline-report.json"))
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    samples = load_jsonl(args.samples)
    registry = load_registry(args.registry)
    # Offline dry run: answers and traces are placeholders; graders plug in real
    # model outputs before scoring. The report records coverage and structure.
    answers = {sample.sample_id: "" for sample in samples}
    summary = evaluate_offline(samples, answers)
    write_json_report(summary, args.out)
    payload = {
        "samples": len(samples),
        "registry_records": len(registry),
        "report": args.out.name,
        "summary": summary.to_dict(),
    }
    print(json.dumps(payload, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
