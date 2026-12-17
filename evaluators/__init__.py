"""Offline evaluation benchmark: samples, registry, rubric and trajectory checks."""

from .loader import Sample, load_jsonl, sample_by_id
from .registry import BenchmarkRecord, load_registry
from .rubric import RubricResult, TrajectoryResult, check_trajectory, score_rubric
from .report import RunSummary, evaluate_offline, write_json_report

__all__ = [
    "Sample",
    "load_jsonl",
    "sample_by_id",
    "BenchmarkRecord",
    "load_registry",
    "RubricResult",
    "TrajectoryResult",
    "check_trajectory",
    "score_rubric",
    "RunSummary",
    "evaluate_offline",
    "write_json_report",
]
from .adapters import convert_records, external_item_to_sample, load_external_jsonl
from .benchmark_readers import load_benchmark_jsonl, load_gsm8k_jsonl, load_humaneval_jsonl
from .multimodal import MediaResource, validate_multimodal_resources, sample_modalities
from .sandbox import (
    CodeResult, CodeSandboxRunner, CodeTask, FAILURE_CATEGORIES, RunnerCapabilities,
    RunnerFactory, StubCodeSandboxRunner, build_task, classify_failure, default_runner_factory,
    validate_code_task, validate_result,
)
