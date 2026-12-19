# Runner adapter boundary (offline contract only)

This document describes the code-evaluation runner contract in
`evaluators/sandbox.py`. The repository ships an **offline contract and a stub
runner only**; it contains no real code executor, subprocess, shell, network
call or filesystem mutation. Real isolation must be provided by an externally
registered runner adapter.

## Contract components

- `CodeTask`: request record with `task_id`, `entry_point`, `candidate_code`,
  `test_code`, `language`, `timeout_ms`, `memory_mb` and `network_enabled`.
- `CodeResult`: result record with `state`, `passed`, `stdout`, `stderr`,
  `duration_ms`, `diagnostics`, `metadata` and `failure_category`.
- `CodeSandboxRunner` Protocol: adapter implements a `mode` attribute and a
  `run(task: CodeTask) -> CodeResult` method.
- `RunnerCapabilities`: adapter metadata — supported languages, network and
  filesystem isolation flags, timeout / memory-limit support and free-form
  `notes`.
- `RunnerFactory`: registry mapping a mode name to a runner constructor.
  `register(mode, factory)`, `create(mode, *args, **kwargs)` and
  `available_modes()` keep adapter selection explicit and testable.
- `classify_failure`: normalizes state, stderr and metadata hints into a stable
  failure category; unknown cases fall back to `unknown` instead of a guessed
  label.
- `validate_result`: enforces state / `passed` / `failure_category` consistency
  before a result enters the offline report.

## Registration and capability metadata

Adapters register a callable returning a runner instance. The factory stores no
reference to a real execution backend; offline tests register a fake adapter
that returns fixed `CodeResult` values without running code.

The adapter's `RunnerCapabilities` are recorded on the runner and copied into
the result `metadata` so an offline report can show which isolation guarantees
the adapter claims. Capability metadata describes the adapter's declared
contract; it does not prove that isolation was enforced at runtime.

## Failure category mapping

The adapter maps its own execution outcome through `classify_failure` (or an
equivalent explicit category) and returns a `CodeResult` whose
`failure_category` matches the state. `validate_result` rejects inconsistent
combinations, for example a `passed` result carrying a non-`none` category, or
a failed result marked `none`.

## Stub boundary

`StubCodeSandboxRunner` always returns an `unexecuted` result. It:

- does not execute the candidate code;
- starts no subprocess or shell command;
- makes no network call and performs no filesystem mutation;
- records its limits in `diagnostics` and capability `notes`.

An `unexecuted` stub result must not be counted as a candidate runtime error,
timeout or memory failure in any offline report.

## Real isolation belongs to the external adapter

Timeout enforcement, memory limits, filesystem isolation and network policy
must be implemented by a separately registered container, microvm or
remote-isolated runner adapter in its own controlled environment. This offline
module defines the request/result shape, state machine and category mapping
only; it does not simulate those isolation guarantees. No real executor,
benchmark execution result or container runtime metric should be reported
until such an adapter has been registered and run in its isolation environment.
