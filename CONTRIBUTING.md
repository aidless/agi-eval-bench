# Contributing to agi-eval-bench

Thanks for taking a look. This project is a **local, deterministic** evaluation
benchmark. Keep every change offline, reproducible and free of model judges.

## Ground rules

- **No network in evaluator modules.** No HTTP calls, package downloads,
  remote model calls or external service access.
- **No LLM judge in scoring.** Rubric, exact-match and environment-state checks
  must be deterministic functions of the record and its reference answer.
- **No invented online data.** Do not add model benchmark scores, team names,
  adoption numbers or production usage figures. Any number in a report must
  come from a local offline run.
- **Demo outputs are stubs.** `evaluators/demo.py` and its report numbers are
  wiring fixtures, not evaluation evidence; label them as stub output in any
  report or note that references them.
- **Restricted benchmark content stays out of the repo.** The registry stores
  provenance, license, scoring method and risk metadata only; do not copy
  benchmark questions into `data/` or `registry/`.

## Setup

```bash
python -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"   # pytest, ruff, pytest-cov, mypy
pytest -q
ruff check .
ruff format --check .
mypy evaluators            # optional local type check; CI runs coverage via pytest-cov
```

## Code style

- Format and lint with Ruff; the configuration lives in `pyproject.toml`.
- Run `ruff check --fix` and `ruff format` before opening a change.
- Keep evaluator modules dependency-light; standard library first.

## Samples

- Add or change samples in `scripts/build_samples.py`, then regenerate:

  ```bash
  python scripts/build_samples.py
  ```

- The committed `data/samples.jsonl` must match the builder byte-for-byte; the
  consistency test fails otherwise.
- Every sample needs a decidable answer, a concrete non-boilerplate rubric, a
  `cost_profile` and trajectory requirements where the task is agentic.
- Sample ids follow `^S-[0-9]{3}$`; do not reuse retired ids.

## Tests

- Add a focused test for new grading, audit, loader or CLI behavior.
- New enums (domain, task type, answer type, predicate) must be added to both
  `evaluators/loader.py` and `schema/sample.schema.json`; the consistency test
  covers this.
- Keep tests deterministic: fixed fixtures, fixed seeds, no wall-clock or
  random external state.

## Git and remotes

- Local commits are fine. The shell environment has no remote credentials; do
  not run a normal `git push` or a force push from scripts. Remote updates go
  through an authorized connector after any local history divergence is
  reconciled with a merge or rebase (never a force push).
- Describe what the change measures and which test covers it in the commit
  message.
