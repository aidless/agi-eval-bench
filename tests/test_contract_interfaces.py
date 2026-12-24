"""Tests for multimodal resource and code sandbox offline contracts."""

from __future__ import annotations

import pytest
from evaluators.multimodal import sample_modalities, validate_multimodal_resources
from evaluators.sandbox import (
    CodeResult,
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


def test_multimodal_resources_validate_unique_media_ids() -> None:
    resources = [
        {
            "resource_id": "img-1",
            "modality": "image",
            "role": "input",
            "ref": "local://assets/fig-1.png",
            "mime_type": "image/png",
        },
        {
            "resource_id": "doc-1",
            "modality": "document",
            "role": "context",
            "ref": "local://assets/spec.pdf",
            "mime_type": "application/pdf",
        },
    ]
    validated = validate_multimodal_resources(resources)
    assert [item.resource_id for item in validated] == ["img-1", "doc-1"]
    assert sample_modalities(resources) == {"image", "document"}


def test_duplicate_media_resource_id_rejected() -> None:
    resources = [
        {
            "resource_id": "m",
            "modality": "audio",
            "role": "input",
            "ref": "local://a.wav",
            "mime_type": "audio/wav",
        },
        {
            "resource_id": "m",
            "modality": "video",
            "role": "reference",
            "ref": "local://b.mp4",
            "mime_type": "video/mp4",
        },
    ]
    with pytest.raises(ValueError, match="duplicate media resource id"):
        validate_multimodal_resources(resources)


def test_unsupported_modality_rejected() -> None:
    record = {
        "resource_id": "x",
        "modality": "hologram",
        "role": "input",
        "ref": "local://x",
        "mime_type": "application/octet-stream",
    }
    with pytest.raises(ValueError, match="unsupported modality"):
        validate_multimodal_resources([record])


def test_code_task_validates_isolation_limits() -> None:
    task = validate_code_task(
        CodeTask(
            task_id="HE-1",
            entry_point="add",
            candidate_code="return a + b",
            test_code="assert add(1, 2) == 3",
            timeout_ms=1_000,
            memory_mb=256,
            network_enabled=False,
        )
    )
    assert task.network_enabled is False
    assert task.timeout_ms == 1_000


def test_code_result_state_consistency_enforced() -> None:
    validate_result(CodeResult(task_id="HE-1", state="passed", passed=True))
    validate_result(
        CodeResult(task_id="HE-1", state="failed", passed=False, failure_category="runtime_error")
    )
    with pytest.raises(ValueError, match="passed state must have"):
        validate_result(CodeResult(task_id="HE-1", state="passed", passed=False))
    with pytest.raises(ValueError, match="failed state must have"):
        validate_result(CodeResult(task_id="HE-1", state="failed", passed=True))


def test_build_task_maps_external_record_fields() -> None:
    task = build_task(
        {
            "task_id": "HE-2",
            "entry_point": "multiply",
            "answer": "return a * b",
            "test": "assert multiply(2, 3) == 6",
            "timeout_ms": 2_000,
            "memory_mb": 384,
        }
    )
    assert task.task_id == "HE-2"
    assert task.test_code == "assert multiply(2, 3) == 6"
    assert task.network_enabled is False


def test_stub_runner_returns_unexecuted_without_running_code() -> None:
    runner = StubCodeSandboxRunner()
    task = CodeTask(
        task_id="HE-3",
        entry_point="identity",
        candidate_code="return x",
        test_code="assert identity(1) == 1",
        timeout_ms=500,
        memory_mb=128,
    )
    result = runner.run(task)
    validate_result(result)
    assert result.state == "unexecuted"
    assert result.passed is False
    assert "stub-offline runner did not execute code" in result.diagnostics
    assert result.metadata["runner"] == "stub-offline"


def test_stub_runner_rejects_unsupported_language() -> None:
    runner = StubCodeSandboxRunner(RunnerCapabilities(languages=("python",)))
    task = CodeTask(
        task_id="HE-4",
        entry_point="main",
        candidate_code="puts 1",
        test_code="assert main == 1",
        language="ruby",
    )
    with pytest.raises(ValueError, match="does not support language"):
        runner.run(task)


def test_runner_capabilities_record_isolation_bounds() -> None:
    capabilities = RunnerCapabilities(
        languages=("python",), network_isolated=True, filesystem_isolated=True
    )
    assert capabilities.supports_timeout is True
    assert capabilities.supports_memory_limit is True


def test_failure_classifier_maps_state_and_stderr_hints() -> None:
    assert classify_failure("passed") == "none"
    assert classify_failure("timeout") == "timeout"
    assert classify_failure("unexecuted") == "unexecuted"
    assert classify_failure("failed", stderr="SyntaxError: invalid syntax") == "syntax_error"
    assert classify_failure("failed", stderr="AssertionError: 1 != 2") == "assertion_failure"
    assert classify_failure("failed", stderr="ModuleNotFoundError: numpy") == "environment_missing"
    assert classify_failure("failed", stderr="MemoryError: out of memory") == "memory_exceeded"
    assert classify_failure("failed", stderr="OSError: network denied") == "network_denied"
    assert classify_failure("failed", stderr="ZeroDivisionError") == "runtime_error"


def test_result_rejects_missing_failure_category_on_failure() -> None:
    with pytest.raises(ValueError, match="requires a non-`none` failure category"):
        validate_result(
            CodeResult(task_id="HE-5", state="failed", passed=False, failure_category="none")
        )


def test_default_factory_registers_stub_runner() -> None:
    factory = default_runner_factory()
    assert StubCodeSandboxRunner.mode in factory.available_modes()
    runner = factory.create(StubCodeSandboxRunner.mode)
    assert isinstance(runner, StubCodeSandboxRunner)


def test_factory_rejects_unknown_mode_and_non_callable() -> None:
    factory = RunnerFactory()
    with pytest.raises(KeyError, match="unknown runner mode"):
        factory.create("container")
    with pytest.raises(ValueError, match="must be callable"):
        factory.register("container", object())


def test_factory_custom_runner_is_selected() -> None:
    class FakeRunner:
        mode = "fake"

        def run(self, task: CodeTask) -> CodeResult:
            return CodeResult(
                task_id=task.task_id, state="passed", passed=True, failure_category="none"
            )

    factory = RunnerFactory()
    factory.register("fake", FakeRunner)
    runner = factory.create("fake")
    result = runner.run(
        CodeTask(task_id="HE-6", entry_point="main", candidate_code="ok", test_code="ok")
    )
    validate_result(result)
    assert result.passed is True


def test_fake_adapter_registers_with_capabilities_and_maps_failure_category() -> None:
    class FakeAdapterRunner:
        mode = "fake-adapter"

        def __init__(self, capabilities: RunnerCapabilities | None = None) -> None:
            self.capabilities = capabilities or RunnerCapabilities(languages=("python",))

        def run(self, task: CodeTask) -> CodeResult:
            stderr = "AssertionError: 1 != 2"
            category = classify_failure("failed", stderr=stderr, metadata={})
            return CodeResult(
                task_id=task.task_id,
                state="failed",
                passed=False,
                stderr=stderr,
                failure_category=category,
                metadata={
                    "runner": self.mode,
                    "capabilities": self.capabilities.__dict__,
                },
            )

    factory = RunnerFactory()
    factory.register(FakeAdapterRunner.mode, FakeAdapterRunner)
    assert FakeAdapterRunner.mode in factory.available_modes()

    capabilities = RunnerCapabilities(
        languages=("python",), network_isolated=True, filesystem_isolated=True
    )
    runner = factory.create(FakeAdapterRunner.mode, capabilities)
    assert runner.capabilities == capabilities

    result = runner.run(
        CodeTask(task_id="HE-7", entry_point="main", candidate_code="ok", test_code="ok")
    )
    validate_result(result)
    assert result.failure_category == "assertion_failure"
    assert result.metadata["runner"] == "fake-adapter"
    assert result.metadata["capabilities"]["network_isolated"] is True


def test_stub_runner_rejects_network_enabled_task_on_non_isolated_runner() -> None:
    runner = StubCodeSandboxRunner(
        RunnerCapabilities(languages=("python",), network_isolated=False)
    )
    task = CodeTask(
        task_id="HE-8",
        entry_point="main",
        candidate_code="ok",
        test_code="ok",
        network_enabled=True,
    )
    with pytest.raises(ValueError, match="controlled networking"):
        runner.run(task)


def test_stub_runner_requires_filesystem_isolation_contract() -> None:
    runner = StubCodeSandboxRunner(
        RunnerCapabilities(languages=("python",), filesystem_isolated=False)
    )
    task = CodeTask(task_id="HE-9", entry_point="main", candidate_code="ok", test_code="ok")
    with pytest.raises(ValueError, match="isolated filesystem contract"):
        runner.run(task)


def test_classifier_falls_back_to_unknown_without_hint() -> None:
    # States other than passed / timeout / unexecuted / failed with no stderr or
    # metadata hint fall back to `unknown` instead of a guessed category.
    assert classify_failure("queued", stderr="ValueError: unexpected state") == "unknown"


def test_classifier_reads_metadata_reason_and_hint() -> None:
    assert classify_failure("failed", metadata={"reason": "memory_exceeded"}) == "memory_exceeded"
    assert classify_failure("failed", metadata={"reason": "network_denied"}) == "network_denied"
    assert (
        classify_failure("failed", metadata={"failure_hint": "environment missing"})
        == "environment_missing"
    )


def test_factory_rejects_empty_mode() -> None:
    factory = RunnerFactory()
    with pytest.raises(ValueError, match="runner mode must be a non-empty string"):
        factory.register("   ", lambda: None)


@pytest.mark.parametrize(
    "task, match",
    [
        (
            CodeTask(task_id="", entry_point="main", candidate_code="ok", test_code="ok"),
            "non-empty `task_id`",
        ),
        (
            CodeTask(task_id="HE-10", entry_point="", candidate_code="ok", test_code="ok"),
            "non-empty `entry_point`",
        ),
        (
            CodeTask(task_id="HE-11", entry_point="main", candidate_code="", test_code="ok"),
            "non-empty `candidate_code`",
        ),
        (
            CodeTask(
                task_id="HE-12",
                entry_point="main",
                candidate_code="ok",
                test_code="ok",
                timeout_ms=0,
            ),
            "`timeout_ms` must be positive",
        ),
        (
            CodeTask(
                task_id="HE-13",
                entry_point="main",
                candidate_code="ok",
                test_code="ok",
                memory_mb=0,
            ),
            "`memory_mb` must be positive",
        ),
    ],
)
def test_code_task_validation_rejects_invalid_limits(task: CodeTask, match: str) -> None:
    with pytest.raises(ValueError, match=match):
        validate_code_task(task)


def test_result_rejects_unsupported_state() -> None:
    with pytest.raises(ValueError, match="unsupported sandbox state"):
        validate_result(CodeResult(task_id="HE-14", state="draining", passed=False))


def test_result_rejects_unsupported_failure_category() -> None:
    with pytest.raises(ValueError, match="unsupported failure category"):
        validate_result(
            CodeResult(
                task_id="HE-15",
                state="failed",
                passed=False,
                failure_category="crashed",
            )
        )


def test_result_failure_state_requires_non_none_category() -> None:
    with pytest.raises(ValueError, match="requires a non-`none` failure category"):
        validate_result(
            CodeResult(task_id="HE-16", state="timeout", passed=False, failure_category="none")
        )


def test_passed_result_must_have_none_failure_category() -> None:
    with pytest.raises(ValueError, match="passed result must have failure_category `none`"):
        validate_result(
            CodeResult(
                task_id="HE-17",
                state="passed",
                passed=True,
                failure_category="assertion_failure",
            )
        )


def test_multimodal_non_object_record_rejected() -> None:
    with pytest.raises(ValueError, match="entry must be an object"):
        validate_multimodal_resources(["not-an-object"])


def test_multimodal_missing_required_field_rejected() -> None:
    record = {
        "resource_id": "img-1",
        "modality": "image",
        "role": "input",
        "mime_type": "image/png",
    }
    with pytest.raises(ValueError, match="must be a non-empty string"):
        validate_multimodal_resources([record])


def test_multimodal_unsupported_role_rejected() -> None:
    record = {
        "resource_id": "img-1",
        "modality": "image",
        "role": "viewer",
        "ref": "local://assets/fig-1.png",
        "mime_type": "image/png",
    }
    with pytest.raises(ValueError, match="unsupported role"):
        validate_multimodal_resources([record])


def test_multimodal_metadata_must_be_object() -> None:
    record = {
        "resource_id": "img-1",
        "modality": "image",
        "role": "input",
        "ref": "local://assets/fig-1.png",
        "mime_type": "image/png",
        "metadata": ["placeholder"],
    }
    with pytest.raises(ValueError, match="`metadata` must be an object"):
        validate_multimodal_resources([record])
