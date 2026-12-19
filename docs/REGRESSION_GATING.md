# Regression gates

A regression gate is a **pre-declared, paired decision about one metric**: did the candidate (right) get worse than the baseline (left) by at least a stated tolerance? It is available through the CLI, the authenticated loopback API, and the Compare lab's **Regression gate** panel. It prints a decision, never an adjusted significance claim and never treats non-significance as proof of no regression.

The authoritative rule is `analysis.regression_gate`. The CLI, API and browser call the same engine function; the browser does not recompute the interval or reimplement the rule. Gates use the **intent-to-treat (ITT) failure-penalized paired series** over the same attempted query set: completed defined values contribute normally; an eligible failed call contributes `0.0` for higher-is-better metrics or `1.0` for lower-is-better rates; structurally undefined metrics remain missing. Nonterminal, mismatched or otherwise blocked comparisons are not evaluated. The seeded paired 95% percentile bootstrap CI is the same series shown in Compare. `max_drop` is in the metric's 0–1 units (for example `0.02` means two points). Normative detail: [docs/benchmark/STATISTICAL_METHODS.md](benchmark/STATISTICAL_METHODS.md).

## Decision rules

`difference` is always right minus left. Direction is determined from the metric base name.

| Decision | When |
|---|---|
| `regression_detected` | For higher-is-better metrics: `difference <= -max_drop` **and** CI upper bound `< 0`. For lower-is-better metrics (`duplicate_rate`, `missing_source_rate`): `difference >= max_drop` **and** CI lower bound `> 0`. |
| `no_regression_detected` | The comparison allowed rankings, a paired metric and CI exist, the detection rule did not fire, **and** the worse-side CI bound lies within `max_drop` (non-inferiority within the declared tolerance). For higher-is-better this is `ci_low >= -max_drop`; lower-is-better is `ci_high <= max_drop`. This is not proof of equivalence or that the candidate is better. |
| `inconclusive` | The detection rule did not fire but the CI extends beyond the tolerance: the data cannot rule out a regression larger than `max_drop`. This is **not** a pass. |
| `insufficient_evidence` | A paired metric exists but has fewer than two paired observations, or no CI/difference could be estimated. This is not evidence of no regression. |
| `not_evaluated` | The comparison withheld rankings because comparability checks blocked them, or the chosen metric is not present on both sides. Resolve the comparability or top-K/metric issue first. |

The result also records `metric`, `max_drop`, `direction`, `comparison_status`, `rankings_allowed`, `n`, `difference`, `ci_low`, `ci_high`, `worse_side_ci_bound`, `non_inferiority_tolerance`, `non_inferior`, and `rule`, plus caveat/diagnostic fields. The gate is one pre-declared metric and does not adjust for multiple comparisons, annotation error or non-stationarity; the full comparison separately reports Holm-adjusted paired p-values. A limited comparison that still allows rankings can be gated; its comparability details remain visible. Only terminal completed runs with matching dataset/manifest snapshot, attempted query set, K, threshold and compatible semantics are eligible.

The Overview's *possible regression* alerts are a separate, advisory heuristic: automatic latest-versus-prior-run nDCG at a fixed −0.020 threshold. They are not this explicit gate. The gate you choose in Compare (metric and tolerance) is deterministic and engine-evaluated.

## CLI

```bash
uv run copilot-rag-benchmark -w .copilot-rag-benchmark compare \
  "$BASELINE_RUN" local-bm25 "$CANDIDATE_RUN" local-hybrid \
  --metric ndcg@5 --gate-metric ndcg@5 --max-drop 0.02 \
  --fail-on-regression --require-gate-evidence --json
```

- `--fail-on-regression` exits **5** when the gate decision is `regression_detected`.
- `--require-gate-evidence` exits non-zero unless the decision is exactly `no_regression_detected`; `inconclusive`, `insufficient_evidence`, `not_evaluated` and `regression_detected` all fail closed. Use both flags in CI.
- Without flags the command is an analysis and exits 0 even when it reports a detected regression. The `--json` payload has `ok` reflecting any requested gate failure and a `regression_gate` object with the fields above.
- `--gate-metric` defaults to `ndcg@10` and `--max-drop` to `0.02`; pass values explicitly so a changed `K` cannot silently disable the gate. Both sides must be on the same frozen dataset snapshot and `K`.

## API

`GET /api/compare?left_run=…&left_provider=…&right_run=…&right_provider=…&gate_metric=ndcg@5&max_drop=0.02`

- Without `gate_metric`, the response contains no `regression_gate`. Supplying `gate_metric` adds it; omitting `max_drop` uses `0.02`.
- `max_drop` must be a finite number between 0 and 1; invalid values or supplying `max_drop` without `gate_metric` return HTTP 400 `INVALID_PARAMETER`. Normal loopback authentication/Host/Origin checks still apply.
- The response is the existing paired comparison plus the `regression_gate` decision object; all normal compare error behavior (different datasets, unknown providers) is unchanged.

## Compare lab

After selecting a baseline and candidate, use the **Regression gate** panel: choose a paired metric, enter the maximum allowed drop (0–1), and select **Evaluate gate**. The panel then shows the badge, chosen metric/tolerance, better direction, paired `n`, delta with 95% CI, the rule and its caveat, and comparability status. It re-evaluates through the API; **Export comparison JSON** includes the last evaluated gate.

`Inconclusive`, `Not evaluated` or `Insufficient evidence` is shown as a neutral/warning state and is **not a pass**. The panel also shows the worse-side bound and non-inferiority tolerance when available. The gate form only appears when there are pairable metrics. Changing the selected runs keeps the chosen gate request and recomputes it against the new comparison.

## CI example

Store a baseline run id and its workspace artifact from a trusted commit; run the candidate on the same dataset snapshot and `K`; then add this step. Use a protected workflow with read-only permissions and the same pinned environment/dependency lock as the baseline.

```yaml
- name: Regression gate
  env:
    BASELINE_RUN: ${{ vars.BASELINE_RUN_ID }}
    CANDIDATE_RUN: ${{ vars.CANDIDATE_RUN_ID }}
  run: |
    uv run copilot-rag-benchmark -w .copilot-rag-benchmark compare \
      "$BASELINE_RUN" local-bm25 "$CANDIDATE_RUN" local-hybrid \
      --metric ndcg@5 --gate-metric ndcg@5 --max-drop 0.02 \
      --fail-on-regression --require-gate-evidence --json | tee gate.json
```

The exit status fails the job on a detected regression or any non-conclusive gate. Upload `gate.json` as a build artifact for audit. Do not choose `--gate-metric` or `--max-drop` after seeing candidate results, and do not compare runs from different dataset snapshots, different K, or fixture/live modes as equivalent. A synthetic local run is a CI mechanism test, not evidence of a provider's production quality. See [EVALUATION_METHODOLOGY.md](../EVALUATION_METHODOLOGY.md), [API_CAPABILITIES.md](../API_CAPABILITIES.md), and [QUALITY_SCORECARD.md](QUALITY_SCORECARD.md) for the wider evidence rules.

## Machine-readable CI formats

The compare command can additionally write the regression-gate decision for CI consumers without changing JSON/human output or exit semantics:

- `--junit-output PATH` writes a one-test JUnit `<testsuite>`: `no_regression_detected` is a passing testcase, `regression_detected` is a `<failure>`, and inconclusive/insufficient/not-evaluated decisions are `<error>` (never a skipped or passing test). The gate fields are also exposed as JUnit properties.
- `--sarif-output PATH` writes SARIF 2.1.0 with rule `RAG-REGRESSION-GATE`: `regression_detected` maps to level `error`, `no_regression_detected` to `note`, and inconclusive/insufficient/not-evaluated to `warning` with gate properties in the result. Severity annotations do not replace the CLI exit status; use `--require-gate-evidence` when CI must fail on any non-conclusive gate.

Both files are derived from the same `analysis.regression_gate` decision object as `--json`; no rule is recomputed. Paths are created atomically-ish by the CLI writer and are suitable as CI artifacts. Escaping is handled by the XML/JSON serializers.
