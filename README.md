# Copilot RAG Benchmark

Local-first, reproducible retrieval evaluation for **Microsoft 365 Copilot Retrieval**, **Microsoft Graph Search**, **Work IQ `retrieve`**, and custom RAG baselines.

> **Status: v0.1.0 foundation / early alpha.** Built and verified on this machine on 2026-12-18; an unreleased experimental deterministic answer-artifact evaluation slice, a deterministic extractive answer baseline and an uncalibrated LLM-judge CLI foundation were added on 2026-12-19. It is a working local benchmark engine, CLI, loopback API, and Fluent 2 browser application. It is **not** a finished commercial product. A **limited 2026-12-19 live tenant smoke** verified delegated PKCE sign-in, Graph Search returning real hits including one canonical filtered query, and Work IQ delegated permission/MCP retrieve reachability; Copilot Retrieval returned HTTP 403 `Authorization Failed - User does not have valid license` and Work IQ retrieve returned a tenant billing-policy error. No live model-provider validation has been recorded. There is no live quality evaluation or provider comparison; see [docs/LIVE_VALIDATION.md](docs/LIVE_VALIDATION.md). The Evaluation Lab's deterministic workflow reports structural/lexical metrics only; it separately displays stored, uncalibrated, single-judge LLM estimates and offers no calibrated semantic grounded-answer evaluation. The optional LLM-judge CLI produces uncalibrated model estimates, not ground truth, and has not been run against a live provider. Those boundaries are stated throughout the interface and reports.

**Post-remediation audit snapshot (2026-12-19):** baseline commit `73fe863` was audited and hardened across metric/statistical semantics, failure-penalized ITT comparisons, three-outcome regression gating, cross-process run leases and atomic finalization, checkpoint error classification, frozen manifest provenance, portable export sidecars, Parquet ACL preservation, content-protection gating, outbound upload opt-in, redaction and evidence-first UI labeling. A follow-up round added 250 randomized independent metric-oracle cases, stronger free-form secret redaction, HTTP-date `Retry-After`, remaining-budget body socket timeouts, explicit provider credential binding, honest Graph pagination capability declaration and a guarded Evaluation Lab file-read race. The latest rounds added absolute socket watchdogs for slow/dripping headers or bodies, context-propagated cooperative cancellation of in-flight HTTP calls, per-provider AIMD adaptive concurrency with capacity-aware claiming, expanded dataset diagnostics, an append-only SQLite schema-v4 human-review ledger/queue exposed through CLI and authenticated API, an opt-in advanced synthetic challenge profile, paired caller-declared index snapshot identity with mismatch-blocking comparability checks, Python/Node CycloneDX SBOMs plus a collected third-party licence-text bundle with explicitly unresolved entries, optional shared-key HMAC experiment-manifest signing/verification, and fixture-tested built-in Azure AI Search and declarative custom REST/OpenAI-compatible retrieval adapters, verified offline Tauri scaffold/Cargo test-build, an enforced 87.5% Python coverage floor (measured 87.73%, displayed 88%), opt-in pre-import SHA-256 plugin source pinning/provenance, an append-only schema-v5 human judge-override ledger/API/CLI, a read-only generation/grounding evaluation workflow joining stages without a composite score, optional human-authored required-fact lexical coverage (explicitly not semantic completeness), a bounded mutation campaign over metric operators (16/16 tested mutants killed after a survivor-guided regression), coverage-guided parser fuzzing (line feedback grew parser coverage 61→63 lines across 400 iterations with zero unexpected exceptions), read-only multi-judge disagreement inspection via CLI/API (descriptive only, no consensus truth), controlled judge perturbations for evidence order, claim position and prompt variant with recorded provenance, a 7-cycle local SQLite contention soak (5,600 writer runs, 4,238 reader snapshots, zero failures), optional shared-key HMAC snapshot attestation (explicitly not independent provider identity), uncalibrated judge agreement bootstrap uncertainty diagnostics, bounded incremental rendering for large dataset/query tables (100-row windows with load-more), and cooperative server-side cancellation of active LLM generation/judge requests via request IDs and `/api/llm-requests/{id}/cancel`, and broader NFKC/zero-width-normalized tokenizer delimiter rejection across judge/generator payloads. See the [product and MoSCoW program](docs/product/MOSCOW_PRIORITIZATION.md), [remediation tracker](docs/planning/REMEDIATION_TRACKER.md), [post-remediation quality scorecard](docs/planning/QUALITY_SCORECARD.md) and [221-item registry](docs/audit/program_registry.json). The weighted self-assessment is **8.33/10 against a ≥9.4 target — target not met** because representative datasets, human judge calibration, live Microsoft tenant validation, extended load/soak evidence, fresh advisory scan, independent signed release evidence and desktop packaging remain open.

[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)

## What this is

This project answers a narrow, testable question: *given one frozen dataset and a fixed top-K, how do different retrieval providers perform on relevance judgments, filters, access scopes, reliability, and cost?*

It is deliberately local-first:

- Datasets, run checkpoints, query evidence, raw provider payloads, and reports stay in a local workspace.
- The Python engine has one SQLite checkpoint database per workspace. Each query/provider pair is durable as soon as it finishes.
  The store treats SQLite `user_version` as its schema authority and refuses newer, unversioned nonempty, or unmigrated databases without restamping; see [SCHEMA_COMPATIBILITY.md](docs/SCHEMA_COMPATIBILITY.md).
- The browser UI is served by an authenticated loopback-only Python server. There is no cloud backend, telemetry pipeline, or user account system.
- Provider comparisons fail closed when result unit, corpus binding, filters, access context, top-K, or fixture execution make a ranking unjustified.

### Implemented and verified in v0.1.0

| Area | State |
|---|---|
| Deterministic synthetic enterprise dataset | 52 documents, 27 queries, 99 judgments; explicit `synthetic: true` disclosure; generate via CLI or authenticated API/Datasets UI with seed/id/version and explicit replace |
| Dataset import/export | Canonical JSON/JSONL, combined JSON/JSONL, BEIR, CSV directory, Parquet directory |
| Local reference retrievers | BM25, hashed-vector baseline, hybrid RRF, hybrid + lexical rerank |
| Retrieval metrics | Precision@K, Recall@K, Hit Rate@K, MRR@K, MAP@K, exponential-gain nDCG@K, micro coverage, duplicate rate, missing-source rate |
| Uncertainty | Seeded percentile bootstrap CIs and paired differences over queries; explicit valid `n` and exclusions |
| Execution | Bounded retries, Retry-After, per-item failure isolation, pause, cancel, resume, retry failed queries as a new immutable run, raw-response toggle |
| Microsoft adapters | Copilot Retrieval, Graph Search, Work IQ retrieve; raw-shape fixture tests. 2026-12-19 live smoke: Graph Search returned hits; Copilot Retrieval HTTP 403 licence; Work IQ not enabled in the tenant. See [docs/LIVE_VALIDATION.md](docs/LIVE_VALIDATION.md) |
| Local API/UI server | Bearer-protected loopback API, Host/Origin checks, CSP, path traversal protection, static SPA serving |
| Fluent 2 UI | React 18 + Fluent UI React v9, twelve routes, command palette, Query Inspector, compare view, reports, settings |
| Reports | Self-contained script-free HTML, Markdown, JSON, CSV; escaping and CSV formula mitigation |
| Tests | 794 Python tests (including 250 randomized metric-oracle cases plus socket cancellation/deadline, adaptive-throttling, parser-fuzz, advanced-synthetic, snapshot-metadata, licence-bundle/SBOM consistency, HMAC manifest signing/verification, Azure AI Search/custom REST fixture/mapping/SSRF/auth, human-review/judge-override ledger/API/migration, judge-ensemble API and evaluation-workflow regressions), 118 Vitest tests across 18 files, 8 Playwright tests (4 desktop flows + 4 responsive tablet/mobile) with accessibility smoke checks including responsive color-contrast; 88% Python statement/branch coverage |

### Deliberately not claimed

- **Only a limited live Microsoft 365 smoke, not broad live verification.** On 2026-12-19, delegated PKCE sign-in and Graph Search worked against one tenant (3 of 4 neutral queries returned hits, limit 3). Copilot Retrieval returned HTTP 403 `Authorization Failed - User does not have valid license`; Work IQ was not enabled (no service principal). Filters, ACL/permission trimming, rate limits, billing, query quality, and the full request surface remain unverified live. See [docs/LIVE_VALIDATION.md](docs/LIVE_VALIDATION.md).
- **No calibrated semantic judge; LLM-judge estimates remain experimental and uncalibrated.** The deterministic evaluator is available through the CLI, authenticated loopback API, and Evaluation Lab UI. It accepts imported answer artifacts and reports citation in-context/relevance, claim citation coverage, normalized quote containment, and lexical reference-answer overlap. It does not itself generate answers or verify claim entailment. A deterministic extractive baseline (`answers generate`) can copy query-overlapping sentences from recorded top-K context into that answer-artifact contract; it is not an LLM and has no network step. The optional judge (`answers judge`, the consent-gated `POST /api/runs/{run_id}/judge-evaluations`, and the Evaluation Lab creation form; CLI and UI are fake-transport tested only) sends answers to an OpenAI-compatible endpoint only with explicit informed consent and reports uncalibrated single-judge faithfulness and answer-relevance estimates plus raw repeat agreement. Stored results are shown separately as uncalibrated estimates. A CLI-only `answers calibration-template` / `answers calibration-score` workflow can produce a blind human-review worksheet and describe a filled annotator’s agreement with judge repeat modes, but no human labels have been collected and no calibrated judge score or UI calibration screen is presented. Groundedness and completeness metrics remain absent. See [EVALUATION_METHODOLOGY.md](EVALUATION_METHODOLOGY.md).
- **No semantic local embeddings by default.** The hashed-vector baseline is a lexical feature baseline. The optional Sentence Transformers adapter is present but was not exercised with downloaded model weights.
- **No complete desktop packaging.** A minimal Tauri 2 shell scaffold lives under [apps/desktop](apps/desktop/README.md). It compiles and its loopback URL-validation Rust test passes, but it does not bundle Python and is not a signed installer or verified distribution. A separate development launcher can start the Python engine and Tauri shell as siblings, hand the loopback URL over only through the shell environment, and stop the engine on exit; it still requires the source checkout and toolchains. See [docs/QUALITY_SCORECARD.md](docs/QUALITY_SCORECARD.md) for the detailed boundary.
- **No production SLA, compliance certification, or independent security audit.**
- **No ground truth for synthetic data.** Synthetic runs validate machinery and regression behavior, not real organization or vendor performance.

For the detailed capability matrix, evidence, and known gaps, read [docs/QUALITY_SCORECARD.md](docs/QUALITY_SCORECARD.md).

The scorecard records that the objective’s overall **≥9.4/10 post-remediation quality target is not met** (weighted self-assessment **8.33/10**); the dimension tables name missing representative data, human calibration, live-provider validation, extended load/soak evidence, fresh advisory/independent-signing checks, cross-OS evidence and packaging rather than inflating the score.

## Quick start

Prerequisites: Python 3.11–3.13 (managed by [uv](https://docs.astral.sh/uv/)), Node.js 22+, and pnpm 12 for the UI. Rust is only needed for the desktop-shell scaffold.

```bash
uv sync --extra dev

# Create a local workspace and seed the openly labelled synthetic dataset.
uv run copilot-rag-benchmark init --demo

# Run two local reference providers with the same frozen dataset and K.
uv run copilot-rag-benchmark run \
  --provider local-bm25 --provider local-hybrid \
  --k 5 --concurrency 2 --name "First local comparison"

# Export an accessible HTML report (also: md, json, csv).
uv run copilot-rag-benchmark report <run-id> --format html
```

Run `uv run copilot-rag-benchmark --help` or `... <command> --help` for all commands. Data and workflow commands accept `--json`; check `<command> --help` for availability (`serve` is a long-running server and has no `--json`). The default workspace is `.copilot-rag-benchmark` (gitignored); pass `-w <path>` or set `COPILOT_RAG_BENCHMARK_HOME`.

### CLI tour

```bash
uv run copilot-rag-benchmark datasets list
uv run copilot-rag-benchmark datasets validate synthetic-enterprise
uv run copilot-rag-benchmark datasets export synthetic-enterprise --format json --output ./my-export
uv run copilot-rag-benchmark runs list
uv run copilot-rag-benchmark runs show <run-id>
uv run copilot-rag-benchmark runs retry-failed <run-id>
uv run copilot-rag-benchmark compare <run-id> local-bm25 <run-id> local-hybrid \
  --metric ndcg@5 --gate-metric ndcg@5 --fail-on-regression --require-gate-evidence
uv run copilot-rag-benchmark providers list
uv run copilot-rag-benchmark doctor
```

The Datasets explorer also offers **Download dataset JSON** for the displayed version. Authenticated `GET /api/datasets/{id}/export?version=<version>` returns the canonical bundle as an attachment. **Import dataset JSON** on the Datasets page validates and saves a downloaded canonical bundle (≤2 MB) through `POST /api/datasets/import`; existing `id@version` is refused. The CLI remains the path for JSONL, BEIR, CSV, Parquet and replace-imports.

Exit codes: `0` success, `1` unexpected error, `2` usage/config/state error, `3` invalid dataset, `4` benchmark failures, `5` regression gate failed. `--allow-partial` makes a run with some failed calls exit successfully while preserving failures in the evidence. The metric- and direction-aware gate is also available in the Compare lab and the API; use `--require-gate-evidence` to fail closed on a missing metric, withheld rankings or insufficient evidence. See [REGRESSION_GATING.md](docs/REGRESSION_GATING.md).

### Unreleased experimental slice: deterministic answer-artifact evaluation (CLI, API, Evaluation Lab)

You can evaluate imported answers against a completed run's recorded in-context evidence without any LLM call. The input is a JSON answer-artifact document (`schema_version` `"1.0"`), with one `answered`/`abstained` artifact per query, optional claims, per-claim `hit_rank` citations, optional quotes, and producer metadata. The output is a versioned JSON evaluation; `--output` also writes it to a file.

```bash
uv run copilot-rag-benchmark answers evaluate \
  --run <run-id> --provider local-bm25 \
  --answers examples/answer-artifacts.example.json \
  --allow-partial --json
```

This experimental evaluator reports seven metrics, each with a definition and valid `n`: citation in-context rate, citation judged-relevant rate, claim citation coverage, claims with a judged-relevant citation, normalized citation-quote match rate, reference token F1, and reference exact match. Citations resolve against the provider's recorded top-K context, and qrel relevance uses the run's threshold. It is deterministic structural/lexical evaluation only: **not** claim entailment, semantic groundedness, faithfulness, answer relevance, or an LLM-judge score. Supplying answers is the caller's responsibility; an optional deterministic extractive baseline can copy query-overlapping evidence sentences into this artifact without an LLM or network call:

```bash
uv run copilot-rag-benchmark answers generate \
  --run <run-id> --provider local-bm25 \
  --max-claims 2 --max-quote-chars 400 \
  --output extractive-answers.json
# Then pass extractive-answers.json to `answers evaluate --answers ...`.
```

The extractive baseline cites exact 1-based context positions and copies verbatim token-clipped sentences. It is not answer synthesis: structural citation/quote metrics are mechanically satisfied when claims are emitted, term overlap is not correctness, and abstention only means no sentence shared a content query term. See [examples/README.md](examples/README.md), [EVALUATION_METHODOLOGY.md](EVALUATION_METHODOLOGY.md), and [docs/FEATURES.md](docs/FEATURES.md).

### Unreleased experimental LLM answer generation (CLI, stateless API and Evaluation Lab)

An optional `answers generate-llm` command can ask one OpenAI-compatible chat-completions endpoint to produce a normal answer-artifact document from the selected run/provider's recorded top-K evidence. It is available from the CLI, a stateless authenticated API route and the Evaluation Lab generation panel; it is not a quality claim:

```bash
# Explicit consent is required; the question and bounded evidence leave the workspace.
uv run copilot-rag-benchmark answers generate-llm \
  --run <run-id> --provider local-bm25 \
  --endpoint https://your-model.example/v1/chat/completions \
  --model your-answer-model --allow-content-upload \
  --output generated-answers.json --report-output generation-report.json
```

The fixed system prompt and single JSON user message contain only the question and bounded evidence with 1-based `hit_rank` positions; no tools or retrieval loop are added. Remote endpoints require HTTPS plus a key in `COPILOT_RAG_GENERATION_API_KEY` (or `--api-key-env`); plain HTTP is loopback-only. Without `--allow-content-upload`, no request is sent. The engine strictly validates an `answered`/`abstained` JSON contract, maps returned ranks to the existing answer-artifact citations, and fails with structured errors for invalid/out-of-range output instead of guessing. Set `--report-output` to retain request hashes, raw model content, usage, evidence truncation metadata and coverage; the generated document also carries prompt/config hashes and per-query request receipts. Generation is not persisted or auto-evaluated. It has only fake-transport evidence, no repeat-variance estimate or live model verification; a valid answer can still be wrong or prompt-injected. See [docs/LLM_ANSWER_GENERATION.md](docs/LLM_ANSWER_GENERATION.md).

The same in-memory generation is available from authenticated `POST /api/runs/{run_id}/llm-answers`. Its JSON body accepts `provider_id`, `endpoint`, `model`, required boolean `allow_content_upload: true`, and optional `temperature`, `top_p`, `max_tokens`, `seed`, `timeout_seconds`, `max_context_chars` and `max_chars_per_evidence`. For remote endpoints the server reads only its fixed `COPILOT_RAG_GENERATION_API_KEY` environment variable; a request cannot choose an environment variable name or supply a key. The response is `{ok, api_key_used, ...}` with coverage, document and per-query report details; it stores no generation or evaluation record. The route requires the normal bearer token and is synchronous, so a 27-query model run can take time; it returns 502 with a stable error code for upstream HTTP, malformed or invalid model output. The Evaluation Lab also has an experimental consent-gated **Generate with LLM endpoint** panel for the same route: enter endpoint/model, confirm content upload, then review/download the generated answers and send the document to the existing Evaluate answers step. Changing provider clears LLM output and consent; no generation record is stored and no background job exists; Evaluation Lab shows elapsed time and can stop waiting in this browser (client-side only). The completed-run Playwright flow exercises this with a fake loopback OpenAI-compatible server (27 requests).

The same baseline is available from authenticated `POST /api/runs/{run_id}/extractive-answers` (body: `provider_id`, optional `max_claims`, `max_quote_chars`, `allow_partial`) and the Evaluation Lab's **Generate extractive answers** control. Each returns/loads the answer-artifact document in memory without calling a provider, LLM or judge and without storing a generation record; the document is persisted only when you submit it for deterministic evaluation. In the lab, changing provider clears a loaded generated document rather than allowing a mismatched-provider evaluation. After generation, an expandable **Review generated answers** preview shows the query, status and each copied quote with its in-context rank, and **Download generated answers JSON** saves the exact artifact for CLI reuse. The Playwright flow exercises generate → download → inspect → evaluate against the real engine and confirms the stored producer identity.

The same evaluator is available through `POST /api/runs/{run_id}/answer-evaluations` and the **Evaluation Lab** route in the Fluent UI. Successful CLI, API, and UI evaluations are stored as immutable, run-scoped records; `GET /api/runs/{run_id}/answer-evaluations` lists summaries and `GET /api/answer-evaluations/{id}` returns the full result. The lab reopens stored results for the selected run, shows the seven metric summaries with valid `n` and CIs, and lets you expand per-query claims/citations. Answer text is not stored in results; claim text is not included in the stored payload, only claim ids and citation resolution details. Stored results omit no metric caveats: evaluator identity, artifact SHA-256, coverage and limitations travel with them.

### Unreleased experimental LLM-judge evaluation (uncalibrated; CLI and consent-gated API creation)

`answers judge` is a separate optional evaluator for imported answer artifacts. It sends the question, answer, supplied claims and a bounded view of the run's recorded top-K evidence to one OpenAI-compatible chat-completions endpoint. The fixed system prompt and answer-relevance rubric are recorded with a SHA-256 in the result, and every repeat records its raw output, request hash, status and response id/usage when present.

```bash
# Explicitly confirm that this content may leave the workspace for your endpoint.
uv run copilot-rag-benchmark answers judge \
  --run <run-id> --provider local-bm25 \
  --answers answers.json \
  --endpoint https://your-judge.example/v1/chat/completions \
  --model your-judge-model --repeats 3 --allow-content-upload --json
```

Set `COPILOT_RAG_JUDGE_API_KEY` for a remote endpoint (the key is read from the environment and never recorded); plain HTTP is allowed only for loopback endpoints. Without `--allow-content-upload`, no request is sent. The supplied document must cover every selected query (`answers.json` above; the one-query example file is not sufficient for the whole synthetic run). It reports `faithfulness` (fraction of supplied claims judged supported, averaged over valid repeats) and `answer_relevance` (a rubric ordinal 0–4 mapped to 0–1), with valid `n`, missing counts, seeded bootstrap CIs and raw modal repeat agreement when at least two valid repeats exist. Invalid judge output or call errors are recorded for that repeat and excluded from means, never coerced. Successful results are stored as immutable run-scoped `judge_evaluations` records with `evaluation_id`/`evaluated_at`; authenticated read-only endpoints list summaries (`GET /api/runs/{run_id}/judge-evaluations`) and return detail (`GET /api/judge-evaluations/{id}`), and the Evaluation Lab's **Stored LLM-judge estimates** panel shows them. The separate consent-gated judge creation form (G30) posts to this API and selects the stored record; no endpoint accepts or displays an API key.

The same judge can be requested from automation through authenticated `POST /api/runs/{run_id}/judge-evaluations`. Its JSON body accepts `provider_id`, the schema-1.0 `answers` document, `endpoint`, `model`, required boolean `allow_content_upload: true`, optional decoding fields (`temperature`, `top_p`, `max_tokens`, `seed`), `repeats`, `timeout_seconds`, context budgets and optional `bootstrap_samples` (0–20000). Unknown fields and wrong types are rejected. The route reads only the fixed server-side `COPILOT_RAG_JUDGE_API_KEY` for remote endpoints; requests cannot choose an env-var name or supply a key. It returns 201 with the stored evaluation; invalid config/coverage is refused before transport and no partial judgment is saved. The Evaluation Lab has a consent-gated judge creation form (G30) for the loaded answer artifact: explicit checkbox approval, endpoint/model/repeats inputs, a full-coverage requirement and no API-key field. The completed-run Playwright flow exercises it with a fake loopback OpenAI-compatible judge endpoint (27 answers × 2 repeats = 54 judge requests). On success the stored evaluation becomes selected in the read-only **Stored LLM-judge estimates** panel. See gates G29/G30. Stored records include raw model responses and prompt/config snapshots, which may echo answer or evidence text; treat the workspace accordingly. Judge results are not provider comparisons. They are **uncalibrated, single-judge model estimates, not ground truth**; no human-calibration study (only the CLI worksheet/scorer; no labels collected), separate groundedness or completeness metric is implemented. No live judge provider was called in this build. See [EVALUATION_METHODOLOGY.md](EVALUATION_METHODOLOGY.md) and [ADR 0006](docs/adr/0006-experimental-llm-judge-foundation.md).

An experimental local-only review workflow starts to address that calibration gap without pretending labels exist. `answers calibration-template <judge-evaluation-id> --answers answers.json --output review.json` builds a blind JSON worksheet from the stored evaluation and its exact answer artifact: each claim and answer has a blank label, with question/answer text, the bounded evidence excerpts recorded for the judge, rubric and stable item ids. It verifies the answer-document hash and evidence metadata; judge verdicts and reasons are omitted from items. A human reviewer fills labels in a copy, then `answers calibration-score <judge-evaluation-id> --labels-file review.json` reports coverage, confusion matrices, raw agreement, Cohen's κ for claim verdicts and exact/within-one/quadratic-weighted κ for answer relevance. The scorer is descriptive, handles partial labels, does not persist a calibration result, and does not by itself make the judge calibrated. `answers calibration-agreement <judge-evaluation-id> --labels-file A.json --labels-file B.json ...` validates two or more independently labelled copies and reports per-pair complete-case raw/exact/within-one agreement plus defined-only means of Cohen's claim κ and quadratic-weighted relevance κ (no consensus label, overall multi-rater coefficient or actual annotation study; both commands also accept `--bootstrap-samples` for seeded paired-item percentile bootstrap intervals on primary coefficients, with null bounds unless at least 95% of resamples define the coefficient). No human labels have been collected in this build and the workflow is not exposed in the API or UI. See [EVALUATION_METHODOLOGY.md](EVALUATION_METHODOLOGY.md).

## Fluent UI application

Build and serve the browser application from the local engine:

```bash
pnpm --dir apps/app install
pnpm --dir apps/app build
uv run copilot-rag-benchmark serve --ui-dir apps/app/dist --port 8791
```

Open the **authenticated launch URL printed by the server**. The launch URL contains a random per-process bearer token; the client stores it in `sessionStorage`, strips it from the address bar, and sends it only to the local API. Do not paste that URL into shared logs or issue reports. Pass `--no-open` to suppress the browser launch.

`serve` can also start against a path that has not been initialized. After the same authenticated session attaches, a Fluent first-run **WorkspaceGate** explains that no database exists and offers one button to create the workspace (optionally with the deterministic synthetic demo). Before setup, only workspace status and health respond; other API routes return `409 WORKSPACE_NOT_INITIALIZED`. The initialize action validates its input, is idempotent under retry and uses the same bootstrap helper as `copilot-rag-benchmark init`. Existing initialized workspaces pass straight through. This is local setup, not remote account onboarding.

Twelve routes are implemented:

- **Overview** — latest results, run activity, quality, p95 latency and observed-window throughput trends, provider readiness
- **Datasets** — inventory and explorer for queries, corpus, relevance coverage, and validation
- **Provider Manager** — declared capabilities, limits, auth/cost notes, verification status
- **Benchmark Builder** — six-step guided workflow with preflight comparability gate
- **Runs** — filterable run history with live progress for active/paused runs
- **Run Dashboard** — progress, metrics, charts, reliability/cost, methods, query explorer
- **Query Inspector** — retrieved evidence, judgments, query metrics, raw payload/trace tabs
- **Compare** — paired provider comparison with bootstrap intervals and query-level disagreements
- **Evaluation Lab** — import an answer artifact for a completed run and provider; inspect deterministic metrics, stored results and per-query citation details, with the semantic-judge boundary explicit
- **Reports** — HTML/Markdown/JSON/CSV preview and download
- **Settings** — light/dark/system/high-contrast theme, density, reduced motion, workspace privacy defaults
- **Results** — redirects to the latest completed run dashboard or shows an honest empty state

The UI uses Fluent UI React v9 components and Fluent 2 design tokens (typography, neutral surfaces, accent, focus strokes, dark and high-contrast palettes). It is not affiliated with or endorsed by Microsoft and does not use Microsoft logos.

Screenshots are in [docs/screenshots](docs/screenshots/README.md).

## Microsoft providers: what is and is not verified

| Provider key | Adapter behavior implemented | Maturity | Live tenant verified |
|---|---|---|---|
| `copilot-retrieval` | `POST /v1.0/copilot/retrieval`; allowlisted KQL filter translation; best-extract score; documented unordered results → derived score-descending rank; max 25 documents; 1,500-char query limit; billing-mode-aware cost observation | Preview | No |
| `graph-search` | `POST /v1.0/search/query` for `driveItem`/`listItem`; queryString + allowlisted KQL; provider order preserved; no invented numeric score; ordinal rank kept diagnostic | GA API, adapter unverified live | No |
| `workiq-retrieval` | Work IQ MCP `retrieve`; validates `structuredContent["application/vnd.ms-workiq.retrieval"]`; preserves grounding passages, citations, sensitivity metadata and `stoppedReason`; optional `[mcp]` live transport | Public preview | No |
| `azure-ai-search` | REST search over a configured Azure AI Search index; explicit index/field mapping, `api-key` from an environment variable, returned order preserved, optional finite scores; filters fail closed | Unverified live adapter; fixture tests only | No |
| `custom-rest` | Declarative HTTPS JSON REST / OpenAI-compatible POST retrieval; explicit nested response mapping, optional credential from env, public-endpoint SSRF checks, order preserved; filters fail closed | Unverified live adapter; fixture/injected-transport tests only | No |

Every Microsoft provider and all three engines can run through `execution_mode = "fixture"` with a local raw-response fixture for adapter validation. Filtered queries still fail closed when a selected provider cannot express their filters; on the shipped synthetic demo, restrict a fixture run to an unfiltered query (for example `query_ids = ["q-procurement-current"]` in a TOML config) so adapter validation can start. Fixture runs:

- are flagged in provider data, comparability checks, limitations, and reports;
- record API-call/credit usage as unobserved rather than claiming a live call;
- cannot support a live-performance claim; rankings are withheld.

Official sources, limits, licensing notes, and cost unknowns are catalogued in [API_CAPABILITIES.md](API_CAPABILITIES.md) and [docs/research/API_LIMITATIONS.md](docs/research/API_LIMITATIONS.md).

Custom RAG adapters can be loaded through the explicit trusted-plugin contract described in [docs/PROVIDER_PLUGINS.md](docs/PROVIDER_PLUGINS.md). Set `COPILOT_RAG_PROVIDER_PLUGINS` to module names and implement `Provider` plus `register_provider`; plugin top-level import/registration still stays in the trusted parent; optional child-process isolation (and macOS OS sandbox) confines only factory construction and query execution. Only load reviewed modules; no installation UI or automatic discovery is implied.

## Scientific conventions

The implementation follows [EVALUATION_METHODOLOGY.md](EVALUATION_METHODOLOGY.md):

- A grade ≥ relevance threshold (default 1) is binary relevant. Unjudged documents are **non-relevant**, never assumed relevant.
- Ranking metrics give a mapped duplicate hit zero gain in its own slot; the first occurrence keeps its slot and gain, later hits are not promoted. Unmapped hits also keep their rank slot.
- Precision divides by K, not by returned count. Recall-type metrics are `undefined` when a query has no positive judgments.
- nDCG uses exponential gain `2^grade − 1` with discount `log2(rank + 1)`, ideal DCG from all positive grades for that query capped at K.
- Failed calls are excluded from metric means and reported through error rate and valid `n`; they are never silently imputed as zero.
- Bootstrap intervals are seeded percentile intervals over queries. They cover query-sampling variability only — not annotation error, corpus bias, index drift, or judge uncertainty.
- “Right minus left” is the paired difference. Native provider scores are diagnostics only and are never compared numerically across providers.

## Reproducibility and evidence

Each run freezes:

- dataset id/version and content SHA-256; the dataset content is rechecked when resuming;
- provider configs (non-secret fields and settings), K, threshold, seed, bootstrap samples, concurrency, retry policy;
- environment snapshot, config timestamp, run events, per-item timestamps/latency, error records;
- per-query evaluation and hits; raw responses when enabled and the execution mode supports them.

Reports include the comparability verdict, methodology/definitions, limitations, valid `n`, intervals, failure states, and cost unknowns. Raw provider payloads are omitted from reports by default and only available in the local Query Inspector. When stored answer or judge evaluations exist, HTML, Markdown and JSON reports add a clearly separated supplementary section with their identity, coverage and summary metrics; CSV remains retrieval-only. Raw judge outputs are not included. The Reports page revalidates on mount, and Playwright checks the supplement in the actual HTML report after a stored judge evaluation.

Measured verification on 2026-12-18, updated for the **post-remediation snapshot on 2026-12-19** (macOS arm64, Python 3.11.15, Node 22.23.2, pnpm 12.29.0). Baseline in parentheses where useful:

| Check | Command | Result |
|---|---|---|
| Python suites | `uv run pytest -q` | 794 passed (289 baseline); 88% statement/branch coverage (83% baseline) |
| Python static lint | `uv run ruff check . --no-cache` | All checks passed; zero findings (gate G12; CI runs `ruff check`) |
| UI unit/component | `pnpm --dir apps/app test` | 116 passed across 18 files (81 baseline) |
| UI typecheck / production build | `pnpm --dir apps/app typecheck`; `pnpm --dir apps/app build` | both passed |
| Browser E2E + axe smoke | `pnpm --dir apps/app exec playwright test` | 8 passed: 4 desktop flows + 4 responsive tablet/mobile tests; responsive axe includes color-contrast; manual screen-reader audit still open |
| CLI workflow | `node scripts/verify-cli-demo.mjs` | passed |
| Desktop scaffold compile + Rust unit test | `node scripts/verify-desktop.mjs`; `cargo check/build --offline --manifest-path apps/desktop/src-tauri/Cargo.toml`; `cargo build --release --offline --manifest-path apps/desktop/src-tauri/Cargo.toml` | Verified 2026-12-19: fmt, clippy warnings-denied, cargo check/test/build passed; 1 Rust loopback URL test and 6 launcher tests passed; debug binary and optimized ~3.2 MB release binary produced. No GUI launch, signed installer, bundled sidecar or clean-machine claim |
| Post-remediation performance probe | `uv run python scripts/performance_probe.py --copies 1 --trials 3 --json` | median 0.0600 s vs 0.0615 s baseline on 54 local synthetic pairs; within noise, no speedup claim |

Gate scripts live in [scripts](scripts/README.md) and are tracked in [GATES.md](GATES.md). CI definitions are in [.github/workflows/ci.yml](.github/workflows/ci.yml); local execution on Windows/Linux was not available for this build, so only macOS was observed here.

**Platform evidence scope.** Local test evidence in this README is from macOS arm64 only. The CI workflow declares Linux and Windows matrix jobs and was statically validated, but no hosted run or local execution on those systems has been observed by this build. Treat Windows/Linux runtime support as provisional until actual CI artifacts are recorded; they are not claimed as verified test platforms.

## Project map

```text
src/copilot_rag_benchmark/   Python engine, CLI, providers, API, reporting
  providers/                 Local + Copilot + Graph + Work IQ adapters
apps/app/                    Fluent UI React v9 + Vite application, Vitest, Playwright
apps/desktop/                Tauri 2 shell scaffold (not a packaged/verified installer)
docs/research/               Eight Phase 0 research documents (sources and analysis)
docs/adr/                    Architecture decision records
docs/screenshots/            Captured product views
scripts/                     Gate verification entry points
tests/                       Python test suites and fixtures
examples/                    Example benchmark configuration and fixture formats
```

Start with [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md), [docs/FEATURES.md](docs/FEATURES.md), [docs/DEVELOPMENT.md](docs/DEVELOPMENT.md), and [docs/ROADMAP.md](docs/ROADMAP.md). If you are changing the evaluation contract or a provider adapter, read [EVALUATION_METHODOLOGY.md](EVALUATION_METHODOLOGY.md) and [CONTRIBUTING.md](CONTRIBUTING.md) first.

## Privacy, security, and limitations

This is an alpha local tool, not a compliance product. Read [SECURITY.md](SECURITY.md). Key points:

- Reports are local files. HTML is script-free and self-contained; Markdown is escaped; CSV formula-leading cells are prefixed.
- Credentials are resolved at request time from documented environment variables or optional OS keychain storage. No plaintext token cache exists; provider configs never store credentials.
- Live Microsoft calls use delegated OAuth permission scopes (PKCE helpers are included). A token being present does not prove tenant entitlement or that dataset ACL contexts match the signed-in identity.
- Synthetic data, fixtures, provider-returned scores, and LLM judgments (future) are not interchangeable forms of evidence.

## License and status

Code and original documentation are [MIT](LICENSE). Microsoft API behavior, names, and documentation remain subject to Microsoft's terms; third-party dependencies keep their own licenses. This project is not affiliated with or endorsed by Microsoft. Product naming is provisional and should receive trademark review before distribution.

Contributions are welcome under [CONTRIBUTING.md](CONTRIBUTING.md) and the [Code of Conduct](CODE_OF_CONDUCT.md). For planned work and known gaps see [docs/ROADMAP.md](docs/ROADMAP.md) and [docs/QUALITY_SCORECARD.md](docs/QUALITY_SCORECARD.md).
