# Contamination comparison boundary (offline)

This document records what the local contamination check can detect, what it
must not do, and where its authority stops. The check runs fully offline and
deterministically; it never downloads benchmark questions or calls a model.

## What the offline fixture contains

`tests/fixtures/external_benchmark_items.jsonl` holds **synthetic local records**
shaped like permitted external benchmark items. It exists to exercise the
comparison pipeline (exact prompt/answer overlap and near-duplicate token
overlap) without redistributing any restricted benchmark question.

Fixture record fields:

- `id`: synthetic local identifier, not an external benchmark record id.
- `benchmark` / `family`: label describing the synthetic suite grouping.
- `prompt` / `question`: synthetic probe text generated for this repo.
- `answer`: synthetic reference answer.

No real MMLU-Pro, GPQA, GSM8K, MATH, HumanEval, MBPP, SWE-bench, AgentBench,
IFEval, TruthfulQA or LongBench question or answer copy is committed here.

## Comparison signals

`evaluators/contamination.py` computes two deterministic signals:

- **Exact overlap**: normalized prompt fingerprint match, or normalized answer
  equality. Treated as an `error` when it matches a supplied external record.
- **Near overlap**: token-set Jaccard similarity for prompts and answers,
  compared against configurable thresholds (`--prompt-threshold`,
  `--answer-threshold`). Treated as a review `warning`.

Signals are computed from plain local strings; there is no embedding model,
remote search index, or network request involved.

## Hard boundaries

1. **No restricted benchmark copies in the repository.** `data/` and `registry/`
   store synthetic samples and metadata only. The registry keeps provenance,
   license, scoring method and risk tags; it does not redistribute questions.
2. **Heuristic, not legal or validity judgement.** A match is a lead for human
   review. It does not establish license compliance, memorization, data
   contamination, or that a benchmark is invalid.
3. **Permitted local copies only.** External records must be supplied by the
   caller from a local copy or runtime record they are licensed to use. The
   evaluator never fetches them.
4. **Thresholds are review knobs, not evidence weights.** A lower threshold
   raises recall at the cost of false positives; results must still be read with
   the sample size noted in the offline report.

## Reusing the fixture offline

- Run the CLI audit with the fixture as the external item list:

  ```bash
  python -m evaluators.cli --out reports/offline-report.json \
    --audit-out reports/sample-audit.json \
    --external-benchmark tests/fixtures/external_benchmark_items.jsonl
  ```

- To add a new offline probe record, keep it synthetic, give it a distinct
  prompt and answer, and do not paste text copied from a paid or restricted
  benchmark dataset.

## Future offline extensions

Possible deterministic extensions (documented in `contamination.py` as well):
local BM25 ranking, locally run embeddings as a candidate filter followed by
deterministic overlap scoring, and richer answer normalization in
`evaluators/textnorm.py`. Any embedding model must run locally; no external
inference service may be called from the evaluator modules.
