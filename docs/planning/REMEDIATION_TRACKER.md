# Remediation Tracker

Status: **Phase 0 in progress.** No source code has been changed yet. This file records the baseline and the defects confirmed by reading the code. None of them is fixed yet.

## Baseline (2026-12-19)

| Item | Result |
|---|---|
| Git commit | None. The repository has no commits; branch `master` is unborn. A source snapshot was taken outside the repo before any change. |
| Python (venv) | 3.11.15 · pydantic 2.14.4 · typer 0.29.5 · pyarrow 23.0.1 |
| Node | v22.23.2 |
| `pytest -q` | 289 passed in about 9.5 s. 42 Typer `is_flag` DeprecationWarnings come from typer/params.py, not project code. |
| `ruff check src tests scripts examples` | All checks passed |
| `tsc --noEmit` (apps/app) | exit 0 |
| `vitest run` (apps/app) | 16 files, 81 tests passed |
| `cargo check --offline` (desktop) | exit 0 |
| `fixtures/` | Empty directory |

## Confirmed defects (found by reading the code, not reproduced yet)

| ID | Sev | Area | Defect | Evidence | Planned fix |
|---|---|---|---|---|---|
| RAG-DEF-001 | P0 | Stats / CI gate | `regression_gate` returns `no_regression_detected` whenever the CI does not prove a drop. That includes a large observed drop with a wide CI (e.g. Δ=-0.05, CI [-0.20, 0.10]). As a result, `--require-gate-evidence` passes on inconclusive evidence. | `analysis.py` `regression_gate` | Use three outcomes: `regression_detected`, `no_regression_detected` only when the worse-side CI bound is within `max_drop` (non-inferiority), and otherwise `inconclusive`. `--require-gate-evidence` fails on `inconclusive`. |
| RAG-DEF-002 | P0 | Stats / fairness | Paired comparisons and the gate use only queries completed on **both** sides. One-sided provider failures are dropped without any notice, so a candidate that fails many queries can still pass the gate. | `analysis.py` `compare_runs` (`left_completed_ids & right_completed_ids`), `statistics.paired_bootstrap_difference` | Add a failure-penalized (intent-to-treat) paired series, where a failed query is scored as an empty ranking. Report excluded counts and add a `paired_failure_parity` check. Gate on the penalized series. |
| RAG-DEF-003 | P0 | Metrics / provider semantics | `ranking_policy` (`provider_order` / `score_desc_derived` / `unranked`) is declared by providers but never read by the metric engine or the comparability checks. MRR, MAP and nDCG would be computed for `unranked` responses. Copilot's derived score ranking is compared with Graph's native order without a label. | `grep ranking_policy` only hits models, providers and UI. `metrics.evaluate_retrieval`, `comparability.evaluate_comparability` | Set rank-sensitive metrics to `None` for `unranked`. Add a `ranking_semantics` comparability check that rates mixed policies as "limited". |
| RAG-DEF-004 | P1 | Metrics | A duplicate hit inside top-K is removed, and the following documents move up a rank. A provider that returns `[A, A, B]` gets the same MRR/AP/nDCG credit for B as one that returns `[A, B, X]`. Unmapped hits keep their slot, so the two cases are handled inconsistently. | `metrics.dedupe_retrieved_ids`, `evaluate_retrieval` | Duplicates keep their slot with zero gain. This is a documented metric change: amend ADR-0002, update the CHANGELOG, and record a metric-version field in the run manifest. |
| RAG-DEF-005 | P2 | Stats | `probability_improved` is the share of bootstrap means above 0, not a probability. There is no significance test, effect size, multiple-comparison correction or small-sample warning, and percentile bootstrap intervals are too narrow for small n. | `statistics.paired_bootstrap_difference` | Add a paired sign-flip randomization test, Cohen's d_z and Holm correction across metrics, plus an n-based warning. Keep the old field for compatibility and document what it means. |
| RAG-DEF-006 | P2 | Reporting | Provider headline means use completed queries only. The error rate is reported separately, but no failure-penalized mean is shown next to them. | `statistics.summarize_provider` | Show a failure-penalized mean next to each metric. This shares its implementation with DEF-002. |
| RAG-DEF-007 | P3 | Comparability | In `compare_runs`, the `same_top_k` check has severity `"warning"` even when it passes. Other checks use `"pass"`. | `analysis.py` `compare_runs` checks list | Make its severity match the other checks. |

## Not yet audited

The runner (concurrency, resume, cancellation), store transactions, the providers in depth, datasets, synthetic data, the LLM judge, the API/auth and security, performance, the UI, competitive research, and the MoSCoW inventory. Required docs from the program brief, other than this file, have not been written.
