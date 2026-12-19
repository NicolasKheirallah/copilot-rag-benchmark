# Verification scripts

The gate ledger is [../GATES.md](../GATES.md). Each script runs real checks, fails non-zero on an assertion/command failure, and prints its success marker only after all assertions pass.

| Script | Gate | What it actually checks |
|---|---|---|
| `verify-docs.mjs` | G1 | All eight Phase 0 research documents exist, have a title/research date/sources, minimum content, and no unresolved placeholders. |
| `run-python-tests.mjs` | G2 | Runs `uv run pytest -q` over unit, scientific-validation, integration, API, security and CLI tests. |
| `verify-cli-demo.mjs` | G3 | Creates a clean temporary workspace, seeds the demo dataset, validates it, completes a 54-call local benchmark, verifies terminal resume refusal leaves evidence unchanged, compares providers, writes four reports, and exports the dataset. Reports the temp workspace only on failure; cleans it in a finally block. |
| `verify-ui.mjs` | G4 | Runs Vitest, TypeScript check, and production build for `apps/app`. |
| `verify-e2e.mjs` | G5 | Rebuilds the production UI, then runs Playwright flows. Playwright's global setup initializes a fresh workspace and starts its own loopback engine on port 8811 (override with `COPILOT_E2E_PORT`/`COPILOT_E2E_TOKEN`). Two Chromium flows cover builder → run → Query Inspector → compare → reports and pre-run navigation/palette; accessibility smoke uses axe-core with thirteen rule families. |
| `verify-security.mjs` | G6 | Runs security-focused and boundary tests: PKCE/no client secret/token redaction, KQL injection rejection, report escaping/formula mitigation/raw omission, API auth/Host/Origin/path traversal, adapter failures, fixture usage honesty, plus the independent-review regression checks in `tests/test_review_security.py` (Graph filtered-query escape, Work IQ error redaction, PKCE state, CSP, NUL paths). |
| `verify-project-docs.mjs` | G7 | Checks required repository documents, local Markdown link resolution across project docs, CI workflow, templates/examples, license, no placeholders in project docs, and scorecard structural requirements. |
| `verify-scorecard.mjs` | G8 | Checks the quality scorecard's review-disposition/limitations/evidence structure and confirms no open disposition lacks a status; checks referenced verification scripts exist. It does not replace the actual gate runs. |
| `verify-answer-evaluation.mjs` | G9 | Runs the deterministic grounded-answer artifact worked examples, contract rejection, reference-token overlap, seeded summary, partial-coverage contract, and `answers evaluate` CLI tests. |
| `verify-answer-lab.mjs` | G10 | Runs the answer-evaluation persistence and API tests plus the Evaluation Lab component tests (import, submit, cached-provider race, stored partial result, validation). The full browser path also runs in G5. |
| `verify-llm-judge.mjs` | G11 | Runs the experimental LLM-judge tests: endpoint safety, explicit consent before transport, prompt/payload identity, strict judge-output validation, repeated-judgment averaging and raw agreement, context-budget truncation, error isolation, run coverage and the `answers judge` CLI. All network I/O is fake-transport or loopback; no live judge provider was called. |
| `verify-lint.mjs` | G12 | Runs `uv run ruff check . --no-cache` over source, tests, scripts and project code with rules E, F, I, UP, B and SIM. The CLI module has an explicit per-file exception for Typer option declarations (B008). |
| `verify-regression-gate.mjs` | G13 | Runs the gate unit tests (higher- and lower-is-better direction, comparability withholding, insufficient evidence, invalid tolerance), compare API parameter/validation checks, CLI gate exit codes and the Compare lab form/render test. |
| `verify-judge-persistence.mjs` | G14 | Runs judge-store immutability/list/detail/cascade tests, the judge CLI's saved-record test, the authenticated read-only judge-evaluation API test, and the Evaluation Lab stored-estimate panel test. No judge endpoint is called. |
| `verify-bundle-budget.mjs` | G15 | Builds the production UI and asserts the HTML entry chunk is ≤ 600 kB raw / ≤ 170 kB gzip and at least ten page chunks are dynamically imported. Reports the measured entry chunk and chunk count. |
| `verify-extractive-answers.mjs` | G16 | Runs deterministic sentence-selection, token-boundary clipping, deduplication/abstention, parameter validation, run-level coverage/partial cases, schema/provenance, repeated-generation determinism and CLI generate→evaluate workflow tests. No network or LLM call. |
| `verify-extractive-integration.mjs` | G17 | Runs the extractive-generation API test (auth, option validation, stateless response, evaluation handoff), CLI baseline suites, and all Evaluation Lab component tests including the generate → load → evaluate and provider-change-clearing paths. |
| `verify-provider-plugins.mjs` | G18 | Runs the six provider-plugin core tests plus all provider tests: public registration/listing, completed plugin run, env-module loading through the real CLI, invalid registration/factory/config, and API/CLI mode-aware config builders. Then invokes the example adapter through the real CLI with explicit env/PYTHONPATH and asserts its metadata carries no live-verification claim. |
| `verify-import-robustness.mjs` | G19 | Runs the eight malformed-import mutation tests (wrong JSON collection/manifest shapes, invalid UTF-8, non-object BEIR metadata, non-finite/missing qrel grades, bad CSV encoding, unknown JSONL record types, corrupt/invalid Parquet) plus all dataset export/import round-trip tests. Every case must raise `DatasetValidationError`; no valid round-trip may regress. |
| `verify-judge-agreement.mjs` | G20 | Runs the LLM-judge suite's Fleiss kappa known examples, undefined designs, repeated-judgment result and summary counts, plus the Evaluation Lab stored-estimate panel tests. Confirms chance-corrected claim-verdict repeat consistency is distinct from human calibration and raw answer-relevance agreement is unchanged. |
| `verify-provider-key-validation.mjs` | G21 | Runs the full API and CLI suites plus new real-server API preflight cases for list/dict/non-string provider keys and CLI config-file cases; asserts structured HTTP 400 `CONFIG_ERROR` instead of uncaught unhashable TypeError/500. |
| `verify-judge-calibration.mjs` | G22 | Runs the real CLI template → filled labels → agreement-score workflow on a stored judge result: blind blank worksheet and reconstructed evidence, provenance/hash/evaluation/item/label rejection, undefined coefficient cases, coverage/confusions, Cohen and quadratic-weighted κ, and no calibration-result persistence. |
| `verify-schema-compatibility.mjs` | G23 | Runs SQLite schema-version guard cases (fresh/current initialization; unversioned nonempty refusal; newer/negative versions fail without restamping) and dataset-manifest version validation through direct and canonical-loader paths. |
| `verify-annotator-agreement.mjs` | G24 | Runs the three-annotator CLI end-to-end `answers calibration-agreement` test: complete-case pairwise n, raw/exact/within-one and defined-only κ means, missing labels, unique-id/too-few-annotator rejection and no persistence. |
| `verify-workspace-onboarding.mjs` | G25 | Runs the uninitialized-workspace API tests (authenticated status, structured 409 gate, validation, demo/empty init and idempotent retry) and the `WorkspaceGate` component tests (route blocking, demo choice, empty option, refetch and error state). |
| `verify-llm-answer-generation.mjs` | G26 | Runs the optional LLM answer-generation suite: consent/key gating before transport, fixed fixed-prompt JSON evidence boundary, context budgets, strict answer/citation validation, structured CLI errors and a real local 27-query document/report run. |
| `verify-llm-answer-api.mjs` | G27 | Runs the authenticated stateless LLM-answers API test: consent/strict-config refusal, fixed server key only, full fake-transport response, evaluator handoff, no persistence and structured 502 errors. |
| `verify-llm-answer-ui.mjs` | G28 | Runs the Evaluation Lab LLM-generation panel tests: consent-gated endpoint/model request, all-citation preview/download, evaluate handoff, provider-change clearing and API-error feedback. |
| `verify-judge-api.mjs` | G29 | Runs the authenticated consent-gated judge-evaluation creation API test: strict config/answers, fixed server judge key, 27-answer two-repeat fake-transport evaluation, list/detail readback and no-partial/invalid-input transport. |
| `verify-judge-ui.mjs` | G30 | Runs Evaluation Lab judge-creation form tests: loaded-answer requirement, endpoint/model/repeats, consent and full-coverage gates, successful API request and stored-result selection. |
| `verify-desktop.mjs` | G31 | Runs `cargo fmt --check`, clippy with `-D warnings`, `cargo check` and the Rust loopback URL-validation unit test for the Tauri scaffold, then the five desktop launcher tests (URL validation, env-only token handoff, timeout, failure cleanup and empty-command refusal). This is a development-launcher/compile gate, not installer or packaging evidence. |

## Run

```bash
node scripts/verify-docs.mjs
node scripts/run-python-tests.mjs
node scripts/verify-cli-demo.mjs
node scripts/verify-ui.mjs
node scripts/verify-e2e.mjs
node scripts/verify-security.mjs
node scripts/verify-project-docs.mjs
node scripts/verify-scorecard.mjs
node scripts/verify-answer-evaluation.mjs
node scripts/verify-answer-lab.mjs
node scripts/verify-llm-judge.mjs
node scripts/verify-lint.mjs
node scripts/verify-regression-gate.mjs
node scripts/verify-judge-persistence.mjs
node scripts/verify-bundle-budget.mjs
node scripts/verify-extractive-answers.mjs
node scripts/verify-extractive-integration.mjs
node scripts/verify-provider-plugins.mjs
node scripts/verify-import-robustness.mjs
node scripts/verify-judge-agreement.mjs
node scripts/verify-provider-key-validation.mjs
node scripts/verify-judge-calibration.mjs
node scripts/verify-schema-compatibility.mjs
node scripts/verify-annotator-agreement.mjs
node scripts/verify-workspace-onboarding.mjs
node scripts/verify-llm-answer-generation.mjs
node scripts/verify-llm-answer-api.mjs
node scripts/verify-llm-answer-ui.mjs
node scripts/verify-judge-api.mjs
node scripts/verify-judge-ui.mjs
```

Prerequisites: `uv sync --extra dev`, `pnpm --dir apps/app install`, and a matching Chromium (`pnpm --dir apps/app exec playwright install chromium`). The E2E script starts its own engine; other scripts assume the checked-in dependencies are installed.

The shared helper `lib/verify.mjs` runs commands without shell interpolation except where Windows requires `shell: true` for `.cmd` shims. Scripts never print secrets; E2E logs are suppressed unless startup fails. The Playwright config uses a test-only token and a dedicated `.e2e/playwright-ui` workspace, which is gitignored.

## About the unlazy ledger

`GATES.md` was passed through the local unlazy `gate-check.mjs --approve` tool after these scripts existed. Approval keys bind the exact check command/expectation/cwd/platform; changing a CHECK/EXPECT and re-running it may require re-approval. Do not edit `.unlazy/` state files by hand. CI runs direct commands, not the local approval ledger.

## Desktop development launcher (not a gate)

`uv run python scripts/desktop_launcher.py --workspace .copilot-rag-benchmark` starts the current-environment Python engine, waits for its `Local URL:` line, validates loopback http, and starts the Tauri shell with the URL in the child environment only (never printed). It stops the engine when the shell exits or startup fails/times out. `--timeout` sets startup seconds; `--shell-command` (last option) overrides `cargo run --manifest-path …`. This is a source-checkout development tool, not packaging. See [apps/desktop/README.md](../apps/desktop/README.md).

## Manual performance probe (not a gate)

`uv run python scripts/performance_probe.py --copies 100 --trials 3 --warmup 1 --providers local-bm25,local-hybrid --concurrency 4` clones the deterministic synthetic corpus (100× = 5,200 documents, unchanged 27 queries), runs local benchmarks in a temporary workspace and reports median/min/max `run_benchmark` seconds, derived `pairs_per_run / wall-clock seconds` throughput plus process peak RSS. `--concurrency` accepts 1–32 and is part of the v2 JSON (`workload.concurrency`); `--json` emits the full report. Throughput includes runner/store/reporting overhead. This is an engineering measurement on the current machine only—not a quality metric, CI threshold or performance SLA. See [docs/QUALITY_SCORECARD.md](../docs/QUALITY_SCORECARD.md).

## Dependency advisory audit (online, not a gate)

`node scripts/audit-dependencies.mjs` exports the frozen Python lock, runs pinned `pip-audit 2.10.1` against OSV, and checks the production and full Node dependency graphs with `pnpm audit`. The CI workflow runs the same script as a separate network-dependent `dependency-audit` job. Results are point-in-time advisory lookups; GitHub-hosted CI execution has not been observed. See [SECURITY.md](../SECURITY.md) for the latest local record and its boundary.
