# Roadmap

This roadmap separates what exists from what is next. It is not a promise of dates. The v0.1 foundation was built on 2026-12-18; see [QUALITY_SCORECARD.md](QUALITY_SCORECARD.md) for the verified boundary.

## Phase 0 — Research and contracts (complete)

Eight sourced research documents under [docs/research](research/) cover API capabilities, limitations, provider design, evaluation methodology, competitive context, licensing/cost, Fluent design, and feasibility. They are a dated documentary review; not live tenant verification.

## Phase 1 — Local benchmark foundation (delivered in v0.1.0)

- Dataset contracts, validation, deterministic synthetic suite, canonical storage, import/export formats.
- Metrics with worked-example tests, missingness and duplicate semantics, seeded bootstrap statistics, paired comparison.
- Checkpointed runner with bounded retries/Retry-After, pause/cancel/resume, failure isolation, cost observations with explicit unknowns.
- Typer CLI and loopback API with bearer session authentication and local-first workspace.
- Self-contained script-free HTML, escaped Markdown, JSON, CSV reports.

## Phase 2 — Retrieval adapters (local verified; limited Microsoft Graph Search smoke)

Delivered: four local reference baselines, Copilot Retrieval v1.0 adapter, Graph Search adapter, Work IQ retrieve normalizer/fixture path, optional live transports, allowlisted KQL filter translation, resolver, fixture tests.

Also delivered (G18): a public trusted external-provider plugin contract (`register_provider`, explicit `COPILOT_RAG_PROVIDER_PLUGINS` module loading, validated capability/factory path and mode-aware API/CLI config builders) plus a working example. Plugin top-level import/registration remains trusted in-process code; optional child-process isolation and macOS sandbox confine factory/query execution only. There is no auto-discovery or installation UI; see [PROVIDER_PLUGINS.md](PROVIDER_PLUGINS.md). This does not change any Microsoft provider live-verification status.

2026-12-19 limited live smoke: delegated PKCE sign-in succeeded. Graph Search returned real hits in 3 of 4 unfiltered queries (limit 3) in the signed-in Avarante tenant; Copilot Retrieval reached the service but returned HTTP 403 `Authorization Failed - User does not have valid license`; Work IQ was not enabled (no service principal). See [LIVE_VALIDATION.md](LIVE_VALIDATION.md). This is not broad live verification and does not satisfy the evidence items below.

Still needed before live claims:

1. Confirm the Copilot licence/entitlement and enable Work IQ, then run a consented tenant pilot with a real delegated identity; record tenant/licensing preconditions and the signed-in principal mapping.
2. Validate effective permission scope against dataset ACL contexts; record unavoidable mismatches as comparability warnings.
3. Capture observed rate-limit behavior, Retry-After, request ids, sensitivity metadata, usage/billing evidence, and schema drift.
4. Gate live-verified wording on checked-in evidence with dates/versions, not on the existence of an adapter.
5. Add a fixture recorder/redaction workflow from sanitized live responses.

The Work IQ retrieve tool remains public preview; its schema and pricing may change. No live beta/perf claims should be made from fixtures.

## Phase 3 — Fluent 2 browser application (delivered in v0.1.0)

Delivered: twelve routes, guided builder with preflight, run dashboard with progress and live polling, Query Inspector, compare with paired difference plot and query-level disagreements, reports preview/download, settings and themes, command palette, accessibility smoke checks in Playwright.

Delivered 2026-12-19: route-level code splitting with an AppShell Suspense fallback; the entry is 530.47 kB raw / 160.34 kB zlib-gzip with 11 lazy page chunks, enforced by gate G15 (budget 600 kB raw / 170 kB gzip, ≥10 dynamic page chunks). The shared charts chunk (417.5 kB raw) remains a page dependency. First-run browser onboarding (G25) now starts from an uninitialized loopback path, shows a Fluent setup gate and can create an optional deterministic demo workspace through an authenticated setup route; an empty workspace can load that demo later from Overview without CLI commands.

Next polish candidates:

- Further UI payload tuning and measurement: the shared charts chunk is 417.5 kB raw; measure initial-route network/load times and split charts further if needed.
- Broader browser matrix (currently Chromium via Playwright; axe smoke covers 13 rule families, not full WCAG conformance).
- Deeper keyboard and screen-reader sessions with real assistive-technology users.

## Phase 4 / P1 — Grounded-answer and judge evaluation (in progress; deterministic slice delivered 2026-12-19)

**Delivered, experimental CLI/API/UI:** a separately versioned answer-artifact contract family (`schema_version` `"1.0"`): answered/abstained artifacts, claims, in-context `hit_rank` citations, optional quotes, caller-supplied producer metadata. `copilot-rag-benchmark answers evaluate`, `POST /api/runs/{run_id}/answer-evaluations`, and the Evaluation Lab page evaluate imported artifacts against a completed run's recorded top-K and qrels for one provider; run-scoped list/detail GET routes and the lab reopen stored results. Successful evaluations are stored as immutable records in the workspace SQLite `answer_evaluations` table, append-only and cascade-deleted with the run. The deterministic evaluator (`deterministic-citation-reference-v1`) reports seven metrics with definitions, valid `n`, seeded bootstrap CIs and explicit undefined values: citation in-context rate, citation judged-relevant rate, claim citation coverage, claims with a judged-relevant citation, normalized citation-quote match rate, reference token F1 and reference exact match. Full coverage is required by default; `--allow-partial` evaluates the intersection and records missing answer/retrieval ids. It is not semantic groundedness, faithfulness, answer relevance, claim entailment, or an LLM-judge score. See [EVALUATION_METHODOLOGY.md](../EVALUATION_METHODOLOGY.md), [examples/README.md](../examples/README.md), `tests/test_answer_evaluation.py`, `tests/test_api.py`, and `apps/app/src/pages/EvaluationLab.test.tsx`.

**Experimental LLM judge (uncalibrated; opt-in CLI and consent-gated API creation, persisted records):** `answers judge` can send imported answers, supplied claims and a bounded recorded-evidence view to one OpenAI-compatible chat-completions endpoint only after explicit consent. It records prompt/rubric identity and hashes, endpoint/model/decoding settings, strict claim verdicts and answer-relevance ordinals, raw outputs, repeat statuses, valid `n`, seeded bootstrap CIs, raw modal agreement and defined-case claim-verdict Fleiss κ. It reports two model-estimated metrics: faithfulness (supported supplied claims) and answer relevance (rubric ordinal mapped to 0–1). Invalid output/transport errors are recorded per repeat and excluded, never coerced. Successful results are immutable `judge_evaluations` records; authenticated list/detail API and the Evaluation Lab **Stored LLM-judge estimates** panel display them. Consent-gated authenticated `POST /api/runs/{run_id}/judge-evaluations` now also creates a judge evaluation (G29) using only the fixed server env key; the Evaluation Lab also has a consent-gated judge creation form (G30) that loads the answer artifact and selects the saved evaluation; there is still no API-key field, provider comparison, claim extraction, separate groundedness/completeness metric, actual human calibration or live-provider verification. See ADR 0006, `tests/test_llm_judge.py`, and `tests/test_judge_persistence.py`. A CLI-only calibration worksheet/scorer now exists (G22): `answers calibration-template` builds a blind review sheet from a stored evaluation plus exact matching answer artifact, and `answers calibration-score` validates filled labels and reports coverage, Cohen claim κ and quadratic-weighted relevance κ. No human labels have been collected, no calibration score is persisted or shown in the UI/API, and the judge remains uncalibrated. See [EVALUATION_METHODOLOGY.md](../EVALUATION_METHODOLOGY.md).

The rest of this phase remains gated:

1. Add an LLM answer-generation UI flow. Delivered 2026-12-19 as an experimental CLI and stateless authenticated API producer: `answers generate-llm` and `POST /api/runs/{run_id}/llm-answers` with explicit consent, endpoint/key safety, fixed JSON question+bounded-evidence boundary, strict answer/citation validation, ordinary answer-artifact output and optional audit report (G26/G27). An experimental deterministic extractive baseline (`answers generate`, authenticated `POST /api/runs/{run_id}/extractive-answers`, Evaluation Lab **Generate extractive answers** with quote preview/download) produces offline quoted artifacts. Imported answer artifacts, immutable storage tied to run/provider/artifact hash, and the Evaluation Lab are delivered. The Evaluation Lab now includes a consent-gated LLM generation panel (G28) that loads the returned document into the answer-artifact slot; there are still no repetition-variance, live-provider verification, auto-evaluation or generator result persistence features.
2. Extend the judge foundation beyond API-boundary and fake-transport tests: live-provider verification, a rubric/version registry for changed prompts or evaluators, a second rubric/judge sensitivity analysis, a separate groundedness/completeness metric, and live/sensitivity verification beyond the current fake-transport API and browser UI path. The fixed prompt/rubric, strict response contract, consent gate, repeats/raw agreement, defined-case claim-verdict Fleiss κ, immutable records and authenticated judge-creation API/Evaluation Lab form (G29/G30) are delivered.
3. Bring redaction boundaries and an audit beyond the current consent checkbox. CLI, authenticated API and the Evaluation Lab judge form require explicit consent and record the evidence/context policy (G29/G30); the UI has no API-key field and the stored-estimates display is read-only. No redaction layer or endpoint data-policy review exists.
4. Prompt-boundary adversarial tests and residual-risk documentation now exist for both judge and optional answer generation (fixed system instruction, single JSON user message, exact ids/ranges). Prompt instructions remain policy, not a security boundary; live-model robustness is unverified.
5. Human-calibrate the recorded seeded repeated judgments on a sample, report uncertainty, chance-corrected agreement with human labels, agreement and disagreement, and treat judge labels as estimates, not ground truth. The current stored result is explicitly uncalibrated and single-judge. A blind worksheet, single-annotator scorer and pairwise multi-annotator agreement command are delivered as experimental CLI support (G22/G24), and primary coefficients now receive seeded paired-item bootstrap intervals via `--bootstrap-samples`; no human labels have been collected, so this remains open and requires pre-registered sampling and actual independent annotators.
6. Keep retrieval, answer, latency, and cost dimensions separate; no composite leaderboard by default.

**Delivered 2026-12-19:** one direction-aware regression gate shared by the CLI, API and Compare lab; optional API gate parameters; fail-closed `--require-gate-evidence`; Compare-gate panel; CI step in [REGRESSION_GATING.md](REGRESSION_GATING.md). See Gate G13. Also delivered: immutable `judge_evaluations` persistence, authenticated read-only API and the Evaluation Lab stored judge-estimates panel (Gate G14); a deterministic offline extractive answer baseline whose artifacts feed existing evaluation (Gate G16), now also exposed through a stateless authenticated API and Evaluation Lab generation control with reviewed/downloadable quotes and real-browser E2E coverage (Gate G17).

## Phase 5 — Desktop distribution and release engineering (not started beyond scaffold)

2026-12-19 development step: `scripts/desktop_launcher.py` starts the local Python engine + Tauri shell as siblings, passes the validated loopback URL only through child environment, and stops the engine on shell exit/failure. It is a source-checkout developer tool only; bundled runtime, installer, signing and clean-VM work remain open.

- Bundle the Python runtime or a verified sidecar, start/stop it from Tauri with per-process auth, and ship the UI through the application.
- Sign/notarize macOS and Windows packages; verify installers in clean VMs; automated updates policy.
- License/trademark review of product naming and Microsoft references.
- Publish reproducible release artifacts; add SBOM/provenance and dependency review.

## Cross-cutting next work

- Larger and cleaner real-world datasets; annotation guidance; inter-annotator agreement studies; dataset licensing.
- Additional retrieval providers through the provider contract (no score path into metrics).
- Automated regression-gate scheduling, baseline artifact retention and repository-policy integration beyond the documented manual CI step.
- Expand the reproducible synthetic local scale probe (`scripts/performance_probe.py`, currently 52→5,200 documents with two local providers) to concurrency (delivered: 1–32 selectable with v2 throughput), separate UI/HTTP latency, SQLite-contention decomposition, many-provider and larger-corpus probes; local timings are machine-specific and not an SLA.
- Windows/Linux CI execution evidence and platform-specific packaging.
- Security review beyond the tested local boundaries; observe the new dependency-audit CI job (defined but not run on GitHub) and add SBOM/provenance (the 2026-12-19 local audit cleared the current locks only); expand the new deterministic malformed-import regression slice (G19) toward coverage-guided fuzzing rather than hand-built shape mutations.
- Documentation maintenance tied to schema versions/migrations: [SCHEMA_COMPATIBILITY.md](SCHEMA_COMPATIBILITY.md) and G23 now cover the SQLite `user_version` guard, dataset manifest version exclusion and a migration checklist; no cross-version migration is registered yet.
