"""Offline sandbox boundary: the stub never executes code and records its limits."""

from __future__ import annotations

from evaluators.sandbox import (
    SANDBOX_BOUNDARY_NOTES,
    CodeTask,
    StubCodeSandboxRunner,
)


def test_stub_runner_returns_unexecuted_and_records_boundary() -> None:
    runner = StubCodeSandboxRunner()
    result = runner.run(
        CodeTask(
            task_id="t-1",
            entry_point="main",
            candidate_code="print(1)",
            test_code="assert True",
        )
    )
    assert result.state == "unexecuted"
    assert result.passed is False
    assert result.failure_category == "unexecuted"
    assert runner.capabilities.notes == SANDBOX_BOUNDARY_NOTES
    assert runner.capabilities.network_isolated is True
    assert runner.capabilities.filesystem_isolated is True
