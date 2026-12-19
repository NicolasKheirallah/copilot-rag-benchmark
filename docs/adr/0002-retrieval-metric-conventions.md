# ADR 0002: Retrieval metric conventions and comparison gates

- Status: Accepted
- Date: 2026-12-18
- Context: v0.1 foundation

## Context

Common RAG evaluation products combine retrieval, generation, and judge scores into leaderboards. That hides missing judgments, incomparable result units, score semantics differences, and sampling uncertainty. This project must make honest comparisons possible before adding more metrics.

## Decision

- v0.1 reports deterministic retrieval metrics against qrels: Precision@K, Recall@K, Hit Rate@K, MRR@K, MAP@K, exponential-gain nDCG@K, micro coverage, duplicate rate, and missing-source rate. No composite score or array of grounded-answer metrics.
- Unjudged documents are non-relevant. Positive relevant grades use a configurable threshold; the unjudged relevance weight accepts only 0.
- Metric v2.0: a mapped duplicate hit keeps its own rank slot with zero gain after the first occurrence (no promotion of later hits) and remains in the duplicate diagnostic; unmapped hits keep original rank slots and cannot match qrels.
- Precision denominator is K. Recall-type metrics are undefined without a positive judgment. Failed calls have no metric values and do not become zero in macro means; error rate and valid n expose failures.
- Per-query uncertainty uses seeded percentile bootstrap CIs over queries. Paired comparisons align by query id and use only values defined on both sides; difference is right minus left. The interval describes query-sampling variability only.
- Comparability checks evaluate shared corpus/qrels, result limit, result unit, filter expressibility, access scope, corpus binding, freshness, fixture execution, score-semantics disclosure, and synthetic disclosure. Integrity limitations withhold rankings; blocked filters/limits prevent a run from starting. Raw provider scores never enter cross-provider metrics.
- Synthetic and fixture labels change the interpretation of every result and are present in UI, data, and reports.

## Consequences

- Results are more conservative than a single leaderboard but diagnostic and defensible. Partial or failed runs remain useful without hiding missingness.
- Users cannot force incomparable evidence into a ranking without changing provider/config/dataset to make checks pass.
- The metric contract is versioned by docs/tests; changing it requires worked-example tests and documentation updates. Grounded-answer and judge work must be separately versioned.
- Comparisons of native score calibration are explicitly out of scope.

## Evidence

`src/copilot_rag_benchmark/metrics.py`, `statistics.py`, `comparability.py`, `tests/test_metrics.py`, `tests/test_comparability.py`, `tests/test_runner.py`, and [EVALUATION_METHODOLOGY.md](../../EVALUATION_METHODOLOGY.md).
