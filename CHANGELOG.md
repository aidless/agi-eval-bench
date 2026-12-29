# Changelog

All notable changes to this project are documented here. The format follows
[Keep a Changelog](https://keepachangelog.com/), and the project tracks
semantic versioning.

## [Unreleased]

### Added — Structured parser diagnostics and uncertain decision states (R14)

- `evaluators/parsing.py` adds stable parse error categories, bounded raw
  excerpts, physical line/column evidence, JSONL parse reports, and a
  filename/path keyword clue that is explicitly low-confidence and cannot
  establish a violation by itself.
- Sample, run, benchmark, adapter and registry JSONL readers now preserve
  file path, line number, field path, sample id and original fragment for
  syntax, encoding, missing-field, type, enum, structure and duplicate-id
  failures. Strict callers still receive `EvaluationParseError`; CLI loads
  diagnostics and continues with valid rows while reporting failures instead
  of silently skipping them.
- `evaluators/decision.py` marks invalid blocks, missing/unparseable choices
  and out-of-enum choices as `uncertain` with `correct: null`; accuracy is
  computed over decidable records, while `wrong` and `uncertain` counts remain
  visible. `evaluators/report.py` and CLI JSON output include
  `parse_diagnostics` and decision uncertainty.
- Tests: `tests/test_parser_diagnostics.py` adds 12 parser-specific cases;
  full suite is 308 passed. `ruff check` and `ruff format --check` pass.

### Added — Schema↔validator bidirectional consistency (R6 remainder)

- `tests/test_runs.py`: new `test_run_record_schema_property_types_cover_validator_rules`
  reverses the existing schema→validator checks: every typed property in
  `schema/run_record.schema.json` gets a violating value (wrong type, below
  `minimum`, shorter than `minLength`) that `validate_run_record` must reject,
  unknown extra fields must stay accepted (`additionalProperties: true`), and
  any schema property without a rejection case fails the test. Full suite 309
  passed.
- Lint note: ruff 0.17.0 via `uvx` still reports 134 E501/RUF001 on the
  non-ASCII local path (per-file-ignores not matched); pure-ASCII copy is
  clean (74 files already formatted).

### Added — Candidate decision sample contract and offline decision accuracy (R13)

- `schema/sample.schema.json`: optional `decision` block (`decision_type`
  choice / binary / score, `options` with unique `id`/`text`,
  `correct_option`, optional `decision_domain`). `evaluators/decision.py`
  provides `validate_decision_block`, `normalize_choice`, `score_decision`
  (string or `{choice/option/selected}` mapping; explicit `wrong` /
  `unknown_option` / `missing_or_unparseable_choice` /
  `invalid_decision_block` reasons) and `aggregate_decision_accuracy`
  (overall and per-type accuracy).
- `evaluators/loader.py` rejects malformed decision blocks at load;
  `evaluators/report.py` scores decision blocks per sample, attaches a
  `decision` detail and emits `decision_summary` when decision records exist.
- Honest boundary: choice-id scoring only; no free-text decision inference,
  no model call, no candidate code execution. The 72 shipped samples contain
  no decision blocks, so `decision_summary` is absent unless decision samples
  are supplied; `decision_domain` grouping and failure-step localization
  remain future work.
- Tests: `tests/test_decision.py` 21 cases; full suite 285 passed,
  `ruff check` and `ruff format --check` clean, coverage ~98%.

### Added — Snapshot step-index attribution, CLI/docs parity test, thin-domain samples

- `evaluators/report.py`: snapshot records accept an optional `step_index`; a
  valid in-range index attaches the diff to the matching trajectory step in
  `state_snapshot_step_attribution`; missing, out-of-range or unknown-id
  records are ignored for step attribution while the sample-level diff
  remains. This is single-step association, not full long-horizon trajectory
  attribution.
- `evaluators/cli.py`: the parser is exposed via `build_parser()`; new offline
  test `tests/test_cli_docs.py` cross-checks README CLI flags against the
  argparse parser in both directions. README examples were added for previously
  undocumented flags; CLI behavior did not change.
- `scripts/build_samples.py`: samples S-066 … S-072 reinforce
  `reliability.factuality`, `efficiency.resource`, `reasoning.transfer`,
  `awareness.self` and `robustness.adversarial`; rebuilt `data/samples.jsonl`
  passes schema validation, builder hash determinism and the audit zero-error /
  zero-warning gate.
- Local baseline: 72 samples (easy 22 / medium 28 / hard 22; rubric 49 /
  exact_match 10 / environment_state 7 / trajectory 6), 285 pytest items
  (offline coverage ~98%);
  `ruff check` and `ruff format --check` pass offline. No network, no LLM
  judge, and no Docker or live-model result is claimed.

### Added — Reserved cost fields, traceability index, runner adapter contract

- `evaluators/cost.py`: reserved extension cost placeholders
  `hardware_cost`, `human_review_cost` and `retry_wait_cost` are summarized
  per field (present / recorded / missing / total / mean). Absent or
  non-numeric values stay None; no operational cost is estimated from token
  counts. Existing token cost and cost-per-correct aggregation are unchanged.
- `evaluators/report.py`: a `traceability` index maps each sample id to its
  detail position, rubric check ids, grade-detail presence, trajectory
  violation counts, snapshot-diff presence, run-record presence and field
  references; the index survives the JSON report roundtrip.
- `evaluators/sandbox.py` contract is covered by offline fake-adapter tests
  for factory registration, capability metadata propagation and failure
  category mapping; `docs/runner-adapter-boundary.md` records that the stub
  executes no code and that real timeout, memory, filesystem and network
  isolation belongs to an externally registered adapter. No real executor was
  added.
- mypy / coverage CI decision: mypy is not installed in the local environment,
  so a full mypy pass cannot be verified; it remains an optional dev extra and
  is not added to the CI gate. Coverage remains report-only with no hard
  `fail_under` threshold; a threshold would be set only against a stable
  measured baseline.

## [0.1.0] - 2026-12-17

First offline baseline release. All evaluation logic is deterministic, runs
locally, uses no LLM judge and makes no network calls.

### Added — P0: baseline integrity and lint/CI

- Ruff lint and format configuration in `pyproject.toml` (Python 3.10,
  line length 100), with per-file ignores for intentional Chinese audit
  messages, builder inline definitions and CJK test inputs.
- Split GitHub Actions CI into a `lint` job (`ruff check`, `ruff format
  --check`) and the existing `test` job.
- Direct unit tests for `normalize_text`, `normalize_number`,
  `canonicalize_list` and the `textnorm` prompt/answer/token/fingerprint
  helpers.
- Dataset and per-sample SHA-256 fingerprints in `evaluators/metadata.py`;
  report metadata records the order-independent dataset fingerprint.
- Builder determinism test: regenerated `data/samples.jsonl` must match the
  committed file byte-for-byte; sample ids are unique, version/seed/source/
  license match the metadata constants, and the fingerprint changes when a
  sample changes.

### Added — P1: scoring, repeated runs, attribution, thresholds and pricing

- `evaluators/grading.py`: offline `exact_match` scalar grading and
  `environment_state` field-level state comparison, dispatched by answer type.
- `evaluators/runs.py`: repeated-run record grouping and local JSONL loader.
- Trajectory result carries step-level violation details (`code`, `message`,
  `step_index`, `tool`) alongside the existing string violations.
- Report wires grading into sample details, records an `answer_score` /
  `answer_pass`, aggregates answer attribution, and writes a reliability block
  from repeated-run records.
- CLI accepts `--runs` (repeated-run JSONL), input/output/blended price flags,
  prompt/answer thresholds and `--k`; price falls back to unset outside demo
  mode.

### Added — P2: RAG/MCP/multi-turn traces, multimodal fixture, boundaries, balance

- Trajectory requirements support `required_kinds`, `required_mcp_servers`,
  `min_turns`, `max_turns` and `min_retrievals`; step kinds are `action`,
  `retrieval`, `mcp`, `turn`.
- Builder samples cover a RAG retrieval trace, an MCP server call trace and a
  two-turn multi-turn trace.
- Offline multimodal descriptor fixture (`tests/fixtures/media_resources.jsonl`)
  and `docs/multimodal-fixtures.md`: descriptors only, no media bytes shipped.
- Explicit offline sandbox boundary notes on the stub runner; contamination
  comparison boundary documented (token-overlap heuristics, metadata-only
  registry, no restricted benchmark copies).
- Domain balance summary in the audit: per-domain counts, min/max ratio, mean,
  underrepresented domains and a severe-imbalance warning.

### Added — P3: project governance, documentation, schema consistency

- `LICENSE` (MIT code; sample data CC-BY-4.0 per record metadata).
- `CONTRIBUTING.md`, `CHANGELOG.md`, and GitHub issue templates.
- README architecture walkthrough, run/CLI reference, and explicit limitations
  (demo stub outputs, no online scores/team/adoption figures, offline-only).
- Schema–loader consistency test keeping schema enums in lock step with loader
  constants; schema documents the new trajectory requirement fields.
- Contamination extension notes recorded for future offline similarity hooks.

### Added — Offline statistics, dev tooling, sample balance and boundaries

- `evaluators/stats.py`: deterministic pass rate, Wilson score interval,
  per-model comparison summary and sample-size note; stdlib only, no random
  sampling or network access.
- Dev optional dependencies (`pytest`, `ruff`, `pytest-cov`, `mypy`) in
  `pyproject.toml`; coverage run/report configuration and mypy settings; CI
  test job installs dev extras and runs pytest with offline coverage.
- Five builder samples added to the previously thin factuality, efficiency,
  reasoning, awareness and robustness domains; dataset rebuilds deterministically
  to 65 samples with audit `error = 0`, `warning = 0`.
- `docs/contamination-boundary.md`: fixture shape, comparison signals, hard
  offline boundaries and reusable offline CLI usage; no restricted benchmark
  questions are copied.
- README offline report JSON snippet (labelled stub data), sample-count updates,
  and a note that Git tags and repository topics are remote settings rather than
  tracked files.

## [Unreleased]

### Added — State diff detail, minimal test image, offline troubleshooting cases

- `evaluators/grading.py`: `grade_environment_state` now reports `extra_fields`
  and per-field `field_diffs` (`missing` / `mismatched` / `matched` with
  expected and actual values); `diff_state_snapshots` compares two offline
  state mappings and returns added / removed / changed / unchanged fields with
  before-after values; non-mapping inputs return a fixed reason.
- Minimal `Dockerfile` and `.dockerignore` for running the pytest / ruff gate
  in a clean Python environment; `docs/container-boundary.md` records build and
  run commands, exit codes, log locations and explicit non-production
  boundaries. The image was not built on the authoring host, which has no
  Docker daemon; no container run result is claimed.
- `docs/troubleshooting-cases.md`: three offline reproducible cases (missing
  optional dev dependency, stub runner leaving a task `unexecuted`, forbidden
  tool or missing required trajectory step), each with symptom, log clue,
  locating steps, conclusion and failure category, using committed stubs and
  fixtures only.
- README and interview notes separate implemented capabilities from the
  container-test status and stub boundaries; no online scale, team, adoption or
  real-model score claims are introduced.

### Added — Optimization roadmap and documentation number alignment

- `docs/optimization-roadmap.md`: P0–P3 prioritized plan covering snapshot-diff
  trajectory attribution, recursive nested-state diff, real runner adapter
  boundary, coverage-threshold / mypy CI decision, thin-domain sample
  reinforcement, repeated-run reliability and small-sample notes, reserved
  cost fields, permitted-copy contamination workflow, report observability,
  and CLI/documentation consistency. Each entry records existing capability,
  honest boundary, planned action, test/evidence and interview phrasing;
  planned items are not described as implemented.
- README and interview notes align the verified local baseline: 65 samples,
  easy 20 / medium 24 / hard 21, rubric 45 / exact_match 7 / environment_state
  7 / trajectory 6, 146 pytest items; CI runs ruff plus pytest-cov, while
  mypy remains a local optional dev extra outside the CI gate.

### Added — Offline nested-state diff, run-record schema validation, report snapshot wiring

- `evaluators/grading.py`: `diff_state_snapshots` recursively expands Mapping
  and list differences into leaf-level paths in `nested_diffs` (added /
  removed / changed / type_mismatch with before-after values); top-level field
  lists and `field_diffs` shape stay backward compatible.
- `evaluators/runs.py`: record schema validation checks the sample id, boolean
  `passed`, positive `run` index, non-negative token / `elapsed_ms` numbers and
  list `trajectory`; `evaluators/reliability.py` reuses the field validator in
  `summarize_runs`. Missing optional fields remain allowed; malformed records
  raise `ValueError` instead of being silently coerced.
- `evaluators/report.py`: per-sample `state_snapshot_diff` attaches the snapshot
  diff by sample id; unknown snapshot ids are ignored and samples without a
  snapshot record keep `None`. Step-level trajectory attribution remains a
  planned item, not a completed long-horizon attribution feature.
- Tests cover nested dict / list order and length changes, type mismatch, empty
  containers, record field-type rejection, empty run sets, snapshot mounting
  and unknown-id handling; local baseline updated to 146 pytest items.
