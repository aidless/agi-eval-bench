"""Offline evaluation benchmark: samples, registry, rubric and trajectory checks."""

from .adapters import convert_records, external_item_to_sample, load_external_jsonl
from .benchmark_readers import load_benchmark_jsonl, load_gsm8k_jsonl, load_humaneval_jsonl
from .grading import (
    GradeResult,
    diff_state_snapshots,
    grade_environment_state,
    grade_exact_match,
    grade_sample_answer,
)
from .loader import Sample, load_jsonl, sample_by_id
from .multimodal import MediaResource, sample_modalities, validate_multimodal_resources
from .parsing import (
    EvaluationParseError,
    ParseIssue,
    collect_jsonl_file,
    filename_keyword_clue,
)
from .registry import BenchmarkRecord, load_registry
from .report import RunSummary, evaluate_offline, write_json_report
from .rubric import RubricResult, TrajectoryResult, check_trajectory, score_rubric
from .runs import group_runs, load_runs_jsonl
from .sandbox import (
    FAILURE_CATEGORIES,
    CodeResult,
    CodeSandboxRunner,
    CodeTask,
    RunnerCapabilities,
    RunnerFactory,
    StubCodeSandboxRunner,
    build_task,
    classify_failure,
    default_runner_factory,
    validate_code_task,
    validate_result,
)

__all__ = [
    "FAILURE_CATEGORIES",
    "BenchmarkRecord",
    "CodeResult",
    "CodeSandboxRunner",
    "CodeTask",
    "EvaluationParseError",
    "GradeResult",
    "MediaResource",
    "ParseIssue",
    "RubricResult",
    "RunSummary",
    "RunnerCapabilities",
    "RunnerFactory",
    "Sample",
    "StubCodeSandboxRunner",
    "TrajectoryResult",
    "build_task",
    "check_trajectory",
    "classify_failure",
    "collect_jsonl_file",
    "convert_records",
    "default_runner_factory",
    "diff_state_snapshots",
    "evaluate_offline",
    "external_item_to_sample",
    "filename_keyword_clue",
    "grade_environment_state",
    "grade_exact_match",
    "grade_sample_answer",
    "group_runs",
    "load_benchmark_jsonl",
    "load_external_jsonl",
    "load_gsm8k_jsonl",
    "load_humaneval_jsonl",
    "load_jsonl",
    "load_registry",
    "load_runs_jsonl",
    "sample_by_id",
    "sample_modalities",
    "score_rubric",
    "validate_code_task",
    "validate_multimodal_resources",
    "validate_result",
    "write_json_report",
]
