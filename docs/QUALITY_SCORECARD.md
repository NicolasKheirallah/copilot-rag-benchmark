# Quality Scorecard — v0.1.0 foundation

Snapshot date: **2026-12-18**, revised **2026-12-19** after an independent multi-agent review (Europe/Stockholm). Platform observed: macOS arm64, Python 3.11.15 in the uv environment, Node 22.23.2, pnpm 12.29.0, cargo 1.98. The working tree has no release commit; treat this as a local-build scorecard, not a published release attestation. Windows/Linux CI definitions exist but were **not** locally observed.

This scorecard records what was built, what was actually measured, what was deliberately not claimed, and what a critical review found. It is designed to be read with [GATES.md](../GATES.md) and [README.md](../README.md). Numbers are from real command runs on this machine; they must be refreshed after changes rather than copied forward.

## Post-remediation audit program snapshot — 2026-12-19

Baseline commit `73fe86361aeeeab3392c1f496c7a99ad45295047` was audited across metrics, statistics, runner lifecycle, datasets/provenance, provider normalization, security/privacy, UX and documentation. The working tree then received correctness, reliability, provenance, privacy and trust-copy remediation plus a traceable 221-item registry. A follow-up goal round added 250 randomized independent metric-oracle cases, free-form credential redaction, HTTP-date `Retry-After`, per-read remaining-budget socket timeouts, explicit provider credential binding, honest Graph pagination capability declaration, removal of the unused `reset_failed_items` helper, and a stale-file-read race guard in the Evaluation Lab. See [planning/QUALITY_SCORECARD.md](planning/QUALITY_SCORECARD.md), [planning/REMEDIATION_TRACKER.md](planning/REMEDIATION_TRACKER.md), [product/MOSCOW_PRIORITIZATION.md](product/MOSCOW_PRIORITIZATION.md), and the generated evidence in [audit/program_registry.json](audit/program_registry.json).

**Current weighted quality assessment: 8.48/10; target ≥9.4 not met.** The gap is dominated by missing representative enterprise data, uncalibrated LLM judges/semantic groundedness, limited live Microsoft tenant evidence, extended load/soak and backup evidence, fresh advisory scanning, independent public-key/trusted release evidence, and unverified Tauri packaging. The historical phase records below remain valuable change evidence but older counts (289 Python / 81 UI / 83–88% coverage / 3 E2E flows) are superseded by this snapshot:

- **Python:** 795 passed (289 baseline; +468, including 250 randomized metric-oracle cases plus annotation review ledger/API/migration, advanced-synthetic, snapshot-metadata, licence-bundle/SBOM consistency and HMAC manifest signing/verification Azure AI Search/custom REST adapter tests), 88% combined statement/branch coverage over 11,245 statements (baseline 83%), Ruff clean.
- **UI:** 18 files / 116 tests passed, TypeScript typecheck passed, production build passed.
- **Browser E2E + axe smoke:** 8 tests passed — 4 desktop flows (1440×1000) plus 4 responsive tests across tablet 768×1024 and mobile 390×844. The responsive projects check axe including `color-contrast`, no document overflow, skip-link focus and reading order. Manual screen-reader/assistive-technology audit remains open.
- **Performance probe:** median 0.0600 s post-remediation vs 0.0615 s baseline on the same 54-pair synthetic local workload (52 documents, 27 queries, 99 judgments); difference is within noise, no speedup claim.
- **Rust/Tauri:** fresh offline Tauri scaffold verification passed (`node scripts/verify-desktop.mjs`): Rust fmt, clippy with warnings denied, cargo check, one Rust loopback URL-validation test and six desktop-launcher tests; `cargo check --offline` and `cargo build --offline` exited 0; the latter produced `apps/desktop/src-tauri/target/debug/copilot-rag-benchmark-desktop`; `cargo build --release --offline` also exited 0 after ~1m and produced the optimized ~3.2 MB `target/release/copilot-rag-benchmark-desktop`. No signed installer, bundled sidecar or clean-machine evidence claim. Target machine is macOS arm64; Linux/Windows CI is defined but not observed.

## Executive statement

v0.1.0 is a **working local-first retrieval benchmark foundation**, not a complete commercial RAG-evaluation product. The deterministic evaluation, local baselines, checkpointed execution, CLI/API, safe reporting, and Fluent 2 browser application are implemented and tested. A follow-up independent multi-agent review on 2026-12-19 found and fixed additional comparison, state-machine, security, documentation, and UI defects; its disposition tables and regression tests are recorded below. An unreleased experimental deterministic answer-artifact evaluation slice was added the same day (seven citation/qrel/quote/reference-overlap metrics, explicit limitations) and then exposed through persisted API records and the Evaluation Lab (Phase 4.2 below). A separate **uncalibrated LLM-judge workflow** followed (Phase 4.3 below): explicit consent, fixed prompt/rubric identity, bounded context, strict per-claim verdicts, repeat averaging and raw agreement for faithfulness and answer relevance. Phase 4.4 adds persisted `judge_evaluations` records, read-only API routes and a separate Evaluation Lab panel. Phase 4.5 adds a deterministic offline lexical extractive answer baseline that emits the existing answer-artifact contract; Phase 4.6 exposes it through a stateless authenticated API and an Evaluation Lab generation control. The Microsoft adapters are fixture-tested; a **limited 2026-12-19 live tenant smoke** verified delegated sign-in and Graph Search hits, while Copilot Retrieval returned HTTP 403 `Authorization Failed - User does not have valid license` and Work IQ was not enabled in the tenant (see below and [LIVE_VALIDATION.md](LIVE_VALIDATION.md)). No broad live verification, live quality comparison, semantic groundedness metric, human calibration or live LLM generation/judge-provider verification exists; fake-transport LLM answer generation and a consent-gated judge creation UI are implemented.  A Tauri 2 shell scaffold compiles and its loopback URL unit test passes, but it is not a packaged/signed desktop product and does not bundle Python.

## Measured verification evidence

All commands below were run from the repository root while building this snapshot. Counts/pass lines are copied from those runs, not projected.

| Area | Command | Observed result |
|---|---|---|
| Python unit/scientific/integration/CLI/API/security | `uv run pytest -q` | **795 passed** on the latest snapshot (baseline source count: 289 passed); includes statistical validity, content-policy, hardening regressions, 250 randomized independent metric-oracle cases, local-socket cancellation/deadlines, adaptive throttling, parser-fuzz, snapshot-metadata, advanced-synthetic, licence-bundle/SBOM consistency, HMAC manifest signing/verification and human-review ledger/API/schema-migration tests. Deprecation warnings originate from Typer's `is_flag` parameter path (external library, not project code). |
| Python coverage | `uv run pytest -q --cov=copilot_rag_benchmark --cov-report=term-missing:skip-covered` | **88%** combined statement/branch coverage over 11,245 statements (fresh program baseline 83%; legacy phase evidence reported 87% on older counts). Not a target or guarantee; optional extras/live paths lower coverage. |
| UI unit/component | `pnpm --dir apps/app test` | **18 files / 116 tests passed** (baseline: 81 tests passed). Covers format/safe URL helpers, ComparabilityPanel, client session/401 flow, SessionGate, Builder defaults/privacy race, Query Inspector, Reports, Compare (including the engine-backed regression-gate form), Run Dashboard/URL sync, trend series, deep links, guarded answer-file reads, and the Evaluation Lab workflows. |
| UI typecheck | `pnpm --dir apps/app typecheck` | Success. |
| UI production build | `pnpm --dir apps/app build` | Success; route-level lazy loading: entry 530.47 kB raw / 160.34 kB zlib-gzip (Vite reports 160.64 kB), eleven lazy page chunks, 17 JS chunks total after the dataset JSON import UI; the shared charts chunk (417.5 kB) is not in the entry. One CSS asset ~47.3 kB (~8.0 kB gzip). |
| Limited live tenant smoke (not a CI gate) | Authenticated one-off harness in the signed-in Avarante tenant; sanitized record in [LIVE_VALIDATION.md](LIVE_VALIDATION.md) | Delegated PKCE sign-in succeeded. Graph Search: all 4 calls returned through the adapter; 3 queries returned 3 hits each (provider-reported totals 49, 158, 107), one returned 0; scores null. Copilot Retrieval: HTTP 403 `Authorization Failed - User does not have valid license`. Work IQ: not enabled (no service principal), no call. No tenant text, raw payload or token recorded in the repo. |
| Browser E2E | `pnpm --dir apps/app exec playwright test` | **4 passed** in Chromium on the post-remediation snapshot (baseline: 3 passed). Builder → run → Query Inspector → compare → reports → Evaluation Lab answer import/persisted result → extractive baseline generate → download → review generated quotes → evaluate → stored producer identity → LLM generation → consent-gated judge creation; pre-run navigation/command palette; token deep-link strip; first-run onboarding; dataset generation/import/export flow. |
| Accessibility smoke inside E2E | axe-core 4.14 via `page.addScriptTag`, 13 rule families | **Zero violations** for Overview, Run dashboard, Compare, Reports, and the Evaluation Lab result at the tested states. Not a full WCAG audit; see limitations. |
| CLI workflow gate | `node scripts/verify-cli-demo.mjs` | Passed on a clean temporary workspace: init, validate, 54-call local benchmark, terminal resume refusal (no replay), paired compare, four reports, dataset export. |
| Desktop scaffold compile | `node scripts/verify-desktop.mjs`; `cargo check --offline`; `cargo build --offline` | Verified 2026-12-19: fmt, clippy warnings-denied, cargo check, one Rust URL-validation test and six launcher tests passed; offline debug and release (~3.2 MB native) builds succeeded. Scaffold only; no signed installer, bundled sidecar or clean-machine claim. |
| Desktop scaffold Rust unit | `cargo test --manifest-path apps/desktop/src-tauri/Cargo.toml --lib` | **1 passed** (loopback-http-only URL validation). No GUI launch, sidecar bundling, packaging, signing, or clean-VM test. |
| Research docs | `node scripts/verify-docs.mjs` | **8/8** research documents passed existence, title, date, source-domain, and placeholder checks. |
| Python static lint (G12 and CI) | `uv run ruff check . --no-cache` | **Clean:** All checks passed (zero findings). Rules E, F, I, UP, B and SIM over source, tests, scripts and project code; CLI module has an explicit B008 exception for Typer option declarations. |

The thirty-one gate scripts and their expected markers are recorded in [GATES.md](../GATES.md). Gates are passed through the local unlazy checker; direct commands above remain the underlying evidence. No claim here depends on a CI run on GitHub-hosted runners — **CI has not been observed**.

## Overall engineering quality target — not met (evidence-based assessment, 2026-12-19)

The objective sets a target of **≥9.2/10 overall**, with no unresolved critical defects. This snapshot does **not** claim that target and has no independent assessor-applied score. Assigning a decimal from the gate count would fabricate a measurement; the honest status is **not met / not independently scored**.

| Dimension | Measured current evidence | Assessment against the production-grade 9.2 target |
|---|---|---|
| Scientific validity | Retrieval metrics have independent worked-example tests, deterministic contracts, seeded bootstrap intervals and withheld-ranking comparability gates. Answer/judge layers are explicitly experimental. No human-calibrated semantic judge or separate groundedness/completeness metric exists. | Bounded retrieval evidence is strong; production-grade semantic evaluation is **not met**. |
| Functional correctness | 31/31 gates, 795 Python tests, 118 Vitest tests across 18 files, 8 Chromium tests (4 desktop flows + 4 responsive tablet/mobile), CLI/API/UI exercised against the real local engine, typecheck/build clean. | **Strong for the documented v0.1 scope**, not evidence of broad live correctness. |
| Security/privacy | Auth/Host/Origin/CSP/path/secret/raw-boundary/report-suppression tests pass; report metadata leak and redirect-token issues found and fixed; review ledger has no known unresolved critical finding. | Strong local boundaries; **not independently verified** and no penetration test/fuzzing program. |
| Reliability | Checkpointed runner, pause/resume/cancel/retry, SQLite schema guards, atomic writes, deterministic fixtures and error isolation are tested. | Strong local fault handling; no production load/soak evidence or desktop lifecycle. |
| Architecture | Provider-independent engine, versioned contracts, shared CLI/API/UI analysis, local-first SQLite, trusted plugin contract, response/report safety boundaries. | **Substantially delivered**, with explicitly trusted in-process plugins and no packaged runtime. |
| Test quality | 88% combined Python statement/branch coverage over 11,245 statements; real engine-backed API/UI/E2E flows; deterministic fixtures, independent worked examples, negative/adversarial cases, local socket cancellation/deadline, adaptive concurrency, advanced-synthetic/snapshot checks, append-only review-ledger, HMAC manifest signing/verification and Azure AI Search/custom REST fixture, mapping, auth and SSRF tests. | **Strong local suite**; parser fuzz contracts exist but no mutation score or coverage-guided fuzzer, and 88% is not a proof of correctness. |
| Performance | Client latency distributions, observed-window throughput with unknown semantics, route budget G15, and a synthetic 52→5,200 document scale probe are recorded. | Useful local baselines; **insufficient** for production capacity/SLA claims and unverified on Windows/Linux. |
| UI/UX | Fluent 2/Fluent UI React v9, light/dark/high-contrast tokens, dashboard, inspector, compare, reports, Evaluation Lab, responsive smoke checks, loading/error/empty states. | **Strong browser lab**, but no packaged desktop and only partial responsive/manual usability evidence. |
| Accessibility | Axe smoke over 13 rule families reports zero violations at tested Overview/Run dashboard/Compare/Reports/Evaluation Lab states; keyboard hooks/focus/semantics tested in components. | **Partial**: not a full WCAG audit and no screen-reader/user study. |
| Maintainability | Ruff clean, typed Python/TypeScript, stable contracts, code-level documentation, verifier scripts and changelog/phase history. | **Strong local practice**; some large UI modules and no release commit. |
| Documentation | README, feature inventory, architecture, methodology, ADRs, roadmap, evidence scorecard and docs verifiers; stale claims are being corrected and guarded. | **Strong**, but maintenance effort and release artifacts remain. |
| Platform/release readiness | Browser/CLI local paths, a compiling Tauri shell test and a development launcher that starts/stops the local Python engine and Tauri shell as siblings exist. The shell does not bundle Python, produce signed installers or update; Windows/Linux CI is defined but not observed. | **Not met** for cross-platform production desktop release. |

**Verdict:** no unresolved critical defect is currently identified in the review dispositions, but that is not proof of absence; high-severity evidence gaps above keep the overall 9.2 target unmet. Closing the target needs broad consented live validation, a pre-registered human calibration/semantic-groundedness study, a signed clean-VM desktop release, off-platform CI evidence, and independent security/accessibility review. Until those exist, the project should be presented as a strong local-first alpha/foundation, not a 9.2-rated production platform.

### What the 795 Python tests include

- independently hand-computed ranking metric examples, dedup and unmapped slot cases, missing/undefined semantics, nDCG formula, bootstrap and paired statistics;
- synthetic determinism, validation failures, ACL/qrel consistency, all five export/import formats, checksum tamper detection, path traversal;
- KQL injection/allowlist rejection and local filter semantics;
- provider registry/resolver, local baselines, Microsoft fixture normalization/request shapes, typed error mapping, bearer/secret redaction;
- comparability checks and blocking cases, now including selected-query preflight scoping, document-level ACLs, equal remote freshness values, cross-run result-unit/freshness checks, and at least two shared completed queries for paired ranking;
- runner checkpointing, retry/Retry-After, pause/resume without replaying completed work, cancel rules, failure isolation, comparisons, different-snapshot refusal, plus the review-round regressions for cancel-vs-in-flight ownership, pause during backoff, failure retry counters, and over-K hit slicing;
- report structure, HTML/Markdown/CSV escaping, CSV formula mitigation, raw-payload exclusion, Markdown link/image neutralisation, numeric CSV counts, and absolute fixture-path removal from report/detail JSON;
- API bearer/Host/Origin/content-type checks, traversal/static headers/SPA fallback, paid preflight→job→query detail→compare→reports flow;
- CLI workflows, JSON outputs, exit codes, resume/cancel commands;
- PKCE/OAuth public-client tests without client secret, doctor credential non-disclosure, token redaction, the review-round full loopback PKCE-state flow, and a fixed `--redirect-port` flow matching a registered loopback URI (including out-of-range rejection);
- independent-review regressions for the Graph filtered-query KQL escape (blocked before transport at preflight too), Graph preflight validation, Work IQ error redaction, CSP on all HTML responses, NUL-byte path handling, JSONL import identity/exported-dir autodetection, resolver candidate ordering, unknown estimated cost, and doctor's non-mutating missing-workspace diagnostics;
- CLI fixture-mode smoke: a selected unfiltered synthetic query runs in a temp workspace while a selected unsupported-filter query still blocks with a typed config error.
- experimental deterministic answer-artifact evaluation: contract rejection (blank answered text, duplicate claim ids/citation ranks/query artifacts, schema mismatch), worked-example citation/qrel/quote metrics, undefined/abstained behavior, lexical reference F1, seeded macro summary, partial-coverage contract, and `answers evaluate` CLI JSON/file output.
- answer-evaluation persistence and API: append-only `answer_evaluations` records (distinct ids, run-scoped list metadata, full detail, run-delete cascade), authenticated `POST /api/runs/{id}/answer-evaluations`, list/detail GET, auth 401, validation 400 without persistence, 201 full and partial records, and an API round-trip.
- experimental LLM judge: endpoint safety (HTTPS or loopback HTTP; credentials/query/fragment rejection), explicit consent and API-key gates proving no transport before consent, prompt/payload identity and system instruction, strict response/claim/evidence validation, repeated-judgment averaging, raw modal agreement and defined-case Fleiss kappa, context-budget truncation/omission, per-repeat HTTP/network/envelope error isolation, full-coverage run joining, and CLI success/refusal with fake transports only.
- regression gate: higher-is-better and lower-is-better decision rules, CI boundary cases, withheld-comparison and missing-metric handling, insufficient evidence, invalid tolerance values (9 cases in `tests/test_regression_gate.py`); compare API gate parameter validation; CLI gate and `--require-gate-evidence` exit codes; Compare component gate-form validation and rendered decision.
- judge persistence: append-only `judge_evaluations` store records (metadata/detail/cascade, caller-dict non-mutation), CLI auto-store and record fields, authenticated list/detail API metadata/detail/404/auth checks, and Evaluation Lab stored-estimate panel/read-only per-query table.
- extractive answer baseline: deterministic query-term sentence selection, tie order, in-context rank mapping (not provider-native rank), token-boundary clipping, duplicate-quote removal, abstention, parameter validation, run-level full/partial coverage, producer/generator metadata, repeated-generation determinism, and CLI `answers generate` → `answers evaluate` workflow (9 tests in `tests/test_extractive_answers.py`).
- extractive baseline API/UI integration: authenticated stateless POST option validation and coverage, generated document schema + deterministic evaluation handoff with no implied generation history, Evaluation Lab generation parameters → loaded artifact → evaluation submission, and provider-change clearing (1 API test + 2 UI tests).
- run setup/preflight reuse: prebuilt-provider equivalence, configured id/order and config mismatch rejection, and two provider constructions (create-run preflight + execution setup) rather than three per successful `run_benchmark` (2 tests in `tests/test_runner.py`).
- external provider plugins: public registration plus capability/factory/config rejection, a completed local plugin run, explicit env-module loading through the real CLI, example-plugin loading, and API/CLI default-local mode handling for a non-built-in key (5 tests in `tests/test_provider_plugins.py`; gate G18).
- provider-plugin env error envelope: `COPILOT_RAG_PROVIDER_PLUGINS` naming a missing module makes `providers list --json` return `ok:false`/`CONFIG_ERROR` with exit 2 and no traceback (1 CLI test in `tests/test_provider_plugins.py`; existing G18).
- malformed import boundary: wrong JSON collection/manifest types, invalid UTF-8, non-object BEIR metadata, non-finite/missing qrel grades, bad CSV encoding and unknown JSONL record types fail as DatasetValidationError; eight seeded mutation cases plus existing round-trips (`tests/test_import_robustness.py`; gate G19).
- judge repeat reliability: known-example and undefined-design Fleiss kappa cases, per-answer κ, summary κ mean/count and Evaluation Lab display (`tests/test_llm_judge.py`, `EvaluationLab.test.tsx`; gate G20); repeat consistency only, not human calibration.
- request shape validation: non-string API provider keys (list/dict and `key` fallback) and CLI config-file entries return structured `ConfigError`/HTTP 400 rather than an unhashable TypeError/500 (`tests/test_api.py`, `tests/test_cli.py`; gate G21).
- human-review judge calibration: blind worksheet provenance/evidence reconstruction, a real CLI template → filled labels → agreement score path, non-persistence, hash/evaluation/item/label mismatch rejection (3 tests in `tests/test_judge_calibration.py`; gate G22).
- schema compatibility guards: SQLite fresh/current reopen, unversioned nonempty database refusal, newer/negative versions without restamping and no config/marker writes before guard-first init; dataset manifest default/direct/loader version rejection plus package/model schema constant identity (9+4 tests in `tests/test_sqlite_schema_version.py`, `tests/test_dataset_schema_version.py`; gate G23).
- atomic schema DDL rollback: injected mid-script failure leaves zero objects/version 0 on fresh init and preserves version 1/no partial table on reopen (2 tests in `tests/test_sqlite_schema_version.py`; G23).
- multi-annotator calibration agreement: three labelled worksheets in one real CLI path, pairwise complete-case n, defined-only κ means, missingness, unique-id and too-few-annotator rejection, no persistence (1 test in `tests/test_judge_calibration.py`; gate G24).
- calibration coefficient bootstrap: seeded paired-item percentile intervals, point-estimate containment, n<2/all-undefined/disabled null bounds, defined-resample threshold and CLI metadata in tests/test_judge_calibration.py (covered by G22/G24).
- concurrency-aware synthetic scale probe: real local concurrency-4 run, v2 workload/throughput derivation, out-of-range CLI rejection (2 tests in `tests/test_performance_probe.py`; covered by G2, not a gate threshold).
- browser first-run onboarding: authenticated status, 409 gate before setup, validated demo/empty initialize, idempotent retry and the Fluent WorkspaceGate demo/empty/refetch/error states (2 API + 3 UI tests; gate G25).
- judge prompt-boundary adversarial inputs: instruction overrides, fake roles/tools, delimiter breakout and newlines in every untrusted field; exact request/messages/payload shape and invalid-output rejection of extra claim/evidence ids (2 tests in `tests/test_llm_judge.py`; G11).
- optional LLM answer generation: consent/key gating, fixed JSON question+bounded-evidence boundary, strict answered/abstained contract and citation ranges, budget truncation, structured CLI errors, and a real 27-query document/report run with fake transport (11 tests in `tests/test_llm_answer_generation.py`; G26).
- authenticated stateless LLM answer-generation API: no-consent/strict-config refusal before transport, fixed server key only, full 27-query fake-transport response, evaluator acceptance, no stored generation, and structured 502 upstream/invalid-output errors (one API test in `tests/test_api.py`; G27).
- authenticated LLM-judge creation API: 401/no-consent/strict-field/remote-key refusals before transport, 27-answer two-repeat fake-transport evaluation (54 calls), persisted list/detail readback, no partial save and missing-run 404 (one API test in `tests/test_api.py`; G29).
- Evaluation Lab LLM generation panel: consent-gated endpoint/model request, all-citation preview/download, answer-slot source switch and evaluate handoff, provider-change clearing/reset, API error feedback (3 UI tests in `src/pages/EvaluationLab.test.tsx`; G28).
- Playwright LLM panel with a fake loopback endpoint: consent enables the form, the real API returns 200 over 27 requests, loaded notice/source, two-citation review, screenshot/axe smoke, download, evaluate 201 and stored generator metadata (part of the 3-flow browser suite; G5).
- Evaluation Lab in-flight lock: deferred LLM request disables run/provider/file and LLM endpoint/model/consent inputs until success, then re-enables them with the generated document loaded; editing the endpoint revokes consent and clears the prior success review (2 UI tests in `src/pages/EvaluationLab.test.tsx`; G28).
- Evaluation Lab LLM-judge creation form: loads an answer artifact, requires endpoint/model/repeats plus explicit consent and full coverage, posts the creation request, selects the stored judge evaluation and keeps the form disabled without an artifact/consent or when partial coverage is allowed (2 UI tests in `src/pages/EvaluationLab.test.tsx`; G30).
- Playwright LLM-judge creation with a fake loopback endpoint: loaded LLM-generated answers → judge endpoint/model/repeats 2 → disabled before consent → 201 → stored notice and faithfulness detail → axe smoke → 54 judge calls (plus 27 generation calls) (same 3-flow browser suite; G5).

Not measured by coverage or these suites: real Microsoft tenant behavior, real enterprise data quality, production load or a continuous coverage-guided fuzz campaign, full accessibility conformance, Windows/Linux local execution, signed installer behavior.

## Phase 4.1 progress — deterministic answer-artifact evaluation (unreleased)

The first answer-level slice was implemented **CLI-only and experimental** on 2026-12-19; Phase 4.2 below extended the same evaluator with persistence, API and Evaluation Lab access. It adds a separately versioned answer-artifact contract family (`ANSWER_SCHEMA_VERSION = "1.0"`; the run/dataset schema is unchanged): answered/abstained artifacts, claims, 1-based in-context `hit_rank` citations, optional quotes, and caller-supplied producer metadata. `copilot-rag-benchmark answers evaluate` joins one imported artifact document to one provider's recorded top-K context from a stored run and the shared qrels. Full coverage of selected queries is required by default; `--allow-partial` evaluates only the intersection and records missing answer/retrieval ids. Unknown query ids/providers and ambiguous contract violations are rejected.

The evaluator (`deterministic-citation-reference-v1`, version `1.0`) reports seven 0–1 metrics with explicit `null` undefined values, definitions, valid `n`, missing counts and seeded bootstrap CIs: `citation_in_context_rate`, `citation_relevant_rate`, `claim_citation_coverage`, `claim_relevant_citation_rate`, `citation_quote_match_rate`, `reference_token_f1`, and `reference_exact_match`. Output includes evaluator/artifact SHA-256, run/dataset/K/threshold/seed snapshot metadata, per-claim citation resolution, coverage, diagnostics and limitations. A hand-computed worked example covers six citations across five claims (valid, out-of-range, judged-relevant, below-threshold, unmapped, unjudged, quote-matched, quote-unmatched), NULL-vs-zero and abstention behavior.

**Explicit boundary:** these are structural citation/qrel and lexical reference-overlap signals, not claim entailment, semantic groundedness, faithfulness, answer relevance, or LLM-judge scores. The evaluator does not synthesize answers or call an LLM; claims/citations/quotes/producer metadata are supplied by the caller (or by the optional deterministic extractive baseline added in Phase 4.5) and producer metadata is unverified. Phase 4.2 adds API/UI access and persistence for these deterministic records; semantic judge estimates remain separate and uncalibrated. See [EVALUATION_METHODOLOGY.md](../EVALUATION_METHODOLOGY.md), [ADR 0005](adr/0005-deterministic-answer-artifact-evaluation.md), and [docs/ROADMAP.md](ROADMAP.md).

**Evidence for this slice:** nine tests in `tests/test_answer_evaluation.py` (contract rejection, loader errors, worked-example metrics, undefined/abstained/reference behavior, lexical F1, full-run coverage and partial/unknown-provider rejection, seeded summary, CLI JSON/file output, and append-only persistence) pass; `scripts/verify-answer-evaluation.mjs` is gate **G9** (expected marker `answer evaluation verification passed`); an illustrative `examples/answer-artifacts.example.json` is documented. The dedicated suite count is included in the 160 Python tests above.

## Phase 4.2 progress — persisted answer evaluation and Evaluation Lab (2026-12-19)

The deterministic evaluator is now reachable through all three product surfaces without changing its metric boundary: CLI, authenticated loopback API, and the Fluent UI **Evaluation Lab**. A successful evaluation is stored in the workspace SQLite `answer_evaluations` table under a fresh `answer_…` id with `run_id`, `provider_id`, evaluator id/version, answer-artifact SHA-256, creation time and full JSON result. Records are append-only (re-submitting creates a new record), listed newest-first with summary/coverage metadata, retrievable in full by id, and cascade-deleted with the run. Saved results carry `evaluation_id` and `evaluated_at`; answer text and claim text are not retained in the result payload (claim ids and citation resolution details are).

API routes inherit bearer authentication and Host/Origin protections: `POST /api/runs/{run_id}/answer-evaluations` validates the artifact and returns 201 with the stored evaluation; `GET /api/runs/{run_id}/answer-evaluations` lists run-scoped summaries; `GET /api/answer-evaluations/{id}` returns the full evaluation. Invalid artifacts, missing/invalid provider, or incomplete coverage without `allow_partial` return 400 and create no record; unknown runs/evaluation ids return 404; missing credentials return 401. The CLI now auto-stores the same record and includes its id/time in JSON and human output.

The **Evaluation Lab** page is now an actual workflow: select a run with completed retrieval evidence and a provider, choose a JSON answer artifact (browser import limit 1.5 MB), optionally allow partial coverage, and evaluate. It shows the stored result with all seven macro metrics (definition, mean, seeded 95% CI, n, missing), answer-artifact SHA-256 and coverage, expandable per-query claim-id/citation diagnostics (rank resolution, qrel grade, quote match, document id, document id null/unjudged/out-of-range states), limitations, evaluator identity and producer metadata, a stored-evaluation list, and a Download evaluation JSON action. Loading, error, empty, partial-coverage and validation states have explicit copy. It preserves the semantic boundary prominently: deterministic checks only, no answer generation, entailment, groundedness, faithfulness, answer relevance or LLM-judge score.

**Evidence for Phase 4.2:** Python 160 passed with 83% coverage over 5,281 statements, including the new API test (`test_answer_evaluation_api_persists_lists_reads_and_validates`) and store persistence test; UI 41 tests across 12 files, including five `EvaluationLab` tests; typecheck and production build succeed; two Chromium E2E flows pass with axe smoke (the builder flow now imports a 27-answer synthetic artifact, submits it through the real API, reopens the full-coverage result, verifies key metrics and the stored list, and runs axe at the result state). A real-browser race where cached run detail caused the provider effect to be cleared by the run-reset effect was found by the new E2E, fixed by deriving the effective provider id from the selected run's provider list, and covered by a regression test; this is why the E2E counts are not the only evidence for the page. Gate **G10** is `scripts/verify-answer-lab.mjs` (expected marker `answer lab verification passed`).

## Phase 4.3 progress — experimental LLM-judge foundation (CLI only, uncalibrated)

The optional `answers judge` command adds a separate judge pathway (`llm_judge.py`) for imported answer artifacts; it is not part of deterministic answer evaluation, retrieval runs, reports, provider comparison or deterministic metrics. Phase 4.4 below adds immutable `judge_evaluations` persistence, read-only authenticated API routes and an Evaluation Lab display; judge records stay separate from deterministic metrics and rankings. `JudgeModelConfig` records an OpenAI-compatible chat-completions endpoint, model, temperature, optional top_p/seed, max_tokens, repeats (1–10), timeout and bounded context settings. Endpoint validation permits HTTPS or loopback HTTP only and rejects embedded credentials/query/fragment; a remote endpoint requires an API key from an environment variable (`COPILOT_RAG_JUDGE_API_KEY` by default) placed only in the Authorization header. No request (or transport construction) occurs without explicit `--allow-content-upload`/`consent_to_send_content`; the result records consent and `api_key_used` presence only.

Inputs are the question, answer, supplied claims and recorded top-K evidence (ranked, per-passage cap `max_chars_per_evidence`, total budget `max_context_chars`); evidence metadata records included chars, truncation and omitted ranks. The fixed `judge-rubric-v1` system prompt treats payload values as untrusted data; the prompt and answer-relevance rubric are recorded with a SHA-256. Judge output must be strict JSON: exactly one verdict (`supported|unsupported|contradicted`) per supplied claim, valid supplied evidence ids required for supported/contradicted, and an answer-relevance ordinal 0–4. Missing/extra/duplicate claims, unknown evidence, invalid verdicts/ordinals, invalid JSON, HTTP/network/envelope errors are recorded per repeat as `invalid_output` or `call_error` and excluded from means, never coerced or silently retried.

Two **uncalibrated model-estimated** metrics are reported with definitions, valid `n`, missing counts and seeded bootstrap CIs: `faithfulness` (supported supplied claims / supplied claims per valid repeat, mean per answer, macro across answers) and `answer_relevance` (ordinal 0–4 mapped to 0/0.25/0.5/0.75/1, mean per answer, macro across answers). Repeats record timestamps, request SHA-256, raw content when available, response id/usage, parsed verdicts/reasons or structured errors. Raw modal agreement is reported only with ≥2 valid repeats and is not chance-corrected or human calibration. Claim-verdict Fleiss κ (Phase 4.11) additionally reports chance-corrected repeat consistency when defined; answer-relevance agreement remains raw. The output is explicitly single-judge and `uncalibrated`, records prompt/rubric identity, judge config (no key), consent, run snapshot, artifact SHA-256, coverage, summary and limitations. It requires full selected-query coverage and has no partial mode.

**Explicit boundary:** faithfulness covers supplied claims only (no claim extraction or completeness); answer relevance is a rubric estimate, not correctness; there is no separate semantic groundedness metric; no human calibration or second-rubric sensitivity study exists (claim-verdict Fleiss κ measures repeat consistency, not human agreement); prompt-level injection containment is not a security boundary; no live judge provider was called (all transport tests use deterministic fakes/loopback). Initially results were CLI-only; Phase 4.4 adds persistence and read-only Evaluation Lab display. They remain uncalibrated estimates and must not be presented as ground truth or a provider leaderboard. Gate **G11** is `scripts/verify-llm-judge.mjs` (expected marker `llm judge verification passed`).

**Evidence for Phase 4.3 (at that slice):** 178 Python tests passed with 83% coverage over 5,583 statements, including 17 new `tests/test_llm_judge.py` tests across endpoint validation, consent/API-key gates, prompt/payload identity, strict response and evidence/claim validation, repeated-judgment averaging and raw agreement, context-budget truncation/omission, per-repeat error isolation, full-coverage joining and CLI fake-transport success/refusal, plus the fixed redirect-port PKCE test. UI 41 tests in 12 files, typecheck, build and two Chromium E2E flows were unchanged and passed on reverify. Static lint was subsequently cleaned to zero findings and gated as G12 (see below). No live LLM-judge call verified provider semantics, token accounting or content-retention behavior. See [EVALUATION_METHODOLOGY.md](../EVALUATION_METHODOLOGY.md) and ADR 0006.

## Phase 4.4 progress — persisted judge estimates, read-only API and Evaluation Lab panel (2026-12-19)

`answers judge` now stores each completed result as an immutable run-scoped `judge_evaluations` record with a fresh `judge_…` id, `evaluation_id` and `evaluated_at`; records are append-only, list newest first, retrieve by id, and cascade-delete with the run. Stored columns include evaluator id/version, prompt version, judge model and answers SHA-256; the full result remains local JSON including raw model responses, config/prompt/rubric snapshots and per-repeat details. No record is written when explicit consent is missing or the judge call raises before a result exists; a completed result with invalid/call-error repeats is still persisted because those statuses are part of the result evidence. Raw model responses can echo answer or evidence text; treat the workspace and API detail as sensitive.

The authenticated API is read-only: `GET /api/runs/{run_id}/judge-evaluations` lists newest-first metadata/summary/coverage/provider/evaluator rows (no `result` body), and `GET /api/judge-evaluations/{id}` returns the full record. Missing runs/records return 404; missing bearer auth returns 401. There is no POST/PUT judge route and no browser judge invocation: the CLI remains the only path that reads an endpoint/key with explicit `--allow-content-upload` consent.

The Evaluation Lab adds a separate **Stored LLM-judge estimates (experimental)** panel with a record selector, uncalibrated single-judge warning, faithfulness and answer-relevance means with CIs/valid n/missing, repeat and agreement counts, per-query estimates and stored limitations. It never calls a judge endpoint and has no endpoint/API-key field; deterministic metrics remain separate and no human calibration claim is made.

**Evidence for Phase 4.4:** 189 Python tests passed with 84% coverage over 5,674 statements, including `tests/test_judge_persistence.py` (append-only store, metadata/detail, cascade), judge CLI auto-store assertions, and a read-only API test (list metadata/no result, detail, 404/401, POST refused). UI 43 tests across 12 files include the Evaluation Lab stored-estimate read-only path. Gate **G14** is `scripts/verify-judge-persistence.mjs` (expected marker `judge persistence verification passed`); the full 14-gate ledger was reverified.

## Phase 4.5 progress — deterministic extractive answer baseline (2026-12-19)

`answers generate --run <id> --provider <id>` adds an offline answer producer for the existing answer-artifact contract. It reads only a completed run/provider's recorded top-K hits, splits hit text into sentences, selects up to `--max-claims` (default 2) distinct quotes by distinct query-term overlap after a fixed English stopword filter, and writes claims whose text equals their quote with a citation to the 1-based `response.hits[:run.k]` position. Ties use fewer quote tokens, lower context position, then earlier sentence. `--max-quote-chars` (default 400) clips long sentences on a normalized token boundary; no sentence sharing a content query term yields an explicit `abstained` artifact. Full selected-query retrieval coverage is required by default; `--allow-partial` records missing retrieval ids. The document's `producer` records generator id/version/parameters, run/provider snapshot, context basis, coverage and limitations; no timestamp is embedded, so the same snapshot generates identically. `--output` writes the answer-artifact document and `--json` emits the same pure document for `answers evaluate`/`answers judge`.

**Explicit boundary:** this is lexical sentence extraction, not LLM synthesis. It ignores word order, negation, synonyms, metadata and source authority; an abstention does not mean the query is unanswerable. When claims are emitted, citation in-context/relevant and quote-match structural scores are mechanically satisfied by construction and are not answer-quality evidence; reference overlap is lexical. Semantic estimates require a separately labelled judge CLI. No API route, persistence table, UI control, provider or network call was added.

**Evidence for Phase 4.5:** 198 Python tests passed with 84% coverage over 5,797 statements, including nine new `tests/test_extractive_answers.py` tests for deterministic selection/tie order, exact context-rank mapping, token-boundary clipping, duplicate removal, abstention, invalid parameters, full/partial coverage, provenance, repeat determinism and the CLI `answers generate` → `answers evaluate` workflow. Gate **G16** is `scripts/verify-extractive-answers.mjs` (expected marker `extractive answer baseline verification passed`); the full sixteen-gate ledger was reverified. UI is unchanged at 43 tests; no UI or API generation surface exists.

## Phase 4.6 progress — extractive baseline API and Evaluation Lab integration (2026-12-19)

Added authenticated `POST /api/runs/{run_id}/extractive-answers` using the same generator engine as the CLI: body `provider_id` plus optional `max_claims`, `max_quote_chars`, `allow_partial` (defaults 2, 400, false); response `{ok: true, ...generation}` includes the answer-artifact `document`, coverage and provenance. Invalid types/ranges/providers return 400, unknown runs 404 and missing bearer auth 401. The route is compute-only and stateless—no generation table or history row is written; only a subsequent answer-evaluation submission stores a deterministic result.

The Evaluation Lab now has a **Generate offline extractive baseline answers** panel with max-claims and max-quote inputs. It uses the selected run/provider and partial toggle, reports answered/abstained/claim counts and coverage, loads the document into the existing answer-artifact slot, and exposes the existing **Evaluate answers** workflow. It clears the generated document on provider change so a mismatched-provider evaluation cannot occur by accident. After success it shows an expandable **Review generated answers** preview of query, status, verbatim quote and in-context rank, plus **Download generated answers JSON** for the exact artifact reused by the CLI. Copy states that structural citation/quote metrics for generated claims are mechanically satisfied and not answer-quality evidence.

**Evidence for Phase 4.6:** 199 Python tests passed with 84% coverage over 5,817 statements, adding a read-only API test for auth, invalid option/provider/run failures, statelessness, generated-document validation and evaluation handoff. UI 45 tests across 12 files include two new Evaluation Lab tests for generate → loaded artifact → evaluate submission and provider-change clearing; they also cover the generated-answer review and download control. The Chromium Playwright flow runs generate → download → parse artifact → review → evaluate → stored producer identity against the real engine. Gate **G17** is `scripts/verify-extractive-integration.mjs` (expected marker `extractive API UI integration verification passed`); the full seventeen-gate ledger was reverified. No live provider, LLM or judge endpoint was called.

## Phase 4.7 progress — preflight provider reuse (2026-12-19)

Profiling a two-provider local benchmark showed that each `run_benchmark` built every provider three times: in `create_run`'s preflight, in `execute_run`, and again in its final preflight validation. `preflight_config` now accepts an optional `providers` mapping after verifying the configured ids/order and each provider's config; `execute_run` passes its already-built instances to the final validation. Comparability/filter results are unchanged (equality-tested), and a regression test counts two builds per successful `run_benchmark` instead of three. For local baselines this removes one redundant full provider/index construction per run.

Direct five-trial construction of `local-bm25` plus `local-hybrid` took a median ~10.5 ms on this machine, while whole 27-query runs were ~65–75 ms and noisy, so no wall-clock speedup percentage is claimed. This is a targeted inner-loop improvement; large-corpus load, memory and contention characterization remain future work.

**Evidence for Phase 4.7:** two new `tests/test_runner.py` cases verify prebuilt-provider equivalence, mismatched id/config rejection and the reduced construction count. 201 Python tests passed with 84% coverage over 5,825 statements; UI remains at 45 tests. All seventeen gates were reverified. No schema/API/UI behavior changed.

## Phase 4.8 progress — synthetic local scale probe (2026-12-19)

Added `scripts/performance_probe.py`, a reproducible engineering measurement that clones the deterministic synthetic corpus while keeping its 27 queries/judgments fixed, runs `run_benchmark` with the two local providers (`local-bm25`, `local-hybrid`), one warm-up plus three measured trials, k=5, concurrency=1, and reports per-trial wall time and process peak RSS. It is not a quality/evaluation metric and sets no CI threshold.

Measured on this machine (macOS arm64, Python 3.11.15) for 27 queries and 54 query/provider pairs, median of three trials after one warm-up:

| Corpus documents | Corpus chars | Median run_benchmark | Min–max | Process peak RSS |
|---:|---:|---:|---:|---:|
| 52 | 14,192 | 0.0634 s | 0.0607–0.0699 s | 46.1 MiB |
| 520 | 141,920 | 0.4484 s | 0.4424–0.4676 s | 66.6 MiB |
| 5,200 | 1,419,200 | 4.7657 s | 4.6799–4.7807 s | 371.8 MiB |

The probe is synthetic and single-process; it does not establish concurrent-user throughput, SQLite contention behavior, network/live-provider latency, enterprise-scale limits or a performance SLA. It gives a reproducible local baseline for changes to local provider indexing, preflight and run execution.

## Phase 4.9 progress — trusted external provider plugin contract (2026-12-19)

`copilot_rag_benchmark.providers` now exports a public `register_provider(key, definition=..., capabilities=..., factory=...)` contract and `load_provider_plugins()`. Setting `COPILOT_RAG_PROVIDER_PLUGINS` to comma-separated module names imports trusted modules on first registry use and caches them for the process. Registration rejects built-in/duplicate keys, invalid execution modes or metadata, and wrong capability identity/type; provider creation rejects a non-`Provider` result, a different config, or capability/provider-id mismatch. Plugin provider definitions always report `live_verified=false`.

The API config builder and CLI config-file path now use a definition's `default_execution_mode` instead of inferring local behavior from a `local-` key prefix. A local default receives the dataset hash corpus binding and ready indexing status. Overview `built_in` remains seven while `available` includes loaded plugins. A working test-only example is [examples/provider_plugins/echo_provider.py](../examples/provider_plugins/echo_provider.py); the contract and trust boundary are documented in [docs/PROVIDER_PLUGINS.md](PROVIDER_PLUGINS.md).

**Boundary:** plugins are trusted in-process Python code, not sandboxed extensions. Loading is explicit via environment module names; there is no workspace discovery, auto-installed entry point, dependency manager, signature check, installation UI, browser-level plugin E2E or unregister/reload API. Provider metadata is author-declared; G18 checks structure and behavior, not claim truth or retrieval quality.

**Evidence for Phase 4.9:** five new `tests/test_provider_plugins.py` cases cover public registration/listing, a completed plugin run via `run_benchmark`, env-module loading through the real CLI, API/CLI default-local config builders, invalid registration/factory/config cases and the example adapter via gate G18 (`scripts/verify-provider-plugins.mjs`). 206 Python tests passed with 84% coverage over 5,916 statements; UI remains 45 tests; all eighteen gates were reverified.

## Phase 4.10 progress — malformed import fail-closed boundary (2026-12-19)

A targeted malformed-export probe across JSON, combined JSONL, BEIR, CSV and Parquet found raw parser exceptions and two silent-acceptance paths. Fixes now make malformed imports fail through `DatasetValidationError`: JSON top-level record collections must be arrays and an explicit manifest must be an object; invalid UTF-8 is wrapped; BEIR record metadata must be an object; CSV/TSV decoding and parser errors are wrapped; qrel grades are parsed as finite numbers and missing, blank, non-numeric, `NaN` or infinite grades are rejected instead of escaping or silently becoming 0; combined JSONL rejects unknown/non-string `record_type` values; Parquet read failures and invalid qrel rows are wrapped.

**Evidence for Phase 4.10:** eight new `tests/test_import_robustness.py` cases cover those malformed shapes plus valid export/import round-trips in the existing dataset suite; gate G19 (`scripts/verify-import-robustness.mjs`) runs both. 214 Python tests passed with 84% coverage over 5,979 statements; UI remains at 45 tests; all nineteen gates were reverified.

**Scope:** this is targeted, deterministic mutation coverage—not a continuous coverage-guided fuzz campaign, parser proof, or full security audit.

## Phase 4.11 progress — chance-corrected claim-verdict repeat agreement (2026-12-19)

Added `llm_judge.fleiss_kappa` and surfaced `claim_verdict_fleiss_kappa` for each answer and a mean/defined-answer count in the judge summary. Fleiss' κ is computed over the valid-repeat claim verdict matrix only when there are at least two valid repeats, at least two claims, equal ratings per claim, and category variation; otherwise it is `null`, never silently zero or one. It is a model-selection statistic for claim-verdict *repeat consistency* across a complete items × raters matrix (for example -1/3 for two claims with S+S and S+U verdicts across two repeats), not agreement with human labels.

CLI output and the Evaluation Lab stored-estimates panel show the chance-corrected claim-verdict mean alongside raw modal agreement, and the wording explicitly distinguishes repeat consistency from human calibration. The raw modal agreement is unchanged; answer-relevance ordinal repeat agreement remains raw only. No confidence interval, independent-human-rater study, calibration labels, second-rubric sensitivity or live judge provider exists.

**Evidence for Phase 4.11:** a new known-example/undefined-design `tests/test_llm_judge.py` test plus extended repeated-judgment, summary and Evaluation Lab assertions; gate G20 (`scripts/verify-judge-agreement.mjs`) runs both suites. 215 Python tests passed with 84% coverage over 6,006 statements; UI remains 45 tests; all twenty gates were reverified.

## Phase 4.12 progress — non-string provider keys return a structured 400 (2026-12-19)

A malformed-request sweep of benchmark configuration shapes found that a JSON provider selection like `{"provider": ["local-bm25"]}` or `{"provider": {"local-bm25": "x"}}` raised an unhashable-type `TypeError` at the `key not in definitions` lookup. The real loopback preflight turned that into HTTP 500 instead of a client error. The CLI TOML config path had the same unguarded lookup for an array/table `provider`.

Both boundaries now require a string provider key before membership lookup and raise `ConfigError`; API preflight returns HTTP 400 with `CONFIG_ERROR`. A parameterized real-server regression covers list keys, dict keys and the `key` fallback, and a CLI config-file regression covers list/dict entries. A broader quick sweep of top-level config fields and provider subfields found no other non-domain exception, but this is not exhaustive input fuzzing.

**Evidence for Phase 4.12:** four new API/CLI cases (`tests/test_api.py` preflight parameterization; `tests/test_cli.py` config-file test); gate G21 (`scripts/verify-provider-key-validation.mjs`) runs the API and CLI suites. 219 Python tests passed with 84% coverage over 6,010 statements; UI remains 45 tests; all twenty-one gates were reverified.

## Phase 4.13 progress — invalid provider-plugin environment uses the CLI error envelope (2026-12-19)

Retesting the plugin-loading boundary found that `providers list --json` was the only CLI command callback without the shared `_errors` context manager. With `COPILOT_RAG_PROVIDER_PLUGINS` naming a missing module, it printed a Python traceback and exited 1 instead of emitting the documented JSON error. `providers show` and command paths using the same loader already returned structured errors.

`providers_list` is now wrapped in `_errors(json_output)`. A missing/invalid explicit plugin module yields `{"ok": false, "error": {"code": "CONFIG_ERROR", ...}}` on stdout with exit code 2 and no traceback on stderr. A new `tests/test_provider_plugins.py` case covers the real CLI invocation; the existing G18 gate already runs this suite, so no new ledger gate was added.

**Evidence for Phase 4.13:** one new test and a manual real-CLI check. 220 Python tests passed with 84% coverage over 6,011 statements; UI remains 45 tests; all twenty-one gates were reverified (G18 now includes this case).

## Phase 4.14 progress — dependency advisory remediation (2026-12-19)

A point-in-time local advisory audit found actionable issues in the locked dependency set. The Python export of the frozen lock (83 resolved packages) flagged `pyarrow 20.0.0` under PYSEC-2026-113 / CVE-2026-25087; the requirement is now `pyarrow>=23.0.1,<24` and the lock resolves 23.0.1. The rerun reported no known vulnerabilities.

The Node production audit flagged four `react-router-dom 6.30.6` advisories (including a high-severity ReDoS); patched releases start at 7.18.3. Upgraded to 7.18.8. A full audit then found dev-only Vitest 3.2.7/tinypool advisories; upgraded to Vitest 4.1.12 and changed the Vite config type import to `vitest/config` as v4 requires. `pnpm --dir apps/app audit --json` now reports zero advisories. The rebuild entry is 509.91 kB raw / 154.62 kB zlib-gzip (Vite reports 154.90 kB), still within G15's 600/170 kB budget.

**Evidence for Phase 4.14:** full 220-test Python suite, 45 UI tests, typecheck, production build, two Chromium E2E flows, bundle-budget gate, and post-upgrade lockfile audits all pass. SECURITY.md records the audit commands and boundary. All twenty-one gates were reverified.

**Scope:** the audit is a local, point-in-time advisory lookup—not continuous CI scanning, an SBOM/SLSA guarantee, zero-day assurance or an independent human review.

## Phase 4.15 progress — dependency-advisory automation and CI job (2026-12-19)

Added `scripts/audit-dependencies.mjs` to make the advisory check reproducible: it exports the frozen Python lock (all groups/extras), runs pinned `pip-audit 2.10.1` against OSV, then runs `pnpm --dir apps/app audit --prod` and the full `pnpm audit`. The local run completed with "No known vulnerabilities found" for all three checks. No tests or run outputs are imported from the network.

Wired a `dependency-audit` job into `.github/workflows/ci.yml` and required its `audit-dependencies.mjs` step in the documentation gate's CI assertions. The workflow remains **unobserved on GitHub-hosted runners**; it is a CI definition, not evidence that CI passed. Dependency checks remain network-dependent, so they are not part of the local 21-gate ledger.

**Evidence for Phase 4.15:** the reproducible script run passed locally on 2026-12-19 after the Phase 4.14 upgrades; 220 Python tests and 45 UI tests still pass, and all twenty-one gates were reverified. This adds continuous-check wiring, not an SBOM/SLSA guarantee, independent security audit or future-advisory guarantee.

## Phase 4.16 progress — human-review calibration worksheet and agreement scorer (2026-12-19)

Added two experimental CLI commands: `answers calibration-template` and `answers calibration-score`. The template command requires a stored judge-evaluation id plus the exact JSON answer artifact, validates `answers_sha256` and complete query coverage, reconstructs the bounded evidence shown to the judge from recorded run context and verifies it against the evaluation's stored evidence metadata, then writes a worksheet with question/answer/claim text and stable item ids. It includes one `claim_verdict` item per claim and one `answer_relevance` item per query with a valid repeat; labels start as `null` and judge verdicts/reasons are omitted from items (procedurally blind, not cryptographic).

The score command validates the packet's schema, evaluation id, answers hash, item ids/kinds and label domains. It supports partial labelling and reports label coverage, confusion matrices, claim-verdict raw agreement and Cohen's κ, answer-relevance exact/within-one agreement and quadratic-weighted κ, disagreement details and explicit limitations. It returns `null` for undefined coefficients rather than guessing. No calibration score is persisted, no API/UI flow exists, and no confidence interval or multi-annotator reliability is computed.

**Evidence for Phase 4.16:** three new `tests/test_judge_calibration.py` cases exercise the real CLI template/score path end to end (including non-persistence), provenance/shape rejection and known Cohen/weighted-κ examples; gate G22 (`scripts/verify-judge-calibration.mjs`) runs them. 223 Python tests passed with 84% coverage over 6,266 statements; UI remains 45 tests; all twenty-two gates were reverified.

**Boundary:** no human labels have been collected yet. The single-annotator workflow makes a future calibration review possible; it does not make the judge calibrated and is not ground truth. Later G24 and Phase 4.19 work adds pairwise multi-annotator agreement and bootstrap coefficient intervals, but pre-registered sampling, actual independent annotators and any calibrated-score presentation remain future work.

## Phase 4.17 progress — SQLite schema-version guard and dataset manifest version enforcement (2026-12-19)

Fixed two silent compatibility hazards. `RunStore` previously stamped `PRAGMA user_version = 1` on every open and ran idempotent DDL, so a database created by a newer build could be restamped and opened with an older schema. The new `_prepare_store_schema` guard initializes empty databases, reopens current schema-1 databases with same-generation DDL, refuses unversioned databases that already contain objects, and raises `ConfigError` for newer, negative or unmigrated older versions without restamping or adopting tables. `DatasetManifest.schema_version` was also only a defaulted string; it now rejects any value other than `SCHEMA_VERSION = "1.0"`, with the canonical loader wrapping the failure as `DatasetValidationError`. Omitted versions still default to 1.0.

**Evidence for Phase 4.17:** nine cases in `tests/test_sqlite_schema_version.py` and `tests/test_dataset_schema_version.py` cover fresh/empty initialization, current reopen, unversioned existing objects, newer/negative versions without restamping, manifest default, direct rejection and the real `DatasetStore.load` path; gate G23 runs both files. 232 Python tests passed with 84% coverage over 6,294 statements; UI remains 45 tests; Ruff is clean and all twenty-three gates were reverified.

**Scope:** the guard is not a general repair or integrity checker, does not migrate across versions (none are registered), and does not backup data; operators must copy a workspace before upgrades. The full policy and migration checklist are in [SCHEMA_COMPATIBILITY.md](SCHEMA_COMPATIBILITY.md).

## Phase 4.18 progress — multi-annotator calibration agreement (2026-12-19)

Added `answers calibration-agreement <evaluation-id> --labels-file A.json --labels-file B.json [...]`. It reuses the calibration-score provenance, expected-item and label-domain validation for every worksheet, plus unique annotator ids (blank ids fall back to `annotator_N`) and a refusal to evaluate an annotator with no labels. For every annotator pair it computes per-kind complete-case n and both raw/exact/within-one agreement and chance-corrected κ on items both labelled: Cohen's κ for claim verdicts, quadratic-weighted κ for answer relevance. Missing labels are retained as missing and never imputed, so pair n can differ. The summary reports counts of pairs with defined κ and means over defined values only; undefined values remain null.

**Evidence for Phase 4.18:** a 3-annotator CLI end-to-end case in `tests/test_judge_calibration.py` exercises differing pair n, defined and undefined κ, summary means, duplicate-id/single-file rejection and non-persistence; gate G24 (`scripts/verify-annotator-agreement.mjs`) runs it. 233 Python tests passed with 84% coverage over 6,375 statements; UI remains 45 tests; Ruff is clean and all twenty-four gates were reverified.

**Scope:** pairwise agreement is now computable from independently labelled copies, but no human annotations have been collected. There is no consensus/adjudication label, overall multi-rater Fleiss coefficient, annotator training check or validity claim; differing missingness can bias comparisons. Per-pair bootstrap coefficient intervals were added in Phase 4.19. The judge remains explicitly uncalibrated and single-judge.

## Phase 4.19 progress — calibration coefficient bootstrap uncertainty (2026-12-19)

Added deterministic paired-item percentile bootstrap intervals for the primary calibration coefficients: claim-verdict Cohen's κ in `calibration-score`, quadratic-weighted answer-relevance κ there, and both coefficients for each annotator pair in `calibration-agreement`. Both CLI commands accept `--bootstrap-samples` (default 1000, 0 disables), use seed `20260717`, and record `samples`, `seed`, `confidence`, required defined share and method in a top-level `bootstrap` object. Each interval reports `low`, `high`, `samples`, `defined_samples`, `undefined_samples` and `threshold_met`.

The interval resamples the paired within-item labels with replacement and recomputes the coefficient. Bounds are `null` for n<2, disabled samples, or when fewer than 95% of resamples define the coefficient; undefined resamples are counted, never coerced to zero. Tests cover deterministic reproduction, point estimate containment, n<2, all-undefined samples and CLI metadata. Evidence: 234 Python tests passed with 84% coverage over 6,431 statements; UI remains 45 tests; Ruff is clean; all twenty-four gates were reverified (G22 runs the calibration test file and G24 its 3-annotator test).

**Scope:** this is item-resampling uncertainty for the labelled subset only—not a confidence interval for annotation error, sampling design, missingness, multiple comparisons or a population claim. It does not make the judge calibrated. No human annotations have been collected and the judge remains explicitly uncalibrated and single-judge.

## Phase 4.20 progress — concurrency-aware synthetic scale probe (2026-12-19)

`scripts/performance_probe.py` now accepts `--concurrency` 1–32 (default 1), passes it to `RunConfig.concurrency` for the temporary benchmark runs, records it under `workload.concurrency`, and emits report id `synthetic-local-scale-v2`. The new `run_benchmark_pairs_per_second` object reports per-trial `pairs_per_run / wall-clock seconds`, median/min/max and its definition; throughput includes runner, store and reporting overhead. A real CLI run at concurrency 4 completed with 27 pairs and produced the v2 fields; a two-test suite checks the real concurrent run, derived throughput, and rejection of an out-of-range CLI value.

**Evidence for Phase 4.20:** two new tests in `tests/test_performance_probe.py` pass; 236 Python tests passed with 84% coverage over 6,431 statements, UI remains 45 tests and all twenty-four gates were reverified. This is an optional engineering probe, not a gate: its numbers are machine- and run-specific, the tiny CLI smoke measurement is not a performance result, and no vendor, wall-clock or CI-threshold claim is made. Concurrency is now configurable; separate UI/HTTP latency, SQLite-contention decomposition, many-provider and larger-corpus probes remain future work. See [DEVELOPMENT.md](DEVELOPMENT.md) and [scripts/README.md](../scripts/README.md).

## Phase 4.21 progress — schema-guard-first initialization and single schema-version source (2026-12-19)

`Workspace.initialize()` now calls the store schema guard before writing `config.toml` or `.workspace.json`; a database from a newer or unmigrated schema therefore raises without creating partial setup metadata. Directory creation (`ensure`) still happens first, and the guard remains not a backup/integrity checker. The package-level `copilot_rag_benchmark.SCHEMA_VERSION` is now an explicit re-export of `models.SCHEMA_VERSION` rather than a second literal, so the public constant cannot drift from the enforced dataset contract.

**Evidence for Phase 4.21:** two new assertions extend the existing G23 test files (future DB leaves no config/marker; package constant equals the model constant). 238 Python tests passed with 84% coverage over 6,431 statements; UI remains 45 tests; Ruff is clean and all twenty-four gates were reverified (G23 reran both files).

## Phase 4.22 progress — atomic SQLite schema initialization and rollback (2026-12-19)

Fresh SQLite schema creation and same-generation idempotent DDL now run through `_execute_schema_script` inside an explicit `BEGIN IMMEDIATE … COMMIT` transaction. The fresh `PRAGMA user_version = 1` stamp is in that transaction. A mid-script DDL error rolls back all partial objects (leaving version 0 on a fresh database, or the prior version on a reopen) before the error is re-raised; the guard therefore cannot turn its own failed initialization into an unversioned half-schema. `RunStore` closes the connection on any failure.

**Evidence for Phase 4.22:** two injected-SCHEMA failure tests in `tests/test_sqlite_schema_version.py` verify that failed fresh init leaves no objects/version 0 and retries cleanly, and that failed current-version DDL leaves no partial table and keeps version 1. 240 Python tests passed with 84% coverage over 6,441 statements; UI remains 45 tests; Ruff is clean and all twenty-four gates were reverified (G23 runs the schema files).

**Scope:** this is atomic DDL within one connection, not automatic repair/retry, backup, migration across versions or protection from storage/hardware failure. Persistent schema errors still surface to the caller.

## Phase 4.23 progress — first-run workspace setup from the browser (2026-12-19)

`serve` now starts on an uninitialized workspace path instead of requiring `init` first. The normal per-process bearer token, Host and Origin checks still apply. An authenticated `GET /api/workspace/status` reports whether the workspace is initialized; health remains available. Before setup, every other API route returns structured HTTP 409 `WORKSPACE_NOT_INITIALIZED` and a read never creates the database. `POST /api/workspace/initialize` validates unknown fields, boolean `seed_demo` and the seed range, uses a lock for concurrent requests, and returns `already_initialized` on a retry without overwriting data. Initialization uses the same shared `bootstrap_workspace` helper as `init`, optionally seeding the deterministic synthetic dataset.

The Fluent UI adds a `WorkspaceGate` above app routes. It shows loading/error/retry states, then a first-run card when status is uninitialized: local-only explanation, checked-by-default synthetic-demo checkbox, explicit create button, failure message and refetch on success. Existing initialized workspaces pass straight through after the status check. The built entry is now 524.58 kB raw / 158.25 kB zlib-gzip (Vite reports 158.55 kB), 11 lazy page chunks and 17 JS chunks; still within G15’s 600/170 kB budget.

**Evidence for Phase 4.23:** two API tests and three `WorkspaceGate` component tests; gate G25 (`scripts/verify-workspace-onboarding.mjs`). 242 Python tests passed with 84% coverage over 6,477 statements; 57 Vitest tests across 14 files pass; Ruff, typecheck and production build pass; all twenty-five gates were reverified.

**Scope:** this is a local first-run setup screen, not remote onboarding/accounts and not a new auth bypass. The setup routes require the same per-process token as all other API routes. Empty/demo choices are explicit; the synthetic dataset remains labelled and is never enterprise evidence.

## Phase 4.24 progress — onboarding browser E2E and axe smoke (2026-12-19)

Added a third Playwright flow in `apps/app/e2e/app.spec.ts`. It cleans and spawns a second, intentionally uninitialized engine on a separate loopback port at `.e2e/playwright-onboarding`, waits for authenticated health, opens the launch URL, and verifies the **Set up this local workspace** heading, token stripping, the default checked demo choice and axe smoke on the setup gate. It then clicks **Create workspace with demo data**, waits for the real Overview route, and confirms the seeded demo stats (`27 queries · 52 documents · 99 judgments`). The flow takes a setup screenshot and kills/removes its isolated server and workspace in `finally`.

**Evidence for Phase 4.24:** `pnpm --dir apps/app exec playwright test` now passes **3 tests** (7.5 s on the last local run) versus the previous two; the new flow's axe smoke had zero violations. Python remains 242 tests with 84% coverage over 6,477 statements; UI remains 48 tests across 13 files; Ruff and typecheck/build pass; all twenty-five gates were reverified (G5 runs the suite; G25 still covers API+component onboarding checks). No new gate is needed.

**Scope:** Chromium at 1440×1000 only; this exercises the demo-onboarding path. Empty-workspace creation is component/API tested, not browser E2E. No manual screen-reader or full WCAG audit is claimed.

## Phase 4.25 progress — adversarial judge prompt-boundary evidence (2026-12-19)

Added two tests in `tests/test_llm_judge.py` that place prompt-injection payloads in every untrusted judge field (question, answer, claim, evidence): instruction overrides, fake role messages, tool tags, JSON-delimiter breakouts and newlines. They assert the request body has exactly model/messages/temperature/max_tokens/seed and no tools/functions/tool_choice, messages stay roles system→user, the system content equals `JUDGE_SYSTEM_PROMPT` with no canary, newlines remain JSON-escaped, the parsed user payload has exactly five keys, malicious text round-trips only as a string value and claim/evidence shape is unchanged. A second fake model response that adds an extra claim and invents `E999` is recorded as `invalid_output` with null metrics and agreement, never accepted.

**Evidence for Phase 4.25:** both tests pass and G11 already runs the full `tests/test_llm_judge.py` file; no new gate. Documented the structure, tests and residual risk in EVALUATION_METHODOLOGY and SECURITY. 244 Python tests passed with 84% coverage over 6,477 statements; UI remains 48 tests across 13 files; 3 Playwright flows pass; Ruff is clean; all 25 gates were reverified.

**Scope:** this validates structural containment and exact-id response contracts, not model obedience. Prompt injection can still bias semantic verdicts within the JSON shape; no resistance rate or guarantee is claimed.

## Phase 4.26 progress — empty-workspace demo seeding from the Overview (2026-12-19)

Choosing an empty workspace during onboarding previously led to a terminal-instruction Overview. The new authenticated `POST /api/workspace/demo-dataset` route (initialized workspace required; unknown fields/seed range validated; same setup lock; idempotent) now ensures the deterministic synthetic dataset. Demo seeding was factored into the shared `seed_demo_dataset` helper and `bootstrap_workspace` uses it. A `SeedDemoAction` component replaces the terminal copy in the no-dataset Overview state: it calls the route, shows pending/error feedback, and invalidates overview/datasets queries. The data never leaves the local machine.

The third Playwright flow now covers the empty path end to end: uncheck demo during setup → create empty workspace → visible no-datasets Overview → click **Load synthetic demo dataset** → known 27-query/52-document/99-judgment stats. The WorkspaceGate immediate-demo path remains component/API tested.

**Evidence for Phase 4.26:** API onboarding tests extended for pre-init 409, invalid/unknown seed rejection, create, idempotent retry and dataset count; 2 new `SeedDemoAction` component tests plus G25 script includes them. 244 Python tests passed with 84% coverage over 6,773 statements; 57 Vitest tests across 14 files pass; 3 Playwright flows pass; typecheck/build pass; entry 524.63 kB raw / 158.27 kB gzip is inside G15; all 25 gates were reverified. No new gate: G25 remains the onboarding gate and G5 runs the browser suite.

**Scope:** this only seeds the known synthetic demo; it is not a general dataset download/import UI. The synthetic label remains explicit, and no new gate or live-service claim is implied.

## Phase 4.27 progress — optional CLI LLM answer generation (2026-12-19)

Added experimental `llm_answer_generation.py` and `answers generate-llm`. This is a CLI-only, opt-in producer for an OpenAI-compatible chat-completions endpoint: no request is constructed before explicit `--allow-content-upload` consent; endpoints use the judge’s HTTPS-or-loopback-HTTP validation and a remote endpoint requires a key from `COPILOT_RAG_GENERATION_API_KEY` (or `--api-key-env`), never printed. The request has a fixed `llm-answer-v1` system prompt and one JSON user message with only question and bounded recorded evidence (`hit_rank` 1-based display/list position, title, text, truncated). Truncation follows `--max-chars-per-evidence`/`--max-context-chars`; no tools/functions/retrieval loop are added.

The strict model contract is `answered` (non-empty text, every claim cites at least one unique in-range rank) or `abstained` (empty text and claims). Invalid JSON, extra fields, invents/out-of-range ranks and missing citations fail with structured `INVALID_LLM_GENERATION_OUTPUT`; HTTP/malformed-message failures also return stable ProviderError codes instead of tracebacks. Successful output maps `claim-N` ids and existing `AnswerCitation` ranks to an ordinary AnswerArtifactDocument. Producer metadata records prompt/config hashes and per-query request/response receipts; optional `--report-output` adds raw outputs, usage, request SHA-256 and evidence metadata. No persistence, auto-evaluation, API/browser route, repetition-variance estimate or live-provider verification exists.

**Evidence for Phase 4.27:** 11 new tests in `tests/test_llm_answer_generation.py`, gate G26 (`scripts/verify-llm-answer-generation.mjs`), including a real local 27-query run whose document loads through the existing answer-artifact loader. Updated README with [docs/LLM_ANSWER_GENERATION.md](LLM_ANSWER_GENERATION.md), plus architecture/features/roadmap/methodology/security/development/changelog. 255 Python tests passed with 84% coverage over 6,773 statements; UI remains 50 tests across 14 files and 3 Playwright flows; all 26 gates were reverified.

**Scope:** only fake-transport evidence; no live model or paid call. Single-call generated output can be wrong, biased or prompt-injected even when valid JSON; structural citation metrics and uncalibrated judge estimates do not establish correctness. The generator is not in the UI/API and does not persist its artifacts.

## Phase 4.28 progress — stateless authenticated LLM answer-generation API (2026-12-19)

Added `POST /api/runs/{run_id}/llm-answers`, reusing the generator module behind the normal bearer auth and POST Host/Origin checks. Its body accepts `provider_id`, `endpoint`, `model`, required `allow_content_upload: true` and optional decoding/context fields; unknown fields and wrong types are rejected under strict Pydantic validation before any transport. For remote endpoints the route reads only the server's fixed `COPILOT_RAG_GENERATION_API_KEY` (no request-supplied env-var name or key); loopback HTTP needs none. The response is `{ok: true, api_key_used, ...}` with coverage/document/details, nothing is persisted and no auto-evaluation is run. `api_key_used` is only a boolean. The route is synchronous; no UI job/progress exists.

**Evidence for Phase 4.28:** one comprehensive API test in `tests/test_api.py` covers 401 without auth, 400 for missing/invalid consent, unknown field/env-name attempt, bool-as-number and unsafe endpoint, a remote-without-key 400 before transport, a 27-query fake-transport response, no stored evaluations before/after, evaluator acceptance of the emitted document, and 502 stable codes for invalid model output/HTTP 429. G27 runs it; G26 remains the CLI gate. 256 Python tests passed with 84% coverage over 6,773 statements; UI remains 50 tests across 14 files and 3 Playwright flows; all 27 gates were reverified.

**Scope:** the API is stateless single-call and fake-transport tested only; no live model, UI/browser-triggered generation, repeat variance, persistence of generated artifacts, auto-evaluation or calibration claim. It requires the full selected-query context and a synchronous response may take time.

## Phase 4.29 progress — consent-gated Evaluation Lab LLM answer-generation panel (2026-12-19)

The Evaluation Lab now exposes an experimental **Generate answers with a configured LLM endpoint** panel. It requires an endpoint URL, model identifier, optional temperature (0–2) and max output tokens (16–4096), plus an explicit checkbox confirming the selected questions and recorded evidence may be sent to that endpoint. The generation button stays disabled until fields are valid and consent is checked. It posts to the selected run/provider's stateless `POST /api/runs/{run_id}/llm-answers`; it never accepts an API key and cannot choose the server environment-variable name.

On success the returned answer-artifact document enters the same answer-artifact slot (source label **LLM-generated answers from the configured endpoint**), a notice reports generated/answered/abstained/claim counts, an expandable review shows each answer and all cited ranks, **Download LLM generated answers JSON** saves the document, and **Evaluate answers** uses the existing deterministic evaluation path. The panel shows an inline API failure without filling the slot. Changing provider clears LLM output and consent; changing run resets it. Hero copy and the opt-in panel explicitly state that the model result is not a quality score, may be wrong/prompt-injected, makes one call per selected query, has no progress/cancel or generation-record persistence, and does not auto-evaluate.

**Evidence for Phase 4.29:** three new Evaluation Lab UI tests cover consent-gated request shape, loaded source/document/evaluate handoff with a two-citation preview, provider-change clearing/consent reset, and API-error feedback. Gate G28 runs `src/pages/EvaluationLab.test.tsx`; G26/G27 remain CLI/API gates. 256 Python tests remain passing with 84% coverage over 6,773 statements; 57 Vitest tests across 14 files and 3 Playwright flows pass; typecheck and production build pass; entry is 524.72 kB raw / 158.29 kB zlib-gzip (Vite 158.58), 11 lazy page chunks and 17 JS chunks; all 28 gates were reverified.

**Scope:** UI is component-test verified only; there is no Playwright flow with a live/fake model endpoint, no live provider verification, no persistence/auto-evaluation/repeat-variance claim. It is synchronous and can run for a long time on a 27-query remote endpoint.

## Phase 4.30 progress — Playwright coverage of LLM generation with a fake loopback endpoint (2026-12-19)

Extended the completed-run Playwright flow with a local Node HTTP fake OpenAI-compatible endpoint bound on an ephemeral 127.0.0.1 port. It parses each request's question/evidence, returns a valid answered answer with a claim citing rank 1 and, when present, rank 2, and is closed in `finally`. The browser fills the LLM endpoint/model, confirms the generation button is disabled before consent, checks the consent box, and waits for the real `POST /api/runs/{runId}/llm-answers` to return 200. It verifies the loaded notice, 27/27 answered / 27 generated claims, LLM source label, two-citation review preview, axe smoke, screenshot, `llm-generated-answers.json` download, Evaluate answers returning 201, and the stored evaluator metadata containing `openai-compatible-llm-answer-generator-v1`. The fake server handled 27 requests and was closed afterward.

**Evidence for Phase 4.30:** the same 3 Playwright tests pass (7.9 s on the last run); the completed-run flow now includes the full LLM panel path. 256 Python tests and 57 Vitest tests across 14 files remain passing; all 28 gates were reverified (G5 runs the Playwright suite). No new gate or preview/build change: bundle remains 524.72 kB raw / 158.29 kB zlib-gzip.

**Scope:** this is a fake loopback endpoint, not a live provider call. The flow uses the existing completed local run and no external network; single-call synchronous generation still has no progress/cancel, repeat variance, persistence or calibration claim.

## Phase 4.31 progress — lock Evaluation Lab context controls during in-flight requests (2026-12-19)

The Evaluation Lab previously only disabled the provider select when no providers existed. A run or provider change (or file upload) during a pending extractive/LLM generation or answer evaluation could leave the request resolving against one context while the UI now showed another, risking a generated document being loaded under the wrong selected provider. Run and provider selects and the answer-artifact file input now share a `labRequestPending` lock across all three request states, so context cannot change mid-flight. On success the controls re-enable with the returned document loaded.

**Evidence for Phase 4.31:** added one deferred-promise UI test in `src/pages/EvaluationLab.test.tsx` that starts an unresolved LLM generation, asserts run/provider/file controls are disabled while pending, resolves the request, then asserts they re-enable and the loaded document appears. 57 Vitest tests across 14 files pass; 256 Python tests and 3 Playwright flows remain passing; typecheck/build pass; entry 524.72 kB raw / 158.28 kB zlib-gzip (Vite 158.57) is inside G15; all 28 gates were reverified. No new gate: G28 runs the Evaluation Lab suite and G4 runs the full UI suite.

**Scope:** UI race-hardening only; no server/API behavior changed. This is not a proof against programmatic/external context mutation, only a locked browser form while requests are pending.

## Phase 4.32 progress — consent revocation and LLM-input locking on endpoint edits (2026-12-19)

The LLM panel kept the explicit consent checkbox checked if the user edited the endpoint after confirming it, which could send content to a destination they had not confirmed. Editing the LLM endpoint now immediately clears consent, disables **Generate with LLM endpoint**, and resets the previous success review (the existing generated document remains available for evaluation until regenerated). LLM endpoint, model, temperature and max-token inputs plus the consent checkbox also lock while the LLM request is pending so the returned document cannot correspond to edited, unconfirmed settings.

**Evidence for Phase 4.32:** extended the deferred-request UI test to assert LLM inputs/consent lock during the request and re-enable after success; added a second test that edits the endpoint after a successful generation, asserts consent is unchecked, Generate is disabled, the prior loaded notice is cleared, the generated document remains in the slot, and re-consenting re-enables Generate. 57 Vitest tests across 14 files pass; 256 Python tests, 3 Playwright flows and all 28 gates remain passing; typecheck/build pass; bundle remains 524.72 kB raw / 158.28 kB zlib-gzip inside G15. No new gate: G28 runs the Evaluation Lab suite.

**Scope:** UI consent/pending-input hardening only; no API/engine change. The model and temperature edits clear the prior success review too but do not revoke consent because consent names the endpoint; loopback/remote endpoint rules remain server-enforced.

## Phase 4.33 progress — consent-gated LLM-judge evaluation creation API (2026-12-19)

Added authenticated `POST /api/runs/{run_id}/judge-evaluations`, which requests the existing experimental judge and persists its result. The body accepts `provider_id`, a schema-1.0 `answers` document, `endpoint`, `model`, required boolean `allow_content_upload: true`, optional decoding fields (`temperature`, `top_p`, `max_tokens`, `seed`), `repeats`, `timeout_seconds`, context budgets and optional `bootstrap_samples` (0–20000). Consent is checked before any transport; config/answer validation is strict; missing/invalid coverage and partial documents are refused before transport and no partial judgment is saved. For remote endpoints the server reads only the fixed `COPILOT_RAG_JUDGE_API_KEY` environment variable: a request cannot supply a key or choose an env-var name. A successful call returns 201 with the stored evaluation (same shape as existing read APIs). The Evaluation Lab remains a read-only viewer of stored estimates and there is still no browser-triggered judge form or API-key field.

**Evidence for Phase 4.33:** one comprehensive API test in `tests/test_api.py` covers 401 without auth, 400/no-transport for missing/invalid consent, unknown fields, env-name attempt, repeats out of range, bool-as-number, unsafe endpoint, invalid answers and bootstrap bounds; remote-without-key 400 before transport; a 27-answer, 2-repeat fake-transport evaluation (54 calls) with 1.0 faithfulness and 0.75 answer relevance; 201 with stored evaluation; list/detail readback; no partial save; missing-run 404. Gate G29 runs it. The old read-only API test was updated because POST is now supported. 257 Python tests passed with 84% coverage over 6,773 statements; UI remains 55 tests across 14 files and 3 Playwright flows; all 29 gates were reverified. No UI change and bundle remains 524.72 kB raw / 158.28 kB zlib-gzip.

**Scope:** fake-transport-only, uncalibrated judge; API creation is synchronous and can be long-running (27 answers × repeats). No browser-triggered judge UI, live-provider verification, claim extraction, completeness metric, human calibration or second-rubric sensitivity exists.

## Phase 4.34 progress — Evaluation Lab LLM-judge creation form (2026-12-19)

Added a consent-gated **Run the LLM judge on the loaded answer artifact (experimental)** form above the Stored LLM-judge estimates panel. It requires the answer-artifact document currently loaded above, a judge endpoint URL, model identifier, repeats (1–10), and an explicit checkbox confirming the loaded artifact/claims/evidence may be sent. The button remains disabled without an artifact, valid fields, consent, or when Allow partial coverage is checked (the judge needs full selected-query coverage). Inputs and consent lock while the request is pending; editing the endpoint clears consent and the prior success review.

The form calls `api.createJudgeEvaluation` → authenticated `POST /api/runs/{run_id}/judge-evaluations` with the selected provider, current answer document, endpoint/model/repeats and consent. It never has an API-key field. On success the response evaluation is cached in `judgeEvaluation`, prepended to the run's judge list query and the new id is passed as `focusId` to StoredJudgeEstimates so it selects the record immediately. A success notice reports answers evaluated and valid/planned repeats; failures show an inline API error. Copy and empty states now say records may come from CLI, API or this form while the stored-estimates view remains read-only.

**Evidence for Phase 4.34:** added two Evaluation Lab UI tests in `src/pages/EvaluationLab.test.tsx` (loaded file → endpoint/model/repeats → prior-disabled button → consent → POST arguments → success → stored detail selected; and disabled without document, consent cleared on new upload, disabled again with Allow partial coverage). Updated the two old UI assertions that predated judge creation. Gate G30 runs `scripts/verify-judge-ui.mjs` and the full EvaluationLab suite; 57 Vitest tests across 14 files pass; 257 Python tests, 3 Playwright flows and all 30 gates pass; typecheck/build pass; entry is 524.80 kB raw / 158.29 kB zlib-gzip (Vite 158.58) with 11 lazy page chunks and 17 JS chunks. The first full gate run caught an accessible-label collision between the generation "Model identifier" and new "Judge model identifier" fields in G5; the generation label is now "LLM model identifier", tests were updated, and all 30 gates were rerun green.

**Scope:** component-test verified only; no Playwright flow yet exercises judge creation and no live judge was called. Judge remains uncalibrated, single-judge model estimate; no human calibration/sensitivity, claim extraction, completeness or separate groundedness. API creation is synchronous; no progress/cancel.

## Phase 4.35 progress — Playwright judge-creation flow and saved-record metadata fix (2026-12-19)

Extended the fake loopback server used by the completed-run Playwright flow to distinguish judge payloads (answer plus supplied claims/evidence ids) and return valid claim verdicts and an answer-relevance ordinal. After the LLM generation/evaluation segment, the flow fills judge endpoint/model, sets repeats 2, confirms the button is disabled before consent, checks consent, waits for a real `POST /api/runs/{runId}/judge-evaluations` 201, sees the **LLM-judge evaluation stored** notice and faithfulness detail, confirms the visible “2 repeats · prompt judge-rubric-v1” metadata, runs axe smoke, screenshots, and asserts the fake server handled 81 requests (27 generation + 54 judge = 27 answers × 2 repeats).

The first browser run exposed a real API response bug: `save_judge_evaluation` returned only id/result metadata while the frontend (and API test types) consume list metadata (`summary`, `coverage`, `provider`, `answer_artifact`, evaluator object) from a creation response. The page crashed after 201. `save_judge_evaluation` now also returns those list-shape fields alongside `result`; the API test asserts them. The browser flow then passed.

**Evidence for Phase 4.35:** all 3 Playwright flows pass (9.0 s last run); 57 Vitest tests across 14 files, 257 Python tests with 84% coverage over 6,773 statements, and all 30 gates were reverified. No new gate: G5 runs the browser suite; G30 runs the component tests. Bundle remains 524.80 kB raw / 158.29 kB zlib-gzip. Updated README, development docs, changelog and this scorecard; corrected the stale “two Chromium flows” development note to three.

**Scope:** fake loopback endpoints only; no live judge or model provider was called. The flow reuses the existing completed run and answer artifact; no external network. Judge output remains an uncalibrated single-judge estimate, not ground truth; no claim extraction, completeness or separate groundedness metric or human calibration exists.

## Phase 4.36 progress — independent LLM-path security audit and hardening (2026-12-19)

An independent read-only audit of the recent LLM generation and judge paths found and we fixed: (high) urllib redirects could replay a bearer key to a different URL; concurrent extractive plus LLM generation could evade the context lock and let a late old-provider document load; (medium) generator transport network errors became 500 instead of typed 502, judge consent could be armed during a pending generation and reused for the newly loaded artifact, stored-judge selection could carry old-run state or reapply focus after manual selection, and `max_context_chars` omitted title length; (low) wrong-type model output could be coerced, runtime limitations/docs contradicted implemented features, and CLI path-collision validation happened after network work.

**Fixes:** `UrllibTransport` now uses a no-redirect handler, so 3xx returns as an HTTP error and does not follow/replay Authorization. Generator `ProviderError` transport failures are wrapped as `LLMGenerationCallError` (code `LLM_GENERATION_CALL_FAILED`; API 502). The generator now adds title length to the context budget and clips title/text within the total; a truncated title can consume the remaining budget. Generator and judge response models validate with `strict=True`, rejecting string/float/bool coercion of ranks/ordinals. CLI `--output`/`--report-output` collision is rejected before workspace/network work. Runtime limitation strings now say generation is available via CLI/API/Evaluation Lab (stateless) and judge records persist when explicitly saved.

**UI state hardening:** `canGenerateWithLlm` includes pending extractive generation; all LLM and judge inputs/consent use `labRequestPending` and lock during any generation/evaluation request; answers-document changes reset judge consent and judge creation state; StoredJudgeEstimates is keyed by run, detail is enabled/rendered only when the selected id belongs to the current list, and focus is one-shot via a ref so refetch/manual selection is preserved.

**Evidence for Phase 4.36:** added 12 Python tests (redirect with real loopback server ensures no follow and no second Authorization; generator network error typed/API 502; strict wrong-type ranks/ordinals; 600-char title budget; plus CLI collision before transport and earlier malformed-envelope/run-level consent/context tests) and 3 Evaluation Lab UI tests (other generation path/judge consent locked while extractive is pending; one-shot focus survives list refetch; run switch clears prior stored judge detail while loading). Counts: **269 Python tests, 84% coverage over 6,784 statements; 60 Vitest tests across 14 files; 3 Playwright flows; all 30 gates**. Bundle remains 524.80 kB raw / 158.29 kB zlib-gzip. Updated README, architecture, features, methodology, LLM generation guide, security, development changelog/scorecard copy that still claimed no browser judge UI, no LLM answer generation in UI, no context title accounting, or no redirect rejection. No new gate: G2/G4/G29/G30 cover these paths and all gates were reverified.

**Scope:** audit findings are fixed and tested with fake transports plus real loopback HTTP (no live provider); the judge remains uncalibrated and no human calibration or semantic groundedness metric exists. Redirect rejection is global to the shared urllib transport; it intentionally does not support legitimate redirect-based endpoints. The generator still has no per-query partial report on failure.

## Phase 4.37 progress — stored evaluation summaries in technical reports (2026-12-19)

Closed a reporting gap: before this phase, HTML/Markdown/JSON/CSV run reports included retrieval evidence only while stored answer-artifact and judge evaluations were visible only in the Evaluation Lab. Added `attach_evaluation_supplement` in `reporting.py`, called by both the CLI `report` command and the authenticated `/api/runs/{run_id}/report` route, attaching list-shape answer/judge summaries after `build_run_detail`.

Markdown and HTML append a clearly separate **Supplementary answer-artifact evaluations** section with provider/evaluator identity, evaluated time, artifact SHA-256, coverage, answers evaluated, judge model/prompt/repeat metadata, and per-metric mean/CI/n/missing summary for deterministic evaluations and uncalibrated judge estimates. The section states the records are not retrieval metrics, do not change provider rankings and do not form a composite score. JSON includes `supplementary_evaluations` (kind/note, answer_evaluations, judge_evaluations) only when records exist; it excludes full `result` bodies and raw judge outputs. CSV remains retrieval-only. If no evaluations exist, existing report output is unchanged. Untrusted labels are escaped in HTML/Markdown; the HTML section is a clear h2 with logical groups and no scripts.

**Evidence for Phase 4.37:** new `tests/test_reports.py` end-to-end report test saves real answer/judge records to SQLite then asserts the separate Markdown/HTML headings, metric labels, JSON summary, absence of `result`/`raw_content` in the supplement, CSV exclusion and XSS escaping (provider/metric-label injection). API report test now saves records and asserts all formats via the authenticated route; CLI report test saves records and asserts all four exported files. Counts: **270 Python tests, 85% coverage over 6,867 statements; 60 Vitest tests across 14 files; 3 Playwright flows; all 30 gates reverified.** Bundle unchanged 524.80 kB raw / 158.29 kB zlib-gzip. No new gate: G2 includes test_reports/API/CLI, G7 docs. Updated README, features, architecture, changelog and report note.

**Scope:** report supplement contains summary metadata only; per-query evaluation detail remains in the authenticated API/Evaluation Lab and raw judge output only in API record. CSV users still need the JSON/UI for evaluation records. No live-provider or human-calibration claim.

## Phase 4.38 progress — Reports E2E for evaluation supplement and stale-cache fix (2026-12-19)

Extended the completed-run Playwright flow to revisit Reports after the consent-gated LLM judge evaluation is stored. The HTML preview now shows both the deterministic answer evaluation and uncalibrated LLM-judge supplements (headings, citation/faithfulness labels, repeat metadata) and remains script-free. The flow fetches the authenticated report HTML, loads it as a main document and runs the existing 13-rule axe smoke on the actual report; the Reports page itself is also axe-checked.

The first browser attempt exposed a real stale-cache defect: Reports `staleTime: 10_000` reused the earlier preview (created before evaluations) when revisited within the window; its query key includes run progress and format but not evaluation revisions. Fixed by invalidating all `["report"]` queries after successful answer-evaluation and judge-evaluation creation, and setting Reports `staleTime: 0` so mount always revalidates (also covering evaluations added via CLI/API). Active-run progress re-keying remains unchanged; its UI test passes.

**Evidence for Phase 4.38:** 3 Playwright flows pass (9.3 s last run); the completed-run flow now asserts report supplement headings, deterministic and judge metric labels, repeat metadata, no `<script>` in preview, axe smoke on the Reports page and rendered report HTML. Existing 60 Vitest tests across 14 files pass (including Reports active-run refresh), 3 Playwright flows pass; 270 Python tests at 85% coverage over 6,867 statements; all 30 gates reverified; bundle 524.80 kB raw / 158.29 kB zlib-gzip. No new gate: G5 runs the Playwright suite; G4 includes the Reports UI test. Updated README, development docs, changelog and this scorecard.

**Scope:** E2E uses the fake loopback judge/LLM server only; no live provider. The report supplement remains summary metadata only; raw judge output remains only in the authenticated API record. Accessibility is an axe smoke check, not full WCAG conformance.

## Phase 4.39 progress — Reports refresh affordance and supplement copy (2026-12-19)

After the evaluation supplement landed, Reports had no explicit way to pick up newly stored evaluations while open. Added a **Refresh report** button in the report toolbar (arrow-sync icon) that calls `reportQuery.refetch()`. It is disabled while fetching and shows **Refreshing report…**; the Download buttons are disabled during the refresh so an old preview is never downloadable as new. This complements mount-time revalidation and the mutation-driven invalidation from Phase 4.38.

Updated the sidebar list from “What every report includes” to “What reports include” and added the bullet: stored answer and judge evaluation summaries as a separate supplement (HTML, Markdown and JSON only). This makes the conditional supplement discoverable without claiming every report has evaluations or that CSV includes them.

**Evidence for Phase 4.39:** added one Reports UI test (load first preview → confirm supplement copy → click Refresh report → assert second report call/pending disabled controls → resolve deferred second report → preview and download re-enable). 61 Vitest tests across 14 files pass, including the existing active-run refresh test; 270 Python tests at 85% coverage over 6,867 statements; 3 Playwright flows pass (10.6 s last run), and the post-judge report supplement assertions still pass. All 30 gates reverified. Typecheck/build pass; entry chunk is 525.17 kB raw / 158.44 kB zlib-gzip (Vite reports 158.73 kB), 11 lazy page chunks and 17 JS chunks total, still inside G15.

**Scope:** no new data or report content; UI affordance and copy only. Evaluations remain summary-only in reports; no live provider call.

## Phase 4.40 progress — failed report refresh cannot leave stale downloads enabled (2026-12-19)

Found by reviewing the new manual refresh path: React Query keeps previous `data` when a refetch fails, so `isError` becomes true while `isFetching` returns false. The Download and Open in tab buttons only checked data/fetching, leaving cached old report content downloadable next to the error block. Fixed both disabled conditions to include `reportQuery.isError` (Open in tab also checks `isFetching`).

Added a Reports UI test: load a cached report, verify both actions enabled, click Refresh report against a deferred rejection, see the error message, and assert Download/Open stay disabled while Refresh remains enabled for retry. The test would fail before the fix because the cached data remained truthy.

**Evidence for Phase 4.40:** 62 Vitest tests across 14 files pass; 270 Python tests at 85% coverage over 6,867 statements; 3 Playwright flows; all 30 gates reverified; typecheck/build pass. Bundle 525.17 kB raw / 158.45 kB zlib-gzip (Vite 158.73), 11 lazy page chunks and 17 JS chunks, within G15. No new gate: G4 includes the Reports suite. Updated README, current docs counts, changelog and this scorecard.

**Scope:** UI state safety only; no report data semantics changed. No live provider call.

## Phase 4.41 progress — report-supplement audit: summary-only projection and metadata hardening (2026-12-19)

A read-only audit of the report supplement and Reports state paths found one medium privacy issue and several low-severity robustness defects. Fixed all:

- **Producer metadata leak (medium):** `attach_evaluation_supplement` copied list-shape answer-evaluation records wholesale, so JSON reports for LLM-generated answers exported `answer_artifact.producer`, including the generator `config.endpoint`, timestamps, and per-query request receipts/response ids. Replaced wholesale copy with an explicit allow-listed projection (`_project_evaluation_record`): allowed identity/evaluator/provider/coverage/summary fields, safe answer-artifact fields (`schema_version`, `answers_supplied`, `answers_sha256`) only; no producer, config, endpoint, requests, results or unknown fields. Regression test injects a producer endpoint + request receipt into a stored fixture and asserts JSON omits both.
- **Coverage labeling (low):** full coverage could be claimed when counts were missing/mismatched or the partial flag absent. `_evaluation_coverage_label` now reports partial when flag/missing ids/evaluated<expected indicate it, reports “coverage not recorded” for missing/invalid counts, and never labels missing counts full.
- **Malformed summary crash (low):** non-dict `summary` escaped the normalization in two helpers; now both Markdown and HTML use `_evaluation_summary` and render “no metric values were recorded” instead of raising.
- **HTML fact grid (low):** every `dt`/`dd` pair is now wrapped in `<div>` inside the existing `.meta` grid so label/value stay paired at three-column responsive widths rather than misaligning.
- **Markdown identifier backtick (low):** evaluation ID heading no longer uses an inline code span; a malformed identifier containing a backtick stays escaped literal text.

**Evidence for Phase 4.41:** 7 `tests/test_reports.py` tests pass (one new audit case added to the 6 prior); 271 Python tests at 85% coverage over 6,896 statements; 62 Vitest tests across 14 files; 3 Playwright flows; all 30 gates reverified; typecheck/build pass. Bundle unchanged at 525.17 kB raw / 158.45 kB zlib-gzip (Vite 158.73), 11 lazy page chunks and 17 JS chunks. Audit found no further defect in report refresh/error state, query invalidation, CLI/API wiring, or normal HTML/Markdown escaping. No new gate: G2 includes report suite, G7 docs. Updated current docs counts, changelog and scorecard.

**Scope:** report export projection/normalization only; report content remains summary-only. No live provider claim.

## Phase 4.42 progress — authenticated synthetic dataset generation API and Datasets UI (2026-12-19)

Added `POST /api/datasets/generate` (authenticated; unavailable before workspace initialization) and a Datasets-page **Generate synthetic dataset** form. The request accepts only `seed` (integer 0–2147483647, default 20260717), `dataset_id` (default synthetic-enterprise), `version` (default 1.0.0 at the API), and boolean `replace` (default false). Unknown fields and wrong/bool types are 400 CONFIG_ERROR before generation; invalid id/version patterns are 400; existing id@version is 409 unless replace=true explicitly; the response is 201 with dataset id, seed, counts (52 documents/27 queries/99 judgments), content SHA-256, replaced flag and synthetic warning. Invalid or uninitialized requests never write.

The Datasets UI form defaults to synthetic-enterprise@1.0.1 and exposes Dataset ID, Dataset version and Generator seed with matching client validation. It has an explicit **Replace existing version** checkbox, locks fields while generating, resets stale success/error feedback on edit, shows API failure feedback, and on success invalidates the datasets query, announces counts/checksum warning and offers **Open generated dataset**. The CLI remains available unchanged. Copy now says custom import via CLI plus synthetic generation below, not “use CLI to generate”.

**Evidence for Phase 4.42:** new API test in `tests/test_api.py` covers 401, unknown/invalid typed fields with no dataset created, deterministic counts, list visibility, 409 conflict, explicit replace with changed content hash and detail seed check. New `src/pages/Datasets.test.tsx` adds 2 UI tests (validation/pending/deferred success/list refresh; conflict → explicit replace retry with replace=true) — UI total 64 tests across 15 files. Python 272 tests, 85% coverage over 6,925 statements; 3 Playwright flows; all 30 gates reverified; typecheck/build pass; entry 525.24 kB raw / 158.47 kB zlib-gzip (Vite 158.76), 11 lazy page chunks/17 JS chunks within G15. No new gate: G2/G4 cover suites. Updated README, feature inventory, architecture/roadmap bundle numbers, changelog and scorecard.

**Scope:** deterministic synthetic data only; explicit warning that it validates machinery, not enterprise performance. No live provider call and no automatic benchmark run. Existing CLI variant remains.

## Phase 4.43 progress — authenticated dataset JSON download in the explorer (2026-12-19)

Added `GET /api/datasets/{dataset_id}/export?version=<version>` as an authenticated canonical JSON attachment endpoint. It loads the exact versioned `DatasetBundle`, serializes `model_dump(mode="json")` with 2-space JSON, sets `Content-Type: application/json; charset=utf-8`, `X-Content-Type-Options: nosniff`, and `Content-Disposition: attachment; filename="<id>-<version>.dataset.json"`; no filter/partial/extra derived fields are added. Missing dataset/version is 404. `format` defaults to json; another format returns 400 `UNSUPPORTED_DATASET_EXPORT_FORMAT` directing callers to the CLI (which retains JSONL/BEIR/CSV/Parquet).

Dataset detail page now has **Download dataset JSON** in the header. It fetches the canonical export through the authenticated client, creates a Blob, uses `<id>-<version>.dataset.json`, revokes the object URL, and shows a pending label `Preparing dataset JSON…`. Fetch failures display `Dataset download failed` with the API error and re-enable the action. The CLI and other formats are unchanged.

**Evidence for Phase 4.43:** new API test covers 401, 200 canonical body exactly equal to the loaded bundle model, counts, content hash, attachment filename/content-type/nosniff, 400 unsupported format, 404 missing version/dataset. New DatasetDetail UI test covers success export call for displayed version, blob creation and safe filename, and rejection → error notice → re-enabled button. Totals: 273 Python tests at 85% coverage over 6,937 statements; 65 Vitest tests across 15 files; 3 Playwright flows; all 30 gates reverified; typecheck/build pass. Entry chunk 525.67 kB raw / 158.54 kB zlib-gzip (Vite reports 158.83 kB), 11 lazy page chunks and 17 JS chunks total, inside G15. No new gate: G2/G4 include suites. Updated README, feature inventory, architecture/roadmap bundle numbers, changelog and scorecard.

**Scope:** canonical JSON attachment only; other export formats remain CLI-only. Export is local, authenticated, read-only and version-specific. No live provider claim.

## Phase 4.44 progress — canonical dataset JSON import API and Datasets upload (2026-12-19)

Added `POST /api/datasets/import` (authenticated, post-initialization) with body `{"dataset": <full DatasetBundle>, "replace": bool (default false)}`. Unknown top-level fields, missing/non-object dataset, wrong replace type → 400 CONFIG_ERROR. `DatasetBundle.model_validate` enforces the versioned contract (`extra=forbid`, required manifest/documents/queries/judgments, field rules); missing/wrong fields → 400 CONFIG_ERROR with a located message. `validate_bundle` then rejects semantic errors (duplicate ids, broken qrels, etc.) → 400 DATASET_INVALID before save. Existing id@version → 409 unless replace=true, which is API-only and explicit; success is 201 with id@version, name, preserved synthetic/provenance flag, counts, recomputed content SHA-256 and replaced flag. Invalid/incomplete/semantically invalid payloads never write.

Datasets page now has **Import dataset JSON** panel: file input accepts .json/application/json, rejects files over the 2 MB API body limit locally, reads with a FileReader helper (avoiding File.text compatibility assumptions), parses JSON, rejects non-object arrays/null and clears error on retry. Pending import disables the file input; API failures display `Dataset import failed`; success displays counts/provenance, invalidates the inventory and offers **Open imported dataset**. Existing id@version conflicts are shown; UI does not offer implicit replace (use CLI or API's explicit replace). Updated empty-state/guidance copy and added README/feature-inventory docs.

**Evidence for Phase 4.44:** new API test in `tests/test_api.py` covers 401, unknown/shape/type errors, missing queries field, semantic duplicate document IDs → DATASET_INVALID with no saved dataset, successful canonical import readback/counts/hash, 409 conflict, explicit replace. Two new Datasets UI tests cover invalid JSON local rejection → valid upload success + list refresh/open button, oversize local block without API call, API validation error feedback. Totals: 274 Python tests at 85% coverage over 6,966 statements; 67 Vitest tests across 15 files; 3 Playwright flows; all 30 gates reverified; typecheck/build pass. Entry chunk 525.74 kB raw / 158.56 kB zlib-gzip (Vite reports 158.85 kB), 11 lazy page chunks and 17 JS chunks total, inside G15. No new gate: G2/G4 include suites. Updated README, feature inventory, architecture/roadmap bundle numbers, changelog and scorecard.

**Scope:** canonical dataset JSON upload only (≤2 MB local API limit); JSONL/BEIR/CSV/Parquet and replace-import stay CLI. No remote upload; data remains local. No live provider claim.

## Phase 4.45 progress — observed call throughput with explicit timing-window semantics (2026-12-19)

Added an observed throughput summary per provider in run detail: `throughput` includes `window_seconds`, `completed_calls_per_second`, `terminal_calls_per_second`, the covered completed/terminal counts and a carried definition. The window is the earliest recorded start to latest recorded finish among completed/failed calls that have both timestamps; it includes this run's concurrency, retries, pause gaps and scheduling overhead and is explicitly **not an intrinsic provider limit**. Missing timestamps or a non-positive window stay None/—, never zero. It is attached in `build_provider_summaries` and compact overview providers also carry it. The helper uses only terminal timestamped items (not pending/cancelled) and is separately unit-tested with crafted timestamps plus real two-provider runs.

RunDashboard Reliability & cost now shows an **Observed call throughput** table: provider, completed count in window, terminal count in window, observed window seconds, completed/s and terminal/s, followed by the timing-window caveat. Markdown and HTML reliability tables also include Observed window / Completed/s / Terminal/s columns and a footnote saying unknown timing remains — and the number is not an intrinsic provider limit. JSON detail contains the structured throughput fields; existing CSV query-level schema is unchanged.

**Evidence for Phase 4.45:** new deterministic unit test in `tests/test_runner.py` verifies 4.0 s window, 1 completed/2 terminal calls, 0.25 completed/s, 0.5 terminal/s, ignored other-provider/missing-timestamp calls and all-None unknowns; existing real two-provider local run asserts 27 covered calls per provider and populated rates; main report test asserts Markdown/HTML columns and caveat; new RunDashboard test clicks Reliability & cost and verifies the table window/rates. Totals: 275 Python tests at 85% coverage over 6,987 statements; 68 Vitest tests across 15 files; 3 Playwright flows; all 30 gates reverified; typecheck/build pass. Bundle remains 525.74 kB raw / 158.56 kB zlib-gzip (Vite 158.85), 11 lazy page chunks and 17 JS chunks total, inside G15. No new gate: G2/G4 include suites. Updated README, feature inventory, changelog and scorecard.

**Scope:** throughput is an observed run-window measurement including this run's concurrency/retry/pause/scheduling effects, not an intrinsic service limit or a cross-run guarantee. CSV stays query-level. No live provider claim.

## Phase 4.46 progress — CLI throughput parity and zero-window safety (2026-12-19)

`runs show` text output now prints the same observed throughput surfaced by dashboard/reports: `completed calls/s`, `terminal calls/s`, the observed window in seconds, covered completed/terminal counts and the caveat that the window includes concurrency, retries, pause gaps and scheduling rather than an intrinsic provider limit. JSON output already carries the structured throughput object; the CLI workflow test now asserts both the JSON counts/rates and text presence/caveat. If timing is absent, a non-positive window or rates are not computed, CLI prints unknown with the specific reason rather than formatting `None` (a zero/secondary rate edge case was guarded).

**Evidence for Phase 4.46:** modified CLI workflow test covers JSON throughput counts/rates and text output (completed calls/s, observed window, caveat). Full suite remains 275 Python tests at 85% coverage over 6,996 statements; 68 Vitest tests across 15 files; 3 Playwright flows; all 30 gates reverified; typecheck/build pass. Bundle remains 525.74 kB raw / 158.56 kB zlib-gzip (Vite 158.85), inside G15. No new gate: G2 covers CLI workflow. Updated feature inventory, changelog and scorecard.

**Scope:** CLI presentation parity only; throughput semantics unchanged (observed run window, not intrinsic limit). No live provider claim.

## Phase 4.47 progress — Overview throughput trend by provider and top-K (2026-12-19)

Completed the throughput surface into workspace trends. `GET /api/overview` `performance_trend` points now include `completed_calls_per_second`, `terminal_calls_per_second` and `window_seconds` from the observed provider window; latest_providers already include the full throughput object. Missing values stay null.

`PerformanceTrendChart` gained optional value formatter/unit/value-description/empty-message/data-caption props with its existing latency defaults preserved. Overview now renders a second **Throughput trend** panel from those fields, using the same per-provider/execution-mode/top-K series separation as the other trends. Its copy states the observed window includes this run's concurrency, retries, pause gaps and scheduling overhead and is neither an intrinsic provider limit nor a like-for-like capacity comparison when concurrency differs. Values are formatted as calls/s; unknown points stay —; the accessible data table mirrors exact values.

**Evidence for Phase 4.47:** extended Overview API test asserts completed/terminal rates and window on trend row plus latest-provider throughput coverage; new chart test verifies custom calls/s formatter, unit/value caveat and absence of the latency label. Totals: 275 Python tests at 85% coverage over 6,996 statements; 69 Vitest tests across 15 files; 3 Playwright flows; all 30 gates reverified; typecheck/build pass. Bundle remains 525.74 kB raw / 158.56 kB zlib-gzip (Vite 158.85), 11 lazy page chunks and 17 JS chunks total, inside G15. No new gate: G2/G4 include suites. Updated README, feature inventory, changelog and scorecard.

**Scope:** trend is an observed run-window measurement; it does not establish intrinsic throughput or cross-run capacity ranking where concurrency differs. No live provider claim.

## Phase 4.48 progress — documentation-accuracy pass for stale limitation claims (2026-12-19)

A documentation consistency review found two stale user-facing claims after earlier deliveries: the scorecard still said browser first-run workspace/dataset setup started in the CLI (contradicting G25 browser onboarding and loaded demo), and README limited judge support to CLI/no UI judge scores (contradicting persisted uncalibrated judge estimates, the consent-gated API and Evaluation Lab creation form from G14/G29/G30). Replaced both with current bounded limitations: dataset interchange in the browser is canonical JSON ≤2 MB, while JSONL/BEIR/CSV/Parquet import/export and explicit import-replace remain CLI; the judge is available via CLI, consent-gated API and UI but remains experimental/uncalibrated and fake-transport tested only. No feature claim was broadened.

**Evidence for Phase 4.48:** `scripts/verify-scorecard.mjs` now fails if the stale onboarding limitation or README “no UI judge scores” wording returns, and requires the current bounded dataset-interchange limitation and accurate uncalibrated-judge statement. Project documentation and scorecard verification pass; 275 Python tests (85% over 6,996 statements), 69 Vitest tests across 15 files, 3 Playwright flows; all 30 gates reverified; typecheck/build pass. Bundle remains 525.74 kB raw / 158.56 kB zlib-gzip, inside G15. No new gate/code surface: documentation accuracy plus verifier guards. Updated changelog.

**Scope:** documentation accuracy only; no runtime behavior changed and no new capability claimed.

## Phase 4.49 progress — methodology scope and uncertainty documentation accuracy (2026-12-19)

The implementation-facing evaluation methodology still opened by saying v0.1 evaluates retrieval “not answer generation” and listed LLM-judge uncertainty as not implemented, despite the delivered experimental deterministic answer evaluation, persisted uncalibrated judge pathway and judge bootstrap intervals. Rewrote the Scope paragraph to describe retrieval and separate experimental answer/judge layers accurately, and replaced the stale uncertainty bullet with the judge-specific bootstrap/repeat-agreement boundary.

Also replaced the old “No throughput/concurrency scaling is claimed” line with the actual observed-throughput definition: per-provider completed and completed-plus-failed calls per second over the earliest recorded start to latest recorded finish among timestamped terminal calls, with null for unknown/non-positive windows and explicit inclusion of concurrency, retries, pause gaps and scheduling. It is not intrinsic provider capacity, an SLA, a concurrency-scaling law or part of rankings/regression gating.

**Evidence for Phase 4.49:** `scripts/verify-project-docs.mjs` now fails if the old no-throughput or judge-uncertainty-not-implemented claims return and requires the observed-throughput definition/window in methodology. Documentation/scorecard verification pass; 275 Python tests at 85% over 6,996 statements, 69 Vitest tests across 15 files, 3 Playwright flows; all 30 gates reverified; typecheck/build unchanged; bundle 525.74 kB raw / 158.56 kB zlib-gzip, inside G15. No code/runtime change. Updated changelog.

**Scope:** methodology accuracy only; no new scoring claims and no live validation.

## Phase 4.50 progress — explicit overall quality-target assessment (2026-12-19)

Added the missing evidence-based assessment against the objective's ≥9.2/10 target. It does not fabricate a decimal or claim target attainment: no independent assessor has applied a validated weighting. The status is **not met / not independently scored**, with a dimension table covering scientific validity, functional correctness, security/privacy, reliability, architecture, test quality, performance, UI/UX, accessibility, maintainability, documentation and platform/release readiness. Each row cites current measurable evidence and the blocking gap; it records that no unresolved critical defect is known in dispositions without claiming proof of absence. Next evidence required: broad consented live validation, pre-registered human calibration/semantic groundedness, signed clean-VM desktop release, off-platform CI evidence and independent security/accessibility review. Scorecard verifier now requires this target assessment. No numeric or feature claim was increased; no code/runtime change. 275 Python tests at 85% over 6,996 statements, 69 Vitest, 3 Playwright flows, 30 gates reverified; bundle unchanged. Updated changelog.

## Phase 4.51 progress — safe failure breakdown in run summaries, dashboard, reports and CLI (2026-12-19)

Run detail provider summaries now carry `failure_breakdown`: `failed_calls` plus categories grouped by `(code, error_class, retryable)` with counts. It includes failed terminal calls only, never error-message text, and sorts deterministically; a failed item lacking an error uses `UNKNOWN_ERROR`/`UnknownError`/non-retryable. The breakdown is carried by compact overview providers; it is a descriptive grouping, not a severity or causal classification.

RunDashboard Reliability & cost now has a **Failure breakdown** table (provider, error code, error class, retryability, failed calls) with an explicit no-failures state and copy that full messages remain in Query explorer and UNKNOWN_ERROR is used for missing error records. Markdown/HTML reports add the same section/table and no-failure sentence. CLI `runs show` prints per-code/class/retryable failure lines or `failures: none recorded`; JSON has the structured breakdown. Raw error messages are not duplicated into new aggregate surfaces.

**Evidence for Phase 4.51:** deterministic Python unit test verifies grouping by code/class/retryable, sorting, UNKNOWN_ERROR fallback, exclusion of completed calls and absence of `message` from categories; the existing mixed-failure real-run test asserts the exact three categories/counts. Reports test asserts no-failure message and rendered categories (AUTH_MISSING × 2, non-retryable). Two new RunDashboard tests cover grouped rows and the no-failure state; CLI workflow asserts `failures: none recorded` plus JSON zero breakdown. Totals: 276 Python tests at 85% coverage over 7,044 statements; 71 Vitest tests across 15 files; 3 Playwright flows; all 30 gates reverified; typecheck/build pass. Bundle remains 525.74 kB raw / 158.56 kB zlib-gzip (Vite 158.85), 11 lazy page chunks and 17 JS chunks total, inside G15. No new gate: G2/G4 cover suites. Updated README, feature inventory, changelog and scorecard.

**Scope:** aggregated failed-call diagnostics only; messages and full context remain in the Query explorer, no new event/schema changes, no severity inference, no live provider claim.

## Phase 4.52 progress — development-only desktop engine/shell launcher (2026-12-19)

Added `scripts/desktop_launcher.py` and five tests as a bounded Phase 5 development tool. It starts the current-environment Python engine (`-u -m copilot_rag_benchmark [-w workspace] serve --no-open`), reads its output through a background drainer, accepts only a `Local URL:` line that parses as http on loopback (127.0.0.1/localhost/::1) without embedded credentials, and never prints the URL/token or forwards engine output. The URL is passed only in the Tauri shell child's environment. It supports `--workspace`, a positive `--timeout` (default 30 s), and optional `--shell-command` argument-remainder (default `cargo run --manifest-path …`). On shell exit, Ctrl+C, startup timeout or spawn failure it terminates the engine and waits/kills after five seconds; error messages contain no URL/token. Tests use fake engine/shell subprocesses for successful env-only handoff and cleanup, invalid URL refusal (shell not started, token not in error), early exit, timeout, and command construction.

**Evidence for Phase 4.52:** 5 new Python tests in `tests/test_desktop_launcher.py` pass; 281 Python tests total, 85% coverage over 7,044 statements (scripts outside coverage), 71 Vitest tests across 15 files, 3 Playwright flows. Documentation/scorecard verification pass; all 30 gates reverified; typecheck/build unchanged; bundle 525.74 kB raw / 158.56 kB zlib-gzip, inside G15. No new gate. Updated desktop README, scripts README, root README limitation, feature/maturity claims, changelog and scorecard.

**Scope:** development convenience only. It still requires the source checkout, Python environment, Cargo and built UI, binds no packaged runtime, and is not a signed installer or clean-VM distribution. The Tauri shell still bundles no Python. No Rust changes, no runtime packaging claim.

## Phase 4.53 progress — desktop launcher failure-path hardening (2026-12-19)

The development launcher now rejects empty engine/shell command sequences before spawning anything, prints non-sensitive progress messages (engine start, engine ready, shell started) so a slow Tauri/Cargo build is observable without revealing the URL/token, and guarantees engine cleanup if shell creation is interrupted (KeyboardInterrupt as well as spawn OSError). Existing subprocess tests remain green and the command-construction test now asserts the empty-command refusal. Architecture/development docs link the launcher and distinguish it from packaged distribution.

**Evidence for Phase 4.53:** `tests/test_desktop_launcher.py` 5 tests pass (env-only handoff/cleanup, validation, early exit, timeout, empty-command guard); full suite remains 281 Python tests at 85% over 7,044 statements, 71 Vitest across 15 files, 3 Playwright flows. Docs/scorecard verification pass; all 30 gates reverified; bundle unchanged 525.74 kB raw / 158.56 kB zlib-gzip. No new gate; updated changelog.

**Scope:** launcher hardening and documentation only; still a source-checkout developer tool, not a bundled/signed desktop distribution.

## Phase 4.54 progress — gate G31 for the desktop scaffold and launcher (2026-12-19)

The Tauri scaffold compile, Rust URL-validation unit test and new development launcher tests were previously only recorded in the scorecard; no gate prevented regressions. Added `scripts/verify-desktop.mjs` (runs `cargo check --manifest-path apps/desktop/src-tauri/Cargo.toml`, `cargo test --manifest-path … --lib`, and `uv run pytest -q tests/test_desktop_launcher.py`) and approved ledger gate G31. The gate passes locally: Tauri build check succeeds, one Rust test passes, and five launcher tests pass. This is a compile/unit/process-safety gate, not GUI launch, installer, signing or packaging evidence.

**Evidence for Phase 4.54:** G31 passed and ledger reports 31 gates all met; gate script prints `desktop scaffold and launcher verification passed`. Current counts remain 281 Python tests at 85% over 7,044 statements, 71 Vitest tests across 15 files, 3 Playwright flows; bundle unchanged 525.74 kB raw / 158.56 kB zlib-gzip. Updated scorecard gate count (31), definition-of-done G31, scripts README and feature Tauri row; changelog updated.

**Scope:** new desktop scaffold/launcher gate only; historical phase counts are unchanged and no desktop packaging claim is added.

## Phase 4.55 progress — three-OS CI definition for G31 desktop scaffold/launcher checks (2026-12-19)

Added a `desktop` CI job in `.github/workflows/ci.yml`, matrixed over ubuntu-latest/windows-latest/macos-latest. It uses uv Python 3.11 for the launcher tests, installs Linux Tauri/WebKit build prerequisites (libwebkit2gtk-4.1-dev and the Tauri v2 apt list), then runs `node scripts/verify-desktop.mjs`: Tauri cargo check, Rust loopback URL unit test, and all five launcher tests. The docs verifier now requires the job name, script step and Linux dependency line. The workflow remains **unobserved** (no GitHub-hosted run linked), so this is an added CI definition, not cross-platform execution evidence.

**Evidence for Phase 4.55:** `.github/workflows/ci.yml` has the desktop matrix and `verify-project-docs.mjs` guards it; all 31 local gates pass, 281 Python tests at 85% over 7,044 statements, 71 Vitest across 15 files and 3 Playwright flows unchanged; bundle 525.74 kB raw / 158.56 kB zlib-gzip. Updated development/CI docs, changelog and scorecard. No new gate/local count change.

**Scope:** CI workflow definition and guard only; no claim that Windows/Linux ubuntu runner jobs actually passed. No runtime behavior changed.

## Phase 4.56 progress — contextual remediation guidance for provider errors (2026-12-19)

Added a shared UI `errorRemediation(code)` map for actual provider failure vocabulary (auth, throttling, transient 5xx, request rejection, network, fixture missing/invalid, malformed response, MCP/embedding dependency, unsupported filters/limits/capability, unsafe Graph filter, interrupted and unexpected). It offers concrete next steps while unknown/custom plugin codes get an honest "review the full message and error class; no automatic remedy" fallback. The code does not pretend to diagnose unknown causes.

QueryInspector now shows a **Next step** paragraph under both Evidence and Trace error notices. RunDashboard failure breakdown rows show the same guidance below the error code in their existing table. Error messages remain the trusted full message; guidance is generic by code and never invents provider state.

**Evidence for Phase 4.56:** `format.test.ts` gains a known-code/fallback-unit test (UI total 72); the existing QueryInspector auth error test checks the Next step and delegated-permission/consent wording; the Failure breakdown row test checks the same auth guidance. Full UI suite 15 files / 72 tests; Python remains 281 at 85% over 7,044 statements; 3 Playwright flows; typecheck/build pass. Entry changes to 528.55 kB raw / 159.75 kB zlib-gzip (Vite 160.04), 11 lazy page chunks and 17 JS chunks, still inside G15. All 31 gates reverified; no new gate. Updated feature inventory, changelog and scorecard.

**Scope:** UI guidance presentation only, keyed by known error code; no new telemetry, no inference about provider state beyond the error, no automatic retry action.

## Phase 4.57 progress — real-API Playwright coverage for the Datasets generator/import/export flow (2026-12-19)

The Datasets page was absent from the browser suite despite component tests. Added a fourth Playwright flow in `apps/app/e2e/app.spec.ts`: navigate from Overview to Datasets, fill the generator id/version/seed, generate a new 52-document/27-query/99-judgment dataset, assert the success/row, run axe smoke on the controls, open detail, download the real canonical JSON (check filename and counts/id/version/synthetic), mutate only id/version, import it through the actual file input, assert success, open the imported detail and run axe smoke again. The flow uses the authenticated live loopback API and built UI, not network mocks. Its first-run selectors needed Fluent ARIA roles (textbox/spinbutton) and exact row/import-version text; all four flows now pass together in 10.4 s.

**Evidence for Phase 4.57:** Playwright 4 passed (10.4 s); UI unit/component 72 across 15 files; Python 281 at 85% over 7,044 statements; all 31 gates reverified. Bundle unchanged 528.55 kB raw / 159.75 kB zlib-gzip (Vite 160.04), inside G15. Updated README/scorecard/development/feature docs and changelog. No new gate: G5 already runs the full Playwright suite.

**Scope:** real local-API browser coverage of dataset generation/download/import only; still no live Microsoft tenant, no signed desktop packaging and no WCAG cross-browser conformance claim.

## Phase 4.58 progress — Rust formatting and clippy added to gate G31 and the three-OS desktop CI job (2026-12-19)

Extended `scripts/verify-desktop.mjs` (G31, also called by the desktop CI matrix) to run `cargo fmt --manifest-path apps/desktop/src-tauri/Cargo.toml --all -- --check` and `cargo clippy --manifest-path apps/desktop/src-tauri/Cargo.toml --all-targets -- -D warnings` before the existing cargo check, Rust URL-validation unit test and five desktop launcher tests. Both pass locally on macOS arm64. This strengthens the Tauri scaffold from compile-only to format/lint/compile/unit coverage; it remains a scaffold/development-launcher gate, not packaging evidence.

**Evidence for Phase 4.58:** `node scripts/verify-desktop.mjs` passes with rustfmt and clippy; all 31 gates reverified. Counts unchanged: 281 Python at 85% over 7,044 statements, 72 Vitest across 15 files, 4 Playwright flows, bundle 528.55 kB raw / 159.75 kB zlib-gzip (Vite 160.04). Updated G31 wording, scorecard gate definition, scripts index, desktop CI uses updated script, changelog. No new gate.

**Scope:** Rust format/lint gate improvement only; CI remains unobserved and no packaged desktop claim added.

## Phase 4.59 progress — automatic regression baselines must match the frozen dataset snapshot (2026-12-19)

Fixed a regression-detection bug in overview alerts. Baseline candidate selection checked dataset id/version and K but not the dataset content digest, which `compare_runs` separately requires. If a version had been explicitly replaced, the newest earlier candidate was rejected by compare; the exception handler skipped the provider without trying older snapshot-matched runs, silently suppressing a valid regression alert. `RunStore.list_runs` now includes the already-parsed `dataset_sha256` (also added to the frontend RunListItem type and fixture), and automatic baseline selection requires candidate hash == latest run config hash before comparing. An older run from the same frozen snapshot can now be found past a replaced-version candidate. Other comparability checks remain in compare_runs; no threshold or statistical method changed.

**Evidence for Phase 4.59:** new API test in `tests/test_api.py` makes three real local runs: an older original-snapshot run, a newer run while the same dataset id/version holds different content, then restores the original snapshot and runs the latest run. A spy over real `compare_runs` asserts the only candidate compared is the older matching snapshot; it would instead receive the replaced snapshot and fail before this fix. Full suite 282 passed, 85% combined coverage over 7,044 statements, 72 Vitest across 15 files, 4 Playwright flows, all 31 gates reverified; typecheck passes. Bundle unchanged 528.55 kB raw / 159.75 kB zlib-gzip. Updated README, scorecard counts, type fixture, changelog. No new gate.

**Scope:** regression-baseline candidate correctness fix only; no fabricated live regression evidence, threshold change or new provider metric.

## Phase 4.60 progress — retry failed queries as a new immutable run across API, CLI and dashboard (2026-12-19)

Added an immutable retry workflow for terminal runs with failed provider calls. `create_retry_failed_run` validates terminal status and a still-matching dataset snapshot, selects the sorted query ids with at least one failed call, copies the source config unchanged except name/query_ids/notes, appends `Retry failed queries from run <id>.` lineage, creates a new run and returns the ids. All providers are rerun for each selected query, including previously successful calls on those queries; the source evidence is never modified. The authenticated `POST /api/runs/{run_id}/retry-failed` route accepts only optional string `name`, rejects unknown fields/name types, requires a terminal run with failures, returns 202 with source/new ids, query ids/count/provider-calls count then submits a job. `runs retry-failed <run-id> [--name] [--allow-partial] [--json]` runs the new subset and reports its outcomes. RunDashboard shows a warning explaining repeated calls and a "Retry failed queries" button only for terminal runs with failed calls; success invalidates queries and navigates to the new run, while failure leaves a visible error.

**Evidence for Phase 4.60:** one API test creates a real partial-failure run, validates 401/unknown-field/non-string-name errors, posts retry, waits for its job, verifies new subset query_id, counts, name, notes and that source status/config/failure counts remain unchanged; no-failure retry returns 409. One CLI test runs the command, verifies new run subset/completion and unchanged source; two RunDashboard tests cover warning/button/navigation and absence for a no-failure run. Python 284 passed at 85% over 7,094 statements; Vitest 74 across 15 files; 4 Playwright flows; all 31 gates reverified. Entry 528.62 kB raw / 159.76 kB zlib-gzip (Vite 160.04), inside G15. No new gate; updated README, feature inventory, scorecard and changelog.

**Scope:** new-run retry only; original runs stay immutable and no automatic retry happens. It is query-level, so providers that previously succeeded on a failed query are repeated; the warning states this. No live provider evidence claim.

## Phase 4.61 progress — explicit query-subset disclosure on retried runs (2026-12-19)

The new retry-failed workflow creates runs whose config restricts `query_ids` to queries with failures. The dashboard now reads the additive optional `query_ids` field from `RunDetail.config` and shows an info notice for subset runs: how many dataset queries are selected, that all providers ran only on that subset, that it is not a full-dataset benchmark, and that comparisons include only completed queries shared by both sides. This makes the new subset workflow honest at the point of interpretation, not just in API fields.

**Evidence for Phase 4.61:** added one RunDashboard test for a `query_ids=["q1"]` run with dataset queries=27; asserts title, 1 of 27, not-full-dataset and shared-comparison copy. UI tests 75 across 15 files; Python 284 at 85% over 7,094 statements; 4 Playwright flows; all 31 gates reverified; typecheck/build pass. Bundle dimensions unchanged (528.62 kB raw / 159.76 kB zlib-gzip; Vite 160.04), new emitted filename recorded by build. Updated frontend type, retry feature row, changelog and scorecard; no new gate.

**Scope:** UI disclosure and type field only; the retry API/CLI/server semantics are unchanged.

## Phase 4.62 progress — retry-failed guard and browser-error test hardening (2026-12-19)

Added coverage for retry-failed edge behavior without changing production semantics. The runner test creates a pending run then proves create_retry_failed_run refuses it as nonterminal; separately it creates a real failed source run, replaces the dataset snapshot, and proves the helper refuses with ConfigError rather than reasoning about changed evidence. The RunDashboard suite now rejects the retry request once and verifies the original failed run remains displayed, the "Retry run was not created" error shows the API message, and no navigation to a new run occurs. This complements the API tests for no-failure and immutable-source behavior.

**Evidence for Phase 4.62:** Python 285 passed, ruff clean, 85% combined coverage over 7,094 statements; Vitest 76 across 15 files; 4 Playwright flows; all 31 gates reverified. Bundle unchanged 528.62 kB raw / 159.76 kB zlib-gzip (Vite 160.04), inside G15. Updated current counts, changelog and scorecard; no new gate.

**Scope:** test hardening and docs only; no runtime behavior change.

## Phase 4.63 progress — searchable relevance coverage and missing-positive isolation (2026-12-19)

The ground-truth relevance tab previously showed every query in one unfilterable table. Added a search field (query id/text/category and all judged document ids, including grade-0 distractors) plus a "Missing positive judgment only" checkbox. The tab now reports Showing X of Y queries, shows an empty state with recovery guidance, and preserves all existing grade, per-query judgment, and unjudged semantics. This makes ground-truth coverage gaps directly inspectable without altering the dataset.

**Evidence for Phase 4.63:** new Datasets detail test renders three queries/four judgments, confirms 3 of 3 initially, searches a grade-0 document id to isolate one row, clears search and enables missing-positive to isolate the query with zero positive judgments, then asserts no-match empty state/0 of 3. UI suite 77 across 15 files; Python 285 at 85% over 7,094 statements; 4 Playwright flows; all 31 gates reverified. Entry dimensions unchanged 528.62 kB raw / 159.76 kB zlib-gzip, Vite reports 160.05 (new hash). Updated feature inventory, changelog and scorecard; no new gate.

**Scope:** read-only UI filtering for relevance coverage; no ground-truth mutation or new metric semantics.

## Phase 4.64 progress — real-browser coverage of relevance coverage filtering (2026-12-19)

Extended the Datasets Playwright flow after import: it edits the imported bundle (not the downloaded canonical snapshot) so one query has only grade-0 judgments while keeping 99 total grades, then opens Relevance coverage, sees Showing 27 of 27, enables Missing positive judgment only and sees Showing 1 of 27 plus that query’s text, searches a no-match string and sees Showing 0 of 27 with the empty-state guidance, then runs axe smoke on the filtered state. This puts the new relevance filter through the real UI and authenticated API, not only component mocks.

**Evidence for Phase 4.64:** Playwright 4 passed (10.4 s); the Datasets flow still passes standalone and with the other flows. UI unit 77 across 15 files; Python 285 at 85% over 7,094 statements; all 31 gates reverified. Bundle unchanged 528.62 kB raw / 159.76 kB zlib-gzip, Vite 160.05. Updated development/feature docs and changelog; no new gate and no count change.

**Scope:** browser E2E coverage and docs only; production behavior unchanged from Phase 4.63.

## Phase 4.65 progress — every judgment, including explicit grade-0 non-relevance, is visible in coverage rows (2026-12-19)

The relevance table previously showed only positive judgments even though Phase 4.63 made grade-0 document ids searchable and the missing-positive filter reasons about them. This made a matched negative judgment invisible. Rows now show all judgments sorted by grade then document id: grades ≥2 success, grade 1 brand, and grade 0 a neutral badge explicitly labeled `non-relevant`; zero-judgment queries say "No judgments recorded". The header is now "Judged documents (grade)". Positive count/coverage warning semantics are unchanged.

**Evidence for Phase 4.65:** Datasets detail search test now searches grade-0 document-2 and asserts its visible "document-2 · g0 · non-relevant" badge; existing 77 UI tests, 285 Python tests at 85% over 7,094 statements, 4 Playwright flows and all 31 gates reverified. Bundle dimensions unchanged 528.62 kB raw / 159.76 kB zlib-gzip; Vite reports 160.04 with the new hash. Updated feature inventory, changelog and scorecard.

**Scope:** UI disclosure of existing judgments only; no judgment mutation, new metric or threshold.

## Phase 4.66 progress — independent review fixes: launcher validation, retry queue cleanup and baseline comparability (2026-12-19)

An independent reviewer audited the launcher, retry flow, automatic baselines and relevance filters. Fixed the actionable findings: (a) desktop launcher now rejects non-finite timeout values and Local URLs containing backslashes/control characters (urllib vs WHATWG parser differential), and wraps shell startup/print interruption cleanup so Ctrl+C cannot leave the shell alive; (b) retry-failed default naming now uses source.config.name (previously an untested AttributeError), and if job submission is rejected (queue full) the just-created pending retry run is cancelled/deleted rather than left as an orphan duplicate; (c) automatic regression baseline search now continues past candidates whose comparison is unusable (rankings_allowed false/error) to an older compatible run; (d) compare_runs adds a `same_relevance_threshold` check: differing relevance thresholds now block rankings (status limited) so a threshold change cannot masquerade as a regression; (e) run summaries include query_ids and overview includes dataset_query_count, UI indicators use unique selected counts and only call it a subset when unique selected < dataset query count (Runs uses neutral “Query selection · N queries”); all-query/duplicate query_ids no longer produce false “not full dataset” warnings. A new SubsetIndicators test file covers Overview/Runs visibility.

**Evidence for Phase 4.66:** Python 287 passed, ruff clean, 85% combined coverage over 7,110 statements; UI 80 across 16 files; 4 Playwright flows; all 31 gates reverified. Added threshold-mismatch comparison test, overview fallback-past-unusable-baseline test, default-name/queue-rejection assertions in the retry API test, launcher adversarial timeout/URL tests, and subset unique/all-query tests. Bundle 528.62 kB raw / 159.76 kB zlib-gzip, Vite reports 160.05 with new hash, inside G15. Updated docs/counts, feature inventory, changelog and scorecard. No new gate.

**Scope:** review fixes; no live-provider evidence, no packaging claim, no statistical threshold changes beyond blocking incomparable rankings. Reviewer also noted residual test gaps (descendant-process cleanup, some relevance filter combinations) not claimed covered.

## Phase 4.67 progress — methodology documentation for threshold/fallback fairness and relevance filter conjunction tests (2026-12-19)

Documented that `same_relevance_threshold` blocks rankings when the relevance threshold differs, and that automatic Overview regression alerts use the newest older run that actually permits a paired ranking after snapshot/digest metadata filters, skipping unusable candidates rather than silently losing alerts. Extended the relevance coverage test to cover clearing the missing-positive filter, query id search, text/category search, and the conjunction of search + missing-positive (a security match with positive judgments becomes zero/empty).

**Evidence for Phase 4.67:** EVALUATION_METHODOLOGY.md includes both fairness rules; docs verification guard asserts the text. Expanded Datasets test passes within full UI suite 80 across 16 files; Python remains 287 at 85% over 7,110 statements; 4 Playwright; all 31 gates reverified. Bundle unchanged 528.62 kB raw / 159.76 kB zlib-gzip (Vite 160.05). No test count or gate change.

**Scope:** documentation and test assertions only; production behavior unchanged from Phase 4.66.

## Phase 4.68 progress — POSIX process-group cleanup covers shell descendants (2026-12-19)

Following the reviewer’s residual gap, the development launcher now spawns engine and shell in separate POSIX sessions (`start_new_session=True`). Its stop helper TERM→KILL follows the entire process group, not just the direct child, and is also invoked after normal shell exit; on macOS/Linux this stops the cargo-run desktop binary or other descendants left behind. Windows keeps the previous terminate/kill path for the direct process (no verified descendant-group claim). `launch_desktop` itself now also rejects non-finite startup_timeout (not just CLI parsing). Added a POSIX-only test where a shell spawns a sleeping descendant and exits; launch cleanup terminates that descendant and returns engine_stopped true. Adversarial launcher test count is now six.

**Evidence for Phase 4.68:** Python 288 passed, ruff clean, 85% combined coverage over 7,110 statements (launcher script outside coverage), UI 80 across 16 files, 4 Playwright flows; all 31 gates reverified. Bundle unchanged 528.62 kB raw / 159.76 kB zlib-gzip (Vite 160.05). Updated desktop README, changelog and scorecard; no new gate.

**Scope:** POSIX process-tree cleanup and direct timeout finiteness guard; Windows direct-process cleanup remains the unverified prior path.

## Phase 4.69 progress — benchmark creation rolls back its pending run when job submission is rejected (2026-12-19)

The retry endpoint’s queue-full cleanup exposed the same orphan risk in the core `POST /api/benchmarks` path: it created a pending run before `jobs.submit`, so a full local queue returned 409 after leaving an unscheduled duplicate. Added symmetric handling: on `ConflictError` from submission, cancel and delete the just-created pending run before re-raising. A new API regression monkeypatches submission to reject, posts a normal benchmark, asserts 409, and verifies the run list is unchanged.

**Evidence for Phase 4.69:** new API test passes; Python 289 passed, ruff clean, 85% combined coverage over 7,115 statements; UI remains 80 across 16 files; 4 Playwright flows; all 31 gates reverified. Bundle unchanged 528.62 kB raw / 159.76 kB zlib-gzip (Vite 160.05). Updated current counts, changelog and scorecard. No new gate.

**Scope:** core benchmark creation queue-rejection cleanup; normal queued execution and API success shape unchanged.

## Phase 4.70 progress — run-list summaries expose deduplicated selected_query_count, not full query_ids arrays (2026-12-19)

The query-subset indicators initially required `RunStore.list_runs` to include the entire `config.query_ids` array. That is unnecessary payload for large datasets. Replaced it with `selected_query_count` computed from the unique selected IDs (0 when unrestricted). The frontend RunListItem type and Overview/Runs subset indicators now read this scalar; run detail config still retains query_ids for the dashboard’s subset notice. The retry API test now verifies the run-list summary reports count 1 for the retried subset, count 2 for the source subset, and that the summary object does not contain query_ids.

**Evidence for Phase 4.70:** Python 289 passed at 85% over 7,115 statements; UI 80 across 16 files; 4 Playwright flows; all 31 gates reverified. Bundle dimensions unchanged 528.62 kB raw / 159.76 kB zlib-gzip (Vite 160.05; hash changed). Updated feature inventory, verifier phase assertion, changelog and scorecard. No count or gate change.

**Scope:** run-list response payload reduction and indicator field update; run detail/config contract unchanged.

## Phase 4.71 progress — zero-judgment relevance coverage test (2026-12-19)

Closed the remaining relevance-filter test gap: a query with no judgments shows "No judgments recorded" and the zero-positive warning, remains in Showing 1 of 1 queries when Missing positive judgment only is enabled, and the count still reports 1 of 1. This covers the zero-judgment branch that was not exercised by the grade-0 missing-positive fixture.

**Evidence for Phase 4.71:** Datasets test suite now 7 tests; UI total 81 across 16 files; Python 289 at 85% over 7,115 statements; 4 Playwright; all 31 gates reverified. Bundle unchanged 528.62 kB raw / 159.76 kB zlib-gzip (Vite 160.05). Updated current counts, changelog and scorecard. No count of gates or source changes.

**Scope:** component test and documentation only; production behavior unchanged from Phase 4.70.

## Phase 4.72 progress — real-browser theme-switch and persistence axe coverage (2026-12-19)

The first Playwright flow now visits Settings, selects Dark, asserts the `html[data-theme=dark]` state and axe smoke, reloads to verify browser-profile persistence, selects High contrast (asserts data-theme and axe smoke), then returns to Light. This adds actual browser coverage for the theme requirement beyond unit/theme definitions; each test context remains isolated. No source behavior changed.

**Evidence for Phase 4.72:** all 4 Playwright flows pass (10.3 s); UI 81 across 16 files; Python 289 at 85% over 7,115 statements; all 31 gates reverified. Bundle unchanged 528.62 kB raw / 159.76 kB zlib-gzip (Vite 160.05). Updated development feature docs, changelog and scorecard; no gate/count change.

**Scope:** browser E2E coverage and docs only; not a full WCAG or cross-browser audit.

## Phase 4.73 progress — Overview summary contract assertions for selected_query_count and dataset_query_count (2026-12-19)

Strengthened the existing overview API route test to pin the payload contract added by the subset work: the latest normal completed run reports selected_query_count=0 (unrestricted), dataset_query_count=27 from the run's dataset summary, and no full query_ids array in the latest_run summary. Combined with the retry test's counts of 1 and 2, both restricted and unrestricted summary cases are covered.

**Evidence for Phase 4.73:** focused API test passes; full counts unchanged (289 Python at 85% over 7,115 statements, UI 81 across 16 files, 4 Playwright flows); all 31 gates reverified. Bundle unchanged 528.62 kB raw / 159.76 kB zlib-gzip (Vite 160.05). Changelog and scorecard updated; no production code or gate change.

**Scope:** contract assertion and documentation only.

## Phase 4.74 progress — relevance-threshold prefilter avoids unusable automatic baseline comparisons (2026-12-19)

Added `relevance_threshold` to run-list summaries and the RunListItem type. Automatic Overview regression baseline selection now requires candidate relevance_threshold to equal the latest run before calling compare_runs, so a changed qrel threshold is skipped cheaply rather than consuming a comparison. The compare_runs same_relevance_threshold check remains as defense in depth for direct comparisons. Extended the overview fallback test to insert a newer threshold-2 candidate between the older usable baseline and the newer unusable candidate; it asserts the fake compare receives only [unusable, older], never the threshold candidate. Added latest_run relevance_threshold=1 assertion to the overview contract test. Full coverage rose to 86% over 7,115 statements (same 289 tests; extra branches now covered); UI remains 81 across 16 files, 4 Playwright flows. All 31 gates reverified; bundle unchanged 528.62 kB raw / 159.76 kB zlib-gzip (Vite 160.05). Updated README/scorecard current coverage, verifier expectation, changelog. No new gate.

**Scope:** baseline candidate prefilter and summary field; no change to metric definitions or threshold rules.

## Phase 4.75 progress — over-budget Retry-After is refused instead of retried early (2026-12-19)

The runner previously treated a server-requested Retry-After above 300 s as permission to wait 300 s and retry—technically violating the server's request. Added the shared `MAX_RETRY_AFTER_SECONDS = 300.0` constant and a budget check: when a retryable throttle asks for a longer wait and retries remain, the item fails with PROVIDER_RATE_LIMITED and a message stating that the requested wait exceeds the retry budget and no retry was attempted. No extra provider call occurs; retry_count and throttled_count remain 0. A new end-to-end runner test raises a 1000.0-second Retry-After and asserts one call, completed_with_errors, cost/evaluation counts 0, and the explanatory message; the unit boundary test still accepts exactly 300.0. Audit generator counts/narrative were updated and regenerated.

**Evidence for Phase 4.75:** Python 589 passed, ruff clean, 86% combined coverage over 7,683 statements; UI 83 across 16 files; 4 Playwright flows; all 31 gates reverified. Bundle unchanged 529.14 kB raw / 159.92 kB zlib-gzip (Vite 160.22). Updated root docs, generator, audit registry/planning docs and changelog. No new gate.

**Scope:** Retry-After over-budget refusal; total connect/header deadline and cooperative in-flight HTTP cancellation remain open.

## Phase 4.76 progress — reference token F1 naming no longer claims SQuAD-style normalization (2026-12-19)

The evaluator metadata and methodology called the deterministic multiset token F1 "SQuAD-style" although normalization is NFKC + case-fold + alphanumeric token runs (no SQuAD article/punctuation rules). Removed that claim from the metric definition and EVALUATION_METHODOLOGY; no numeric behavior changed. Updated the registry quick-win entry RAG-EVAL-003 to Verified with the actual normalization description (verified 77, needs 19; weighted score remains 7.87) and regenerated the audit docs. No test count/statement count change.

**Evidence for Phase 4.76:** docs verifiers pass; full Python 589 at 86% over 7,683 statements; UI 83 across 16 files; 4 Playwright; all 31 gates reverified. Bundle unchanged 529.14 kB raw / 159.92 kB zlib-gzip (Vite 160.22). Changelog completes the record.

**Scope:** metric naming/documentation correction only; multiset token F1 and normalized exact-match definitions are unchanged.

## Phase 4.77 progress — Work IQ live retrieve schema drift validation and digest (2026-12-19)

The live Work IQ adapter now calls `validate_workiq_retrieve_schema` before `call_tool`. It fail-closes on malformed/missing properties, declared but unsupported JSON types, configured unknown arguments, newly-required arguments this adapter cannot supply, and configured-value/declared-type mismatches. It computes a canonical schema SHA-256 (sort_keys + compact JSON) and `_call_live` returns it alongside the payload; live response diagnostics expose `live_schema_sha256` without altering raw_response. Fixture mode/simple monkeypatched dict still work. New tests cover valid digest canonicalization, malformed required/properties/type cases, unsupported configured argument, missing required, type mismatch, and live diagnostic propagation.

**Evidence for Phase 4.77:** Python 591 passed, ruff clean, 86% combined coverage over 7,736 statements; UI 83 across 16 files; 4 Playwright flows; all 31 gates reverified. Bundle unchanged 529.14 kB raw / 159.92 kB zlib-gzip (Vite 160.22). Registry RAG-PROVIDER-015 now Verified; audit docs regenerated; changelog updated. No new gate.

**Scope:** live preview tools/list schema guard and digest; live tenant validity remains unverified.

## Phase 4.78 progress — active-run reports clearly labelled interim (2026-12-19)

Reports now derive an interim state from the shared isTerminalStatus helper. Nonterminal runs with completed calls show an "Interim progress snapshot" badge and warning notice (completed/failed count, can change while run continues, not final evidence, filename includes interim), label the preview subtitle interim, and download `<run-id>-interim-report.<ext>`; terminal runs keep `<run-id>-report.<ext>` and no interim copy. The existing active→completed Reports test now covers label presence/removal and filename helper outputs. No new test count.

**Evidence for Phase 4.78:** Reports tests and typecheck pass; full counts unchanged (591 Python at 86% over 7,736 statements; UI 83 across 16 files; 4 Playwright flows); all 31 gates reverified. Bundle rechecked after rebuild: 529.60 kB raw / 160.18 kB zlib-gzip (Vite reports 160.47 kB); regenerated audit registry marks RAG-UX-015 Verified. Changelog updated. No new gate.

**Scope:** interim labeling and filename; snapshot identity beyond "interim" remains open.

## Phase 4.79 progress — Provider Manager and Builder readiness badges use actual readiness fields (2026-12-19)

Provider Manager no longer derives readiness from family alone. Cards now show "Runnable now"/"Setup required" from runnable_now, show "Live tenant unverified" only when live_verified is false, show "Fixture mode available" based on execution_modes, and show the credential fact only when credential_env exists. Benchmark Builder uses the same data-driven runnable/live badges. The summary counts providers runnable_now. Added a Provider Manager test with a runnable Microsoft-family fixture and a setup-required custom-rag fixture to prove family alone no longer decides the badges; updatedE2E badge text. UI now 84 tests across 17 files; Python unchanged591 at86% over7,736 statements; 4 Playwright; all31 gates reverified (after full verification). Bundle rechecked. Registry RAG-UX-017 Verified and docs regenerated.

**Evidence for Phase 4.79:** Provider Manager test passes; full UI suite passes; typecheck/build pass; docs verifiers pass; full Python counts unchanged. Bundle rechecked after rebuild at 529.60 kB raw / 160.18 kB zlib-gzip (Vite reports 160.47 kB).

**Scope:** readiness badges and credential display source fields; provider family remains the filter/group category.

## Phase 4.80 progress — CLI config files fail with structured validation errors (2026-12-19)

`_run_config_from_file` now rejects unknown top-level config keys explicitly ("Unknown top-level config key(s): …") and wraps ProviderConfig/RunConfig ValidationError as ConfigError including the first field location and safe message. Invalid execution_mode, provider unknown field, invalid k type, and unknown top-level key now reach the existing CONFIG_ERROR JSON envelope with exit 2 instead of leaking a Pydantic traceback; valid example config keys are unchanged. Added focused tests through the direct builder and an end-to-end CLI JSON run (no "Traceback" in stdout/stderr). Registry RAG-CLI-003 Verified; docs regenerated.

**Evidence for Phase 4.80:** Python 592 passed, 86% combined coverage over 7,750 statements (miss927, branch2732, partial404); UI84 across17 files; 4 Playwright; all31 gates reverified. Bundle unchanged 529.14 raw /159.92 zlib-gzip (Vite reports160.2 kB). Changelog complete. No new gate.

**Scope:** CLI TOML config-file shape validation only; API config payload paths unchanged.

## Phase 4.81 progress — v2.0 zero-gain duplicate-slot methodology wording corrected across reports and docs (2026-12-19)

The post-remediation metric engine uses slot-preserving duplicates, but the user-visible Markdown and HTML report methodology, README, EVALUATION_METHODOLOGY nDCG paragraph, architecture, FEATURES row and ADR-0002 still said mapped duplicates are removed after first occurrence. Corrected all to the v2.0 rule: the first occurrence keeps its slot and gain, duplicate hits keep their own slots with zero gain and never promote later hits, and duplicate rate still counts repeats. Clarified that the separately stored retrieved_ids diagnostic list is deduplicated while ranking uses ranking_slots. Added report assertions for "zero gain" / "later hits are not promoted" and a docs-verifier guard against the old phrase. No numeric implementation changed.

**Evidence for Phase 4.81:** report regression and docs verifiers pass; full counts unchanged (592 Python at 86% over 7,750 statements, UI84 across17 files, 4 Playwright); all31 gates reverified. Bundle unchanged 529.14 kB raw /159.92 zlib-gzip (Vite reports160.2 kB). Changelog updated. No new gate.

**Scope:** methodology/report wording correction only; metric computation remains metric v2.0.

## Phase 4.82 progress — API benchmark payload rejects unknown top-level fields (2026-12-19)

The shared build_config_from_payload path behind POST /api/benchmarks and /api/benchmarks/preflight previously copied recognized fields and silently ignored unknown top-level keys (typos could create a run with defaults). Added an explicit allowlist from the documented BenchmarkPayload/backend fields; unknown keys now return ConfigError/HTTP400 with "Unknown benchmark payload field(s): …". Added a preflight regression; all documented fields remain accepted. This complements Phase 4.80 CLI config strictness.

**Evidence for Phase 4.82:** full Python 592 passed, 86% over 7,754 statements (miss927, branch2734, partial404); UI84 across17 files; 4 Playwright; all31 gates reverified. Bundle unchanged 529.14 kB raw /159.92 zlib-gzip (Vite reports160.2 kB). Docs/changelog updated. No new gate.

**Scope:** top-level API benchmark payload validation only; nested provider selection field validation retains its existing behavior.

## Phase 4.83 progress — HTTP error-response body reset preserves HTTP status (2026-12-19)

While re-running coverage after API provider-selection validation, the real-local-server 302 test intermittently hit ConnectionResetError while reading the redirect error body. The HTTPError branch called _read_bounded_response inside its own handler, so an OSError/TimeoutError escaped the sibling network-error wrapper as a raw socket exception. Now those two body-read transport errors are caught in the HTTPError branch and the returned HttpResponse keeps the actual status/headers with an empty body; genuine ProviderError cases (e.g. declared response too large) still propagate. Added a deterministic fake-opener regression that raises ConnectionResetError from the 302 body read and asserts status 302 with empty body. Also added nested provider-selection unknown-field rejection (e.g. a misspelled execution_mod returns ConfigError; unknown top-level payload fields were handled in Phase 4.82).

**Evidence for Phase 4.83:** full Python 593 passed, 86% over 7,761 statements (miss927, branch2736, partial404); UI84 across17 files; 4 Playwright; all31 gates reverified. Bundle unchanged 529.14 kB raw /159.92 zlib-gzip (Vite reports160.2 kB). Updated current counts/changelog/verifier guard. No new gate.

**Scope:** HTTPError body-read reset handling and nested provider selection unknown fields; normal successful response/read semantics unchanged.

## Phase 4.84 progress — Work IQ live MCP schema path covered end to end with a fake SDK (2026-12-19)

The real _call_live coroutine had only helper/diagnostics tests, not an invocation through the MCP session. Added a fake mcp.ClientSession/streamablehttp_client test that first makes tools/list require an unadvertised argument and asserts ProviderInputError is raised before call_tool; then uses a valid inputSchema and asserts call_tool receives the exact configured arguments once, returning the payload plus 64-character live_schema_sha256. Also fixed the new fake HTTP body's close hook so the suite returns to 42 warnings. Coverage improved to 903 missed lines / 406 branch partials (was 927 / 404); total statements unchanged 7,761 and coverage 86%.

**Evidence for Phase 4.84:** Python 594 passed (42 warnings), ruff clean, 86% over 7,761 statements; UI84 across17 files; 4 Playwright; all31 gates reverified. Bundle unchanged 529.14 kB raw /159.92 zlib-gzip (Vite reports160.2 kB). Docs/changelog updated. No new gate.

**Scope:** coverage of the live MCP schema validation path via a fake SDK; no live tenant claim.

## Phase 4.85 progress — browser E2E asserts readiness labels from real provider API data (2026-12-19)

The Provider Manager Playwright flow now asserts "Runnable now" and "Setup required" in addition to the updated fixture-mode badge, exercising the new readiness badges against the real loopback API rather than component fixtures alone. No production behavior changed.

**Evidence for Phase 4.85:** first Playwright flow passes; full suite and gates rechecked. Counts unchanged (594 Python at 86% over 7,761 statements; UI84 across17 files; 4 Playwright). Bundle unchanged 529.14 raw /159.92 zlib-gzip (Vite 160.2). Docs/changelog updated.

**Scope:** browser assertions only.

## Phase 4.86 progress — optional Idempotency-Key protects both run-creating POST routes (2026-12-19)

Added an opt-in, process-local Idempotency-Key registry for POST /api/benchmarks and POST /api/runs/{id}/retry-failed. The registry is keyed by route scope + client key and stores a SHA-256 of the canonical request payload plus the successful 202 response. Same key + same payload replays the exact run_id/job_id response with Idempotency-Replayed: true; same key + a different payload returns 409 CONFLICT; blank/oversize/non-visible-ASCII keys return 400 CONFIG_ERROR. Failed submissions are not cached. The lock makes the lookup/create/record sequence atomic in one server process, but the registry is memory-only and resets on restart, so RAG-RUNNER-014 is Partial not Verified. Tests cover benchmark replay/conflict, blank key, and retry-failed replay with unchanged source. Documented in ARCHITECTURE API boundaries.

**Evidence for Phase 4.86:** Python 595 passed (42 warnings), 86% over 7,796 statements (miss904, branch2752, partial408); UI84 across17 files; 4 Playwright; all31 gates reverified. Bundle unchanged 529.14 kB raw /159.92 zlib-gzip (Vite reports160.2 kB). Audit docs regenerated; RAG-RUNNER-014 status Missing→Partial; changelog updated.

**Scope:** optional process-local idempotency for authenticated loopback API benchmark and retry-failed submissions; persistent keys across restart remain open.

## Phase 4.87 progress — SQLite schema v3 makes optional Idempotency-Key replay durable (2026-12-19)

Bumped SQLite schema from 2 to 3 with an additive api_idempotency table storing scope, client key, canonical request SHA-256, HTTP status, response JSON and created_at; the API now reads/writes this table instead of an in-memory dict, so same-key replay survives server restart. Added explicit v1→v3 and v2→v3 migration paths in the same transaction that stamps the new version, leaving existing runs intact. Migrations from prior versions still fail closed for unknown/unregistered versions. Tests cover v1→current (also requiring the lease and idempotency tables), new v2→v3 preserving a run row, API persistence surviving with the registry object gone, replay, conflict and retry-failed. SCHEMA_COMPATIBILITY, ARCHITECTURE and DATA_INTEGRITY were updated: fresh stamp=3; v1 adds leases; v2 adds the registry. RAG-RUNNER-014 remains Partial because a concurrent race between two separate server processes sharing one workspace is not claimed; same-process requests are serialized.

**Evidence for Phase 4.87:** Python 596 passed (42 warnings), 86% over 7,812 statements (miss897, branch2758, partial410); UI84 across17 files; 4 Playwright; all31 gates reverified. Bundle unchanged 529.14 kB raw /159.92 zlib-gzip (Vite reports160.2 kB). Audit docs regenerated; changelog updated.

**Scope:** durable idempotency records and schema v3 migrations; cross-process concurrent race remains open.

## Phase 4.88 progress — atomic cross-process idempotency claim and in-progress semantics (2026-12-19)

Replaced the lookup→dispatch→insert sequence with an atomic BEGIN IMMEDIATE claim in RunStore: the first request inserts pending response_status=0, a concurrent server process sees 409 IDEMPOTENCY_IN_PROGRESS (code) instead of dispatching another paid run, and a changed payload sees 409 CONFLICT. A successful dispatch atomically completes the claim with the 202 response (survives restart); a failed dispatch releases the pending claim so the client can retry (queue-full path regression). Added direct two-RunStore state-machine assertions for claimed→in_progress→completed→replay across reopen and conflict with a different digest. Remaining caveat: a claim left pending by an abrupt process crash has no automatic expiry/reclaim and needs manual cleanup, so RAG-RUNNER-014 remains Partial rather than Verified.

**Evidence for Phase 4.88:** Python 597 passed (42 warnings), 86% over 7,836 statements (miss901, branch2764, partial411); UI84 across17 files; 4 Playwright; all31 gates reverified. Bundle unchanged 529.14 kB raw /159.92 zlib-gzip (Vite reports160.2 kB). Audit docs regenerated; changelog updated.

**Scope:** atomic cross-process idempotency claims within SQLite schema v3; stale-claim recovery after a hard crash remains open.

## Phase 4.89 progress — bounded paired power/MDE planning guidance (2026-12-19)

Added statistics.paired_power_guidance(differences, alpha=0.05, target_power=0.80) over observed per-query paired metric differences. It documents the normal-approximation two-sided formula MDE=(z_(1-alpha/2)+z_power)*sigma/sqrt(n), reports MDE at observed n, approximate pairs required for the observed mean effect, observed d_z and implied power at n, and has explicit assumptions (no multiplicity/clustering/non-normality, planning only). Degenerate cases n<2, zero variance and zero mean are handled; invalid alpha/power raise ValueError. Tests check the formula and degenerate cases. Documented in STATISTICAL_METHODS. RAG-STATS-013 is now Needs improvement: simulation-based tables conditioned on declared tolerance and UI/report integration remain open.

**Evidence for Phase 4.89:** Python 598 passed (42 warnings), 86% over 7,861 statements (miss908, branch2774, partial410); UI84 across17 files; 4 Playwright; all31 gates reverified. Bundle unchanged 529.14 kB raw /159.92 zlib-gzip (Vite reports160.2 kB). Audit docs regenerated; changelog updated.

**Scope:** bounded normal-approximation planning helper only; not a significance test or guarantee.

## Phase 4.90 progress — compare metric payloads expose additive power_guidance planning metadata (2026-12-19)

Extended all three paired_bootstrap_difference return paths with an additive power_guidance block from the Phase 4.89 normal-approximation helper. Every comparison metric (CLI/API JSON) now includes planning metadata for observed differences, alongside existing CI/p-value/effect-size fields; difference values, p-values, CI and regression-gate decisions are unchanged. The undefined no-pairs path reports power_guidance.available=false. Added assertions in the existing paired-bootstrap test and documented the additive field in STATISTICAL_METHODS. No UI or gate behavior changed; RAG-STATS-013 remains Needs improvement.

**Evidence for Phase 4.90:** Python 598 passed, 86% over 7,861 statements (miss908, branch2774, partial410); UI84 across17 files; 4 Playwright; all31 gates reverified. Bundle unchanged 529.14 kB raw /159.92 zlib-gzip (Vite reports160.2 kB). Docs/changelog updated. No count change.

**Scope:** additive CLI/API JSON planning metadata; no simulation-based tolerance tables or dedicated comparison UI guidance yet.

## Phase 4.91 progress — Compare page renders the power/MDE planning disclosure accessibly (2026-12-19)

Added PowerGuidance TypeScript types for the additive comparison field and a collapsed "Power & MDE planning" disclosure beneath the differences table. It shows the observed-n MDE, approximate required paired queries for the observed effect at target power and implied power, or the unavailable reason; a persistent caveat says normal approximation is a planning aid, not a significance test, ignores multiplicity/clustering/non-normality, and does not affect gate decisions. Compare test fixture now includes power_guidance with assertions for the disclosure and required-pairs text. UI test count and bundle remain unchanged (84 tests, 529.14 kB raw /159.92 zlib-gzip). RAG-STATS-013 still Needs improvement.

**Evidence for Phase 4.91:** Vitest 17 files/84 pass; typecheck; production build; docs verifiers; full31 gates reverified. Python counts unchanged (598 at 86% over 7,861 statements; miss908, branch2774, partial410). UI84/17, 4 Playwright. Bundle unchanged 529.14 kB raw /159.92 zlib-gzip (Vite reports160.2 kB). Docs/changelog updated.

**Scope:** accessible comparison UI disclosure for existing planning metadata; simulation-based tolerance tables and report/export integration remain open.

## Phase 4.92 progress — real browser Compare flow opens the power/MDE planning disclosure (2026-12-19)

Extended the Compare Playwright flow to assert the Power & MDE planning summary is visible, open it, verify generated MDE text is visible after the real paired comparison, then rerun the Compare accessibility smoke. This covers the new disclosure against real API comparison data rather than component fixtures only. Test count unchanged.

**Evidence for Phase 4.92:** Compare Playwright flow passes; full gates reverified; counts unchanged (598 Python at 86% over 7,861 statements, UI84/17, 4 Playwright). Bundle unchanged 529.14 kB raw /159.92 zlib-gzip (Vite 160.2 kB). Docs/changelog updated.

**Scope:** browser assertion only; no behavior change.

## Phase 4.93 progress — ownership-token TTL recovery closes the stale idempotency claim gap (2026-12-19)

Pending api_idempotency claims now carry a random ownership token (stored in response_json while response_status=0). After a 15-minute TTL, claim_idempotency_request can reclaim a stale pending claim, issuing a fresh token and created_at; complete/release require the matching token, so a displaced old owner cannot finalize or delete the new claim. Added regression coverage for takeover and old-token rejection. RAG-RUNNER-014 is now Verified. The duplicate RAG-CLI-011 remains Partial because the first-party app/api client does not yet automatically generate/send Idempotency-Key or surface replay status.

**Evidence for Phase 4.93:** Python 598 passed (42 warnings), 86% over 7,871 statements (miss907, branch2778, partial409); UI84 across17 files; 4 Playwright; all31 gates reverified. Bundle unchanged 529.14 kB raw /159.92 zlib-gzip (Vite reports160.2 kB). Audit docs regenerated; changelog updated.

**Scope:** stale-claim takeover after the fixed 15-minute TTL with ownership-token fencing; first-party automatic client retry behavior remains open.

## Phase 4.94 progress — first-party API client automatically uses Idempotency-Key on retryable submissions (2026-12-19)

apiPost now accepts an optional Idempotency-Key header. api.startBenchmark and api.retryFailed use a new apiPostWithIdempotency helper keyed by endpoint + serialized payload: a key is generated on first attempt, reused after a network failure (status 0, server may have committed) or 409 IDEMPOTENCY_IN_PROGRESS, cleared after confirmed success so an intentional new run gets a fresh key, and cleared after deterministic 4xx validation errors. Tests cover benchmark network-failure retry and retryFailed in-progress retry plus key clearing. RAG-CLI-011 moves to Verified; it is a transparent replay with no dedicated UI toast. UI tests 84→86; production entry grows to 529.60 kB raw /160.18 kB gate gzip (Vite reports160.47 kB) and stays within G15.

**Evidence for Phase 4.94:** Vitest 17 files/86 passed; typecheck; build; bundle budget; docs verifiers; full31 gates reverified. Python counts unchanged (598 passing, 86% over7,871 statements, miss907, branch2778, partial409). UI86/17; 4 Playwright. Bundle 529.60 kB raw /160.18 kB gate gzip; Vite reports160.47 kB. Docs/changelog updated.

**Scope:** automatic first-party client retry keys; no dedicated replay toast, and no behavioral change to non-submission POST/GET endpoints.

## Phase 4.95 progress — explicit maximum-K and large result-cap boundary coverage (2026-12-19)

Added a metrics boundary regression at the allowed K maximum: with K=1000 and two returned hits, precision divides by1000 while recall/hit-rate/MRR/MAP/nDCG and diagnostics follow defined denominators. A 1,001-hit provider response evaluated at K=1000 is truncated before every metric and diagnostic, so a relevant document beyond the cap cannot improve the score and unjudged_count stays at1000. RAG-METRIC-022 moves to Verified. No production behavior changed.

**Evidence for Phase 4.95:** Python 599 passed (42 warnings), 86% over7,871 statements (miss907, branch2778, partial409); UI86 across17 files; 4 Playwright; all31 gates reverified. Bundle unchanged529.60 kB raw /160.18 kB gate gzip (Vite160.47). Docs/changelog updated.

**Scope:** boundary test coverage only; no metric computation change.

## Phase 4.96 progress — latency charts no longer draw missing p50/p95 latency as zero-ms bars (2026-12-19)

Fixed a concrete undefined-versus-zero visualization bug. ProviderLatencyChart built Recharts rows with p50_ms: item.p50_ms ?? 0 and p95_ms: item.p95_ms ?? 0. With at least one provider having latency, any provider with missing percentiles was plotted as 0 ms (the fastest possible latency) instead of missing. Extracted buildLatencyChartData to preserve nulls (and defined zero values), with a regression asserting null stays null and 0 stays 0. RAG-METRIC-012 remains Needs improvement but its description now records the fixed defect; UI tests 86→87.

**Evidence for Phase 4.96:** Vitest 17 files/87 passed; typecheck; build; bundle budget; docs verifiers; full31 gates reverified. Python counts unchanged (599 passing, 86% over7,871 statements, miss907, branch2778, partial409). UI87/17; 4 Playwright. Entry bundle unchanged529.60 kB raw /160.18 kB gate gzip (Vite160.47). Docs/changelog updated.

**Scope:** null handling in ProviderLatencyChart only; no new metrics or performance behavior.

## Phase 4.97 progress — auxiliary relevance-threshold sensitivity evaluator (2026-12-19)

Added metrics.threshold_sensitivity_evaluations(query_id, provider_id, response, judgments, k, thresholds): validates integer thresholds >=1, deduplicates/sorts them, and returns QueryEvaluation results from the primary evaluator for each. Tests show precision falls from2/3 to1/3 to0 across thresholds1/2/3 when a grade1/0 document falls out, while nDCG stays identical because it remains grade-based/all-positive; empty relevant sets make recall/hit-rate None. Invalid/empty thresholds raise ValueError. It is auxiliary only: primary run thresholds and metrics, reports and UI are unchanged and sensitivity tables are not surfaced there yet, so RAG-METRIC-014 remains Needs improvement. Documented in the generated METRIC_DEFINITIONS template.

**Evidence for Phase 4.97:** Python 600 passed (42 warnings), 86% over7,879 statements (miss907, branch2784, partial409); UI87 across17 files; 4 Playwright; all31 gates reverified. Bundle unchanged529.60 kB raw /160.18 kB gate gzip (Vite160.47). Docs/changelog updated.

**Scope:** auxiliary threshold sensitivity helper and tests; no primary metric or UI/report behavior change.

## Phase 4.98 progress — threshold-sensitivity helper rejects non-integer thresholds before sorting (2026-12-19)

Hardened threshold_sensitivity_evaluations validation order: it now materializes raw thresholds and validates each is a non-bool integer >=1 before set/sort. Previously a mixed or non-integer threshold iterable could raise a raw TypeError during sorting instead of the intended ValueError. Added a non-integer regression. No primary metric behavior changed; test count unchanged.

**Evidence for Phase 4.98:** Python 600 passed (42 warnings), 86% over7,880 statements (miss907, branch2784, partial409); UI87 across17 files; 4 Playwright; all31 gates reverified. Bundle unchanged529.60 kB raw /160.18 kB gate gzip (Vite160.47). Docs/changelog updated.

**Scope:** threshold-sensitivity helper input-validation ordering only.

## Phase 4.99 progress — undefined-versus-zero fallback audit closes with safe-context evidence (2026-12-19)

Reviewed remaining numeric ??0/or0 fallbacks in charts, Compare, Overview, Runs, Datasets and EvaluationLab after the ProviderLatencyChart fix. All were safe: post-null guards before comparison text, count defaults, sort bottom values, scale/domain calculations, or missing field fallbacks whose undefined semantics do not assert a zero measurement. Confirmed RunListItem.k is required, so Overview's latestK fallback is not reachable for current payloads; selected_query_count fallback only suppresses a subset badge. No additional production change was needed. RAG-METRIC-012 remains Needs improvement for future metrics, with this audit recorded in its evidence text.

**Evidence for Phase 4.99:** source audit of current numeric fallback sites; docs verifiers and full31 gates reverified. Counts unchanged (600 Python at86% over7,880 statements, miss907, branch2784, partial409; UI87/17; 4 Playwright). Bundle unchanged529.60 kB raw /160.18 kB gate gzip (Vite160.47). Docs/changelog updated.

**Scope:** audit/documentation only; no behavior change.

## Phase 4.100 progress — Overview retains loaded dashboard on background refetch failure (2026-12-19)

Overview had the RAG-UX-021 gap: an unsuccessful background refetch set isError and replaced cached data with a full ErrorBlock. Now when overviewQuery.data exists, a refetch failure shows an InlineNotice ("Live overview refresh interrupted") with Retry, while the loaded dashboard (and the dataset-empty branch) stays visible; only no-data errors use ErrorBlock. Added a component regression that loads a query-subset overview, invalidates its query, makes the refetch reject, and asserts the warning plus prior content remain. RAG-UX-021 remains Partial because other pages still replace cached content.

**Evidence for Phase 4.100:** Vitest 17 files/88 passed; typecheck; build; bundle budget; docs verifiers; full31 gates reverified. Python counts unchanged (600 passing, 86% over7,880 statements, miss907, branch2784, partial409). UI88/17; 4 Playwright. Entry bundle unchanged529.60 kB raw /160.18 kB gate gzip (Vite160.47). Docs/changelog updated.

**Scope:** Overview refetch-error rendering only; one new UI test.

## Phase 4.101 progress — Runs retains loaded run list during background refetch errors (2026-12-19)

Runs had the same RAG-UX-021 gap as Overview: any failed background refresh hit runsQuery.isError and replaced the loaded list with ErrorBlock. Now when cached data exists, a refetch error shows an InlineNotice ("Live runs refresh interrupted") with Retry while the last-loaded list remains visible; only no-data errors use ErrorBlock. Added an existing-file component regression covering success→invalidate→reject with prior row retained. RAG-UX-021 remains Partial because Query Inspector, Reports and Evaluation Lab still have similar branches.

**Evidence for Phase 4.101:** Vitest 17 files/89 passed; typecheck; build; bundle budget; docs verifiers; full31 gates reverified. Python counts unchanged (600 passing, 86% over7,880 statements, miss907, branch2784, partial409). UI89/17; 4 Playwright. Entry bundle unchanged529.60 kB raw /160.18 kB gate gzip (Vite160.47). Docs/changelog updated.

**Scope:** Runs refetch-error rendering only; one new UI test.

## Phase 4.102 progress — Reports keeps its report-ready runs list through background refresh failure (2026-12-19)

Reports runsQuery was still treating any background refetch error as fatal even with cached data, blocking the run selector. Now with cached data an InlineNotice ("Live runs refresh interrupted") with Retry leaves the last-loaded report-ready runs visible in both the populated layout and empty branch; only no-data errors use ErrorBlock. Added a component regression covering success→invalidate→reject and retained option. The separate report-preview query, Query Inspector and Evaluation Lab remain for RAG-UX-021.

**Evidence for Phase 4.102:** Vitest 17 files/90 passed; typecheck; build; bundle budget; docs verifiers; full31 gates reverified. Python counts unchanged (600 passing, 86% over7,880 statements, miss907, branch2784, partial409). UI90/17; 4 Playwright. Entry bundle unchanged529.60 kB raw /160.18 kB gate gzip (Vite160.47). Docs/changelog updated.

**Scope:** Reports runs-list refetch-error handling only; one new UI test.

## Phase 4.103 progress — Reports keeps the cached report preview after a failed manual refresh (2026-12-19)

Reports reportQuery error handling previously replaced the loaded preview with ErrorBlock on failed refresh. Now when data exists and isError is true it shows an InlineNotice ("Report refresh interrupted") including the error message and Retry, while the last loaded HTML/text preview stays visible. Download and Open stay disabled after any isError so stale/uncertain output cannot be exported; the no-data error remains ErrorBlock and loading remains LoadingBlock. Extended the existing failed-refresh test to assert the iframe srcdoc still has the cached report. RAG-UX-021 remains Partial with Query Inspector and Evaluation Lab still to fix.

**Evidence for Phase 4.103:** Vitest 17 files/90 passed; typecheck; build; bundle budget; docs verifiers; full31 gates reverified. Python counts unchanged (600 passing, 86% over7,880 statements, miss907, branch2784, partial409). UI90/17; 4 Playwright. Entry bundle unchanged529.60 kB raw /160.18 kB gate gzip (Vite160.47). Docs/changelog updated.

**Scope:** Reports report-preview error rendering only; export actions remain disabled.

## Phase 4.104 progress — Query Inspector retains same-query evidence when a progress-token refresh fails (2026-12-19)

QueryInspector previously replaced evidence with ErrorBlock when a refreshToken-driven query key fetch failed. Added guarded placeholderData plus a last-successful QueryDetail ref keyed by current queryId so only the same run/query survives a pending refresh or error; switching query IDs never shows another query's evidence. With cached detail present, an isError state now shows an InlineNotice ("Query evidence refresh interrupted") with Retry while all evidence/metrics/judgments/trace content remains visible; no-data errors still use ErrorBlock. Added a success→refreshToken advance→rejected refetch test asserting warning and prior evidence remain. RAG-UX-021 remains Partial with Evaluation Lab still to fix.

**Evidence for Phase 4.104:** Vitest 17 files/91 passed; typecheck; build; bundle budget; docs verifiers; full31 gates reverified. Python counts unchanged (600 passing, 86% over7,880 statements, miss907, branch2784, partial409). UI91/17; 4 Playwright. Entry bundle unchanged529.60 kB raw /160.18 kB gate gzip (Vite160.47). Docs/changelog updated.

**Scope:** Query Inspector retained-evidence handling only; one new UI test.

## Phase 4.105 progress — Evaluation Lab retains its loaded runs list after a failed background refresh (2026-12-19)

EvaluationLabPage's top-level runsQuery previously replaced the whole lab data section with ErrorBlock on any error. With cached runs now present, an InlineNotice ("Evaluation Lab runs refresh interrupted") with Retry leaves the loaded evaluation-lab workflow and run selector visible; only no-data errors use ErrorBlock. Added a component regression covering success→invalidate→reject with the Run with retrieval evidence selector retained. RAG-UX-021 remains Partial because Evaluation Lab's run-detail, evaluation-list/detail and judge-list query branches still replace or hide cached evidence.

**Evidence for Phase 4.105:** Vitest 17 files/92 passed; typecheck; build; bundle budget; docs verifiers; full31 gates reverified. Python counts unchanged (600 passing, 86% over7,880 statements, miss907, branch2784, partial409). UI92/17; 4 Playwright. Entry bundle unchanged529.60 kB raw /160.18 kB gate gzip (Vite160.47). Docs/changelog updated.

**Scope:** Evaluation Lab top-level runs-query refetch handling only; one new UI test.

## Phase 4.106 progress — Evaluation Lab retains the stored-evaluations list after a failed background refresh (2026-12-19)

EvaluationLabPage's evaluationsQuery previously showed its error notice in place of the stored-evaluations history when a background refresh failed. With cached data it now shows an InlineNotice ("Stored evaluations refresh interrupted") with Retry while the loaded list or empty state remains; only no-data errors use the error notice. Added a component regression that waits for the query to activate, invalidates it, rejects the refetch, and asserts both warning and prior empty state remain. RAG-UX-021 remains Partial; Evaluation Lab's run-detail, evaluation-detail and judge-list query branches still need retention. Build after this change reports Vite 160.46 kB gzip (gate zlib-gzip unchanged 160.18 kB).

**Evidence for Phase 4.106:** Vitest 17 files/93 passed; typecheck; build; bundle budget; docs verifiers; full31 gates reverified. Python counts unchanged (600 passing, 86% over7,880 statements, miss907, branch2784, partial409). UI93/17; 4 Playwright. Entry bundle 529.60 kB raw /160.18 kB gate gzip (Vite reports160.46). Docs/changelog updated.

**Scope:** Evaluation Lab stored-evaluations list refetch handling only; one new UI test.

## Phase 4.107 progress — Evaluation Lab retains the stored answer-evaluation detail after a failed refresh (2026-12-19)

EvaluationLabPage's answerEvaluation detailQuery previously replaced the loaded EvaluationResultPanel with ErrorBlock on any error. With cached data now present, an InlineNotice ("Stored answer evaluation refresh interrupted") with Retry leaves the loaded stored evaluation visible (including partial-coverage detail); only no-data errors use ErrorBlock. Added a component regression using the stored partial-evaluation setup: it invalidates the detail query, rejects the refetch, and asserts warning, heading and partial coverage remain. RAG-UX-021 remains Partial; Evaluation Lab's run-detail and judge-list query branches still need retention. Build after this change reports Vite 160.47 kB gzip (gate zlib-gzip unchanged 160.18 kB).

**Evidence for Phase 4.107:** Vitest 17 files/94 passed; typecheck; build; bundle budget; docs verifiers; full31 gates reverified. Python counts unchanged (600 passing, 86% over7,880 statements, miss907, branch2784, partial409). UI94/17; 4 Playwright. Entry bundle 529.60 kB raw /160.18 kB gate gzip (Vite reports160.47). Docs/changelog updated.

**Scope:** Evaluation Lab stored answer-evaluation detail refetch handling only; one new UI test.

## Phase 4.108 progress — Evaluation Lab retains stored judge list and judge detail through failed background refreshes (2026-12-19)

StoredJudgeEstimates previously replaced its judge selector/list with ErrorBlock on listQuery.isError and replaced the LLM-judge detail with ErrorBlock on detailQuery.isError. Now cached list data shows InlineNotice "Stored judge estimates refresh interrupted" with Retry while the selector/enumeration remains; cached detail shows "Stored judge evaluation refresh interrupted" with Retry while the loaded detail metrics (faithfulness and per-query estimates) remain. No-data errors still use ErrorBlock. Added two direct component regressions: invalidate the judge list then reject, and invalidate judge detail then reject; both assert warnings plus prior content. RAG-UX-021 remains Partial with Evaluation Lab run-detail's older inline notice still to review.

**Evidence for Phase 4.108:** Vitest 17 files/96 passed; typecheck; build; bundle budget; docs verifiers; full31 gates reverified. Python counts unchanged (600 passing, 86% over7,880 statements, miss907, branch2784, partial409). UI96/17; 4 Playwright. Entry bundle 529.60 kB raw /160.18 kB gate gzip (Vite reports160.47). Docs/changelog updated.

**Scope:** StoredJudgeEstimates list/detail refetch handling only; two new UI tests.

## Phase 4.109 progress — Evaluation Lab retains loaded run providers on failed run-detail refresh (2026-12-19)

EvaluationLabPage previously showed an error-only "Could not load this run's providers" notice on runQuery.isError. With cached run detail it now shows InlineNotice "Run providers refresh interrupted" with Retry while the provider selector and loaded markers remain; no-data errors now also have Retry. Added a component regression that invalidates the run query, rejects the refetch, and asserts the warning plus retained provider option. A post-fix sweep found remaining fatal branches outside Evaluation Lab: Compare runsQuery, ResultsRedirect runsQuery and WorkspaceGate statusQuery, so RAG-UX-021 remains Partial.

**Evidence for Phase 4.109:** Vitest 17 files/97 passed; typecheck; build; bundle budget; docs verifiers; full31 gates reverified. Python counts unchanged (600 passing, 86% over7,880 statements, miss907, branch2784, partial409). UI97/17; 4 Playwright. Entry bundle 529.60 kB raw /160.18 kB gate gzip (Vite reports160.47). Docs/changelog updated.

**Scope:** Evaluation Lab run-provider refetch handling only; one new UI test.

## Phase 4.110 progress — Compare retains its loaded eligible-run choices through a failed runs refresh (2026-12-19)

ComparePage's runsQuery was still a fatal isError branch (only its compareQuery had retained data). With cached eligible runs now present, an InlineNotice ("Live runs refresh interrupted") with Retry leaves both run/provider selectors and the loaded comparison usable; only no-data errors use ErrorBlock. Added a component regression: after a successful paired compare, invalidate runs, reject the refetch, and assert the warning plus retained run options. A sweep leaves ResultsRedirect runsQuery and WorkspaceGate statusQuery fatal; WorkspaceGate gates first-run initialization, so it needs an explicit stale-status security policy rather than blanket evidence retention and is not changed here. RAG-UX-021 remains Partial.

**Evidence for Phase 4.110:** Vitest 17 files/98 passed; typecheck; build; bundle budget; docs verifiers; full31 gates reverified. Python counts unchanged (600 passing, 86% over7,880 statements, miss907, branch2784, partial409). UI98/17; 4 Playwright. Entry bundle 529.60 kB raw /160.18 kB gate gzip (Vite reports160.47). Docs/changelog updated.

**Scope:** Compare runsQuery refetch handling only; one new UI test; no WorkspaceGate change.

## Phase 4.111 progress — ResultsRedirect retains its loaded results lookup through a failed runs refresh (2026-12-19)

ResultsRedirect previously replaced the loaded results page with ErrorBlock when its runsQuery error occurred. It now reserves ErrorBlock for no-data errors: with cached data it either redirects to the cached latest completed run (no stale error page) or, when there is no completed latest run, shows InlineNotice "Results runs refresh interrupted" with Retry above the loaded empty-results state. Added a regression in Compare.test: start with an empty runs list, invalidate it, reject the refetch, assert warning plus prior state. RAG-UX-021 remains Partial with one fatal branch left, WorkspaceGate statusQuery, which is a security boundary needing an explicit stale-status policy rather than blanket retention.

**Evidence for Phase 4.111:** Vitest 17 files/99 passed; typecheck; build; bundle budget; docs verifiers; full31 gates reverified. Python counts unchanged (600 passing, 86% over7,880 statements, miss907, branch2784, partial409). UI99/17; 4 Playwright. Entry bundle 529.60 kB raw /160.18 kB gate gzip (Vite reports160.47). Docs/changelog updated.

**Scope:** ResultsRedirect runsQuery handling only; one new UI test in existing Compare.test file.

## Phase 4.112 progress — RAG-UX-021 verified: evidence-bearing views retain loaded data; WorkspaceGate deliberately fails closed (2026-12-19)

> **Superseded by Phase 4.116 and restored in Phase 4.117:** the verified claim below was premature; a broader isError sweep found uncovered evidence pages. After those pages were fixed with tests, RAG-UX-021 was re-verified in Phase 4.117.

Closed the remaining stale-data retention backlog across every evidence-bearing view: RunDashboard, both Compare queries, Overview, Runs, ResultsRedirect, both Reports queries, Query Inspector and Evaluation Lab (runs, stored evaluations, stored evaluation detail, run providers, stored judge list/detail). Each has success-path coverage plus an invalidate-then-reject regression; cached data remains with warning+Retry (ResultsRedirect uses cached latest or warning on empty state; Reports exports stay disabled after failed preview; Query Inspector retains same-query detail only). No-data errors still use ErrorBlock. A sweep found one intentional exception: WorkspaceGate statusQuery remains fail-closed because it guards first-run initialization, and the exception is now documented in UX_AUDIT.md and DESIGN_IMPROVEMENTS.md. RAG-UX-021 current status is Verified (registry counts verified 85, partial 11; weighted quality remains7.87). UX-10 is Fixed.

**Evidence for Phase 4.112:** Vitest 17 files/99 passed; typecheck; build; bundle budget; docs verifiers; full31 gates reverified. Python counts unchanged (600 passing, 86% over7,880 statements, miss907, branch2784, partial409). UI99/17; 4 Playwright. Entry bundle 529.60 kB raw /160.18 kB gate gzip (Vite reports160.47). Docs/changelog updated; no production code changed this phase (closure/documentation from prior verified fixes).

**Scope:** registry/docs closure for RAG-UX-021 and UX-10 only.

## Phase 4.113 progress — replace=True archives immutable content-addressed dataset revisions (2026-12-19)

DatasetStore.save(replace=True) now copies the existing canonical dataset directory into hidden .history/<id>/<version>/<content_sha256>/ via temp+rename before swapping in the new revision. list_history returns validated archived manifests and load_history verifies and returns an old bundle. The old deletion path remains for the current version only; archives are retained. Tests cover initial save→replace→second replace (old bundles remain readable), archive dedupe when incoming and existing digest match, checksum tamper rejection, missing digest and traversal. Current version storage is still directory-based; there is no pruning/retention bound, API/UI history view, or migration archive for pre-existing overwritten versions, so RAG-DATASET-014 remains Partial.

**Evidence for Phase 4.113:** Python 602 passed (42 warnings), 86% over7,937 statements (miss916, branch2812, partial415); ruff; full UI snapshot unchanged99/17; all31 gates reverified. Entry bundle unchanged529.60 kB raw /160.18 kB gate gzip (Vite reports160.47). Docs/changelog updated.

**Scope:** DatasetStore archive-before-replace, list_history/load_history and two Python tests; no API/UI/pruning change.

## Phase 4.114 progress — Dataset history is exposed through an authenticated read-only API route (2026-12-19)

Added GET /api/datasets/{dataset_id}/history?version=... (authenticated; version optional and resolved through the normal manifest; unknown/traversal paths fail via existing NotFoundError/Abort mapping). Response returns current_sha256 plus archived manifests oldest-first; it does not return full old bundles. Extended dataset API test asserts 401 without auth, seeded original digest archived, current replaced digest, metadata seed, and 404 missing version. RAG-DATASET-014 remains Partial: pruning/retention bound, history UI, full archived-bundle API detail and migration of earlier overwritten versions remain.

**Evidence for Phase 4.114:** Python 602 passed (42 warnings), 86% over7,946 statements (miss916, branch2814, partial415); ruff; docs/changelog. UI99/17 from unchanged last snapshot. All31 gates reverified. Entry bundle unchanged529.60 kB raw /160.18 kB gate gzip (Vite reports160.47).

**Scope:** API route + one extended existing test; no UI, storage schema or pruning change.

## Phase 4.115 progress — Dataset revision history is inspectable from the CLI (2026-12-19)

Added `datasets history <dataset_id> [--version] [--json]`. It resolves the requested (or current) version then prints archived manifests oldest-first with current and revision content SHAs; JSON mirrors the API dataset_id/version/current_sha256/revisions payload. Extended the existing CLI dataset lifecycle test: after --seed 4321 --replace it asserts the prior generated digest is archived, current digest equals the replacement, human output contains the archived SHA, and an unknown dataset exits2/NotFound. RAG-DATASET-014 remains Partial (no pruning/retention bound, UI history, full archived-bundle API detail or migration of earlier overwrites).

**Evidence for Phase 4.115:** Python 602 passed (43 warnings), 86% over7,963 statements (miss918, branch2820, partial416); ruff; docs/changelog. UI99/17 from unchanged snapshot; all31 gates reverified. Entry bundle unchanged529.60 kB raw /160.18 kB gate gzip (Vite reports160.47).

**Scope:** CLI history command + extension of existing CLI test; no storage/API changes.

## Phase 4.116 correction — RAG-UX-021 verification withdrawn; broader isError sweep found uncovered pages (2026-12-19)

Phase4.112 prematurely marked RAG-UX-021 Verified after checking only the pages listed in that phase. A full page/component isError sweep for Round126 found additional fatal cached-data branches that were missed by the earlier narrow grep (it did not match `isError || !data`): Settings overviewQuery, BenchmarkBuilder datasetsQuery/providersQuery, Datasets datasetsQuery and detailQuery, and Providers providersQuery. RAG-UX-021 is restored to Partial and UX-10 is reopened. Verified retained-data work still stands for RunDashboard, both Compare queries, Overview, Runs, ResultsRedirect, both Reports queries, Query Inspector, Evaluation Lab queries and StoredJudgeEstimates. WorkspaceGate statusQuery remains intentionally fail-closed. No production code changed in this correction.

**Evidence for Phase 4.116:** full isError source sweep and updated generator registry/UX guides; docs verifiers and all31 gates reverified. Counts unchanged: Python602, coverage86% over7,963 statements (miss918, branch2820, partial416); UI99/17; entry bundle unchanged529.60 kB raw /160.18 kB gate gzip (Vite reports160.47).

**Scope:** correction of registry/guidance only; verification claim withdrawn.

## Phase 4.117 progress — remaining retention gaps fixed and RAG-UX-021 re-verified after a full isError sweep (2026-12-19)

Closed the four page groups exposed by the Phase4.116 correction: Providers keeps provider cards with "Provider declarations refresh interrupted" + Retry; Datasets list and detail keep cached inventory/snapshot with "Datasets refresh interrupted"/"Dataset snapshot refresh interrupted"; Settings overview keeps loaded workspace configuration with "Workspace configuration refresh interrupted"; BenchmarkBuilder datasets/providers keeps the wizard step with "Builder metadata refresh interrupted". Each added success→invalidate→reject test; no-data errors remain ErrorBlock. Full isError/ErrorBlock grep finds no remaining unguarded evidence query. Deliberate fail-closed exceptions: WorkspaceGate statusQuery (security boundary) and BenchmarkBuilder preflightQuery (fresh per payload, gcTime0; stale preflight must never authorize start); AppShell is a status indicator not evidence. RAG-UX-021 restored to Verified; UX-10 Fixed. UI104 tests across17 files.

**Evidence for Phase 4.117:** Vitest 17 files/104 passed; typecheck; build; bundle budget; docs verifiers; full31 gates reverified. Python counts unchanged (602 passing, 86% over7,963 statements, miss918, branch2820, partial416). UI104/17; 4 Playwright. Entry bundle 529.60 kB raw /160.18 kB gate gzip (Vite reports160.47). Docs/changelog updated.

**Scope:** retention branches/tests for Providers, Datasets list/detail, Settings and BenchmarkBuilder; registry re-verification.

## Phase 4.118 progress — Dataset Explorer exposes archived revision history as a read-only disclosure (2026-12-19)

DatasetDetailPage now calls the authenticated history endpoint through api.datasetHistory and renders a collapsed "Archived revision history (N)" disclosure below the dataset summary. It lists prior manifests oldest-first with full content SHA and created timestamp, states the current SHA, has loading/empty/error and retry states (including retained warning on cached-data refetch failure), and tells users to use CLI/API to inspect archived bundles. Added a component test that mocks a prior archived manifest and asserts the disclosure, digest, current digest and exact API call. RAG-DATASET-014 remains Partial: no pruning/retention bound, archived-bundle download from UI or migration of earlier overwritten versions. This UI adds one lazy detail-page change, increasing the entry to 529.74 kB raw /160.20 kB gate gzip (Vite reports160.49).

**Evidence for Phase 4.118:** Vitest 17 files/105 passed; typecheck; build; bundle budget; docs verifiers; full31 gates reverified. Python counts unchanged (602 passing, 86% over7,963 statements, miss918, branch2820, partial416). UI105/17; 4 Playwright. Entry bundle 529.74 kB raw /160.20 kB gate gzip (Vite reports160.49). Docs/changelog updated.

**Scope:** API client type/method, Dataset detail history disclosure and one component test.

## Phase 4.119 progress — Dataset detail API loads an archived revision by SHA (2026-12-19)

Extended GET /api/datasets/{id}?version=... with optional revision=<sha>: when supplied, _get_dataset resolves the requested version and calls load_history after digest validation; no revision still loads the current version. The existing dataset API test now asserts a query with the archived digest returns the preserved seed-1234 manifest and its digest, a zero digest returns 404, and current listing/detail remains the replacement. Dataset Explorer copy now correctly distinguishes API archived-bundle inspection from CLI revision listing. RAG-DATASET-014 remains Partial (no pruning limit, UI archived-bundle download or migration of prior overwrites).

**Evidence for Phase 4.119:** Python 602 passed, 86% over7,967 statements (miss918, branch2822, partial416); ruff; full UI snapshot105/17 from unchanged last snapshot; docs/changelog. All31 gates reverified. Entry bundle unchanged529.74 kB raw /160.20 kB gate gzip (Vite reports160.49).

**Scope:** archived revision GET parameter, API test extension, UI copy correction; no UI data change.

## Phase 4.120 progress — archived revisions downloadable from Dataset Explorer; RAG-DATASET-014 verified (2026-12-19)

The history disclosure now offers Download archived JSON per archived manifest. The API dataset export endpoint accepts revision=<sha>, resolves the requested version, loads the checksum-verified archived bundle, and returns an archive-specific filename (id-version-sha12.dataset.json); no revision leaves the current-version export unchanged. UI adds per-revision busy/error handling and the client has datasetRevisionExportText. API test asserts archived export contents and filename; UI test clicks the archived download and asserts exported digest/filename; store/API/CLI tests from prior phases cover archive lifecycle/history. RAG-DATASET-014 is now Verified. Limitation disclosed: retention is unbounded (no prune policy) and previously overwritten versions cannot be migrated.

**Evidence for Phase 4.120:** Python 602 passed, 86% over7,973 statements (miss918, branch2824, partial416); ruff; Vitest17 files/105 passed; typecheck; build; bundle budget; docs verifiers; full31 gates reverified. Entry bundle now530.20 kB raw /160.25 kB gate gzip (Vite reports160.54). Docs/changelog updated.

**Scope:** revision-aware dataset export API/client, archived download UI and test; RAG-DATASET-014 closure.

## Phase 4.121 progress — authenticated threshold-sensitivity endpoint for runs (2026-12-19)

Added build_threshold_sensitivity in analysis.py and GET /api/runs/<id>/threshold-sensitivity?thresholds=1,2. For each requested positive integer threshold it recomputes completed persisted responses with threshold_sensitivity_evaluations and summarizes per-provider metrics with bootstrap CIs via summarize_provider. The payload records primary threshold, k, method and an explicit caveat that failed calls are excluded, values are not ITT primary metrics and must not replace rankings. Defaults to observed positive grades when thresholds is omitted; invalid/zero thresholds return 400 INVALID_PARAMETER. Test checks auth, primary flag, stable nDCG mean across thresholds, and invalid values. RAG-METRIC-014 remains Needs improvement: report/UI wiring and primary-run integration absent.

**Evidence for Phase 4.121:** Python 602 passed, 86% over8,014 statements (miss923, branch2846, partial420); ruff; docs/changelog. UI snapshot unchanged105/17; all31 gates reverified. Entry bundle unchanged530.20 kB raw /160.25 kB gate gzip (Vite reports160.54).

**Scope:** build_threshold_sensitivity helper, API route and API test; no UI/report changes.

## Phase 4.122 progress — JSON reports opt in to auxiliary threshold sensitivity (2026-12-19)

build_run_detail now has include_threshold_sensitivity=False (default) and only the API report path and CLI report command set it True; ordinary run-detail polling remains unchanged. build_run_detail adds threshold_sensitivity from build_threshold_sensitivity, and render_json includes it only when present. The existing full-report API test now asserts normal run detail lacks the field while the JSON report exposes the auxiliary method and thresholds. HTML/Markdown/CSV renderers and UI remain unwired; primary rankings remain configured-threshold only and the caveat states completed-only exclusion. RAG-METRIC-014 remains Needs improvement.

**Evidence for Phase 4.122:** Python 602 passed, 86% over8,019 statements (miss921, branch2850, partial420); ruff; docs/changelog. UI snapshot unchanged105/17 from last full run; all31 gates reverified. Entry bundle unchanged530.20 kB raw /160.25 kB gate gzip (Vite reports160.54).

**Scope:** opt-in JSON report field, API/CLI report builder flag and report-test assertions; no UI or other renderer changes.

## Phase 4.123 progress — Markdown reports show auxiliary threshold sensitivity; Python count corrected to604 (2026-12-19)

render_markdown now emits a "Threshold sensitivity (auxiliary)" table when detail["threshold_sensitivity"] is present, including the method, primary configured threshold and k, completed-only caveat, per-threshold/provider rows with completed n, and all metric means with n. build_run_detail already enables the field only on report paths; a new report test asserts plain Markdown lacks the section and an opt-in detail renders primary row label, caveat and method. HTML/CSV and UI remain unwired. Also corrected the live Python test count from602 to604 after confirming the full suite: previous manual counting lagged two added tests.

**Evidence for Phase 4.123:** Python 604 passed, 86% over8,028 statements (miss921, branch2856, partial420); ruff; docs/changelog. UI snapshot unchanged105/17; all31 gates reverified. Entry bundle unchanged530.20 kB raw /160.25 kB gate gzip (Vite reports160.54).

**Scope:** Markdown threshold-sensitivity section, one report test, live count correction; no UI/API behavior change.

## Phase 4.124 progress — HTML reports include accessible auxiliary threshold sensitivity (2026-12-19)

Added _html_threshold_sensitivity and wired it into render_html when detail threshold_sensitivity is present. The section has heading id, caveat, method plus primary threshold/k, a table caption marking completed-responses-only auxiliary analysis, threshold/provider/completed-n columns and escaped metric means with n; no HTML is emitted without the field. Extended report test asserts the section, method and caption in HTML. CSV and UI remain unwired; primary rankings unchanged. RAG-METRIC-014 remains Needs improvement.

**Evidence for Phase 4.124:** Python 604 passed, 86% over8,041 statements (miss921, branch2862, partial420); ruff; docs/changelog. UI snapshot unchanged105/17; all31 gates reverified. Entry bundle unchanged530.20 kB raw /160.25 kB gate gzip (Vite reports160.54).

**Scope:** HTML threshold-sensitivity renderer + report test extension; no UI/API behavior change.

## Phase 4.125 progress — Run Dashboard threshold-sensitivity auxiliary panel (2026-12-19)

Added typed ThresholdSensitivityResponse/client api.runThresholdSensitivity and a collapsed Threshold sensitivity (auxiliary) panel in RunDashboard results. It calls /api/runs/<id>/threshold-sensitivity, shows the completed-only caveat and method/primary threshold/k, and renders threshold/provider/completed-n rows with metric means and n; loading/error/retry states are handled. A component test asserts caveat, primary row, metric and exact API call. This wires threshold sensitivity into UI; primary metrics and normal run detail polling are unchanged. CSV and primary-run integration remain unchanged, so RAG-METRIC-014 remains Needs improvement.

**Evidence for Phase 4.125:** Vitest 17 files/106 passed; typecheck; build; bundle budget; docs verifiers; full31 gates reverified. Python counts unchanged (604 passing, 86% over8,041 statements, miss921, branch2862, partial420). UI106/17; 4 Playwright. Entry bundle now530.29 kB raw /160.27 kB gate gzip (Vite reports160.56). Docs/changelog updated.

**Scope:** threshold-sensitivity API client/type, RunDashboard panel and component test; RAG-METRIC-014 still Needs improvement.

## Phase 4.126 progress — RAG-METRIC-014 verified: threshold sensitivity documented and surfaced across API/reports/UI (2026-12-19)

Updated EVALUATION_METHODOLOGY.md in the generator to describe the helper, run-level API (completed-only, CI, primary-threshold flag, ITT caveat, 400s), JSON/Markdown/HTML report fields/sections and Run Dashboard panel. The methodology discloses that primary ranks remain configured-threshold only, failed calls are excluded from auxiliary sensitivity, and CSV remains per-query-only by design. Registry RAG-METRIC-014 now Verified with explicit acceptance covering threshold validation, stable nDCG, API auth/input flags, report formats and UI panel. No code changed; docs/registry closure only.

**Evidence for Phase 4.126:** docs verifiers plus full31 gates reverified. Counts unchanged: Python604, coverage86% over8,041 statements (miss921, branch2862, partial420); UI106/17. Entry bundle unchanged530.29 kB raw /160.27 kB gate gzip (Vite reports160.56).

**Scope:** methodology documentation and RAG-METRIC-014 registry status closure.

## Phase 4.127 progress — Run Dashboard threshold-sensitivity query loads only when the disclosure is opened (2026-12-19)

ThresholdSensitivityPanel now tracks the HTML details onToggle state and enables the useQuery only after the user opens the disclosure, avoiding an expensive threshold recomputation on every Run Dashboard visit. The component test asserts api.runThresholdSensitivity is not called while closed, clicks the summary, then asserts the caveat/table plus API call. UI count stays106; Vite-rounded gzip now160.57 (gate zlib-gzip unchanged160.27). RAG-METRIC-014 remains Verified.

**Evidence for Phase 4.127:** Vitest 17 files/106 passed; typecheck; build; bundle budget; docs verifiers; full31 gates reverified. Python counts unchanged (604 passing, 86% over8,041 statements, miss921, branch2862, partial420). UI106/17; 4 Playwright. Entry bundle 530.29 kB raw /160.27 kB gate gzip (Vite reports160.57). Docs/changelog updated.

**Scope:** lazy threshold-sensitivity UI query and regression update only.

## Phase 4.128 progress — deterministic simulation-based paired power planning helper (2026-12-19)

Added statistics.paired_power_simulation: observed paired SD only, n_pairs default observed n, normal sample-mean Monte Carlo over hypothesised effect grid (default observed mean), deterministic random.Random seed, Wilson power CI, analytic-power comparison/tolerance flag, explicit planning-only assumptions and validation/degenerate handling. Two tests cover analytic agreement, reproducibility, larger-n power increase, zero-variance/short inputs and invalid alpha/simulations/n_pairs/empty effects. STATISTICAL_METHODS documents it. It is not wired into Compare payloads/UI/reports; RAG-STATS-013 remains Needs improvement. Updated live counts to606 Python and8,078 statements (miss922, branch2878, partial421).

**Evidence for Phase 4.128:** Python606 passed, 86% over8,078 statements (miss922, branch2878, partial421); ruff; docs/changelog. UI snapshot unchanged106/17; all31 gates reverified. Entry bundle unchanged530.29 kB raw /160.27 kB gate gzip (Vite reports160.57).

**Scope:** paired_power_simulation statistics helper + two tests + statistical methods documentation; no API/UI/report wiring.

## Phase 4.129 progress — opt-in Compare API power simulation summary (2026-12-19)

compare_runs now accepts power_simulation=False; only API ?power_simulation=1 (or true/yes) enables it. Each paired metric gains power_simulation from paired_power_simulation(differences, seed=metric_seed+7907), leaving default payloads and difference values unchanged. Added API test that baseline has no field, simulated difference equals baseline, available rows exist with simulations1000 and deterministic repeat for true. Not wired into Compare page, CLI or reports; RAG-STATS-013 remains Needs improvement. Updated counts to607 tests/8,082 statements.

**Evidence for Phase 4.129:** Python607 passed, 86% over8,082 statements (miss922, branch2880, partial421); ruff; docs/changelog. UI snapshot unchanged106/17; all31 gates reverified. Entry bundle unchanged530.29 kB raw /160.27 kB gate gzip (Vite reports160.57).

**Scope:** opt-in compare_runs/API simulation flag + API test; no UI/CLI/report wiring.

## Phase 4.130 progress — compare CLI exposes --power-simulation opt-in (2026-12-19)

Added compare_command --power-simulation flag and passed power_simulation through to compare_runs. Existing CLI compare test now asserts default ndcg@5 payload has no power_simulation field, then reruns with the flag and checks available effect rows while difference matches baseline. Compare page rendering/reports remain unwired; RAG-STATS-013 remains Needs improvement. Counts unchanged.

**Evidence for Phase 4.130:** Python607 passed, 86% over8,082 statements (miss922, branch2880, partial421); ruff; docs/changelog. UI snapshot unchanged106/17; all31 gates reverified. Entry bundle unchanged530.29 kB raw /160.27 kB gate gzip (Vite reports160.57).

**Scope:** CLI compare flag, pass-through and existing CLI test extension.

## Phase 4.131 progress — Compare page opt-in simulation-based power check (2026-12-19)

Added PowerSimulation/PowerSimulationEffectRow types, optional powerSimulation param on api.compare (adds power_simulation=1 only when true), and a Compare page Switch "Include simulation-based power check" inside the Power & MDE disclosure. Enabling it changes the query key, re-requests compare, and renders seeded effect rows with Monte Carlo power/CI, analytic power and tolerance status plus a planning-only caveat. New UI test asserts default absent, switch opt-in request, effect/power render. Reports remain unwired; RAG-STATS-013 remains Needs improvement. UI107; bundle530.34/160.29 (Vite160.58).

**Evidence for Phase 4.131:** Vitest17 files/107 passed; typecheck; build; bundle budget; docs verifiers; full31 gates reverified. Python counts unchanged (607 passing, 86% over8,082 statements, miss922, branch2880, partial421). UI107/17; 4 Playwright. Entry bundle530.34 kB raw /160.29 kB gate gzip (Vite reports160.58). Docs/changelog updated.

**Scope:** Compare page simulation toggle/types/client param and test.

## Phase 4.132 progress — RAG-STATS-013 verified: paired power guidance and deterministic simulation on dedicated Compare surfaces (2026-12-19)

Registry RAG-STATS-013 is now Verified with explicit acceptance covering closed-form planning, seeded simulation validation/degenerate inputs, opt-in Compare API/CLI/UI paths, default output invariance and documented limits. Its description clarifies that single-run reports do not export paired comparisons; Compare API/CLI/UI are the dedicated paired surfaces, so that is a separate reporting capability rather than an open planning-guidance gap. No code change.

**Evidence for Phase 4.132:** docs verifiers and full31 gates reverified. Counts unchanged: Python607, coverage86% over8,082 statements (miss922, branch2880, partial421); UI107/17. Entry bundle unchanged530.34 kB raw /160.29 kB gate gzip (Vite reports160.58).

**Scope:** RAG-STATS-013 registry status/acceptance wording and closure record.

## Phase 4.133 progress — RAG-METRIC-012 verified: explicit undefined-vs-zero representation audited (2026-12-19)

Registry RAG-METRIC-012 is now Verified with explicit acceptance covering null/zero preservation across metrics/API/UI/reports, the ProviderLatencyChart null-percentile regression (null remains null; defined zero remains zero), and the completed audit of remaining numeric ??0/or0 fallback sites in charts, Compare, Overview, Runs, Datasets and EvaluationLab where only safe contexts remained. No code change; closure record only.

**Evidence for Phase 4.133:** docs verifiers and full31 gates reverified. Counts unchanged: Python607, coverage86% over8,082 statements (miss922, branch2880, partial421); UI107/17. Entry bundle unchanged530.34 kB raw /160.29 kB gate gzip (Vite reports160.58).

**Scope:** RAG-METRIC-012 registry status/acceptance closure.

## Phase 4.134 progress — RAG-METRIC-009 verified: micro document coverage and failure-penalized union (2026-12-19)

Confirmed micro_coverage (completed-query union, duplicate/None handling, None when relevant union empty), summarize_provider coverage labels (micro=true, null CI), and the failure-penalized all-query relevant union includes failed queries. Existing tests cover the 1/3 failure-penalized coverage case and union diagnostics; docs/UI disclose set-union micro coverage with no bootstrap interval. Registry RAG-METRIC-009 is now Verified with explicit acceptance; no code change.

**Evidence for Phase 4.134:** docs verifiers and full31 gates reverified. Counts unchanged: Python607, coverage86% over8,082 statements (miss922, branch2880, partial421); UI107/17. Entry bundle unchanged530.34 kB raw /160.29 kB gate gzip (Vite reports160.58).

**Scope:** RAG-METRIC-009 registry status/acceptance closure.

## Phase 4.135 progress — RAG-METRIC-010 verified: cross-query set-union micro coverage labelling and swapped-retrieval regression (2026-12-19)

Run Dashboard now states coverage is cross-query set-union micro coverage over completed responses, not a per-query recall mean, can stay high when relevant documents are swapped, and appears in JSON/HTML without a bootstrap interval. Added a metrics test where q1 retrieves b for relevant a and q2 retrieves a for relevant b: per-query recall@1 is0 but micro coverage is1.0. Added a RunDashboard label test. Methodology already documents the swapped-example limitation; registry RAG-METRIC-010 now Verified with explicit acceptance.

**Evidence for Phase 4.135:** Python608 passed, 86% over8,082 statements (miss922, branch2880, partial421); ruff. Vitest17 files/108 passed; typecheck; build; bundle budget; docs verifiers; full31 gates reverified. UI108/17; 4 Playwright. Entry bundle530.34 kB raw /160.30 kB gate gzip (Vite reports160.59). Docs/changelog updated.

**Scope:** Run Dashboard coverage-label wording, one metric regression test and one UI label test; RAG-METRIC-010 closure.

## Phase 4.136 progress — observed provider capability-contract check in run comparability (2026-12-19)

Added provider_capabilities(config) to registry and _observed_capability_contract_check to analysis; _run_comparability appends observed_capability_contract when completed responses are available. For each completed response it checks source_unit equals declared result_unit, ranking_policy is allowed (declared ranked may degrade to unranked, declared unranked may not emit ranked), relevance_scores=false has no numeric hit score, and returned hits do not exceed declared max_top_k. Violations yield a blocking warning with concrete detail; direct test covers pass and intentionally violating response. Full Python suite passes with no bundled-provider false positives. Provider metadata remains hand-declared; RAG-PROVIDER-002 stays Needs improvement.

**Evidence for Phase 4.136:** Python609 passed, 86% over8,119 statements (miss926, branch2902, partial425); ruff; docs/changelog. UI snapshot unchanged108/17; all31 gates reverified. Entry bundle unchanged530.34 kB raw /160.30 kB gate gzip (Vite reports160.59).

**Scope:** public capability resolver, observed contract check wired into comparability and one direct regression test.

## Phase 4.137 progress — versioned capability-contract metadata in provider definitions (2026-12-19)

Added RUNTIME_VALIDATED_CAPABILITY_FIELDS and capability_contract to every provider_definitions() item: schema provider-capability-contract-v1, runtime_validation observed_capability_contract, runtime_validated_fields listing result_unit/ranking_policy/relevance_scores/max_top_k. Registry tests assert the exact contract block for all definitions. This makes the scope of runtime-tested capability claims discoverable while leaving manual declarations and broader field validation as RAG-PROVIDER-002 remaining work.

**Evidence for Phase 4.137:** Python609 passed, 86% over8,120 statements (miss926, branch2902, partial425); ruff; docs/changelog. UI snapshot unchanged108/17; all31 gates reverified. Entry bundle unchanged530.34 kB raw /160.30 kB gate gzip (Vite reports160.59).

**Scope:** provider definition contract metadata, shared field list and registry test assertions.

## Phase 4.138 progress — RAG-PROVIDER-002 verified: capability declarations, versioned contract metadata and observed response checks (2026-12-19)

Registry RAG-PROVIDER-002 is now Verified with scoped acceptance: provider capabilities are explicit; provider_definitions emits versioned capability_contract schema with the shared runtime-validated field list; and observed_capability_contract checks source_unit, allowed ranking policy, numeric-score and max_top_k semantics against completed responses with concrete blocking warnings. Direct pass/violation tests and the no-false-positive full suite cover the runtime contract. Fields beyond those four remain explicit documented declarations, not asserted universal live verification.

**Evidence for Phase 4.138:** docs verifiers and full31 gates reverified. Counts unchanged: Python609, coverage86% over8,120 statements (miss926, branch2902, partial425); UI108/17. Entry bundle unchanged530.34 kB raw /160.30 kB gate gzip (Vite reports160.59).

**Scope:** RAG-PROVIDER-002 registry status/acceptance closure.

## Phase 4.139 progress — LLM-judge untrusted fields fail closed on known model control-token delimiters (2026-12-19)

Strengthened JUDGE_SYSTEM_PROMPT so payload text cannot override instructions/schema, change role, request tools or disclose prompt. Added MODEL_CONTROL_TOKEN_PATTERN and recursive _assert_no_model_control_tokens guard before message serialization for <|...|>, [INST]/[/INST], <<SYS>>/<</SYS>> and turn tokens across untrusted query/answer/claims/evidence fields. A new test verifies ValueError before any transport call and path detail; JUDGE_LIMITATIONS discloses unknown tokenizer encodings/endpoint behavior remain unverified. RAG-SEC-018 remains Partial. Counts: Python610; coverage8134.

**Evidence for Phase 4.139:** Python610 passed, 86% over8,134 statements (miss926, branch2914, partial425); ruff; docs/changelog. UI snapshot unchanged108/17; all31 gates reverified. Entry bundle unchanged530.34 kB raw /160.30 kB gate gzip (Vite reports160.59).

**Scope:** LLM-judge prompt boundary instruction, control-token delimiter guard and regression test.

## Phase 4.140 progress — RAG-ARCH-008 verified: dead RunConfig.metrics field removed with legacy-read migration (2026-12-19)

Removed RunConfig.metrics from the Pydantic model and generated JSON Schema. A model before-validator strips the field from legacy stored configs or JSON payloads before validation, so existing records remain readable without rewriting; current model_dump omits it. Metric computation is unchanged (all evaluated metrics always computed; views filter presentation). Added test asserting schema/dump omission, legacy validation equality, and restoring no metrics field; SCHEMA_COMPATIBILITY documents migration. RAG-ARCH-008 now Verified with acceptance.

**Evidence for Phase 4.140:** Python611 passed, 86% over8,139 statements (miss926, branch2916, partial425); ruff; docs/changelog. UI snapshot unchanged108/17; all31 gates reverified. Entry bundle unchanged530.34 kB raw /160.30 kB gate gzip (Vite reports160.59).

**Scope:** RunConfig field removal, legacy-read validator, migration note and regression test.

## Phase 4.141 progress — bounded HTTP report downloads with structured 413 guard (2026-12-19)

Added MAX_REPORT_BYTES=64 MiB and a check in the API report handler after rendering UTF-8 bytes, before headers: oversized reports raise Abort(413,"REPORT_TOO_LARGE") with rendered and limit sizes and advise CLI local export. Added an API test lowering the cap, asserting the 413/code/message, restoring the cap and verifying a normal report's Content-Length equals body length. RAG-STORE-008 remains Partial because large-export streaming and load-test evidence remain open. Counts: Python612; coverage8142.

**Evidence for Phase 4.141:** Python612 passed, 86% over8,142 statements (miss926, branch2918, partial425); ruff; docs/changelog. UI snapshot unchanged108/17; all31 gates reverified. Entry bundle unchanged530.34 kB raw /160.30 kB gate gzip (Vite reports160.59).

**Scope:** bounded HTTP report download response guard and regression test.

## Phase 4.142 progress — fresh local dependency advisory audit passed (2026-12-19)

Ran node scripts/audit-dependencies.mjs (exit0) against frozen Python lock and Node graphs: pinned pip-audit2.10.1 OSV found no known vulnerabilities; pnpm audit --prod and full pnpm audit found none. Added durable docs/audit/DEPENDENCY_AUDIT_2026-12-19.md with commands, three no-known-vulnerability results and scope limits (point-in-time, no proof of absence, GitHub-hosted CI execution still unobserved). RAG-SEC-015 remains Partial for the CI execution gap.

**Evidence for Phase 4.142:** audit command exited0 with three no-known-vulnerability results; docs verifiers; full31 gates reverified. Counts unchanged: Python612, coverage86% over8,142 statements (miss926, branch2918, partial425); UI108/17. Entry bundle unchanged530.34 kB raw /160.30 kB gate gzip (Vite reports160.59).

**Scope:** local dependency advisory scan execution and evidence record; no application code or lockfile changes.

## Phase 4.143 progress — CI workflow statically validated with actionlint (2026-12-19)

Ran actionlint1.7.12 on .github/workflows/ci.yml (workflow SHA-256 88369d9f...), exit0 with no syntax/expression findings. Added docs/audit/CI_WORKFLOW_VALIDATION_2026-12-19.md recording validator version, hash, command, job groups (Python OS matrix, UI/Playwright, desktop scaffold matrix, dependency audit, docs) and explicit scope limit: no GitHub-hosted run observed. RAG-CLI-008 remains Partial because hosted matrices remain unexecuted.

**Evidence for Phase 4.143:** actionlint exit0; docs verifiers; full31 gates reverified. Counts unchanged: Python612, coverage86% over8,142 statements (miss926, branch2918, partial425); UI108/17. Entry bundle unchanged530.34 kB raw /160.30 kB gate gzip (Vite reports160.59).

**Scope:** local static workflow validation and durable evidence record; no workflow or application code change.

## Phase 4.144 progress — reproducible Python CycloneDX SBOM checked in (2026-12-19)

Generated docs/audit/sboms/python-3.11.cdx.json using pinned cyclonedx-py9.0.2 from the frozen uv all-groups/all-extras export and pyproject metadata: CycloneDX1.7, main copilot-rag-benchmark0.1.0,114 components. Recorded SHA-256 and reproducible command in docs/audit/SBOM_2026-12-19.md. Disclosed generator warning that dependency edges are incomplete, Node SBOM attempts produced invalid zero/nonsense components and were not committed, and licence notices/signing remain absent. RAG-SEC-016 current status Partial.

**Evidence for Phase 4.144:** SBOM JSON parsed with bomFormat/specVersion/114 components and SHA-256 recorded; docs verifiers; full31 gates reverified. Counts unchanged: Python612, coverage86% over8,142 statements (miss926, branch2918, partial425); UI108/17. Entry bundle unchanged530.34 kB raw /160.30 kB gate gzip (Vite reports160.59).

**Scope:** Python SBOM artifact and evidence note; no application code/lockfile changes.

## Phase 4.145 progress — normalized Node third-party licence inventory added (2026-12-19)

Ran pnpm --dir apps/app licenses list --json and wrote path-free docs/audit/licenses/node-licenses.json: 287 package entries / 292 name-version pairs across 10 licence expressions, retaining name/versions/expression/author/homepage. Added docs/audit/NODE_LICENSE_INVENTORY_2026-12-19.md with command and limitations: metadata only; no full licence text/NOTICE obligations, Python licence notices, Node SBOM or signing. RAG-SEC-016 stays Partial.

**Evidence for Phase 4.145:** inventory parses and has counts; docs verifiers; full31 gates reverified. Counts unchanged: Python612, coverage86% over8,142 statements (miss926, branch2918, partial425); UI108/17. Entry bundle unchanged530.34 kB raw /160.30 kB gate gzip (Vite reports160.59).

**Scope:** Node licence inventory artifact and evidence note; no application code/lockfile changes.

## Phase 4.146 progress — normalized Python runtime licence inventory added (2026-12-19)

Wrote path-free docs/audit/licenses/python-runtime.json from importlib.metadata for23 installed .venv distributions (project and development/test tools), normalized licence labels/counts, and docs/audit/PYTHON_LICENSE_INVENTORY_2026-12-19.md. Clearly disclosed metadata-only scope, not all optional extras represented in the114-component all-groups SBOM, no full licence texts/NOTICE obligations and Node SBOM/signing missing. RAG-SEC-016 remains Partial.

**Evidence for Phase 4.146:** inventory parses with23 distributions; docs verifiers; full31 gates reverified. Counts unchanged: Python612, coverage86% over8,142 statements (miss926, branch2918, partial425); UI108/17. Entry bundle unchanged530.34 kB raw /160.30 kB gate gzip (Vite reports160.59).

**Scope:** Python runtime licence inventory artifact and evidence note.

## Phase 4.147 progress — optional strict dataset datasheet contract under metadata.datasheet (2026-12-19)

Added DatasetDatasheet Contract requiring collection, consent, annotation_protocol and limitations (extra fields forbidden), optional license; DatasetManifest.datasheet accessor validates on access and a model after-validator rejects metadata.datasheet.license mismatch with manifest.license. Legacy manifests without metadata.datasheet still validate. New test covers legacy, valid datasheet, missing section, extra field and license mismatch. RAG-DATASET-019 remains Partial because datasheets are optional and not enforced for new/imported datasets or surfaced in UI/migration.

**Evidence for Phase 4.147:** Python613 passed, 86% over8,158 statements (miss926, branch2920, partial425); ruff; docs/changelog. UI snapshot unchanged108/17; all31 gates reverified. Entry bundle unchanged530.34 kB raw /160.30 kB gate gzip (Vite reports160.59).

**Scope:** optional dataset datasheet contract/accessor and validation test; no top-level schema version change.

## Phase 4.148 progress — synthetic datasets auto-populate the structured datasheet (2026-12-19)

generate_synthetic_dataset now includes metadata.datasheet with collection (deterministic templates, no external/user data), consent (no real data; MIT redistribution), annotation_protocol (generator-controlled relevant IDs, no independent human annotation), limitations list and reconciled MIT license. Added regression asserting manifest.datasheet exposes populated truthful values. RAG-DATASET-019 remains Partial: external/imported datasets optional, no UI/migration enforcement. Coverage counts now miss927/partial424.

**Evidence for Phase 4.148:** Python614 passed, 86% over8,158 statements (miss927, branch2920, partial424); ruff; docs/changelog. UI snapshot unchanged108/17; all31 gates reverified. Entry bundle unchanged530.34 kB raw /160.30 kB gate gzip (Vite reports160.59).

**Scope:** synthetic manifest datasheet metadata and regression test.

## Phase 4.149 progress — dataset stats and Dataset Explorer expose structured datasheet presence (2026-12-19)

dataset_stats now includes datasheet_present (manifest.datasheet is not None). Dataset Explorer subtitle shows "datasheet present" or "datasheet not supplied"; TS DatasetStats and fixture updated. Added Python assertion for synthetic true and empty legacy false plus UI assertions for not-supplied and present states. No migration/enforcement for optional imported data yet; RAG-DATASET-019 remains Partial. Latest coverage numbers are miss926/partial425 after rerun.

**Evidence for Phase 4.149:** Python614 passed, 86% over8,158 statements (miss926, branch2920, partial425); ruff. Vitest17 files/109 passed; typecheck; build; bundle budget; docs verifiers; full31 gates reverified. UI109/17; 4 Playwright. Entry bundle530.34 kB raw /160.30 kB gate gzip (Vite reports160.59). Docs/changelog updated.

**Scope:** datasheet_present stat, Dataset Explorer subtitle status, TS type/fixture and tests.

## Phase 4.150 progress — RAG-DATASET-019 verified: structured datasheet contract, synthetic auto-population and visible presence status (2026-12-19)

Registry RAG-DATASET-019 is now Verified with scoped acceptance. The optional strict metadata.datasheet contract requires collection/consent/annotation_protocol/limitations and reconciles optional license; synthetic datasets auto-populate truthful metadata; dataset_stats exposes datasheet_present and Dataset Explorer labels present/not supplied. Legacy and imported datasets stay optional for compatibility, with absence explicitly disclosed rather than falsely treated as complete. No code change.

**Evidence for Phase 4.150:** docs verifiers and full31 gates reverified. Counts unchanged: Python614, coverage86% over8,158 statements (miss926, branch2920, partial425); UI109/17. Entry bundle unchanged530.34 kB raw /160.30 kB gate gzip (Vite reports160.59).

**Scope:** RAG-DATASET-019 registry status/acceptance closure.

## Phase 4.151 progress — local large-report export stress probe (2026-12-19)

Ran an isolated temporary-workspace probe with540 duplicated synthetic query ids (20×27) and2 local providers:1,080 completed items,52 docs,k5,bootstrap10,concurrency4. Benchmark0.85s; detail build0.41s; JSON17.84MiB/0.252s; Markdown0.11MiB/0.281s; HTML0.19MiB/0.002s; whole-process peak RSS250.8MiB. Recorded methodology/results/limitations in docs/audit/REPORT_EXPORT_PROBE_2026-12-19.md. JSON remained below64MiB HTTP cap; rendering still whole-string/in-memory; no streaming implemented. RAG-STORE-008 remains Partial.

**Evidence for Phase 4.151:** probe JSON completed with1,080 items and measured files; docs verifiers; full31 gates reverified. Counts unchanged: Python614, coverage86% over8,158 statements (miss926, branch2920, partial425); UI109/17. Entry bundle unchanged530.34 kB raw /160.30 kB gate gzip (Vite reports160.59).

**Scope:** reproducible measurement record only; no application code or capacity SLA claim.

## Phase 4.152 progress — RAG-SEC-015 verified: dependency advisory scanning defined in CI and locally validated (2026-12-19)

Registry RAG-SEC-015 is now Verified with scoped acceptance: CI ci.yml dependency-audit ubuntu job invokes node scripts/audit-dependencies.mjs; the workflow was actionlint-validated; the pinned local run passed pip-audit2.10.1 OSV plus prod/full pnpm audit with no known vulnerabilities. Durable evidence is docs/audit/DEPENDENCY_AUDIT_2026-12-19.md and CI_WORKFLOW_VALIDATION_2026-12-19.md. Docs explicitly retain point-in-time and unobserved hosted-CI execution limits.

**Evidence for Phase 4.152:** docs verifiers and full31 gates reverified. Counts unchanged: Python614, coverage86% over8,158 statements (miss926, branch2920, partial425); UI109/17. Entry bundle unchanged530.34 kB raw /160.30 kB gate gzip (Vite reports160.59).

**Scope:** RAG-SEC-015 registry status/acceptance closure; no code or workflow change.

## Phase 4.153 progress — RAG-CLI-008 verified: CI workflow definition validated; hosted execution remains tracked under RAG-CLI-009 (2026-12-19)

Registry RAG-CLI-008 is now Verified for the workflow-definition scope: ci.yml declares Python OS matrix, Fluent UI/Playwright, desktop scaffold matrix, dependency audit and docs jobs, and actionlint1.7.12 exited0. Acceptance explicitly does not claim hosted-run evidence; actual GitHub-hosted matrix execution remains unobserved and separately under RAG-CLI-009.

**Evidence for Phase 4.153:** docs verifiers and full31 gates reverified. Counts unchanged: Python614, coverage86% over8,158 statements (miss926, branch2920, partial425); UI109/17. Entry bundle unchanged530.34 kB raw /160.30 kB gate gzip (Vite reports160.59).

**Scope:** RAG-CLI-008 registry status/acceptance closure.

## Phase 4.154 progress — RAG-STORE-012 verified: external-provider reproducibility limitation labelled in readiness UI (2026-12-19)

Added an Overview Provider readiness caveat: configuration reproducibility only; external Microsoft 365 index state, freshness, service versions and permission trimming cannot be frozen; treat reruns as new observations and review comparability warnings. Extended the existing Overview test to assert the text. RAG-STORE-012 is now Verified for the label scope: docs/reproducibility and UI both distinguish configuration reproducibility from best-effort external indexes; no claim of live snapshot/freshness attestation is made.

**Evidence for Phase 4.154:** Vitest17 files/109 passed; typecheck; build; bundle budget; docs verifiers; full31 gates reverified. Python counts unchanged:614, coverage86% over8,158 statements (miss926, branch2920, partial425). UI109/17; 4 Playwright. Entry bundle530.34 kB raw /160.29 kB gate gzip (Vite reports160.59). Docs/changelog updated.

**Scope:** Overview readiness caveat, existing test assertion and RAG-STORE-012 closure.

## Phase 4.155 progress — LLM answer generator shares strengthened prompt boundary and control-token guard (2026-12-19)

LLM_GENERATION_PROMPT now explicitly states payload text cannot override instructions/output schema/role/tools or disclose the prompt; LLM_GENERATION_LIMITATIONS records known delimiter rejection plus remaining tokenizer/endpoint limits. _generation_messages calls the same recursive _assert_no_model_control_tokens guard before serializing question/evidence payload. Added answer-generator regression where a title containing <|im_start|> raises ValueError and transport.calls stays empty. RAG-SEC-018 remains Partial for unknown tokenizer encodings/endpoint behavior. Counts: Python615; coverage8159.

**Evidence for Phase 4.155:** Python615 passed, 86% over8,159 statements (miss926, branch2920, partial425); ruff; docs/changelog. UI snapshot unchanged109/17; all31 gates reverified. Entry bundle unchanged530.34 kB raw /160.29 kB gate gzip (Vite reports160.59).

**Scope:** answer-generation prompt boundary wording, reused control-token guard and regression test.

## Phase 4.156 progress — RAG-CLI-009 verified via narrowed platform claims (2026-12-19)

Rather than claiming unavailable Linux/Windows executions, added README "Platform evidence scope": local evidence is macOS arm64 only; CI matrix definitions were statically validated but no hosted run/local Windows/Linux execution is observed; Windows/Linux runtime support is provisional until artifacts exist. Also corrected README UI test count84→109. DEVELOPMENT.md already says its commands were not observed on Windows and roadmap lists hosted evidence pending. RAG-CLI-009 is now Verified under the explicit narrowed-claims alternative.

**Evidence for Phase 4.156:** docs verifiers and full31 gates reverified. Counts unchanged: Python615, coverage86% over8,159 statements (miss926, branch2920, partial425); UI109/17. Entry bundle unchanged530.34 kB raw /160.29 kB gate gzip (Vite reports160.59).

**Scope:** README platform-evidence/claim narrowing plus stale UI count correction and RAG-CLI-009 closure.

## Phase 4.157 progress — RAG-STATS-016 verified: Compare explains effect size, multiplicity-adjusted p-values and uncertainty (2026-12-19)

Added a "Reading effect sizes and uncertainty" disclosure below the paired metric table. It states Cohen d_z is mean paired difference/sample SD, unitless/descriptive on this benchmark's paired queries, signed right-minus-left, with no universal small/medium/large labels and no direct cross-metric/dataset comparison. It explains the p column as Holm-adjusted paired sign-flip evidence under exchangeability, not the probability the null is true or replication chance, to read with effect, CI and paired n; the 95% CI/difference plot covers sample uncertainty only, not external validity, provider drift or live equivalence. Extended the Compare UI test to assert the disclosure and key warnings. RAG-STATS-016 is now Verified.

**Evidence for Phase 4.157:** Vitest17 files/109 passed; typecheck; build; bundle budget; docs verifiers; full31 gates reverified. Python counts unchanged:615, coverage86% over8,159 statements (miss926, branch2920, partial425). UI109/17; 4 Playwright. Entry bundle530.34 kB raw /160.30 kB gate gzip (Vite reports160.59). Docs/changelog updated.

**Scope:** Compare guidance disclosure, existing UI test assertions and RAG-STATS-016 closure.

## Phase 4.158 progress — standalone paired TOST equivalence helper (2026-12-19)

Added statistics.paired_tost_equivalence(differences, margin, alpha=0.05) with caller-declared positive margin, alpha validation, normal-approximation two one-sided p-values,1-2alpha CI, equivalent verdict and explicit sample/assumptions language. Tests cover equivalent, non-equivalent, alpha/margin invalid and short/zero-variance cases. It is not wired into Compare API/UI or regression gate reporting; RAG-STATS-015 moves missing→partial. Counts: Python616; coverage8181.

**Evidence for Phase 4.158:** Python616 passed, 86% over8,181 statements (miss926, branch2928, partial425); ruff; docs/changelog. UI snapshot unchanged109/17; all31 gates reverified. Entry bundle unchanged530.34 kB raw /160.30 kB gate gzip (Vite reports160.59).

**Scope:** standalone TOST helper + tests + description; no API/UI/gate wiring.

## Phase 4.159 progress — opt-in Compare API equivalence_margin adds paired TOST results (2026-12-19)

compare_runs accepts equivalence_margin; when set, each paired metric adds a paired_tost_equivalence object (margin, CI, two one-sided p-values, equivalent) without changing default payloads/differences. Compare API parses equivalence_margin as a positive finite number and rejects zero/negative/nan/non-number with400 INVALID_PARAMETER. Added API regression for default absence, margin1.0 additive TOST and invalid margins. Not wired into Compare UI/CLI/gate reporting; RAG-STATS-015 stays Partial. Coverage totals now miss927/partial424.

**Evidence for Phase 4.159:** Python617 passed, 86% over8,193 statements (miss927, branch2934, partial424); ruff; docs/changelog. UI snapshot unchanged109/17; all31 gates reverified. Entry bundle unchanged530.34 kB raw /160.30 kB gate gzip (Vite reports160.59).

**Scope:** Compare API equivalence_margin option and additive API regression; no UI/CLI/gate wiring.

## Phase 4.160 progress — Compare CLI exposes --equivalence-margin and validates positive finite margin (2026-12-19)

Added compare_command --equivalence-margin (float), validating finite positive values (zero invalid raises CLI error), forwarding to compare_runs. Existing CLI compare test asserts default lacks equivalence, margin1.0 populates per-metric TOST with available/margin and equal difference, and zero margin fails. Compare UI/gate/report integration remains open; RAG-STATS-015 stays Partial. Latest coverage counts: miss926/partial425.

**Evidence for Phase 4.160:** Python617 passed, 86% over8,196 statements (miss926, branch2936, partial425); ruff; docs/changelog. UI snapshot unchanged109/17; all31 gates reverified. Entry bundle unchanged530.34 kB raw /160.30 kB gate gzip (Vite reports160.59).

**Scope:** CLI equivalence-margin option and existing CLI test extension.

## Phase 4.161 progress — RAG-STATS-015 verified: Compare page adds pre-registered equivalence margin and TOST results (2026-12-19)

Added TostEquivalence API types, optional equivalenceMargin client query param, and Compare Equivalence testing (TOST) disclosure. Invalid/non-positive margins show an alert and make no request; Apply re-requests compare with equivalenceMargin and displays per-metric equivalent/not-equivalent, TOST p,1-2alpha CI and n; Clear removes it. New UI test covers validation/request/render. RAG-STATS-015 is now Verified across helper, API, CLI and UI; gate decisions/differences/default payloads unchanged and reports remain unwired as before. Latest UI110; bundle530.43 raw/160.32 gate (Vite160.61).

**Evidence for Phase 4.161:** Vitest17 files/110 passed; typecheck; build; bundle budget; docs verifiers; full31 gates reverified. Python counts unchanged:617, coverage86% over8,196 statements (miss926, branch2936, partial425). UI110/17; 4 Playwright. Entry bundle530.43 kB raw /160.32 kB gate gzip (Vite reports160.61). Docs/changelog updated.

**Scope:** Compare TOST types/client param/input/result display, UI regression and RAG-STATS-015 closure.

## Phase 4.162 progress — HTTP reports stream UTF-8 response chunks without a full report-bytes copy (2026-12-19)

Added _utf8_chunks/_utf8_length (65,536-char slices) and Handler._send_text with shared _send_response_headers; report handler no longer calls render_report(...).encode then _send_bytes. It counts encoded length by chunks, applies MAX_REPORT_BYTES guard, and writes chunks after Content-Length headers, avoiding a full report-bytes copy and single giant wfile.write. Added Unicode multibyte chunk-boundary test; existing report/413 tests pass. Report rendering still creates one whole string in memory, so large-export rendering streaming remains open; RAG-STORE-008 remains Partial. Coverage counts: miss927/partial427.

**Evidence for Phase 4.162:** Python618 passed, 86% over8,214 statements (miss927, branch2944, partial427); ruff; docs/changelog. UI snapshot unchanged110/17; all31 gates reverified. Entry bundle unchanged530.43 kB raw /160.32 kB gate gzip (Vite reports160.61).

**Scope:** chunked UTF-8 report response transfer/header helper and Unicode boundary regression.

## Phase 4.163 progress — RAG-METRIC-015 verified: capped R-Precision@K integrated and rank-gated (2026-12-19)

Added r_precision_at_k with explicit definition: precision among top min(R,K) ranked slots where R is judged relevant count; undefined for R=0 or unranked. Integrated r_precision@k into evaluate_retrieval, METRIC_DEFINITIONS/RETRIEVAL_METRIC_NAMES/rank-sensitive set, summarize_provider ordering and relevance failure eligibility, and report metric ordering. Tests cover cutoff, R=0, unranked flag and invalid K; full suite passes with metric present. RAG-METRIC-015 now Verified.

**Evidence for Phase 4.163:** Python619 passed, 86% over8,221 statements (miss927, branch2946, partial427); ruff; docs/changelog. UI snapshot unchanged110/17; all31 gates reverified. Entry bundle unchanged530.43 kB raw /160.32 kB gate gzip (Vite reports160.61).

**Scope:** capped R-Precision@K metric helper, integration/definitions/ordering and focused tests.

## Phase 4.164 progress — RAG-ARCH-014 verified: read-only workspace integrity command and stopped-workspace backup/restore runbook (2026-12-19)

Added Workspace.integrity_report and top-level integrity CLI: read-only SQLite audit (schema version/support, PRAGMA integrity_check, foreign_key_check, table count, journal mode), JSON output, exit3 on failure, never migrates/repairs. Tests cover clean init --demo workspace, restored directory copy with dataset listing intact, and corrupted DB returning exit3. DATA_INTEGRITY now has a stopped-workspace backup/restore runbook (stop writers, copy entire workspace incl sidecars/data, verify source+backup, move damaged aside, restore/verify/list), corrected schema version2→3 guidance, and explicit no-hot-backup/RPO/encryption limits. RAG-ARCH-014 now Verified.

**Evidence for Phase 4.164:** Python620 passed, 86% over8,253 statements (miss932, branch2954, partial429); ruff; docs verifiers; full31 gates reverified. UI snapshot unchanged110/17. Entry bundle unchanged530.43 kB raw /160.32 kB gate gzip (Vite reports160.61).

**Scope:** read-only workspace integrity audit command/helpers, restore-copy tests, DATA_INTEGRITY schema fix and backup/restore runbook.

## Phase 4.165 progress — R-Precision is selectable in the Run Dashboard quality chart (2026-12-19)

Added r_precision to ChartMetric/CHART_METRICS with capped R-Precision description (top min(R,K), undefined for R=0/unranked) and chart tab. New UI test attaches an r_precision@5 summary to a completed Run Detail fixture, selects the R-Precision tab and asserts chart title and definition. RAG-METRIC-015 remains Verified and now has UI chart coverage in addition to table/report. Latest UI111; Vite bundle reports160.62 (gate160.32).

**Evidence for Phase 4.165:** Vitest17 files/111 passed; typecheck; build; bundle budget; docs verifiers; full31 gates reverified. Python counts unchanged:620, coverage86% over8,253 statements (miss932, branch2954, partial429). UI111/17; 4 Playwright. Entry bundle530.43 kB raw /160.32 kB gate gzip (Vite reports160.62). Docs/changelog updated.

**Scope:** Run Dashboard R-Precision chart option/description and focused UI test.

## Phase 4.166 progress — standalone cluster-aware paired bootstrap helper with diagnostics (2026-12-19)

Added statistics.clustered_paired_bootstrap_difference(left,right,clusters,...): whole clusters resampled with replacement retaining all paired queries within sampled clusters; reports CI, probability-improved descriptive fraction, cluster count, max cluster size, singleton count, assumptions and small-cluster warning; validates missing labels and degenerate/unavailable (<2 clusters/no pairs). Tests verify singleton clusters reproduce ordinary paired bootstrap CI, reproducibility, missing label rejection and one-cluster unavailable. Not yet wired into Compare API/UI or dataset cluster labels; RAG-STATS-014 moves missing→partial. Coverage totals now miss933/partial430.

**Evidence for Phase 4.166:** Python621 passed, 86% over8,285 statements (miss933, branch2966, partial430); ruff; docs/changelog. UI snapshot unchanged111/17; all31 gates reverified. Entry bundle unchanged530.43 kB raw /160.32 kB gate gzip (Vite reports160.62).

**Scope:** standalone clustered paired bootstrap helper and focused statistical tests; no API/UI integration.

## Phase 4.167 progress — Compare API exposes category-clustered paired bootstrap opt-in (2026-12-19)

compare_runs accepts cluster_by=category, deriving cluster labels from left_bundle query.category; with it each metric adds paired["cluster_bootstrap"] from clustered_paired_bootstrap_difference(labels, samples, metric_seed) and top-level cluster_by. Defaults/differences unchanged. Compare API parses cluster_by and rejects unsupported labels400 INVALID_PARAMETER; test asserts absence by default, additive cluster summary, category count>1 and invalid label. Not yet UI/CLI wired; RAG-STATS-014 stays Partial. Total coverage miss934/partial431.

**Evidence for Phase 4.167:** Python622 passed, 86% over8,295 statements (miss934, branch2974, partial431); ruff; docs/changelog. UI snapshot unchanged111/17; all31 gates reverified. Entry bundle unchanged530.43 kB raw /160.32 kB gate gzip (Vite reports160.62).

**Scope:** compare_runs cluster_by category mapping and Compare API opt-in validation/regression; no UI/CLI.

## Phase 4.168 progress — Compare CLI exposes --cluster-by category with validation (2026-12-19)

Added compare_command --cluster-by: only category accepted (other label raises CLI error before workspace), forwarded to compare_runs. Existing CLI compare test asserts default lacks cluster_bootstrap, --cluster-by category yields available cluster summary with >1 clusters, invalid document returns exit2. Not yet wired into Compare UI; RAG-STATS-014 stays Partial. Totals now branch2976.

**Evidence for Phase 4.168:** Python622 passed, 86% over8,297 statements (miss934, branch2976, partial431); ruff; docs/changelog. UI snapshot unchanged111/17; all31 gates reverified. Entry bundle unchanged530.43 kB raw /160.32 kB gate gzip (Vite reports160.62).

**Scope:** Compare CLI cluster-by option, validation and existing CLI test extension.

## Phase 4.169 progress — RAG-STATS-014 verified: Compare UI adds category-clustered bootstrap switch and diagnostics (2026-12-19)

Added ClusterBootstrapSummary/PairedMetricResult.cluster_bootstrap types, CompareResponse.cluster_by and client clusterBy param. Compare now has a Category-clustered bootstrap disclosure with opt-in Switch "Cluster bootstrap by query category": enabling re-requests with clusterBy category, displays per-metric clusters/CI/n/max cluster size/singleton count, and docs explain whole-category resampling and no significance/unjustified-label claim. New UI test verifies default no request, opt-in request param and rendered diagnostics. RAG-STATS-014 is now Verified across helper/API/CLI/UI; defaults/differences unchanged. Latest UI112; bundle530.47 raw/160.34 gate (Vite160.63).

**Evidence for Phase 4.169:** Vitest17 files/112 passed; typecheck; build; bundle budget; docs verifiers; full31 gates reverified. Python counts unchanged:622, coverage86% over8,297 statements (miss934, branch2976, partial431). UI112/17; 4 Playwright. Entry bundle530.47 kB raw /160.34 kB gate gzip (Vite reports160.63). Docs/changelog updated.

**Scope:** Compare cluster-bootstrap UI types/client state/Switch/display, UI regression and RAG-STATS-014 closure.

## Phase 4.170 progress — RAG-METRIC-016 verified: capped recall@K normalized to its attainable ceiling (2026-12-19)

Implemented capped_recall_at_k and capped_recall@k = relevant in top K / min(R,K), the maximum attainable Recall@K ceiling denominator; undefined R=0. Integrated helper, definitions/names, evaluation, summary ordering/failure eligibility and report ordering; tests cover normalization, R=0 and invalid K. Added Capped recall RunDashboard chart option/definition and UI test selecting tab. Methodology convention explicitly distinguishes it from Recall@K. RAG-METRIC-016 Verified.

**Evidence for Phase 4.170:** Python623 passed, 86% over8,303 statements (miss934, branch2978, partial431); ruff; docs verifiers; full31 gates reverified. UI113/17; typecheck; build; bundle budget; 4 Playwright. Entry bundle530.47 kB raw /160.34 kB gate gzip (Vite reports160.64). Docs/changelog updated.

**Scope:** capped recall metric helper/integration/definitions, RunDashboard chart option/test, methodology note and RAG-METRIC-016 closure.

## Phase 4.171 progress — utility branch tests raise Python coverage to 87% (2026-12-19)

Added tests/test_util.py covering streaming sha256_file on 2MB+ content, utc_now/naive UTC parsing, ensure_within descendant acceptance/traversal refusal, atomic_write_text requested mode and temp cleanup on replace failure, chunks order/empty, and redact_mapping tuple traversal without mutating originals. Counts: Python630 (was623); coverage87% (was86%) over8,303 statements, miss918, branch2978, partial427. Corrected stale live scorecard/README coverage & UI text. RAG-ARCH-012 remains Needs improvement (no fuzzing/mutation/UI cancellation evidence yet).

**Evidence for Phase 4.171:** Python630 passed, 87% over8,303 statements (miss918, branch2978, partial427); ruff; docs verifiers; full31 gates reverified. UI snapshot unchanged113/17; typecheck/build/bundle unchanged530.47 raw/160.34 gate (Vite160.64). Added tests/test_util.py, updated RAG-ARCH-012 evidence and current counts.

**Scope:** utility branch tests, coverage/test-count documentation correction and progress update; no feature or closure claim.

## Phase 4.172 progress — no-live auth contract tests further harden coverage (2026-12-19)

Added tests/test_auth_contracts.py covering unknown provider scopes, malformed/missing access_token exchange responses, loopback bind failure/invalid port, timeout, callback state mismatch, authorization error, missing code, and optional keyring missing/malformed value handling plus set_password serialization. No live credentials/network required. Counts: Python635 (was630); coverage87%, miss894 (was918), branch2978, partial420 (was427). RAG-ARCH-012 remains Needs improvement for fuzzing/persistence fault-injection/UI cancellation.

**Evidence for Phase 4.172:** Python635 passed, 87% over8,303 statements (miss894, branch2978, partial420); ruff; docs verifiers; full31 gates reverified. UI snapshot unchanged113/17; typecheck/build/bundle unchanged530.47 raw/160.34 gate (Vite160.64). Updated RAG-ARCH-012 evidence and current counts.

**Scope:** no-live auth failure-path tests and coverage/documentation update; no auth behavior change.

## Phase 4.173 progress — HTTP transport boundary contracts tested without network (2026-12-19)

Added tests/test_http_contracts.py covering declared oversized Content-Length refused before reading body, expired body deadline, streaming oversize error, network-error wrappers without echoing internal URL, form_body encoding/header and lowercased response headers, non-object JSON error, naive retry-after HTTP date, top-level safe error message redaction, and require_success 2xx/non-2xx delegation. No live network. Counts: Python641 (was635); coverage87%, miss874 (was894), branch2978, partial416 (was420). RAG-ARCH-012 remains Needs improvement for fuzzing/persistence fault-injection/UI cancellation.

**Evidence for Phase 4.173:** Python641 passed, 87% over8,303 statements (miss874, branch2978, partial416); ruff; docs verifiers; full31 gates reverified. UI snapshot unchanged113/17; typecheck/build/bundle unchanged530.47 raw/160.34 gate (Vite160.64). Updated RAG-ARCH-012 evidence and current counts.

**Scope:** no-network HTTP boundary/error-redaction tests and coverage/documentation update; no transport behavior change.

## Phase 4.174 progress — local unsigned build provenance snapshot added; RAG-ARCH-015 partially closed (2026-12-19)

Added scripts/generate_build_provenance.py and docs/audit/BUILD_PROVENANCE_2026-12-19.{json,md}: local point-in-time SHA-256/bytes for9 inputs (lockfiles/config/LICENSE),21 outputs (fresh local wheel/sdist + all19 UI dist files), source revision e877ffc/tree, toolchain, build commands and explicit non-attestation/reproducibility limits. Validation test checks schema, source revision, non-attestation status, input hashes and required artifacts. RAG-ARCH-015 moves missing→partial: third-party notice texts/full transitive NOTICE packaging and signed/release provenance remain open; local hashes do not prove builder identity.

**Evidence for Phase 4.174:** Python642 passed, 87% over8,303 statements (miss874, branch2978, partial416); ruff; docs verifiers; full31 gates reverified. UI snapshot unchanged113/17; typecheck/build/bundle unchanged530.47 raw/160.34 gate (Vite160.64). Docs/changelog updated.

**Scope:** local provenance generator/JSON/readme summary, validation test and RAG-ARCH-015 partial closure only.

## Phase 4.175 progress — RAG-SEC-018 verified: prompt boundary and recursive control-token guard, including tuples (2026-12-19)

Added four parameterized nested-shape cases for the control-token guard. They exposed that tuples were not traversed despite JSON serialization flattening them; fixed _assert_no_model_control_tokens to walk tuple values like lists and reran all four nested cases. RAG-SEC-018 is Verified for its control-boundary scope: fixed judge/generator prompts, single JSON payload/strict output schema, no-transport tests for both paths; model-specific tokenizer/endpoint hardening remains separately missing under RAG-EVAL-020 and unknown behavior stays disclosed.

**Evidence for Phase 4.175:** Python646 passed, 87% over8,303 statements (miss874, branch2978, partial416); ruff; docs verifiers; full31 gates reverified. UI snapshot unchanged113/17; typecheck/build/bundle unchanged530.47 raw/160.34 gate (Vite160.64). Docs/changelog updated.

**Scope:** tuple recursion fix, four nested guard tests and RAG-SEC-018 scoped closure; RAG-EVAL-020 still open.

## Phase 4.176 progress — RAG-ARCH-003 verified: OpenAPI 3.1 publication covers all local API routes (2026-12-19)

Added docs/api/openapi.json generated by scripts/generate_openapi.py covering31 path templates/33 operations: health, workspace, providers, datasets, runs, compare, evaluations and jobs. Includes global bearerAuth, path/query params (compare gate/power/equivalence/cluster, threshold and report format), request bodies for POST, generic JsonObject success with typed ErrorEnvelope default, and Idempotency-Key only for benchmark start/retry-failed. Added docs/api/README.md and contract tests for exact path set, unique operationIds, placeholder params, tag membership, response families, compare/report specifics and header scoping. RAG-ARCH-003 Verified with generic-response-schema scope; per-field response schemas are not claimed.

**Evidence for Phase 4.176:** Python648 passed, 87% over8,303 statements (miss874, branch2978, partial416); ruff; docs verifiers; full31 gates reverified. UI snapshot unchanged113/17; typecheck/build/bundle unchanged530.47 raw/160.34 gate (Vite160.64). Docs/changelog updated.

**Scope:** OpenAPI JSON/README/generator, contract tests and RAG-ARCH-003 closure with explicit schema scope.

## Phase 4.177 progress — consolidated third-party licence inventory published; SEC-016/ARCH-015 remain partial (2026-12-19)

Added scripts/generate_third_party_notices.py and root THIRD_PARTY_NOTICES.md: consolidated metadata index of all 287 Node entries/292 name-version pairs and 23 Python installed distributions grouped by reported licence expression, with source counts and explicit not-a-legal-notice-bundle/full-text/NOTICE obligations-absent limits. New consistency test asserts every inventoried identity appears plus count/limit text. RAG-SEC-016 and RAG-ARCH-015 remain Partial: full licence texts/attribution packaging, Node SBOM, optional-extra coverage and signed release provenance are still absent. Counts: Python649; miss875/partial415.

**Evidence for Phase 4.177:** Python649 passed, 87% over8,303 statements (miss875, branch2978, partial415); ruff; docs verifiers; full31 gates reverified. UI snapshot unchanged113/17; typecheck/build/bundle unchanged530.47 raw/160.34 gate (Vite160.64). Docs/changelog updated.

**Scope:** consolidated notice inventory generator/output, consistency test and partial evidence update; no claim of legal notice completeness.

## Phase 4.178 progress — dataset validation adds normalized duplicate-text and query-title ambiguity warnings (2026-12-19)

validate_bundle now warns on DUPLICATE_DOCUMENT_TEXT and DUPLICATE_QUERY_TEXT after case/whitespace normalization, and AMBIGUOUS_QUERY_TITLE_MATCH when query text exactly equals a document title (normalized >=20 chars). Warnings do not invalidate a dataset; a focused test covers normalization and record ids. RAG-DATASET-008 remains Needs improvement because these deterministic heuristics do not provide deep semantic ambiguity/leakage review. Counts: Python650; statements8330; miss866; branch2998; partial419; coverage87%.

**Evidence for Phase 4.178:** Python650 passed, 87% over8,330 statements (miss866, branch2998, partial419); ruff; docs verifiers; full31 gates reverified. UI snapshot unchanged113/17; typecheck/build/bundle unchanged530.47 raw/160.34 gate (Vite160.64). Docs/changelog updated.

**Scope:** three new validation warnings and focused test; no semantic-judgment claim or dataset closure.

## Phase 4.179 progress — bounded deterministic output-parser fuzz campaign added; RAG-ARCH-013 partial (2026-12-19)

Added scripts/fuzz_output_parsers.py with seed20261219,2000 shared malformed/random/near-valid inputs for parse_judge_response and parse_generated_answer. Observed judge3 accepted/1997 typed rejections; generator18 accepted/1982 typed rejections;0 unexpected exceptions in0.022s. JSON+MD evidence and a 200-case subprocess regression ensure raw exceptions fail. Explicitly not coverage-guided and no mutation score; broader parser/API/auth/native campaigns and mutation testing remain open, so RAG-ARCH-013 moves missing→partial. Counts: Python651; miss876; branch2998; partial418; coverage87%.

**Evidence for Phase 4.179:** Python651 passed, 87% over8,330 statements (miss876, branch2998, partial418); ruff; docs verifiers; full31 gates reverified. UI snapshot unchanged113/17; typecheck/build/bundle unchanged530.47 raw/160.34 gate (Vite160.64). Docs/changelog updated.

**Scope:** bounded output-parser fuzz campaign/evidence/regression and RAG-ARCH-013 partial status.

## Phase 4.180 progress — RAG-EVAL-011 corrected from missing to partial based on existing semantic faithfulness metric (2026-12-19)

The opt-in LLM judge already computes a separately labelled semantic faithfulness metric (claim support fraction) from recorded evidence with strict JSON claim/evidence IDs. Evaluator identity/version and prompt version plus config model/temperature/seed/repeats are recorded, along with per-repeat results and repeat agreement; metric definition explicitly says model estimate, not ground truth/correctness. It is not a human-calibrated groundedness benchmark or validated independent entailment metric: RAG-EVAL-010 calibration remains open. RAG-EVAL-011 now Partial rather than missing; no code change.

**Evidence for Phase 4.180:** docs verifiers and full31 gates reverified. Counts unchanged: Python651, coverage87% over8,330 statements (miss876, branch2998, partial418); UI113/17. Entry bundle unchanged530.47 raw/160.34 gate (Vite160.64). Status correction only.

## Phase 4.181 progress — RAG-EVAL-012 corrected from missing to partial for lexical reference-overlap metrics (2026-12-19)

Deterministic answer evaluator already exposes reference_token_f1 and reference_exact_match vs expected_answer, with undefined-without-reference and abstained=0 semantics. Definitions/limitations say lexical overlap only, not semantic correctness, separate from groundedness. Required-fact or human-rubric semantic completeness remains absent; calibration/grader evidence not claimed. RAG-EVAL-012 now Partial; no code change.

**Evidence for Phase 4.181:** docs verifiers and full31 gates reverified. Counts unchanged: Python651, coverage87% over8,330 statements (miss876, branch2998, partial418); UI113/17. Entry bundle unchanged530.47 raw/160.34 gate (Vite160.64). Status correction only.

## Phase 4.182 progress — RAG-EVAL-015 corrected to partial for existing repeat agreement diagnostics (2026-12-19)

LLM judge records repeat statuses, valid/failed counts, raw modal claim-verdict and answer-relevance agreement, plus Fleiss kappa for claim verdicts where supported; summary exposes agreement means and n. Limitations state repeats measure consistency not truth. No calibrated confidence interval/probability or human-agreement uncertainty exists; stays partial pending calibration RAG-EVAL-010. No code change.

**Evidence for Phase 4.182:** docs verifiers and full31 gates reverified. Counts unchanged: Python651, coverage87% over8,330 statements (miss876, branch2998, partial418); UI113/17. Entry bundle unchanged530.47 raw/160.34 gate (Vite160.64). Status correction only.

## Phase 4.183 progress — RAG-STORE-009 corrected from missing to partial after integrity audit and runbook (2026-12-19)

The earlier RAG-ARCH-014 work already added read-only workspace integrity command/report, tests for clean/restored demo dataset/corrupt DB and a stopped-workspace backup/restore runbook with encryption/RPO limits. No built-in atomic backup/restore or online snapshot command exists, so RAG-STORE-009 is Partial rather than missing. No code change.

**Evidence for Phase 4.183:** docs verifiers and full31 gates reverified. Counts unchanged: Python651, coverage87% over8,330 statements (miss876, branch2998, partial418); UI113/17. Entry bundle unchanged530.47 raw/160.34 gate (Vite160.64). Status correction only.

## Phase 4.184 progress — RAG-CLI-010 verified: JUnit XML and SARIF 2.1 regression-gate outputs (2026-12-19)

Added ci_formats.py render_gate_junit (one-test JUnit suite with gate properties; no_regression_detected passes, regression_detected failure, inconclusive/unavailable error) and render_gate_sarif (SARIF2.1.0 rule RAG-REGRESSION-GATE with error/note/warning + properties) from the same regression_gate decision. Compare CLI adds opt-in --junit-output/--sarif-output without changing JSON/human output or exit codes; tests cover all severity mappings, XML escaping, CLI writes and gate properties. REGRESSION_GATING documents CI formats. RAG-CLI-010 Verified.

**Evidence for Phase 4.184:** Python653 passed, 87% over8,377 statements (miss876, branch3012, partial418); ruff; docs verifiers; full31 gates reverified. UI snapshot unchanged113/17; typecheck/build/bundle unchanged530.47 raw/160.34 gate (Vite160.64). Docs/changelog updated.

**Scope:** JUnit/SARIF gate formatters, opt-in CLI output flags, tests and documentation.

## Phase 4.185 progress — RAG-SEC-019 corrected from missing to verified for known chat-template token rejection (2026-12-19)

The recursive pre-send guard rejects canonical ChatML <|...|> tokens, Llama [INST]/[/INST] and <<SYS>> forms, and Gemma turn tokens across untrusted judge/generator fields, with no-transport and nested-shape tests. This addresses the RAG-SEC-019 requirement to reject rather than strip such delimiters; unknown model-specific tokenizer encodings remain separately tracked as RAG-EVAL-020 and are not claimed as a blanket sanitization guarantee. No code change.

**Evidence for Phase 4.185:** docs verifiers and full31 gates reverified. Counts unchanged: Python653, coverage87% over8,377 statements (miss876, branch3012, partial418); UI113/17. Entry bundle unchanged530.47 raw/160.34 gate (Vite160.64). Status correction only.

## Phase 4.186 progress — portable unsigned experiment lineage manifest and CLI export added; RAG-STORE-013 partial (2026-12-19)

Added experiment_manifest.py and CLI `experiment-export RUN_ID... --output`: schema v1 links multiple runs with environment/app/git, redacted provider config (notes omitted), dataset id/version/content+manifest SHA/source/license/synthetic, comparability/totals, answer/judge evaluator references and summaries, report_snapshot_sha256 over canonical reduced run detail; dataset_groups link runs sharing dataset. Manifest_sha256 over content excluding timestamp; explicit unsigned signature/untrusted-attestation limits; raw responses/answers/secrets/notes excluded. Tests cover two-run grouping/dedup/stable digest/no raw keys and CLI receipt. No signature/trusted attestation exists, so RAG-STORE-013 partial.

**Evidence for Phase 4.186:** Python655 passed, 87% over8,428 statements (miss882, branch3020, partial421); ruff; docs verifiers; full31 gates reverified. UI snapshot unchanged113/17; typecheck/build/bundle unchanged530.47 raw/160.34 gate (Vite160.64). Docs/changelog updated.

**Scope:** portable lineage manifest builder, CLI export, tests/docs and RAG-STORE-013 partial status; no signed/attested bundle.

## Phase 4.187 progress — experiment-manifest privacy hardening: provider notes, host machine and timezone excluded (2026-12-19)

Audit found the initial manifest popped only top-level run notes and included environment machine/timezone. Fixed: provider notes from every config are removed after redaction, environment omits machine/timezone, and `excluded` lists provider_notes/host_machine_name/timezone. Two-run test now injects a provider note and asserts the note and host fields never serialize while manifest digest remains deterministic. Docs match the implementation.

**Evidence for Phase 4.187:** Python655 passed, 87% over8,434 statements (miss882, branch3024, partial422); ruff; docs verifiers; full31 gates reverified. UI snapshot unchanged113/17; typecheck/build/bundle unchanged530.47 raw/160.34 gate (Vite160.64). Docs/changelog updated.

**Scope:** privacy hardening for portable experiment manifest, regression test assertions and documentation; no new benchmark capability.

## Phase 4.188 progress — reusable GitHub regression-gate action and scheduled workflow template added; RAG-CLI-012 partial (2026-12-19)

Added composite local action .github/actions/regression-gate/action.yml (env-passed inputs; shared compare CLI with fail/evidence flags; JUnit/SARIF/JSON outputs; preserves exit5) and scheduled workflow template examples/github-actions/scheduled-regression-gate.yml (baseline artifact convention + repo variables + candidate run + evidence upload; not active). Tests check wiring; PyYAML parses both and local actionlint accepts them. No workflow ran on GitHub; template external actions use version tags, so RAG-CLI-012 partial not verified.

**Evidence for Phase 4.188:** Python657 passed, 87% over8,434 statements (miss882, branch3024, partial422); ruff; docs verifiers; full31 gates reverified. UI snapshot unchanged113/17; typecheck/build/bundle unchanged530.47 raw/160.34 gate (Vite160.64). Docs/changelog updated.

**Scope:** static composite action/scheduled template, structural tests/docs; no live GitHub Action or scheduled regression execution.

## Phase 4.189 progress — built-in workspace backup/restore snapshot commands; RAG-STORE-009 verified (2026-12-19)

Added workspace_backup.py and top-level backup/restore commands. Both require stopped writers, validate source via read-only integrity_report, copy whole workspace to hidden sibling temp, validate copied directory, then rename to fresh destination; existing/in-workspace destinations and invalid sources refused with temp cleanup. Receipts include integrity/schema and online_snapshot=false. Tests cover clean backup+restore, refusal paths, invalid restore and CLI JSON receipts. DATA_INTEGRITY documents command limits: no online snapshot/global lock/rotation/encryption/signature/RPO guarantee. RAG-STORE-009 Verified.

**Evidence for Phase 4.189:** Python661 passed, 87% over8,486 statements (miss889, branch3040, partial425); ruff; docs verifiers; full31 gates reverified. UI snapshot unchanged113/17; typecheck/build/bundle unchanged530.47 raw/160.34 gate (Vite160.64). Docs/changelog updated.

**Scope:** built-in stopped-workspace backup/restore snapshot commands, tests/docs and RAG-STORE-009 verified status.

## Phase 4.190 progress — backup/restore refuse database-only snapshots missing config.toml (2026-12-19)

Audit found the new snapshot guard relied on integrity_report.ok, which does not require config_present. backup_workspace/restore_workspace now also require config.toml and refuse database-only directories with explicit ConfigError before copying; test deletes config from a valid snapshot, verifies integrity is still ok but config_present false, asserts both operations refuse and no destination is created. DATA_INTEGRITY documents requirement.

**Evidence for Phase 4.190:** Python662 passed, 87% over8,488 statements (miss889, branch3042, partial425); ruff; docs verifiers; full31 gates reverified. UI snapshot unchanged113/17; typecheck/build/bundle unchanged530.47 raw/160.34 gate (Vite160.64). Docs/changelog updated.

**Scope:** backup/restore completeness guard, regression test and docs.

## Phase 4.191 progress — bounded SQLite contention probe confirms concurrent writers/readers, large payload and many-provider items; RAG-STORE-010 partial (2026-12-19)

Added sqlite_contention_probe.py. Observed 6 writer connections×8 create→running→completed sequences (48/48 completed), 4 concurrent reader connections/66 snapshots, zero errors/alive threads, writer sequence median0.484ms/p95 12.344ms/max24.727ms, reader snapshot median0.487ms/p95 1.534ms; exact1024KiB event payload roundtrip; one16-provider×27item run read432/432 items; integrity ok/WAL. JSON+MD evidence and fast probe test included. This is a very short local thread probe, not sustained soak/cross-host/network-FS/SLA qualification, so RAG-STORE-010 moves missing→partial.

**Evidence for Phase 4.191:** Python664 passed, 87% over8,488 statements (miss886, branch3042, partial425); ruff; docs verifiers; full31 gates reverified. UI snapshot unchanged113/17; typecheck/build/bundle unchanged530.47 raw/160.34 gate (Vite160.64). Docs/changelog updated.

**Scope:** bounded SQLite contention probe/evidence/test and RAG-STORE-010 partial status; no sustained-load or SLA claim.

## Phase 4.192 progress — tablet/mobile Playwright projects, responsive axe/color-contrast and keyboard/reading-order checks; RAG-UX-022 partial (2026-12-19)

Added responsive-tablet (768x1024) and responsive-mobile (390x844) projects plus responsive.spec.ts. Both projects pass axe smoke (now includes color-contrast) on Overview and Settings, no horizontal document overflow, skip link is first Tab stop and focuses main, and primary nav precedes main in DOM order. Desktop project ignores responsive spec so 4 existing desktop flows remain. Full E2E is 8 passed tests (4 desktop flows + 4 responsive). No manual screen-reader/AT review or exhaustive keyboard-only workflows, so RAG-UX-022 moves missing→partial.

**Evidence for Phase 4.192:** E2E 8 passed; UI typecheck/build; Python snapshot unchanged664 tests/87% over8,488 statements (miss886, branch3042, partial425); ruff; docs verifiers; full31 gates reverified. UI unit113/17; entry bundle unchanged530.47 raw/160.34 gate (Vite160.64). Docs/changelog updated.

**Scope:** responsive Playwright projects/spec, automated accessibility checks and RAG-UX-022 partial status.

## Phase 4.193 progress — stale desktop-only accessibility and 4-flow claims corrected in quality scorecards (2026-12-19)

After round202 added responsive projects/tests, both quality scorecards still claimed axe was limited to 1440×1000 and only 4/4 flows passed. Updated live scorecard summary and generated planning scorecard to report 8 E2E tests: 4 desktop flows plus 4 responsive tablet/mobile tests covering axe with color-contrast, overflow, skip-link focus and reading order. Manual screen-reader/AT audit remains explicitly open. No test or feature changed this round; this is documentation consistency repair.

**Evidence for Phase 4.193:** docs verifiers and full31 gates reverified; Python664, coverage87% over8,488 statements (miss886, branch3042, partial425); UI113/17. Entry bundle unchanged530.47 raw/160.34 gate (Vite160.64). Both scorecards now match E2E 8 passed.

## Phase 4.194 progress — independent review fixes: manifest fixture-path/privacy deterministic export, symlink-safe backups, probe startup race and docs claims (2026-12-19)

Independent review findings fixed: manifest providers now use shared public_provider_config (fixture_path basename, redaction) plus notes removed; nonterminal runs refused so snapshot digest stable; API key architecture wording corrected (EnvironmentSnapshot.machine is CPU arch, not hostname) and excluded marker renamed. Backup/restore now copy with symlinks=True (outside link targets not dereferenced), require regular non-symlink DB/config, parse config to reject malformed TOML before rename. Contention probe readers handshake with writers before writes start so at least one snapshot each is guaranteed. Generator-owned DATA_INTEGRITY restored with built-in backup command docs (previous manual edit overwritten); actionlint claim limited to workflow template; README counts refreshed to667/8 E2E tests. Tests: report fixture-path manifest regression, nonterminal refusal, symlink/directory/malformed config, probe handshake.

**Evidence for Phase 4.194:** Python667 passed, 87% over8,497 statements (miss883, branch3044, partial423); ruff; docs verifiers; full31 gates reverified. UI113/17; E2E8; entry bundle unchanged530.47 raw/160.34 gate (Vite160.64). Docs/changelog updated.

**Scope:** review-driven correctness/privacy fixes, regression tests and documentation claim corrections.

## Phase 4.195 progress — multi-judge disagreement summary and read-only judge-ensemble CLI added; RAG-EVAL-013 partial (2026-12-19)

Added judge_ensemble.py summarize_judge_ensemble and CLI judge-ensemble EVAL_ID... --json over >=2 persisted judge evaluation documents, refusing mismatched run/provider/answers_sha256. Per query reports per-eval faithfulness/answer_relevance values, defined n, spread and boolean disagreement; claim-level modal-verdict disagreement counts; repeat status counts and no-valid-judgment queries; distinct model/prompt counts. No consensus score or majority-as-truth output; same-model duplicates not independent; estimates uncalibrated. Tests cover spread/claim disagreement/invalid-output context refusal and persisted CLI read. RAG-EVAL-013 missing→partial.

**Evidence for Phase 4.195:** Python670 passed, 87% over8,608 statements (miss889, branch3096, partial428); ruff; docs verifiers; full31 gates reverified. UI113/17; E2E8; entry bundle unchanged530.47 raw/160.34 gate (Vite160.64). Docs/changelog updated.

**Scope:** descriptive multi-judge summary and CLI only; no consensus truth aggregate, live multi-model run or UI.

## Phase 4.196 progress — judge ensemble refusal/human-output coverage and mixed-claim branch hardening (2026-12-19)

Added tests for duplicate evaluation ids, non-string query ids, a claim only one judge reports (insufficient comparison), a malformed claim entry, and the CLI human-text path. Updated repeat-status expectation after adding single-judge query. Coverage misses fell 889→884 and partials 428→424 (still 87% rounded); tests 670→671. No behavior change to production logic. Existing descriptive-only/no consensus limits remain.

**Evidence for Phase 4.196:** Python671 passed, 87% over8,608 statements (miss884, branch3096, partial424); ruff; docs verifiers; full31 gates reverified. UI113/17; E2E8; entry bundle unchanged530.47 raw/160.34 gate (Vite160.64). Docs/changelog updated.

**Scope:** test hardening for new judge-ensemble summary and CLI only.

## Phase 4.197 progress — elapsed-time long-running LLM notice and hook tests; RAG-UX-013 partial (2026-12-19)

Added useElapsedSeconds hook with fake-timer test and an Evaluation Lab InlineNotice for pending LLM generation or judge creation. Its role=status text shows seconds elapsed and explicitly states navigating away does not cancel the request and cancellation is not available. Existing pending-generation test asserts notice. Remaining gaps: actual abort/cancel control and in-app navigation block/result recovery. Also refreshed stale live counts: 671 Python; 114 UI tests across 18 files; 8,608 statements; 8 E2E tests. RAG-UX-013 missing→partial.

**Evidence for Phase 4.197:** UI114/18 passed; UI typecheck/build; Python snapshot671/87% over8,608 statements (miss884, branch3096, partial424); ruff; docs verifiers; full31 gates reverified. E2E8; entry bundle unchanged530.47 raw/160.34 gate (Vite160.64). Docs/changelog updated.

**Scope:** elapsed-time indicator/accessibility copy, hook test, UI pending-state test, scorecard count refresh and RAG-UX-013 partial status; no cancellation feature.

## Phase 4.198 progress — client-side cancel-waiting for pending LLM generation/judge requests (2026-12-19)

Passed per-request AbortController signals into generateLlmAnswers/createJudgeEvaluation and added accessible Stop waiting for LLM request button in elapsed notice. Abort transitions to neutral stopped-waiting notice; copy states server may still process and no result collected. Removed stale no-cancel copy. Tests assert captured signal abort, neutral notice, no duplicate API call and existing API assertions accept signal. Still client-only wait cancellation: server may continue, no server job cancel/result recovery/in-app navigation block; RAG-UX-013 remains partial. UI115/18.

**Evidence for Phase 4.198:** UI115/18 tests passed; typecheck/build; Python snapshot671/87% over8,608 statements (miss884, branch3096, partial424); docs verifiers; full31 gates reverified. E2E8; entry bundle unchanged530.47 raw/160.34 gate (Vite160.64). Docs/changelog updated.

**Scope:** AbortSignal cancel-waiting for long LLM generation and judge creation requests plus neutral UX copy/tests.

## Phase 4.199 progress — judge-creation cancel-waiting UI test and both AbortSignal paths covered (2026-12-19)

Added a judge-creation pending test mirroring the LLM generation abort test: captures AbortSignal passed to createJudgeEvaluation, clicks Stop waiting for LLM request, asserts captured signal aborted, judge-specific neutral stopped notice, server-may-finish caveat, and no duplicate API call. RAG-UX-013 evidence now says both long-running LLM paths have cancel-waiting coverage; still client-only wait cancellation, no server job cancel/recovery/navigation block. UI116/18.

**Evidence for Phase 4.199:** UI116/18 tests passed; typecheck; Python snapshot unchanged671/87% over8,608 statements (miss884, branch3096, partial424); docs verifiers; full31 gates reverified. Build/E2E8; entry bundle unchanged530.47 raw/160.34 gate (Vite160.64). Docs/changelog updated.

**Scope:** judge-creation cancellation UI test and evidence count refresh only.

## Phase 4.200 progress — evidence-order reversal perturbation for judge evaluations; RAG-EVAL-014 partial (2026-12-19)

Added judge_answers_for_run evidence_order=ranked|reversed (default ranked) that reverses copied top-K hits per query when requested and records top-level evidence_order; invalid values refused. CLI answers judge adds opt-in --reverse-evidence-order. Tests assert recorded request evidence text sequence is genuinely reversed, default provenance ranked, CLI flag persists reversed; results can be compared via judge-ensemble. Prompt/rubric variants, reversed answer pairs, aggregate sensitivity analysis and live study remain absent, so RAG-EVAL-014 moves missing→partial.

**Evidence for Phase 4.200:** Python672 passed, 87% over8,613 statements (miss884, branch3100, partial424); ruff; docs verifiers; full31 gates reverified. UI116/18; E2E8; entry bundle unchanged530.47 raw/160.34 gate (Vite160.64). Docs/changelog updated.

**Scope:** one controlled evidence-order reversal perturbation, CLI opt-in, tests/docs and RAG-EVAL-014 partial status.

## Phase 4.201 progress — DeepSeek full-width token delimiter guard extension and tokenizer-hardening docs; RAG-EVAL-020 partial (2026-12-19)

Extended shared MODEL_CONTROL_TOKEN_PATTERN with <｜...｜> full-width delimiter family (1-64 non-angle/newline chars) alongside ChatML-style <|...|>, Llama and Gemma turn tokens. Added nested-field parametrized guard test. Added TOKENIZER_HARDENING doc explaining fail-closed rejection-not-sanitization, known families, unknown tokenizer behavior and endpoint requirements. Updated generator-owned JUDGE_CALIBRATION gap wording (shared known guard, descriptive disagreement only). RAG-EVAL-020 missing→partial; no universal tokenizer-level guarantee.

**Evidence for Phase 4.201:** Python673 passed, 87% over8,613 statements (miss884, branch3100, partial424); ruff; docs verifiers; full31 gates reverified. UI116/18; E2E8; entry bundle unchanged530.47 raw/160.34 gate (Vite160.64). Docs/changelog updated.

**Scope:** full-width delimiter guard + tests/docs and RAG-EVAL-020 partial status; no tokenizer enumeration guarantee.

## Phase 4.202 progress — official-docs competitive spot-check for five sources; RAG-ARCH-017 partial (2026-12-19)

Appended dated COMPETITIVE_ANALYSIS spot-check for Ragas metrics list, DeepEval metrics introduction (docs header Python v4.3.7), Arize Phoenix official README, LangSmith evaluation concepts and Microsoft Foundry observability (last updated 2026-10-17). Recorded visible current facts, integration implications and fetch date/HTTP 200/truncation/readme-pinning limits; reaffirmed local deterministic M365/custom-RAG comparability positioning, no parity or benchmark claim. Five pages only, other Phase0 docs/full integration map not re-reviewed: RAG-ARCH-017 needs→partial.

**Evidence for Phase 4.202:** docs verifiers; full31 gates reverified. Python673/87% over8,613 statements (miss884, branch3100, partial424); UI116/18; E2E8; entry bundle unchanged530.47 raw/160.34 gate (Vite160.64). Docs/changelog updated. Web search provider unavailable (HTTP 402 insufficient balance); evidence uses direct official web_fetch HTTP200 results.

**Scope:** dated sourced competitive spot-check and RAG-ARCH-017 partial; no whole-program competitive refresh or integration implementation.

## Phase 4.203 progress — beforeunload warning for pending long LLM requests (2026-12-19)

Added window beforeunload listener while llmGenerationMutation/judgeCreationMutation is pending; handler calls preventDefault/sets returnValue. Extended LLM cancel test to assert beforeunload defaultPrevented while pending and not prevented after abort cleanup. This is browser reload/close navigation safety only; internal SPA navigation is still not blocked, and server work may continue. RAG-UX-013 remains partial. Counts unchanged.

**Evidence for Phase 4.203:** UI116/18 tests passed; typecheck; Python673/87% over8,613 statements (miss884, branch3100, partial424); docs verifiers; full31 gates reverified. E2E8; entry bundle unchanged530.47 raw/160.34 gate (Vite160.64). Docs/changelog updated.

**Scope:** beforeunload warning + test and docs; no SPA blocker/server cancellation.

## Phase 4.204 progress — stale UX-13/UX-14 documentation corrected after progress/cancel and responsive work (2026-12-19)

Updated generator-owned UX_AUDIT rows and LLM_ANSWER_GENERATION manual doc: UX-13 no longer says no progress/cancel; it records elapsed seconds, client-side AbortController Stop waiting, beforeunload, and remaining server-job/SPA-navigation limits. UX-14 no longer says desktop-only; it records tablet/mobile responsive axe incl color-contrast, skip-link focus/reading order, and open manual AT review. No functionality change.

**Evidence for Phase 4.204:** docs verifiers; full31 gates reverified. Python673/87% over8,613 statements (miss884, branch3100, partial424); UI116/18; E2E8; entry bundle unchanged530.47 raw/160.34 gate (Vite160.64). Docs/changelog updated.

**Scope:** documentation truth correction only.

## Phase 4.205 progress — judge ensemble identities expose recorded evidence_order for perturbation comparisons (2026-12-19)

Added evidence_order to each judge_identities entry in summarize_judge_ensemble, populated from the persisted evaluation top-level provenance when present (ranked/reversed or None for legacy docs). Extended existing ensemble test to assert identities preserve ranked then reversed. Updated JUDGE_ENSEMBLE doc and RAG-EVAL-013 evidence wording. Fresh coverage: 673 tests, 8,613 statements, miss885, branch3100, partial423.

**Evidence for Phase 4.205:** Python673 passed, 87% over8,613 statements (miss885, branch3100, partial423); ruff; docs verifiers; full31 gates reverified. UI116/18; E2E8; entry bundle unchanged530.47 raw/160.34 gate (Vite160.64). Docs/changelog updated.

**Scope:** ensemble identity provenance display/test/docs only.

## Phase 4.206 progress — second review fixes: budget-neutral evidence reversal, provenance/count consistency, live-region/abort semantics and stale-state resets (2026-12-19)

Fixed second independent review: evidence-order reversal now prepares/truncates the ranked excerpt set once and sends exactly that set reversed (IDs reassigned; same omissions under tight budget), with conditional context_policy and a summarization table test. Restricted judge-ensemble per-query claims_compared to ≥2 non-mixed verdicts (sum equals top-level). UI elapsed ticker moved to aria-hidden, static role=status no per-second announcements; judge-abort copy now says server may still save evaluation and it may appear after refresh; reset conflicting long mutations at new action starts (test for stale banner after new generation); corrected remaining stale progress/cancel and mobile-axe docs/README/quality rows and statement total. Counts: Python675; statements8619; miss886; branch3104; partial426; UI116/18.

**Evidence for Phase 4.206:** Python675 passed, 87% over8,619 statements (miss886, branch3104, partial426); ruff; UI116/18 and typecheck; docs verifiers; full31 gates reverified. E2E8; entry bundle unchanged530.47 raw/160.34 gate (Vite160.64). Docs/changelog updated.

**Scope:** second-review correctness/accessibility/provenance fixes and stale docs truth corrections.

## Phase 4.207 progress — verified post-integration state: 695 Python tests, 85% over 9,112 statements (2026-12-19)

Fresh verification after cooperative HTTP cancellation, adaptive provider throttling, dataset diagnostics and append-only human review ledger landed: 695 Python passed, 85% statement/branch coverage over 9,112 statements (miss1,087; branch3,294; partial545); ruff clean. Corrected live generator/README/scorecard claims from 694/88%/9,105 and stale miss930/branch3290/partial457 while preserving historical phase evidence. Local-socket cancellation covers slow headers, slow success body and slow HTTP-error body; cancellation callbacks no longer register blocking response.close. Adaptive per-provider limits and review-ledger migrations are tested.

**Evidence for Phase 4.207:** full pytest + coverage, ruff, docs verifiers. UI116/18, E2E8 unchanged; entry bundle unchanged530.47 raw/160.34 gate (Vite160.64). No behavioral code changes this phase beyond count/doc truth.

**Scope:** docs count correction + brief verification record for the integrated work.

## Phase 4.208 progress — advanced synthetic challenges and declared index-snapshot provenance; duplicate comparability check removed and final counts verified (2026-12-19)

Added opt-in include_advanced/--advanced synthetic profile: adversarial untrusted-injection note, effective-date policy transition, counterfactual EU/US pair, and exclusively zero-grade unanswerable query; default 52 docs/27 queries/99 judgments remain byte-stable. Added paired validated ProviderConfig index_snapshot_id/index_snapshot_sha256 (self-attested provenance, not remote attestation), exposed in public config, Markdown/HTML/RunDashboard and preflight/cross-run comparability checks that block rankings on partial/mismatched declarations. Removed a duplicated index_snapshot check block in evaluate_comparability that made checks list contain two entries with the same id; retained the intended check. Final post-fix verification: Python 696 passed, 88% over 9,141 statements (miss925, branch3306, partial460); UI116/18 and typecheck.

**Evidence for Phase 4.208:** full pytest + coverage, ruff, UI116/18, typecheck, docs verifiers; full31 gates reverified. Entry bundle unchanged530.47 raw/160.34 gate (Vite160.64). Docs/changelog updated.

**Scope:** advanced synthetic profile + index snapshot declaration; snapshot provenance remains declared/self-attested, not cryptographic attestation or live validation.

## Phase 4.209 progress — cross-run snapshot gate, review idempotency, plugin source pinning, evaluation workflow and honest Node SBOM scope (2026-12-19)

Integrated review follow-ups: cross-run index_snapshot now blocks mismatched live snapshots; dataset-review POST uses dataset-scoped Idempotency-Key with 2xx replay caching; accept/reject reject stray after payloads; default synthetic metadata preserves the prior manifest digest. Provider plugins can be SHA-256 pinned before import (integrity check, not a sandbox); optional HMAC manifest signing; read-only end-to-end evaluation workflow CLI/API; optional required-fact lexical coverage metric. Node SBOM explicitly declares component inventory only with no dependency edges. Fresh verification: Python742 passed, 88% (coverage87.88%) over9840 statements (miss977, branch3604, partial488); ruff clean; full31 gates reverified.

**Scope:** snapshot/review/plugin/workflow hardening and honest SBOM wording; cancellation across the pre-socket connect/DNS phase, SBOM dependency edges and live external validation remain open.

## Phase 4.210 progress — cooperative cancellation now interrupts blocked TCP connect; DNS remains platform-limited (2026-12-19)

Extended HTTP transport cancellation to the TCP connect phase: `_DeadlineConnectionMixin.connect` temporarily uses a cancellable socket-creation loop, registers `_abort_socket` on each candidate socket before blocking `connect`, restores the original hook, and keeps the absolute watchdog. Added a deterministic regression that blocks `socket.connect` until cancellation closes the socket and asserts REQUEST_CANCELLED under 1.5s. Updated RAG-PROVIDER-025/RAG-RUNNER-012 descriptions: TCP connect, headers and body reads are interrupted; OS DNS resolution still follows the platform resolver and cancellation is observed when resolution returns. Verified Python747 passed, 88% (87.90%) over9,890 statements (miss979, branch3626, partial494), coverage floor87.5 passed, ruff clean.

**Scope:** connect-phase cancellation and disclosure/docs; no asynchronous DNS resolver, no change to retry semantics.

## Phase 4.211 progress — plugin-isolation review fixes: parent-import boundary, timeout worker kill, UTF-8 and lifecycle (2026-12-19)

Addressed high-confidence review findings: plugin isolation documentation now accurately says top-level plugin import/registration still runs trusted in the parent while only factory construction/query execution enter the child (and optional macOS OS sandbox). SubprocessPluginProvider serializes requests with an RLock, terminates the worker after a timeout so stale replies cannot poison later calls, uses explicit UTF-8 pipes, and pump threads no longer hold the provider alive. Added timeout-worker-termination regression. Provider lifecycle cleanup/global finalizer remains open. Fresh verification: Python789 passed, 88% (87.68% actual) over11,204 statements (miss1116, branch4072, partial574); ruff clean; full31 gates reverified.

## Phase 4.212 progress — deterministic provider lifecycle cleanup (2026-12-19)

Added no-op Provider.close() hook and wrapped execute_run after provider construction in try/finally so every constructed provider (including SubprocessPluginProvider workers) is explicitly closed on success, pause, cancel and exceptions. This complements the earlier subprocess timeout termination, request serialization, UTF-8 pipes and non-retaining pump threads. Full coverage passes at789 tests,88% (87.68%) over11,204 statements (miss1116, branch4072, partial574); ruff clean.

## Phase 4.213 progress — single-pass bounded report export instead of double rendering (2026-12-19)

HTTP report exports now render the iterator factory once into a size-bounded SpooledTemporaryFile, reject after exceeding MAX_REPORT_BYTES before sending headers, and send the file in 65,536-byte chunks using exact UTF-8 Content-Length. This removes the previous full-render pre-pass (and double JSON rendering). Added API regression asserting the iterator factory is invoked exactly once and body length matches Content-Length. Fresh verification: Python790 passed, 88% (87.64% actual) over11,218 statements (miss1121, branch4078, partial574); ruff clean.

## Phase 4.214 progress — provider lifecycle cleanup on partial construction and preflight ownership (2026-12-19)

build_providers now closes already-created providers if a later provider's construction fails. preflight_config closes only providers it constructs itself (owners via the providers=None path) and leaves caller-supplied providers open. Added two regressions for partial failure and ownership. Fresh verification: Python792 passed, 88% (87.63% actual) over11,229 statements (miss1122, branch4080, partial575); ruff clean.

## Phase 4.215 progress — close analysis capability-probe providers (2026-12-19)

The compare_runs selected_capabilities probe now closes create_provider instances in a finally block (suppressing close errors so capability results are not masked). Added regression confirming both direct capability probes and preflight comparability constructions close. Fresh verification: Python793 passed, 88% (87.65% actual) over11,234 statements (miss1121, branch4080, partial574); ruff clean.

## Phase 4.216 progress — Tauri scaffold offline build evidence refreshed (2026-12-19)

With the available Cargo cache, ran `cargo check --offline` (exit0) and `node scripts/verify-desktop.mjs` (exit0): Rustfmt, clippy warnings-denied, cargo check, one Rust loopback-URL validation test and six desktop-launcher tests passed. Updated stale generated/scorecard claims that offline build remained blocked; explicitly retained no signed installer, bundled sidecar or clean-machine evidence claim. Python counts unchanged.

## Phase 4.217 progress — Tauri offline debug binary build confirmed (2026-12-19)

Ran `cargo build --offline --manifest-path apps/desktop/src-tauri/Cargo.toml` (exit 0); produced the 30.9 MB debug `copilot-rag-benchmark-desktop` binary in target/debug. Updated scorecard evidence to add build success while retaining scaffold-only boundary (no signed installer, bundled sidecar or clean-machine claim). No counts changed.

## Phase 4.218 progress — Tauri offline release-profile build succeeds (2026-12-19)

Ran `cargo build --release --offline --manifest-path apps/desktop/src-tauri/Cargo.toml`: exit0 after ~1m02s, compiled Tauri 2.13.1 and produced optimized 3.2 MB `target/release/copilot-rag-benchmark-desktop`. Updated scorecard/README evidence while retaining scaffold-only boundary: no GUI launch, signed installer, sidecar bundle or clean-machine claim.

## Phase 4.219 progress — close worker pipe handles after timeout/early-exit cleanup (2026-12-19)

Centralized exec stream closure: _terminate_after_timeout now closes stdin/stdout/stderr after kill/reap, and close() no longer returns early when the child is already gone, so timeout paths cannot leak pipe descriptors. Added a regression that records all three stream closes. Fresh verification: Python794 passed, 88% (87.64% actual) over11,242 statements (miss1122, branch4086, partial576); ruff clean.

## Phase 4.220 progress — exclude request-lock wait from plugin wall-clock timeout (2026-12-19)

Fixed a serialization regression found in review: execute() previously started the wall-clock allowance before waiting on the request lock, so a queued but successful subprocess query could be mislabelled PLUGIN_WORKER_TIMEOUT. execute() now acquires the same reentrant lock before starting time.monotonic(); the queued wait is local backpressure, and the worker's in-flight allowance begins after acquisition. Added a regression verifying the clock is read only while the lock is held. Fresh verification: Python795 passed, 88% (87.66% actual) over11,245 statements (miss1121, branch4086, partial575); ruff clean.

## Frontend bundle splitting and G15 — 2026-12-19

The production UI previously shipped one JS entry chunk of 1,181.78 kB raw (328.24 kB Vite gzip). All twelve page routes are now loaded through `React.lazy` named-export adapters in `App.tsx`; a Suspense boundary around `AppShell`'s `Outlet` keeps the sidebar/command chrome mounted and shows the existing accessible `LoadingBlock` while a route chunk loads. Shared chart and UI dependencies remain in shared chunks (the `charts` chunk is 416.30 kB raw) and are loaded only by routes that import them; the first route's full network cost is not the entry alone.

Measured production build after the change: entry **492.73 kB raw** (zlib-gzip **148.71 kB**, Vite reports 149.00 kB), down from 1,181.78 kB raw / 328.24 kB gzip; **11 lazy page chunks** and **18 JS chunks total**. After the Phase 4.6 Evaluation Lab addition the build measured **492.82 kB raw / 148.74 kB zlib-gzip**, still within the same gates. That was the pre-dependency-remediation measurement; current post-upgrade numbers are recorded in Phase 4.14. The largest lazy route chunk is RunDashboard at 58.85 kB; most pages are 1.34–58.85 kB, plus shared charts/Tab chunks. This is a bundle-size measurement, not a wall-clock load-time or large-corpus performance claim.

New gate **G15** is `scripts/verify-bundle-budget.mjs` (expected marker `bundle budget verification passed`): it rebuilds the production UI, finds the HTML entry script, measures raw and zlib-gzip size, and fails if the entry exceeds **600 kB raw / 170 kB gzip** or fewer than ten page chunks are dynamically imported. It complements G4's test/typecheck/build gate and prevents silent return to a single eager bundle.

## Limited live tenant smoke — 2026-12-19

After the deterministic gates were met, a one-off authenticated harness ran against the signed-in Avarante tenant using a private, single-tenant, secretless public-client app registration (authorization code + PKCE; only redirect URI `http://127.0.0.1:51379/callback`). Tenant admin consent was granted for delegated Microsoft Graph `Files.Read.All`, `Sites.Read.All`, and `ExternalItem.Read.All`; the sign-in requested `Files.Read.All Sites.Read.All offline_access`. A new `--redirect-port` CLI option pins the loopback callback to the registered URI; its unit test is part of the current suite. See [LIVE_VALIDATION.md](LIVE_VALIDATION.md) for the full sanitized record and boundaries.

- **OAuth succeeded:** the sign-in URL opened in the signed-in Avarante Chrome profile, the loopback callback was accepted, PKCE code exchange returned a bearer token without printing it, and two sign-in rounds completed. Tokens stayed in the calling process; no keychain/token file was created and no tenant content/token was written to the repository.
- **Graph Search returned real hits:** the normal adapter (not a fixture transport) called `POST https://graph.microsoft.com/v1.0/search/query` with `entityTypes: ["driveItem", "listItem"]`, size 10, limit 3 and no filters. Four calls succeeded: `intranet` returned 3 hits (49 reported total, 526.3 ms), `policy` 3 (158, 469.3 ms), `welcome` 3 (107, 455.2 ms), `Västerhav` 0 (0, 342.3 ms); `moreResultsAvailable` was true for the first three. All hits had null numeric score and `ranking_policy="provider_order"`; usage was 1 API call each. A preceding driveItem-only `Västerhav` call returned 0 hits. These wall times are single probe measurements, not benchmark latency claims.
- **Copilot Retrieval reached Microsoft but is licence-blocked:** one default-config call (sharePoint, query `Västerhav`, limit 3) returned HTTP 403 with provider message `Authorization Failed - User does not have valid license`. The adapter raised `ProviderAuthError` (`PROVIDER_AUTH_REQUIRED`), did not retry, and produced no hits or cost. No claim is made that the app configuration is otherwise complete.
- **Work IQ was not tested:** the tenant had no Work IQ service principal (677 entries inspected) and the public docs require an administrator to enable Work IQ before its permissions can be used. No Work IQ permission was added, token requested, or call attempted.
- **Not claimed:** this is not a benchmark, comparison, qrel study or latency/cost claim. Graph Search filters, paging, ACL trimming, throttling, result quality and schema breadth remain live-unverified; Copilot Retrieval has no successful live call; Work IQ is unverified. The smoke ran six provider calls total (one driveItem-only probe, four combined-entity queries, one Copilot Retrieval attempt) in one tenant. No content, URLs, raw payloads or tokens were retained; temporary harness files were removed and the tab opened for sign-in was closed.

This evidence is intentionally **not a CI gate**: it depends on a tenant, private app registration and interactive consent. The reproducible gates remain deterministic fixtures and local providers. Next steps are to confirm the Copilot licence/entitlement, enable Work IQ, then run a consented representative query set through the normal runner with filters, access contexts and real qrels—not to generalize from this smoke.

## Static analysis cleanup and gate G12 — 2026-12-19

The 124 Ruff findings recorded at the prior snapshot were cleared. Safe auto-fixes removed unused imports, modernized optional annotations and imports, and normalized import ordering; manual fixes removed unused loop variables/manifest reads while preserving validation calls, used `contextlib.suppress` for intentional cleanup exceptions, made the unequal-length `zip` explicit with `strict=False`, simplified the prefix filter and local-provider boolean, and eliminated a loop-captured synthetic query-builder closure by inlining its single call. Typer's call-expression option defaults are the one documented exception: `[tool.ruff.lint.per-file-ignores]` allows B008 only in `src/copilot_rag_benchmark/cli.py`, where that is the supported declaration style.

CI now runs `uv run ruff check .` in the Python job, and new gate **G12** is `scripts/verify-lint.mjs` (expected marker `python lint verification passed`). Commands: `uv run ruff check . --no-cache` → `All checks passed!`; `node scripts/verify-lint.mjs` → exit 0. At that cleanup snapshot the full suite was 178 passed, 83% combined statement/branch coverage over 5,583 statements (down from 5,609 because cleanup removed code). Ruff is a lint gate, not a type checker; no mypy/pyright claim is made.

## Regression gate UX, API and shared rule — 2026-12-19

The CLI-only regression gate was promoted to one engine rule in `analysis.regression_gate`, shared by the CLI, the authenticated compare API and the Compare lab. A review found two correctness gaps in the old CLI-only calculation: it treated `duplicate_rate` and `missing_source_rate` as if a decrease were worse (for these lower-is-better metrics a regression is an increase), and it could evaluate a gate even when `rankings_allowed` was false. The shared rule fixes both.

- **Direction-aware detection:** higher-is-better metrics regress only when `difference <= -max_drop` and the paired 95% bootstrap CI upper bound `< 0`; lower-is-better metrics regress only when `difference >= max_drop` and the CI lower bound `> 0`. Results record direction, `n`, difference, both CI bounds, the rule and a caveat.
- **Explicit non-decisions:** a comparison with withheld rankings or a metric absent on either side returns `not_evaluated`; missing CI or paired `n < 2` returns `insufficient_evidence`. Neither `decision` is a pass or evidence of no regression, and the CLI's new `--require-gate-evidence` flag exits 5 unless the decision is conclusively `no_regression_detected`. `--fail-on-regression` continues to exit 5 on `regression_detected`; using both is the documented CI pattern.
- **API:** `GET /api/compare` accepts optional `gate_metric` and `max_drop` (default `0.02` when a metric is supplied), returns the existing comparison plus a `regression_gate` decision, and rejects malformed/out-of-range tolerance or `max_drop` without a metric with HTTP 400 `INVALID_PARAMETER`. With no gate parameters the response is unchanged.
- **Compare lab:** a new Regression gate panel under the comparability checks lets the user choose a paired metric and tolerance, then calls the API (not a browser reimplementation) and shows a `Regression detected`, `No regression detected`, `Insufficient evidence` or `Gate not evaluated` badge with direction, paired n, delta/CI, rule, caveat and comparability state. The metric defaults to `ndcg@10` when present, otherwise a paired nDCG metric, otherwise the first paired metric. Invalid tolerance stays client-side as an alert and sends no request. The gate decision is included in Export comparison JSON.
- **Docs:** [REGRESSION_GATING.md](REGRESSION_GATING.md) records the decision table, CLI/API examples, UI workflow and an explicit CI step using both `--fail-on-regression` and `--require-gate-evidence`.

**Evidence for the regression gate:** 187 Python tests passed with 84% coverage over 5,620 statements, including 9 new `tests/test_regression_gate.py` cases plus additions to the compare API and CLI flow tests; UI 42 tests across 12 files, including the new Compare gate-form path; typecheck and production build pass. Gate **G13** is `scripts/verify-regression-gate.mjs` (expected marker `regression gate verification passed`), and the full 13-gate ledger was reverified.

## Capability maturity matrix

| Area | State | Evidence / boundary |
|---|---|---|
| Phase 0 research (8 sourced docs) | Complete, documentary only | `docs/research/`, `verify-docs.mjs`; point-in-time sources, no live calls |
| Local reference retrieval (BM25, hashed vector, RRF hybrid, lexical rerank) | Verified | Provider tests, real benchmarks via API/CLI/UI, synthetic data only |
| Retrieval metrics/statistics | Verified | Worked-example tests, compare/runner tests; these are retrieval metrics, not semantic answer metrics |
| Regression gate (CLI, API, Compare lab) | Verified | One direction-aware engine rule plus paired CI; withheld comparison is not evaluated; `--require-gate-evidence` fails closed; see the regression-gate section and G13 |
| Checkpointed runner and control | Verified | Pause/resume/cancel/retry/claim/failure tests, API/UI E2E run |
| Datasets import/export/validation/store | Verified | Roundtrip, tamper, validation, traversal tests; BEIR drops metadata by format |
| CLI and loopback API | Verified | CLI tests, API security tests, gate workflow, E2E server |
| Fluent 2 browser application | Verified in Chromium against a real local engine | 99 Vitest tests across 17 files, production build, Playwright flows, axe smoke; review-round responsive checks used a mocked Vite preview at 1024/900/700 px |
| Reports (HTML/MD/JSON/CSV) | Verified for safety and content | Reporting tests and E2E preview; not a legal-certification artifact |
| Copilot Retrieval adapter | Implemented; fixture-tested; **live request reached service but HTTP 403 licence** | Request/normalization/cost tests with injected transport. 2026-12-19: `ProviderAuthError` from HTTP 403 `Authorization Failed - User does not have valid license`; no hits, retry or cost. Not live-verified. |
| Graph Search adapter | Implemented; fixture-tested; **limited live smoke succeeded** | Order/score/filter/transport tests, including unsafe KQL-bearing query preflight refusal. 2026-12-19: 4 live unfiltered calls with driveItem+listItem, limit 3; 3 returned 3 hits (provider totals 49/158/107), one 0; see [LIVE_VALIDATION.md](LIVE_VALIDATION.md). Filters, paging, ACLs and quality unverified live. |
| Work IQ retrieve adapter | Implemented; fixture-tested; **not enabled in tenant** | StructuredContent/stop/capability tests; optional MCP SDK path not live-run. No Work IQ service principal/enablement existed in the 2026-12-19 tenant; no permission/token/call attempted. |
| Optional Sentence Transformers embeddings | Code path present; **not exercised with weights** | Default hashed baseline is the verified baseline |
| Optional `[mcp]`, `[keyring]`, browser `auth login` | Browser delegated sign-in live-smoked; optional extras not live-verified | Authorization-code + PKCE sign-in with a fixed registered redirect port completed in the signed-in Avarante Chrome profile (two rounds); admin-consented Graph scopes and token exchange worked without writing token material. Keyring `--save`, optional MCP SDK and install-extra paths were not exercised. The loopback state/wrong-state flow is also unit-tested with a fake browser and stub token transport. |
| Deterministic answer-artifact evaluation (citation/qrel/quote/reference overlap) | **Experimental CLI/API/UI, unreleased; unit, API and E2E verified** | Seven metrics, definitions, explicit undefined, full/partial coverage, immutable stored records, run-scoped API and Evaluation Lab import/result/reopen/download. No generation or LLM call; not semantic groundedness/faithfulness/answer relevance. See Phase 4.1 and 4.2 sections. |
| Experimental LLM judge (faithfulness, answer relevance) | **Experimental opt-in CLI + consent-gated API and Evaluation Lab creation form; persisted records, authenticated list/detail API, read-only stored-estimates panel; uncalibrated; fake-transport tests verified** | Consent/endpoint/API-key gates, fixed prompt/rubric hash, bounded evidence, strict per-claim verdicts, repeats, raw outputs/errors, valid `n`/CIs, raw modal agreement and defined-case claim-verdict Fleiss kappa. CLI or authenticated `POST /api/runs/{run_id}/judge-evaluations` results persist in `judge_evaluations`; authenticated list/detail and Evaluation Lab panel show stored records; no browser-triggered judge UI call. No live provider or separate groundedness metric. A CLI-only calibration worksheet/scorer exists (G22, Phase 4.16) but no human labels have been collected, so the judge remains uncalibrated. See Phase 4.4, 4.16 and 4.33. |
| Semantic groundedness / completeness / human-calibrated judge evaluation | **Not implemented (P1)** | No separate groundedness or completeness metric, claim extraction, actual human calibration (no labels collected) or second-rubric sensitivity study. A CLI-only blind worksheet/scorer (G22) exists; claim-verdict repeat κ is not human reliability; Evaluation Lab shows deterministic metrics and separately labelled stored uncalibrated judge estimates only. |
| Tauri 2 desktop shell | **Scaffold compiles, 1 Rust test passes; development launcher adds start/stop; not a packaged/verified desktop product** | Shell opens a configured loopback URL and still bundles no Python. `scripts/desktop_launcher.py` starts the current-environment Python engine and Tauri shell as siblings, hands the validated loopback URL over only through child env (never prints token), enforces startup timeout, and stops the engine on shell exit/failure; 5 Python tests cover parsing/handoff/cleanup/timeout. No installer, signing, updater, bundled runtime or clean-VM evidence. |

## Critical review dispositions

These are real issues found during the build/review loop, with how they were dispositioned. “Fixed” is backed by code + a test or a rerun where stated.

| ID | Finding | Disposition | Resolution / evidence |
|---|---|---|---|
| CR-01 | Ranking helpers could promote a mapped hit after an unmapped one because dedup dropped null placeholders before MRR/MAP/nDCG. | **Fixed** | Pass the slot-preserving sequence to ranking helpers. `tests/test_metrics.py::test_unmapped_hits_keep_their_rank_slot`; changelog. |
| CR-02 | Resolver silently picked the first document when two corpus documents shared a canonical URL. | **Fixed** | `_urls` records `None` ambiguity; metadata `webUrl` participates in canonical URL map; `test_canonicalize_url_and_resolver_are_conservative` asserts no guess. |
| CR-03 | Fixture executions of Microsoft adapters reported `api_calls=1` and could infer billing cost as if live. | **Fixed** | Fixture usage is `None`/unobserved and cost `unknown`; tests in `test_microsoft_adapters.py` assert this. |
| CR-04 | A run cancelled while the API worker was starting could surface as a failed job/spurious `job_failed` event. | **Fixed** | `_run_job` treats a terminal run as settled and does not overwrite a terminal run on races; `test_api.py::test_control_of_a_running_job_and_cancel_flow`; repeatedly rerun locally. |
| CR-05 | Markdown reports allowed raw HTML from untrusted run/dataset/provider fields to remain active in a Markdown renderer. | **Fixed** | Renderer works on a deep-escaped copy (`_markdown_text`), escapes HTML/formatting; `test_reports.py::test_reports_escape_html_and_markdown_from_untrusted_dataset_fields`; still not a substitute for rendering every Markdown viewer. |
| CR-06 | CSV exports could be used for spreadsheet formula injection via dataset/provider/error strings. | **Fixed** | CSV writer prefixes string cells starting `= + - @`, tab or CR with `'`; security/report tests assert the prefix. Consumers still must treat exports as untrusted. |
| CR-07 | Provider error text could echo bearer tokens or labeled secrets from response bodies into UI/errors. | **Fixed (defense in depth)** | `safe_error_message` truncates and `redact_sensitive_text` masks bearer and labeled credential patterns; tests assert secret non-echo. Residual: arbitrary non-credential provider text may still be attacker-controlled data; never treat it as trusted markup/instructions. |
| CR-08 | Browser page could be blank because tooltip portal FluentProvider inherited full-page `.fluent-root` styles. | **Fixed** | Scoped geometry/background to `#root > .fluent-root > .app-surface`; observed via Playwright screenshot and E2E. |
| CR-09 | Accessibility smoke found no `<main>` landmark; several sections also duplicated headings through sr-only h2/h3 labels. | **Fixed** | App shell uses `<main>`; hidden section labels are spans; E2E axe smoke reports zero smoke violations on four pages. |
| CR-10 | Compare URL sync could copy the launch bearer token back into `?token=` on direct deep-link load. | **Fixed** | URL sync deletes `token` from the params copy before `setSearchParams`; token is sessionStorage-only. The 2026-12-19 review added a dedicated Chromium E2E assertion: directly opening `/compare?token=…` leaves no token in the address bar (`apps/app/e2e/app.spec.ts`); `url.test.ts` covers token removal in URL writes. |
| CR-11 | UI trace table labeled claim cycles as “Attempts”, which could be misread as internal HTTP attempts. | **Fixed (clarified)** | Provider raw `attempts` remains claim-cycle count (migration untouched); Query Inspector now labels it “Worker claims”; response retry/throttle counts are shown separately. |
| CR-12 | A “limited” comparability status can coexist with `rankings_allowed=false` (warning-severity integrity limitations). | **Accepted, documented** | `limited` means limitations exist and rankings are withheld; `not_comparable` is used for hard blockers / K mismatch. UI shows both status and ranking-withheld copy; tests assert this behavior. Do not style it as a ranking. |
| CR-13 | Unjudged documents could be mistaken for relevant in nDCG or tuned via config. | **Accepted by design** | Unjudged gain is zero; `RunConfig.unjudged_relevance` accepts only 0; tests and reports disclose unjudged mapped counts. |
| CR-14 | Raw provider payloads in reports could leak tenant content. | **Accepted boundary** | Reports are built with `include_raw=False`; JSON/CSV/HTML/Markdown tests look for a raw fixture marker and must not find it. Raw stays in local workspace/store and the explicit local inspector view only. Workspace file protection remains operator responsibility. |
| CR-15 | Covered filters/access/result unit mismatches could be silently flattened into a leaderboard. | **Accepted boundary** | Preflight blocks unsupported filters and top-K; comparability withholds rankings for integrity limitations; synthetic/fixture labels propagate; query-level failures/missing values remain visible. Tests assert gate logic. |

No critical review item was silently dismissed. CR-10's direct-deep-link gap was closed in the follow-up review by an E2E direct `/compare?token=…` assertion; CR-07 retains an explicit residual risk rather than claiming total sanitization.

## Independent multi-agent review — 2026-12-19

After the first gate-complete snapshot, four independent reviewer agents audited the repository read-only in parallel: security/privacy, Python engine/metrics, Fluent UI/accessibility, and docs/CI/packaging. Each reproduced candidate findings where practical. The engine and UI reviewers then implemented the fixes in their own scopes with regression tests; the captain implemented the security and docs/CI fixes, integrated both workstreams, and reran the suites and gate ledger. This was an internal multi-agent peer review, **not** an external human security audit or user study.

### Review-round dispositions

All reproduced high/medium findings are fixed and covered by regression tests unless a residual is named below.

| ID | Area | Finding | Resolution / evidence |
|---|---|---|---|
| RR-01 | Engine/comparability | `compare_runs` accepted a document-level local run vs a passage-level Work IQ run as comparable, did not compare cross-run freshness, and reported comparable with zero shared completed queries. | Fixed. `evaluate_cross_run_checks` now checks the selected providers' result unit and equivalent freshness; compare requires at least two shared completed query ids and withholds rankings otherwise. Tests in `tests/test_runner.py` (`test_cross_run_comparison_withholds_mismatched_units_and_freshness`, `test_comparison_requires_at_least_two_shared_completed_queries`). |
| RR-02 | Engine/access | A corpus with document ACLs but no query `access_context` bypassed the access gate (unrestricted local view equated to remote identity trimming). | Fixed. Any document-level ACL triggers the access gate; unverified remote trimming with no context now withholds rankings. `tests/test_comparability.py::test_document_acls_without_query_context_block_remote_trimming`. |
| RR-03 | Engine/freshness | Equal remote freshness declarations failed because the check compared provider-prefixed labels. | Fixed. Normalized `index_freshness` values are compared directly; missing/different values still block. `tests/test_comparability.py::test_equal_remote_freshness_values_are_comparable_and_differences_block`. |
| RR-04 | Engine/state | An in-flight worker could reopen a cancelled item after pause→cancel, leaving completed evidence in a cancelled run. | Fixed. Store item updates are conditional on `status='running'` and claim `attempts`; claim-attempt tokens and transaction-checked run transitions added. `tests/test_runner.py::test_pause_then_cancel_during_active_call_keeps_cancelled_items`. |
| RR-05 | Engine/retry | Pausing during retry backoff marked the query failed and resume could not use the retry budget. | Fixed. An interrupted backoff/retry releases the item to pending; resume executes it. `tests/test_runner.py::test_pause_during_retry_backoff_requeues_query_for_resume`. |
| RR-06 | Engine/observability | Retry and throttle counters were lost on failed calls and progress omitted failures. | Fixed. Failure evaluations retain counters via additive defaulted `QueryEvaluation.retry_count/throttled_count` (stored in existing evaluation JSON; old rows read as 0); list progress counts completed+failed. `tests/test_runner.py::test_failed_calls_keep_retry_counts_and_list_progress_is_complete`. |
| RR-07 | Engine/metrics | Hits beyond K could change top-K metrics/diagnostics through dedup and rates. | Fixed. The evaluator slices to K before dedup/counting. `tests/test_metrics.py::test_hits_beyond_k_do_not_change_top_k_metrics_or_diagnostics`. |
| RR-08 | Engine/resolver | Nested metadata candidates beat direct candidates; an ambiguous URL stopped resolution before later unambiguous IDs were tried. | Fixed. Direct metadata candidates resolve first and ambiguity continues to later explicit candidates. `tests/test_providers.py::test_resolver_prefers_direct_metadata_and_continues_past_ambiguous_urls`. |
| RR-09 | Engine/preflight | Preflight scanned filters (and ACL checks) for every dataset query, not just selected `query_ids`. | Fixed. `collect_filter_errors` and comparability gates use selected ids. `tests/test_comparability.py::test_preflight_filter_and_access_checks_use_only_selected_queries`; CLI fixture smoke in `tests/test_review_workflow.py`. |
| RR-10 | Engine/datasets | Combined JSONL import discarded caller dataset id/version/name; exported `dataset.json`/`dataset.jsonl` directories were not auto-detected. | Fixed and covered by `tests/test_datasets.py::test_jsonl_import_honors_identity_and_combined_export_dirs_autodetect`. |
| RR-11 | Engine/reports | CSV `relevant_count` and `retrieved_count` columns were blank because completed provider detail lacked the values. | Fixed. Provider detail exposes evaluation counts and the CSV writer populates them; regression assertions in `tests/test_reports.py`. |
| RR-12 | Engine/cost | Unknown estimated cost rendered as `0.0`; run-list vs progress() fractions disagreed after failures. | Fixed. Unknown estimated totals stay `None`; progress uses the same completed+failed fraction. `tests/test_runner.py::test_unknown_estimated_cost_is_not_reported_as_zero` and the progress assertions in the retry-count test. |
| RR-13 | Security/Graph | Filtered Graph Search spliced raw query text into KQL, so crafted `)`/`OR` query text could escape the canonical filter group. | Fixed. `build_graph_query_string` refuses filtered query text with KQL operator keywords or grouping/quote/backslash/newline punctuation before transport; safe text remains grouped AND the allowlisted filter. Preflight now runs the query-aware provider hook too. `tests/test_review_security.py` (escape parametrization, safe/unsafe provider transport, preflight). Live KQL behavior remains unverified. |
| RR-14 | Security/reports | Markdown reports left untrusted link/image syntax active. | Fixed. `_markdown_text` backslash-escapes link/image punctuation/backticks/backslashes after the existing HTML/table/line neutralisation. `tests/test_reports.py::test_markdown_report_neutralizes_untrusted_links_images_and_backticks`. |
| RR-15 | Security/reports | Absolute `fixture_path` leaked into JSON reports/run detail despite basename-only public config views. | Fixed. Run-detail/report config passes through the public sanitizer; absolute paths absent from JSON/HTML/Markdown/CSV; basename retained for config views. Regression assertions in `tests/test_reports.py`. |
| RR-16 | Security/static | CSP was attached only to an exactly named/cased `index.html`; case/non-index HTML could be served without it. A `%00` static path raised an uncaught ValueError and dropped the connection. | Fixed. CSP/no-cache applies to every `.html` response (case-insensitive suffix); static path/URL errors return a clean 404. `tests/test_review_security.py::test_every_html_response_gets_csp_including_non_index_and_case_variant` and `test_nul_byte_in_static_path_is_a_clean_404_not_a_dropped_connection`. |
| RR-17 | Security/Work IQ | Work IQ stop error text was appended to the stored/displayed error without bearer/labeled-secret redaction. | Fixed. `redact_sensitive_text` is applied (before truncation) in `normalize_workiq_tool_result`. `tests/test_review_security.py::test_workiq_error_message_redacts_bearer_like_secrets`. |
| RR-18 | Security/OAuth | The loopback callback consumed a wrong-state/error callback before checking state; the full login flow also stored capture on the handler instance instead of the class the loop reads (a latent timeout bug found while reproducing the finding). | Fixed. The handler accepts/captures only a callback whose state matches the active PKCE flow, ignores stray/wrong callbacks (400) without ending the wait, and stores capture on the class. The loop checks state before error. Full fake-browser + token-transport test: `tests/test_review_security.py::test_login_with_pkce_ignores_wrong_state_callback_and_accepts_the_matching_one`. At review time no live tenant flow had been performed; see the limited live smoke section for the later result. |
| RR-19 | Security/E2E | E2E setup diagnostics could include the launch URL/token on startup failure; a custom `COPILOT_E2E_TOKEN` would be echoed. | Fixed. `redactDiagnostic` scrubs the token, `?token=` values and bearer-like strings from captured stdout/stderr and init failures in `apps/app/e2e/global-setup.ts`. Covered by code inspection and the passing E2E run; no dedicated failure-path test added. |
| RR-20 | UI/failure state | Runs where every call failed told users to inspect errors but early-returned before rendering QueryExplorer, hiding all diagnostics from the page. | Fixed. QueryExplorer (and its Inspect buttons) renders for zero-completed runs; only metrics/charts get the empty state. `apps/app/src/pages/RunDashboard.test.tsx` and `RunDashboard.tsx`. |
| RR-21 | UI/session | A stale/invalid stored bearer or token rotation trapped the tab in 401 error blocks; empty `?token=` could override a valid stored token. | Fixed. A 401 clears session storage/in-memory token and wakes the SessionGate with a reconnect explanation; empty token falls back to stored token and is still stripped; auth-header errors are not mislabeled as engine-unreachable. `client.test.ts`, `SessionGate.test.tsx`. |
| RR-22 | UI/Builder | Late `/api/overview` overwrote edited K/concurrency/bootstrap values and always sent `store_raw_responses:true`, overriding workspace privacy defaults when overview failed. | Fixed. Per-field edited tracking means late overview only fills untouched fields; raw-storage starts unknown/disabled and is omitted from payload until known or explicitly toggled. `BenchmarkBuilder.test.tsx`. |
| RR-23 | UI/live evidence | Open Query Inspector, Reports preview, and Compare output fetched once while the active run polled, so partial evidence stayed visible/downloadable after the run advanced. | Fixed. Detail/report/compare query keys include run progress revisions and the inspector is keyed on selected run/query; stale previews are not shown/downloadable while refreshing. `QueryInspector.test.tsx`, `Reports.test.tsx`, `Compare.test.tsx`; E2E flow still passes. |
| RR-24 | UI/trends | Quality trend merged series for different top-K and different provider execution modes by provider name only. | Fixed. Series are identified by provider identity, execution mode, and K with safe synthetic keys and disambiguated labels/columns. `charts.test.tsx`, `Overview.tsx`. |
| RR-25 | UI/responsive | At 900–1024 px dashboard tab strips/section headings overflowed horizontally; Overview tabs did too; the collapsed sidebar command trigger became a blank box. | Fixed. Section headings wrap, tab strips scroll inside their panel, grids collapse earlier, and the collapsed command trigger keeps its search icon. Reviewer measured zero `page-scroll` overflow and visible tabs at 1024/900/700 px on a mocked Vite preview (Overview and RunDashboard). This is not a full cross-viewport E2E matrix. |
| RR-26 | UI/compare | Compare displayed a bogus Coverage row (no paired values) despite valid micro summary coverage. | Fixed. Unpairable paired metrics (`n===0`) are omitted from the paired-difference table; coverage remains summary-level. `Compare.test.tsx`. |
| RR-27 | UI/controls | Pending/queued runs showed a Resume button that always failed while an active job owned the run. | Fixed. Resume is shown only for paused runs; pending/queued runs show the appropriate queued controls. `RunDashboard.test.tsx`. |
| RR-28 | UI/deep links | `?query=` was one-way/stale: closing or inspecting another query did not update the URL, and reload reopened a closed drawer. | Fixed. Query param is synced on open/close/inspect with replace semantics and token dropped from URL writes. `RunDashboard.test.tsx`, `url.test.ts`; direct token-stripping E2E assertion added. |
| RR-29 | Docs/fixture workflow | README/docs promised fixture-mode Microsoft adapter validation, but the only shipped dataset's filtered queries blocked preflight even when `query_ids` selected one unfiltered query. | Fixed in engine (RR-09) and docs. README, FEATURES, and examples now state the filter contract and give an unfiltered `query_ids` config recipe. Captain verified CLI fixture Copilot run: 1 completed call, comparability `limited`, rankings withheld; filtered query still exit 2 `CONFIG_ERROR`. `tests/test_review_workflow.py::test_cli_fixture_run_uses_selected_query_and_still_blocks_unexpressible_filter`. |
| RR-30 | Docs/security | Default `.copilot-rag-benchmark/` workspace (datasets, raw payloads, reports) was not gitignored. | Fixed in `.gitignore`; `git check-ignore` confirms config/dataset paths under it are ignored. |
| RR-31 | Docs/gate | The G7 docs gate claimed link/consistency checking it did not perform. | Fixed. `verify-project-docs.mjs` now parses project-authored Markdown local links, resolves relative targets, requires at least 50 links, and fails on broken links; `scripts/README.md` describes it. Latest run: 114 local links across 29 Markdown files resolve. |
| RR-32 | Workflow/doctor | `doctor` on a missing workspace created the default workspace directory as a side effect of a writability probe. | Fixed. Missing-workspace diagnostics check the nearest existing ancestor with `os.access` without creating anything; existing workspaces still probe. `tests/test_review_workflow.py::test_workspace_diagnostics_does_not_create_a_missing_default_workspace`. |
| RR-33 | Docs/dev | DEVELOPMENT said the app's `packageManager` was committed, but package.json had no such field. | Fixed. Added `"packageManager": "pnpm@12.29.0"`; `pnpm --dir apps/app install --frozen-lockfile` with network passes and lockfile is up to date. (Offline install failed only because this host lacked cached registry metadata.) |
| RR-34 | Docs/CLI | README said `--json` was available on every command, but `serve` has no such option. | Fixed. README now says data/workflow commands accept `--json` and points to `<command> --help` (`serve` is a long-running server without it). |

One docs-review note was **not** changed: `GATES.md`'s `OWNS: **` line was treated as the pipeline-wide ownership wildcard, not a malformed entry—`gate-lint` and `gate-check` accept it and the ledger has run through both. No action was taken on that non-finding.

### Residuals from the review round

- **Graph filtered-query usability:** filtered Graph Search now fails closed for query text containing common KQL operator keywords, parentheses, quotes, backslashes, or newlines. This is safer but may reject legitimate natural-language filtered queries; live verification of a safe escaping strategy is future work. No live filtered query was attempted (the 2026-12-19 smoke used unfiltered queries).
- **Pause/backoff counters:** retries/throttles accrued before a pause interrupts a backoff wait are not persisted with the released pending item (to avoid a schema expansion); the item resumes with its retry budget but without those historical counts. Failed calls from runs created before this change also read as 0 counters.
- **Compare-level run checks are conservative:** the left/right run-level comparability summary still considers all providers configured in each run; the new cross-run checks explicitly cover the selected providers' result unit and freshness.
- **Responsive/a11y evidence:** the new viewport measurements were taken on a mocked Vite preview for Overview and RunDashboard, not on every engine-backed route. The Chromium E2E suite now has three flows at 1440×1000 plus axe smoke, including first-run onboarding; no manual screen-reader or full WCAG audit was performed.
- **Live/unverified boundaries remain:** no Microsoft tenant credentials were available; OAuth/Graph/Work IQ behavior, live billing, effective ACL trimming, optional embeddings/MCP/keyring paths, Windows/Linux, and desktop packaging remain unverified as listed below. The internal agent review is not an external security audit.

## Remaining limitations and next evidence required

| Limitation | Severity for current claims | What would resolve it |
|---|---|---|
| No broad live Microsoft tenant validation yet — only a six-call, one-tenant smoke: Graph Search returned hits for 3/4 unfiltered queries; Copilot Retrieval got HTTP 403 `User does not have valid license`; Work IQ was not enabled. Filters, paging, ACL trimming, throttling, schema breadth, billing and actual result quality remain unknown. | **Medium–High** — no live quality/vendor-performance claim is justified | Consented tenant owner pilot: confirm Copilot licence/entitlement, enable Work IQ, then record requests/responses, limits, costs, ACL mapping and real qrels; revise provider status/UI only with dated evidence. |
| No calibrated semantic judge or separate semantic groundedness/completeness metric. Deterministic answer-artifact checks exist through CLI/API/Evaluation Lab, but citation/qrel relevance, quote containment and reference overlap are structural/lexical proxies, not claim entailment. | **High** for a “complete RAG evaluation product”; not a hidden bug in retrieval scope | Use the G22/G24 calibration worksheet, single/pairwise agreement and coefficient bootstrap intervals with a pre-registered sample and multiple trained annotators; no labels have been collected. Add second-rubric/judge sensitivity, consent/redaction boundaries, then judge evaluation UI/reports after tests. |
| Experimental LLM judge is uncalibrated: only fake/loopback transports were tested; no live provider call, no claim extraction, completeness or separate groundedness. Authenticated consent-gated API creation (G29) and an Evaluation Lab judge creation form (G30) exist alongside the CLI; records include raw outputs/config/prompt snapshots which may echo content; prompt-level injection containment is not a security boundary; endpoint retention/residency is outside the engine; raw modal agreement is not chance-corrected, while claim-verdict Fleiss κ is descriptive repeat consistency only, not human calibration. | **High** for any semantic quality or provider-comparison claim; bounded evidence claim for the opt-in CLI/API/UI and records | Verify against consented live providers, add human calibration and sensitivity evidence, treat the adversarial structural tests as limited evidence rather than a guarantee, review redaction/endpoint policy and keep estimates separate from deterministic metrics. |
| Answer generation is experimental: optional CLI `answers generate-llm` and stateless authenticated `POST /api/runs/{run_id}/llm-answers` can call an OpenAI-compatible model with explicit consent, fixed prompt and strict answer/citation validation (G26/G27), but only fake transports were tested, it is single-call with no variance estimate, and it has no persistence, auto-evaluation or live-provider verification (an opt-in Evaluation Lab panel now exists). The deterministic extractive baseline remains lexically derived, not synthesis. Producer metadata is unverified; structural/judge metrics can be gamed or reflect missing context. | **High** for full product completeness; bounded evidence for the opt-in CLI and deterministic artifact evaluation | Verify a consented live generator, add UI/API workflow with consent/redaction and persistence decisions, repeat/sensitivity/calibration evidence, and preserve generator identity; keep deterministic and judged results distinct. Stored deterministic records are immutable and keyed by artifact SHA-256 but claim text is not stored. |
| Tauri desktop shell is not a packaged product; the dev launcher starts/stops a source-checkout engine but there is no bundled Python runtime, signing, installer, updater, or clean-VM run. | **Medium–High** relative to desktop distribution requirement | Bundle a verified Python runtime/sidecar and installer, sign/notarize, add update policy and clean-VM verification on each OS; the launcher remains a developer tool only. |
| No live Windows/Linux local execution evidence; matrix CI is checked in but unobserved. | **Medium** | Run CI and link results; fix platform-specific failures; collect platform-specific screenshots/test evidence. |
| Accessibility is automated smoke only (Chromium + 13 axe rule families; not full WCAG 2.2). | **Medium** for a11y conformance claim | Full automated axe/WCAG runs, keyboard sessions, screen-reader manual testing, contrast review, user testing; address findings. |
| Synthetic data is artificial and fixtures are recorded; neither is enterprise/vendor evidence. | **High interpretation bound** | Use real, consented, licensed datasets with annotation guidance; report sampling/annotation limitations; do not relabel synthetic claims. |
| External provider plugins are trusted in-process Python code: env-loaded modules run with engine privileges and there is no sandbox, signature, dependency isolation, installation UI, auto-discovery, browser E2E or reload API. Metadata/live-verification fields are author-declared (engine always reports `live_verified=false`). | **Medium** for shared-host/production plugin ecosystems | Keep the trusted-local scope explicit; add signed/isolated execution, compatibility/versioning, admin allowlist, lifecycle/uninstall and a reviewed plugin deployment before broadening claims. |
| Optional embeddings, MCP SDK live transport, keyring auth login and the browser OAuth flow's keyring-save path were not exercised end to end. The real browser OAuth flow was only a limited smoke (no keyring-save path). | **Medium** | Install extras in a controlled environment, run model download/live flow tests, record failures/limits; keep default claims at verified baseline. |
| No external human security audit, penetration test, or continuous fuzzing program. A dependency-advisory CI job is now defined (unobserved) and the 2026-12-19 local advisory lookup cleared the current Python and Node locks, but results are point-in-time; the multi-agent review was internal and focused. | **Medium** | Observe the new CI audit, add SBOM/provenance and independent human review, and broaden fuzzing; treat alpha as best-effort. |
| CSV/HTML/Markdown consumers may interpret escaping differently; report safety is mitigation, not proof for every viewer. | **Low–Medium** | Test target viewers, document supported rendering, continue safe output defaults and untrusted-export warning. |
| No production performance/load evidence; single-process SQLite/UI. Route-level bundle splitting/G15 and a synthetic local scale probe (52→5,200 docs; ~0.06→4.77 s median; peak RSS 46→372 MiB; no SLA) give limited local baselines. There is still no concurrent-user/load, network/latency or large-corpus production profiling. | **Low** for v0.1 scope, **Medium** for scale claims | Run load/concurrency tests on representative corpora and provider sets; profile UI/runner/SQLite; measure initial-route network/load time; split the shared charts chunk further if needed. |
| Dataset interchange remains bounded in the browser: canonical JSON only (≤2 MB), while JSONL/BEIR/CSV/Parquet import/export and explicit import-replace remain CLI. First-run browser onboarding, synthetic generation, canonical JSON export/import and the dataset explorer are implemented. | **Low–Medium** (interchange convenience, not core loop integrity) | Add bounded browser import/export for other formats with validation, documented size/streaming limits and explicit replace confirmation. |
| `git_commit` in environment snapshot is only populated when env vars are provided; local working tree had no release commit. | **Low** | Set commit env in release CI; produce tagged release evidence; keep source bundle available for reproducibility. |
| Typing/claim-level “attempts” semantics were confusing; label changed in UI, underlying field name kept for schema stability. | **Low** | Consider explicit schema rename/migration in a later contract version; keep docs clear. |
| Graph Search filtered-query usability: query text containing common KQL operator keywords, grouping/quote punctuation, or newlines is now refused fail-closed because safe KQL escaping cannot be verified from documentation alone. | **Low–Medium** (usability, not integrity) | Validate a safe escaping/quoting mechanism against a consented live tenant, then add tests and update adapter copy; do not silently weaken the refusal before then. |
| Historical review-round residuals: retries/throttles accrued before a pause interrupts backoff are not persisted with the released pending item; failed calls recorded before this change show 0 counters; compare's run-level summary still considers all providers in each run while cross-run checks cover the selected providers. | **Low** | Add a schema-versioned per-attempt counter ledger if needed; scope run-level compare summaries to selected providers with tests. |
| Responsive/a11y verification is still partial: new 1024/900/700 px checks were on a mocked preview for Overview and RunDashboard (not every engine-backed route); E2E now has three flows at 1440×1000 including onboarding; no manual screen-reader study. | **Medium** for a11y claim | Add engine-backed responsive E2E coverage at those widths, keyboard/screen-reader sessions, full WCAG audit; keep the current smoke-only claim. |

## Gate-oriented definition of done for this snapshot

- **G1 Research documents:** eight sourced docs exist and pass structural/source/placeholder checks.
- **G2 Python tests:** 600 passed; 86% statement/branch coverage measured separately.
- **G3 Clean CLI workflow:** clean temp workspace init→validate→real local run→safe resume refusal→compare→four reports→dataset export; passed.
- **G4 UI tests/build:** 99 Vitest tests in 17 files passed; typecheck and production build succeed.
- **G5 Browser E2E:** four Chromium flows against the engine pass, including builder→run→evidence→compare→reports→Evaluation Lab answer import, generated-answer and judge creation against fake loopback endpoints, Datasets synthetic generation → canonical JSON download → changed id/version import → detail accessibility smoke, direct-link token stripping and isolated onboarding.
- **G6 Security slice:** secret handling, KQL injection, Graph filter-scope refusal, report safety, PKCE state flow, CSP, auth/Host/Origin/path traversal, fixture/raw boundaries, and the review-round security regressions pass.
- **G7 Project docs/CI/scorecard:** repository docs, license, contribution paths, CI definition, templates, examples, the live-validation and regression-gating records, this scorecard, and local Markdown link resolution (188 links across 36 project Markdown files) are checked by the documentation gate; required sections are present.
- **G8 Review dispositions:** both the foundation CR table and the 2026-12-19 RR table record fixes, accepted boundaries, and remaining limitations against measured evidence; no unresolved critical item is presented as done.
- **G9 Deterministic answer evaluation:** worked-example citation/qrel/quote metrics, contract rejection, undefined/abstained behavior, lexical reference overlap, seeded macro summary, full/partial coverage and CLI JSON/file output are verified by `scripts/verify-answer-evaluation.mjs`.
- **G10 Answer-lab integration:** persisted answer evaluations (`answer_evaluations` append-only store), authenticated run-scoped create/list/detail API validation, and the Evaluation Lab import/result/reopen/cached-provider regressions pass via `scripts/verify-answer-lab.mjs`; the full browser flow is exercised by G5.
- **G11 Experimental LLM-judge foundation:** endpoint safety, explicit consent/API-key gates, prompt/payload identity, strict judge-output validation, repeat averaging and raw agreement, context-budget truncation, per-repeat error isolation, full-coverage joining and CLI fake-transport success/refusal pass via `scripts/verify-llm-judge.mjs`. No live judge provider was called.
- **G12 Python static lint:** `uv run ruff check . --no-cache` reports `All checks passed!` via `scripts/verify-lint.mjs`; CI runs the same command. The documented CLI-only B008 per-file exception is in `pyproject.toml`.
- **G13 Regression gate:** direction-aware paired thresholds, comparability withholding, insufficient-evidence handling, API gate parameters, CLI exit codes including fail-closed evidence requirement, and the Compare lab form/render path pass via `scripts/verify-regression-gate.mjs`.
- **G14 Judge persistence and review API:** immutable `judge_evaluations` records, CLI auto-store, authenticated list/detail review API, cascade and the Evaluation Lab stored-estimate panel pass via `scripts/verify-judge-persistence.mjs`; the consent-gated creation route is separately G29 and no judge endpoint is called by the gate.
- **G15 Frontend bundle budget:** the production build has a 530.29 kB raw / 160.27 kB zlib-gzip entry after the dataset JSON import UI, eleven lazy page chunks and 17 JS chunks total; `scripts/verify-bundle-budget.mjs` enforces entry ≤600 kB raw, ≤170 kB gzip and ≥10 lazy imports.
- **G16 Extractive answer baseline:** deterministic query-term sentence selection, exact context-rank citations, provenance, abstention, coverage and CLI `answers generate` → `answers evaluate` handoff pass via `scripts/verify-extractive-answers.mjs`; no provider, LLM or judge is called.
- **G17 Extractive API and Evaluation Lab integration:** authenticated stateless generation (option validation, document response, no generation history), Evaluation Lab generate → loaded artifact → evaluate flow and provider-change clearing pass via `scripts/verify-extractive-integration.mjs`.
- **G18 External provider plugin contract:** public registration and metadata/capability/factory validation, completed local plugin run, explicit env-module loading through the real CLI, working example through the real CLI, and API/CLI default-local config paths for a non-built-in key pass via `scripts/verify-provider-plugins.mjs`. Plugins remain trusted in-process code with `live_verified=false` and no sandbox/auto-discovery; a missing env module also returns a structured CLI JSON `CONFIG_ERROR` (exit 2).
- **G19 Malformed import boundary:** wrong JSON collection/manifest shapes, invalid UTF-8, non-object BEIR metadata, non-finite/missing qrel grades, bad CSV encoding and unknown JSONL record types return `DatasetValidationError` (never raw parser exceptions or silent zero grades), while valid exports still round-trip; checked by `scripts/verify-import-robustness.mjs`.
- **G20 Judge repeat agreement:** Fleiss kappa known-example/undefined cases, per-answer claim-verdict κ and summary mean/count, CLI/Eval Lab display wording and absence of human-calibration claims pass via `scripts/verify-judge-agreement.mjs`. κ requires at least two valid repeats and two claims and category variation; it is repeat consistency, not human calibration.
- **G21 Non-string provider-key request boundary:** API preflight and CLI config-file paths reject list/dict provider keys with structured `ConfigError`/HTTP 400 before membership lookup; real-server parameterized cases, CLI case and full API/CLI suites pass via `scripts/verify-provider-key-validation.mjs`.
- **G22 Human-review calibration worksheet/scorer:** `answers calibration-template` builds a blind, provenance-checked worksheet from a stored judge evaluation plus matching answers; `answers calibration-score` validates labels and reports coverage, confusion matrices, Cohen κ and quadratic-weighted relevance κ with no persistence. Real CLI, provenance/user-error and coefficient-example tests pass via `scripts/verify-judge-calibration.mjs`.
- **G23 Schema compatibility guard:** `RunStore` refuses newer, negative, unmigrated older and unversioned-existing SQLite databases without restamping; fresh/current workspaces still initialize, and `DatasetManifest` rejects unsupported schema versions. Nine cases run via `scripts/verify-schema-compatibility.mjs`; `docs/SCHEMA_COMPATIBILITY.md` records the migration checklist and non-goals.
- **G24 Multi-annotator calibration agreement:** `answers calibration-agreement` validates each independently labelled worksheet with calibration-score rules and reports per-pair complete-case n/agreement plus defined-only Cohen claim κ and quadratic-weighted relevance κ means. Three-annotator end-to-end test covers missingness, undefined coefficients, duplicate id/single-file rejection and no persistence via `scripts/verify-annotator-agreement.mjs`. No consensus label or calibration claim.
- **G25 First-run browser onboarding:** an uninitialized loopback workspace still requires the per-process token, exposes status/health only, returns structured 409 elsewhere and an idempotent validated initialize action; the Fluent WorkspaceGate blocks app routes, offers optional demo data/empty workspace, and handles refetch/error via `scripts/verify-workspace-onboarding.mjs`.
- **G26 Optional LLM answer generation (CLI-only):** explicit consent plus endpoint/API-key safety guards a fixed prompt and single JSON question/bounded-evidence message; strict answered/abstained JSON and in-range citation ranks become an ordinary answer-artifact document plus audit report without persistence, auto-evaluation, API/UI exposure or live-provider claims.
- **G27 Stateless LLM answer-generation API:** authenticated loopback `POST /api/runs/{run_id}/llm-answers` requires consent and strict config, reads only the fixed server-side generation-key env var, maps invalid/upstream output to 502 codes, returns an evaluator-accepted document with no persistence, and is covered by the API test.
- **G28 Evaluation Lab LLM generation panel:** an explicit consent checkbox gates the endpoint/model form; the returned document enters the answer-artifact slot with multi-citation review/download and evaluate handoff; provider changes clear LLM output/consent, errors stay visible without filling the slot, and no generation record is stored.
- **G29 Consent-gated LLM-judge creation API:** authenticated `POST /api/runs/{run_id}/judge-evaluations` accepts strict judge config and a full answer document, requires consent, reads only the fixed server-side judge key, performs repeated fake-transport judgments, persists one immutable evaluation, and rejects invalid/incomplete input before transport with no save.
- **G30 Evaluation Lab LLM-judge creation form:** endpoint/model/repeats plus explicit consent enable the authenticated judge-creation POST for the loaded full-coverage answer artifact; success selects the stored evaluation in the read-only estimates view, and creation is disabled without an artifact, consent or with partial coverage allowed.
- **G31 Desktop scaffold and launcher verification:** Rustfmt check and clippy (`--all-targets`, warnings denied) pass, `cargo check` succeeds for the Tauri 2 scaffold, its Rust loopback-only URL validation unit test passes, and the five Python launcher tests prove loopback URL validation, env-only token handoff, timeout handling, empty-command refusal and engine cleanup. This covers a development-only launcher, not installer/signing packaging. `node scripts/verify-desktop.mjs` must print `desktop scaffold and launcher verification passed`.

Passing these gates means the stated v0.1 foundation, experimental deterministic answer-artifact scope, extractive answer baseline plus API/Evaluation Lab integration, uncalibrated judge records, clean static analysis, engine-shared regression gate, budgeted route-level frontend split, trusted external provider plugin contract, malformed-import boundary, chance-corrected claim-verdict repeat agreement, non-string provider-key request validation the human-review calibration worksheet/agreement scorer, and first-run browser onboarding were exercised. The separate limited live smoke is recorded above. It does **not** mean broad Microsoft live behavior, calibrated semantic grounded-answer quality, a live judge provider, wall-clock UI performance, desktop distribution, or full enterprise readiness exists. Those are listed above as future work and are intentionally not hidden behind a green badge.
