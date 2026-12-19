# Development Guide

This guide is for working on the v0.1.0 foundation. It assumes macOS/Linux-like shell syntax; Windows is a CI target, not the environment these commands were observed on.

## Prerequisites

- Python 3.11–3.13 and [uv](https://docs.astral.sh/uv/)
- Node.js 22+ and pnpm 12 (the app's `packageManager`/lockfile are committed)
- Chromium for Playwright (`pnpm --dir apps/app exec playwright install chromium`)
- Rust 1.77+ and platform Tauri prerequisites if you want to try the desktop scaffold

Versions observed while building: Python 3.11.15 (via uv), Node 22.23.2, pnpm 12.29.0, cargo 1.98, macOS arm64.

## Python environment

```bash
uv sync --extra dev
uv run copilot-rag-benchmark --help
uv run copilot-rag-benchmark init --demo
uv run pytest -q
```

Optional extras: `uv sync --extra embeddings` (Sentence Transformers), `--extra mcp` (Work IQ live transport via official MCP SDK), `--extra keyring` (OS keychain token storage). These extras were not exercised for live/vendor claims in this build. Use `uv lock` when intentionally changing dependencies.

### Test layout

`tests/conftest.py` provides a temporary initialized workspace and synthetic bundle. Suites cover:

- `test_metrics.py` — independently worked metric values, missingness, dedup, unmapped slots, nDCG, bootstrap.
- `test_datasets.py` — determinism, validation, ACL/qrel consistency, roundtrips, checksums/traversal.
- `test_import_robustness.py` — malformed JSON/JSONL/BEIR/CSV/Parquet shapes, encodings and missing/non-finite qrel grades raise `DatasetValidationError`; no raw parser exception or silent zero grade; gate G19 also reruns dataset round-trips.
- `test_filters.py` — KQL allowlist safety and local filter semantics.
- `test_providers.py` — registry, resolver, local baselines, error mapping/redaction.
- `test_microsoft_adapters.py` — fixture normalized shapes, request bodies, typed failures, fixture usage honesty.
- `test_comparability.py` — passing/blocking checks and kit-specific gate logic.
- `test_runner.py` — checkpoints, retries, pause/resume, failure isolation, comparisons, store reopen.
- `test_reports.py` — report sections, escaping, formula mitigation, raw-payload omission.
- `test_api.py` — auth/Host/Origin, static serving/traversal, preflight→job→query detail→compare→reports.
- `test_cli.py` — CLI workflows, JSON output, exit codes, resume/cancel commands.
- `test_security.py` — PKCE/no client secret, token non-disclosure, redaction, doctor JSON.
- `test_review_security.py` — independent-review regressions: Graph filtered-query KQL escape and preflight refusal, Work IQ error redaction, full loopback PKCE state flow, every-HTML CSP, NUL path.
- `test_review_workflow.py` — non-mutating doctor diagnostics and CLI fixture-mode selected-query workflow (unfiltered accepted, filtered blocked).
- `test_answer_evaluation.py` — answer-artifact contract rejection, worked-example citation/reference metrics, undefined/abstained behavior, seeded summary, partial-coverage rules, `answers evaluate` CLI JSON/output, and append-only `answer_evaluations` persistence/cascade.
- `EvaluationLab.test.tsx` — Evaluation Lab empty state, answer-artifact upload and submission, cached-run-detail provider regression, persisted partial result reopen, validation error state, and per-query citation detail rendering.
- `EvaluationLab.test.tsx` also covers the stored uncalibrated judge-estimate panel: list selection, read-only display, metric table and per-query detail.
- `EvaluationLab.test.tsx` also covers the offline extractive-baseline workflow: option inputs, generate API parameters, loaded-artifact feedback, evaluate handoff and clearing generated answers on provider change.
- `EvaluationLab.test.tsx` also covers the consent-gated LLM answer-generation panel: endpoint/model inputs, consent-gated API request, loaded source/document, multi-citation preview/download, evaluate handoff, provider-change clearing and inline API error.
- `EvaluationLab.test.tsx` also covers the consent-gated LLM-judge creation form: loaded-answer requirement, endpoint/model/repeats, consent and full-coverage gates, create API arguments and selecting the stored evaluation after success.
A deferred-request test also verifies run/provider/file controls lock while the LLM request is pending and re-enable after success.
- `Compare.test.tsx` — paired metric filtering, live-refresh behavior, and the engine-backed regression-gate form (invalid tolerance alert, API gate request, rendered decision/CI/rule).
- `test_llm_judge.py` — experimental judge endpoint validation, explicit consent/API-key gates before transport, fixed prompt/payload identity, strict claim/evidence/relevance output validation, repeated-judgment averaging, raw modal agreement and defined-case claim-verdict Fleiss κ, context-budget truncation/omission, per-repeat error isolation, full-coverage run joining and the `answers judge` CLI with fake transports.
- `test_llm_answer_generation.py` — optional LLM answer generator consent/endpoint/API-key gates, fixed system prompt and single JSON question/evidence boundary, context-budget truncation, strict answered/abstained contract and in-range citation validation, structured HTTP/invalid-output CLI errors, and a real local 27-query `answers generate-llm` run writing a loadable answer document plus report (G26). The authenticated `POST /api/runs/{run_id}/llm-answers` API boundary is tested in `tests/test_api.py` under G27 (consent/strict config, fixed server key, evaluator-compatible output, no persistence, structured 502 errors).
- `test_regression_gate.py` — direction-aware higher-/lower-is-better gate rules, comparability withholding, missing metrics, insufficient evidence and invalid tolerance values.
- `test_judge_persistence.py` — append-only `judge_evaluations` records, metadata/list shape, full detail, run-delete cascade and caller-dict non-mutation.
- `test_api.py` now includes authenticated `POST /api/runs/{run_id}/judge-evaluations` under G29: consent/strict config/answer validation before transport, fixed server-side judge key, 27-answer two-repeat fake evaluation persisted and readable through list/detail, no partial save and missing-run 404.
- `test_judge_calibration.py` — CLI `answers calibration-template` → filled labels → `answers calibration-score` on a real stored judge result; blind blank worksheet with reconstructed evidence, provenance/label/unknown-item rejection, undefined coefficient cases and no persistence; seeded paired-item bootstrap interval determinism/threshold/null cases via `--bootstrap-samples`; plus the 3-annotator `answers calibration-agreement` path (pairwise complete-case n/agreement, missingness, defined-only means, duplicate-id/single-file refusal, per-pair bootstrap metadata).
- `test_sqlite_schema_version.py` — fresh SQLite store initialization and WAL, empty zero-version initialization, refusal of existing objects without a version stamp, newer/negative version refusal without restamping, current reopening, no config/marker writes from `initialize()` when the schema is newer, and injected-DDL failures that roll back partial objects/version stamps.
- `test_dataset_schema_version.py` — manifest default version, direct rejection of an unknown version, canonical `DatasetStore.load` wrapping it as `DatasetValidationError`, and the package-level `SCHEMA_VERSION` re-export matching the model constant.
- `test_extractive_answers.py` — deterministic query-term sentence selection, exact in-context citation ranks, token-boundary clipping, deduplication and abstention, invalid parameters, full/partial run coverage, provenance and CLI `answers generate` → `answers evaluate` workflow.
- `test_provider_plugins.py` — public external-provider registration/listing, capability and factory rejection, a completed local plugin run, explicit env-module loading through the CLI, working example, API/CLI default-local mode handling and missing-env module structured CLI error; gate G18.

All tests avoid live Microsoft network calls; provider transport is injected or fixture-backed.

### Coverage and packaging

```bash
uv run pytest -q --cov=copilot_rag_benchmark --cov-report=term-missing:skip-covered
uv build
```

The observed local coverage was 84% statement/branch coverage after the 2026-12-19 extractive-answer integration (not a target guarantee). Optional extras/auth browser flows are not fully exercised. Review `dist/` and `.venv/` are gitignored. Run `uv run ruff check . --no-cache` if you change Python; gate G12 and the CI Python job run the same command.

## UI development

```bash
pnpm --dir apps/app install
pnpm --dir apps/app typecheck
pnpm --dir apps/app test
pnpm --dir apps/app build
```

`pnpm --dir apps/app build` runs TypeScript then Vite and writes `apps/app/dist`.

### Local browser development

1. Start the Python engine in a workspace with a demo dataset:

   ```bash
   uv run copilot-rag-benchmark init --demo
   uv run copilot-rag-benchmark serve --port 8791 --no-open
   ```

   The server prints an authenticated launch URL with `?token=…` (it binds loopback only). Do not share it. Running `serve` without `--ui-dir` exposes the API and a small API-only page.

2. In another terminal run the Vite dev server:

   ```bash
   pnpm --dir apps/app dev
   ```

   Vite runs on port 5173 with a strict port and proxies `/api` to `http://127.0.0.1:8791` by default; override with `COPILOT_RAG_ENGINE_URL`. The proxy sets a loopback Origin matching the engine so the Host/Origin checks are meaningful. The production flow (build, then `serve --ui-dir apps/app/dist`) is what the E2E suite verifies.

3. Open the launch URL printed by the engine (or the Vite URL plus `?token=<per-process token>` as development requires). The token is held in `sessionStorage` for that browser tab/session, never in workspace files.

### Frontend map

- `src/api/types.ts` and `src/api/client.ts` — typed local API and session token handling.
- `src/pages/` — route pages (Overview, Datasets, Providers, BenchmarkBuilder, Runs, RunDashboard, Compare, EvaluationLab, Reports, Settings, ResultsRedirect).
- `src/components/` — AppShell, CommandPalette, ComparabilityPanel, QueryInspector, charts, shared Fluent UI primitives.
- `src/stores/ui.ts` — persisted appearance/sidebar stores.
- `src/styles.css` — Fluent-token design system/global styles. **Portal FluentProviders inherit the wrapper class; never style bare `.fluent-root` with page geometry** (a tooltip provider would cover the app). Use `#root > .fluent-root` and `.app-surface[data-density=…]`.
- `src/lib/format.ts` — formatting and status labels.

The font stack prefers Segoe UI Variable and falls back on other OSes. Theme is resolved through FluentProvider (`webLightTheme`, `webDarkTheme`, `teamsHighContrastTheme`); the `<html data-theme>` attribute is for CSS hooks, not the sole theme source.

### Component tests

Vitest runs in jsdom with `@testing-library/react`; `src/test/setup.ts` mocks `ResizeObserver` and `matchMedia`. See `src/lib/format.test.ts` and `src/components/ComparabilityPanel.test.tsx` for current examples. Prefer accessible roles in queries.

## Browser E2E tests

```bash
pnpm --dir apps/app exec playwright install chromium
pnpm --dir apps/app exec playwright test
```

`apps/app/playwright.config.ts` uses `e2e/global-setup.ts`, which:

1. removes `.e2e/playwright-ui` and initializes a fresh workspace with the synthetic demo dataset using `uv run copilot-rag-benchmark`;
2. starts the loopback engine serving `apps/app/dist` on `127.0.0.1:8811` with a test-only process token;
3. waits for authenticated health, returns cleanup that terminates the server;
4. sets Playwright `baseURL` and `bypassCSP` (CSP is separately tested by the Python API suite; axe-core is injected through a local path for smoke checks).

Environment overrides: `COPILOT_E2E_PORT` and `COPILOT_E2E_TOKEN`. Do not commit launch URLs/tokens. The browser suite starts its own Python engine, so `uv sync --extra dev` must have run. It uses the built `dist`; rebuild before running after UI changes (the gate script does this for you).

The Playwright spec runs four Chromium flows: empty-state/navigation/provider/lab/command-palette plus Settings dark/high-contrast theme switch, reload persistence and axe smoke; builder → run → Query Inspector → compare → reports → imported answer evaluation → extractive baseline generation/download/review/evaluation → LLM generation and consent-gated judge creation against fake loopback endpoints → Reports revisit with the supplementary evaluation section and axe smoke; the isolated uninitialized-workspace onboarding flow; and Datasets generation → detail → canonical JSON download → import a changed id/version → imported detail axe smoke → relevance search/missing-positive filter/empty-state axe smoke after zeroing one imported query’s grades. All include axe-core smoke checks with 13 rule families where applicable. `bypassCSP` does not disable application logic; CSP/headers are asserted in Python API tests. The suite is not a full WCAG conformance audit or a cross-browser matrix.

## Gate scripts and CI

Gate entry points are documented in [scripts/README.md](../scripts/README.md) and [GATES.md](../GATES.md). They print their success marker only after assertions pass. Run a single gate, e.g.:

```bash
node scripts/verify-cli-demo.mjs
node scripts/verify-e2e.mjs
node scripts/verify-lint.mjs
```

The repository's GATES ledger was completed with the unlazy gate checker after the scripts existed. `GATES.md` records which commands ran; it is not a substitute for CI.

CI (`.github/workflows/ci.yml`) is split into Python (Ubuntu/Windows/macOS × Python 3.11/3.13 where configured), UI (Ubuntu, Python via uv, Node 22/pnpm, Chromium), a desktop scaffold/launcher job (Ubuntu/Windows/macOS; installs Linux WebKit build prerequisites and runs `verify-desktop.mjs`) and a network-dependent dependency-audit job. It runs direct commands, not the local unlazy ledger. **CI execution on GitHub has not been observed from this build**; only local macOS results are measured evidence. The workflow covers `uv sync --extra dev`, `ruff check`, pytest, pnpm install/test/build, Playwright install/test, `uv build`, `node scripts/verify-desktop.mjs` on three desktop OSes, and `node scripts/audit-dependencies.mjs`. Run that audit locally with `node scripts/audit-dependencies.mjs`: it exports the frozen Python lock, runs pinned `pip-audit` against OSV, and audits both Node graphs. It is not a gate and returns point-in-time results. Run the lint gate locally with `uv run ruff check . --no-cache` or `node scripts/verify-lint.mjs`; the single per-file B008 exception for Typer option declarations is documented in `pyproject.toml`.

### Human-review calibration worksheet (experimental CLI)

`answers calibration-template <evaluation-id> --answers <answers.json> --output <worksheet.json>` requires the exact answer artifact whose hash the stored judge evaluation records; it reconstructs the bounded judge-visible evidence and emits question/answer/claim text with null labels. Fill a copy’s labels, then `answers calibration-score <evaluation-id> --labels-file <filled.json> --json` reports coverage, confusion matrices, Cohen’s κ for claim verdicts, and exact/within-one/quadratic-weighted κ for answer relevance. No labels have been collected in this build: the worksheet is not evidence that the judge is calibrated. Gate G22 covers the tests; see [EVALUATION_METHODOLOGY.md](../EVALUATION_METHODOLOGY.md).

### Local scale probe (not a gate)

`uv run python scripts/performance_probe.py --copies 100 --trials 3 --warmup 1 --providers local-bm25,local-hybrid --concurrency 4` clones the deterministic synthetic corpus, runs local benchmarks in a temporary workspace and prints median/min/max `run_benchmark` seconds, derived `run_benchmark_pairs_per_second` median/min/max plus process peak RSS. `--concurrency` is 1–32 (default 1), feeds `RunConfig.concurrency`, and appears as `workload.concurrency` in the v2 report. Throughput includes runner, store and reporting overhead. Use `--json` for the complete report. It is an engineering measurement on the current machine only, not a quality claim, CI threshold or performance SLA; see [docs/QUALITY_SCORECARD.md](QUALITY_SCORECARD.md) for results and limitations.

### Manual live-tenant smoke (not a gate)

The one-off live tenant result is recorded in [LIVE_VALIDATION.md](LIVE_VALIDATION.md); it is deliberately not a CI gate because it needs a tenant, a private app registration and interactive admin consent. If an app registration uses a fixed loopback redirect URI, bind that same port with `auth login --redirect-port <port>` (for example `51379`); `0` remains an ephemeral port. Use `--no-browser` if you need to open the printed authorization URL yourself. Never paste tokens into a file, command line argument, issue or report; `auth login --save` requires the optional keyring extra and otherwise refuses to persist. Live call evidence belongs in a dated sanitized record, not in fixtures or synthetic benchmark claims. See [ROADMAP.md](ROADMAP.md) Phase 2 for the remaining tenant prerequisites.

## Windows/Linux and desktop notes

- The Node gate scripts use `shell: true` on win32 so `uv`/`pnpm` shims resolve. Paths use `node:path`. No Windows/Linux local runs are claimed; report platform results from actual CI/VM runs.
- Desktop scaffold: see [apps/desktop/README.md](../apps/desktop/README.md). The Tauri project compiles (`cargo check --manifest-path apps/desktop/src-tauri/Cargo.toml`) and its loopback URL-validation Rust unit test passes (`cargo test --manifest-path apps/desktop/src-tauri/Cargo.toml --lib`). It is not part of the verified default gate path, has no verified native window launch, and does not bundle Python or produce an installer. Do not describe it as a packaged desktop release until that exists.

- Desktop development launcher: `uv run python scripts/desktop_launcher.py --workspace .copilot-rag-benchmark` starts the local engine and Tauri shell as siblings. Read [scripts/desktop_launcher.py](../scripts/desktop_launcher.py), [apps/desktop/README.md](../apps/desktop/README.md) and the launcher tests before changing URL parsing or process cleanup. It never prints the loopback URL/token and stops the engine on shell exit/failure/timeout; it requires source toolchains and is not packaged distribution.

## Common problems

- **Playwright “Executable doesn't exist”** — the locked `@playwright/test` version expects a specific Chromium build; run `pnpm --dir apps/app exec playwright install chromium`.
- **UI blank/white page** — check for CSS applied to bare `.fluent-root` (portal FluentProvider for tooltips can cover the page). Use `#root > .fluent-root`. Also check browser console/CSP.
- **`serve` refuses to start** — pass `--ui-dir apps/app/dist` after building; it requires `index.html`. `--host` must stay loopback.
- **401 from browser/API** — tokens are per process. Restart the server and reopen the printed launch URL; do not reuse an old token or paste it into config.
- **Typer boolean flags** — this Typer version requires `is_flag=True` on boolean `typer.Option` declarations; changing that can produce “flag needs an argument” behavior in tests. There are external `is_flag` deprecation warnings from Typer; they are not from project code.
- **Hung resume/cancel** — check `runs show`/events. Completed items are never replayed; `running` items are requeued on a new resume attempt. The API job registry prevents two active jobs for one run in one process.
- **Workspace dataset checksum error** — don't hand-edit stored canonical files; re-import/export or generate a new version explicitly.

## Browser onboarding

`tests/test_api.py -k onboarding` covers the authenticated status route, the 409 gate, setup request validation, idempotent initialize and demo/empty workspace creation. `apps/app/src/components/WorkspaceGate.test.tsx` covers the Fluent first-run gate. Gate G25 runs both; `scripts/verify-workspace-onboarding.mjs` is the command. A third Playwright flow in `apps/app/e2e/app.spec.ts` spawns an isolated uninitialized server, opens its authenticated launch URL, runs axe on the setup gate, creates an empty workspace, then loads the demo from the Overview action and checks the resulting stats; the full E2E suite is covered by G5. `tests/test_api.py -k onboarding` also covers demo-dataset gating/validation/idempotence, and `SeedDemoAction.test.tsx` runs in G25. `serve` may be started against an uninitialized path because the UI now provides `POST /api/workspace/initialize` with the same bearer-token protection.
