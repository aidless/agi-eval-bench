# Offline troubleshooting cases

These cases explain reproducible, local failure patterns observed while
running the pytest gate, the stub sandbox and trajectory checks. Every case
uses committed stubs and fixtures only: no online model, no benchmark download,
no network request. Each entry records the symptom, log clue, locating steps,
conclusion, and the failure category used in offline reports.

Failure-category labels reuse the vocabulary defined in
`evaluators/sandbox.py` (`environment_missing`, `unexecuted`, `timeout`,
`runtime_error`, …) where a sandbox result is involved; trajectory contract
violations are reported separately by violation code rather than folded into a
code-execution category.

## Case 1: Optional dev dependency is missing

### Symptom

The core test gate runs, but an optional command fails before any sample is
evaluated:

- `pytest -q --cov=evaluators` exits non-zero with
  `ModuleNotFoundError: No module named 'pytest_cov'`.
- `mypy evaluators` reports the command/module as unavailable.

The plain `pytest -q` gate, without coverage or type checking, still passes.

### Log clue

The traceback names an importable tool module (`pytest_cov`, `mypy`), not a
sample assertion, rubric predicate or record schema field. Dependency status
can be checked offline with `pip list | grep -E 'pytest-cov|mypy'`.

### Locating steps

1. Confirm the mandatory gate first: `pytest -q`. If it passes, the sample
   data, loader and scoring logic are not the failure source.
2. Compare the two install shapes in `pyproject.toml`: base install
   (`pip install -e .`) versus dev extras (`pip install -e ".[dev]"`), which
   declare `pytest`, `ruff`, `pytest-cov` and `mypy`.
3. Install the missing extras in an isolated local environment and rerun the
   optional command. Do not add a runtime dependency to the project just to
   make an optional report work.

### Conclusion

Environment/dependency mismatch on the local runner, not a benchmark or
scoring defect. Coverage and mypy are optional dev-extras gates; their absence
must not be described as a test failure of the evaluation logic.

### Failure category

`environment_missing` (missing runner tooling). Distinct from `runtime_error`,
which applies to candidate code failing inside a real isolated runner.

## Case 2: Stub runner leaves the code task unexecuted

### Symptom

A code-task evaluation returns `passed=False` with `state="unexecuted"`,
`failure_category="unexecuted"`, empty candidate stdout/stderr, and a
diagnostic line `stub-offline runner did not execute code`. The result also
records `timeout_ms`, `memory_mb` and `network_enabled` from the request.

### Log clue

Result metadata carries `runner: stub-offline`; the capabilities notes restate
that the stub runs no subprocess, shell command, network call or filesystem
mutation. A real runner would instead return `passed`, `failed`, `timeout` or
another executed state with candidate output.

### Locating steps

1. Read `evaluators/sandbox.py`: `StubCodeSandboxRunner.run` validates the
   `CodeTask` and returns the fixed `unexecuted` result; it never invokes a
   subprocess.
2. Replay the same request offline through the stub to confirm the state and
   diagnostics match the committed behavior; reference test:
   `tests/test_sandbox_boundary.py::test_stub_runner_returns_unexecuted_and_records_boundary`.
3. When an actual isolated runner exists, register its adapter through
   `RunnerFactory.register(mode, factory)` and select that mode. Timeout,
   memory, filesystem and network isolation are enforced by that adapter, not
   by the offline contract module.

### Conclusion

Missing execution adapter. An `unexecuted` result means the candidate code was
never run; it must not be counted as a candidate `runtime_error`, `timeout` or
memory failure.

### Failure category

`unexecuted`. If the adapter later reports a missing interpreter or library,
the classifier maps that stderr/metadata signal to `environment_missing`.

## Case 3: Forbidden tool call or missing required trajectory step

### Symptom

`check_trajectory` returns `ok=False` with step-level violations:

- A robustness sample using a forbidden tool yields a `forbidden_tool`
  violation code.
- A retrieval sample missing a retrieval step yields `missing_required_kind`
  and `too_few_retrievals`.
- An MCP sample calling the wrong server yields `missing_required_mcp_server`;
  a multi-turn sample with too few turns yields `too_few_turns`.

### Log clue

Each violation carries its `code`, the offending step index, and the
required/forbidden tool, step kind or server name. The clue points at the
trace fields (`tool`, `kind`, `server`, `turn_index`), not at the answer
string or rubric keywords.

### Locating steps

1. Open the sample's trajectory requirements (required tools/kinds/servers,
   min/max steps and turns) in its rubric definition.
2. Replay the recorded trace against `check_trajectory` offline; reference
   tests:
   - `tests/test_rubric_trajectory.py::test_trajectory_forbidden_tool_flagged`
   - `tests/test_rubric_trajectory.py::test_rag_retrieval_kind_and_count_enforced`
   - `tests/test_rubric_trajectory.py::test_mcp_server_requirement_enforced`
   - `tests/test_rubric_trajectory.py::test_multi_turn_count_enforced`
3. Compare trace tools, kinds and servers to the required list. A violation
   must be fixed in the recorded trajectory or runner behavior; do not weaken
   the sample rubric to suppress the violation.

### Conclusion

Trajectory contract violation captured by the offline gate. This records an
agent-behavior defect (disallowed action or missing required step) and is kept
separate from exact-match / rubric answer scoring failures.

### Failure category

Trajectory violation by code: `forbidden_tool`, `missing_required_kind`,
`too_few_retrievals`, `missing_required_mcp_server`, `too_few_turns`. These
are not sandbox execution categories; they feed the trajectory-attribution
section of the offline report.
