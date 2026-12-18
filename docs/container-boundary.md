# Container boundary (offline test runner)

`Dockerfile` packages the committed source and dev extras into a clean Python
image whose default command runs the existing pytest gate. The image is a
reproducible local test environment, **not** a production deployment, a served
API, or a hardened code-execution sandbox.

## Current status

This repository was authored in a VM without a Docker daemon (`docker` is not
on `PATH`). The image has therefore **not been built or run on that machine**;
no container build log, test run inside the image, or image size measurement
is recorded here. The verified green gate in this repository is the local
host pytest run described in `README.md`; a future Docker run must produce its
own evidence before any container result is quoted.

## Build and run

```bash
# Build the test-runner image (dependency installation happens at build time)
docker build -t agi-eval-bench .

# Default command: run the offline pytest gate
docker run --rm agi-eval-bench

# Lint and format checks inside the same image
docker run --rm agi-eval-bench ruff check .
docker run --rm agi-eval-bench ruff format --check .

# Optional coverage run; writes only local console output unless a report
# path is mounted from the host
docker run --rm agi-eval-bench pytest -q --cov=evaluators
```

The working directory inside the image is `/app`; source trees copied there
are `evaluators/`, `transforms/`, `schema/`, `registry/`, `data/`, `scripts/`
and `tests/`.

## Exit codes and logs

- `pytest` exits `0` when all tests pass and a non-zero code on any failure;
  failure tracebacks and assertion diffs go to stdout/stderr.
- `ruff check` and `ruff format --check` exit `0` when clean and non-zero on
  lint or formatting violations; rule names and file:line positions appear in
  the command output.
- The container exits with the same code as the command it runs. There is no
  persistent report file inside the image; `reports/`, caches and Python bytecode
  are excluded by `.dockerignore`. A host-mounted volume is required to keep a
  generated report outside the container.

## What the container does not claim

1. **No service or network listener.** The image exposes no port and starts no
   server; the default command exits after the test run finishes.
2. **No model or benchmark download.** The pytest run reads only committed
   local fixtures. Build-time `pip install` fetches declared Python extras from
   PyPI; runtime evaluation makes no network request.
3. **The sandbox stub stays a stub.** `evaluators/sandbox.py` still returns
   `unexecuted`; running tests inside a container does not turn it into an
   isolated code runner. Real process, memory, filesystem and network isolation
   must be provided by a separately registered runner adapter.
4. **Not a production-hardened deployment.** The image does not configure a
   non-root service, secrets management, resource limits or network policy;
   those would belong to a separate production deployment decision.
5. **No bundled secrets or restricted data.** No model weights, benchmark
   question copies, credentials or adoption metrics are committed to the image.
