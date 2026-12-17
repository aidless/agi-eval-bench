"""Offline code-sandbox interface contract for code evaluation.

The benchmark defines the request, result and state machine used by a real
isolated runner. No production sandbox, subprocess execution, network access or
filesystem mutation happens in this module. A concrete runner adapter must
implement `CodeSandboxRunner` and enforce timeouts, memory limits, filesystem
isolation and network restrictions outside this offline contract.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Protocol

ALLOWED_SANDBOX_STATES = {"queued", "running", "passed", "failed", "timeout", "unexecuted"}
ALLOWED_EXECUTION_MODES = {"local-process", "container", "microvm", "remote-isolated"}

# Explicit offline boundary for the stub runner. The stub performs no
# subprocess, shell, network or filesystem mutation; real isolation
# (timeout, memory, filesystem, network policy) must be enforced by the
# registered runner adapter, not by this contract module.
SANDBOX_BOUNDARY_NOTES = (
    "The offline stub runs no subprocess, shell command, network call or filesystem mutation.",
    "Timeout, memory, filesystem isolation and network policy are enforced by the runner adapter,",
    "not by this module.",
    "CodeTask.network_enabled defaults to False; enabling it needs a controlled network policy.",
)
FAILURE_CATEGORIES = {
    "none",
    "syntax_error",
    "assertion_failure",
    "runtime_error",
    "timeout",
    "memory_exceeded",
    "network_denied",
    "environment_missing",
    "unexecuted",
    "unknown",
}


@dataclass(frozen=True)
class CodeTask:
    task_id: str
    entry_point: str
    candidate_code: str
    test_code: str
    language: str = "python"
    timeout_ms: int = 5_000
    memory_mb: int = 512
    network_enabled: bool = False
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class CodeResult:
    task_id: str
    state: str
    passed: bool
    stdout: str = ""
    stderr: str = ""
    duration_ms: float = 0.0
    diagnostics: list[str] = field(default_factory=list)
    metadata: dict[str, Any] = field(default_factory=dict)
    failure_category: str = "none"


class CodeSandboxRunner(Protocol):
    mode: str

    def run(self, task: CodeTask) -> CodeResult:
        """Execute one code task in an isolated environment and return a result."""


@dataclass(frozen=True)
class RunnerCapabilities:
    languages: tuple[str, ...]
    network_isolated: bool = True
    filesystem_isolated: bool = True
    supports_timeout: bool = True
    supports_memory_limit: bool = True
    notes: tuple[str, ...] = field(default_factory=tuple)


class StubCodeSandboxRunner:
    """Offline adapter skeleton that performs no code execution.

    The stub checks request metadata and returns an `unexecuted` result. It is
    intended for schema tests, CI wiring, and future adapter replacement. Real
    execution must be provided by a separate container, microvm or remote-isolated
    runner that enforces timeout, memory, filesystem and network boundaries.
    """

    mode = "stub-offline"

    def __init__(self, capabilities: RunnerCapabilities | None = None) -> None:
        self.capabilities = capabilities or RunnerCapabilities(
            languages=("python",),
            network_isolated=True,
            filesystem_isolated=True,
            supports_timeout=True,
            supports_memory_limit=True,
            notes=SANDBOX_BOUNDARY_NOTES,
        )

    def _check_task(self, task: CodeTask) -> None:
        validate_code_task(task)
        if task.language not in self.capabilities.languages:
            raise ValueError(f"runner does not support language: {task.language!r}")
        if task.network_enabled and not self.capabilities.network_isolated:
            raise ValueError(
                "network-enabled task requires a runner that permits controlled networking"
            )
        if not self.capabilities.filesystem_isolated:
            raise ValueError("offline runner skeleton must use an isolated filesystem contract")

    def run(self, task: CodeTask) -> CodeResult:
        self._check_task(task)
        return CodeResult(
            task_id=task.task_id,
            state="unexecuted",
            passed=False,
            diagnostics=[
                "stub-offline runner did not execute code",
                f"timeout_ms={task.timeout_ms}",
                f"memory_mb={task.memory_mb}",
                f"network_enabled={task.network_enabled}",
            ],
            metadata={"runner": self.mode, "capabilities": self.capabilities.__dict__},
            failure_category="unexecuted",
        )


def classify_failure(state: str, stderr: str = "", metadata: dict[str, Any] | None = None) -> str:
    """Normalize a sandbox failure into a stable category for offline analysis.

    The classifier uses state first, then stderr/metadata hints. It does not
    parse or execute code. Real runner adapters should attach a precise category
    here; unknown cases fall back to `unknown` rather than a guessed label.
    """
    metadata = metadata or {}
    if state == "passed":
        return "none"
    if state == "timeout":
        return "timeout"
    if state == "unexecuted":
        return "unexecuted"
    lowered = stderr.lower()
    hint = str(metadata.get("failure_hint", "")).lower()
    if "memory" in lowered or "memory" in hint or metadata.get("reason") == "memory_exceeded":
        return "memory_exceeded"
    if "network" in lowered or "network" in hint or metadata.get("reason") == "network_denied":
        return "network_denied"
    if "modulenotfound" in lowered or "importerror" in lowered or "environment" in hint:
        return "environment_missing"
    if "syntaxerror" in lowered or "parse error" in lowered:
        return "syntax_error"
    if "assertionerror" in lowered or ("assert" in lowered and "failed" in lowered):
        return "assertion_failure"
    if state == "failed":
        return "runtime_error"
    return "unknown"


class RunnerFactory:
    """Registry that maps runner mode names to runner constructors.

    Adapters register a callable returning a `CodeSandboxRunner`. The factory
    keeps no reference to a real execution backend; tests can register a fake
    runner and verify selection, isolation metadata and result propagation.
    """

    def __init__(self) -> None:
        self._registry: dict[str, Any] = {}

    def register(self, mode: str, factory: Any) -> None:
        if not mode.strip():
            raise ValueError("runner mode must be a non-empty string")
        if not callable(factory):
            raise ValueError("runner factory must be callable")
        self._registry[mode] = factory

    def create(self, mode: str, *args: Any, **kwargs: Any) -> CodeSandboxRunner:
        if mode not in self._registry:
            raise KeyError(f"unknown runner mode: {mode!r}")
        return self._registry[mode](*args, **kwargs)

    def available_modes(self) -> tuple[str, ...]:
        return tuple(sorted(self._registry))


def default_runner_factory() -> RunnerFactory:
    factory = RunnerFactory()
    factory.register(StubCodeSandboxRunner.mode, StubCodeSandboxRunner)
    return factory


def validate_code_task(task: CodeTask) -> CodeTask:
    if not task.task_id.strip():
        raise ValueError("code task requires non-empty `task_id`")
    if not task.entry_point.strip():
        raise ValueError("code task requires non-empty `entry_point`")
    if not task.candidate_code.strip():
        raise ValueError("code task requires non-empty `candidate_code`")
    if task.timeout_ms <= 0:
        raise ValueError("code task `timeout_ms` must be positive")
    if task.memory_mb <= 0:
        raise ValueError("code task `memory_mb` must be positive")
    return task


def validate_result(result: CodeResult) -> CodeResult:
    if result.state not in ALLOWED_SANDBOX_STATES:
        raise ValueError(f"unsupported sandbox state: {result.state!r}")
    if result.failure_category not in FAILURE_CATEGORIES:
        raise ValueError(f"unsupported failure category: {result.failure_category!r}")
    if result.state == "passed" and not result.passed:
        raise ValueError("passed state must have `passed=True`")
    if result.state in {"failed", "timeout"} and result.passed:
        raise ValueError(f"{result.state} state must have `passed=False`")
    if result.state == "passed" and result.failure_category != "none":
        raise ValueError("passed result must have failure_category `none`")
    if result.state != "passed" and result.failure_category == "none":
        raise ValueError(f"{result.state} result requires a non-`none` failure category")
    return result


def build_task(record: dict[str, Any]) -> CodeTask:
    return CodeTask(
        task_id=str(record.get("task_id") or record.get("id") or ""),
        entry_point=str(record.get("entry_point") or ""),
        candidate_code=str(record.get("candidate_code") or record.get("answer") or ""),
        test_code=str(record.get("test_code") or record.get("test") or ""),
        language=str(record.get("language", "python")),
        timeout_ms=int(record.get("timeout_ms", 5_000)),
        memory_mb=int(record.get("memory_mb", 512)),
        network_enabled=bool(record.get("network_enabled", False)),
        metadata=dict(record.get("metadata") or {}),
    )
