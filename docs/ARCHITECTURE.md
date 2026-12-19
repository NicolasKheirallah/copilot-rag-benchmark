# Architecture

Status: v0.1.0 foundation, 2026-12-18. This document describes the code that exists, not an intended target architecture.

## Design goals and constraints

1. **Local-first evidence.** A run, its input snapshot, raw payloads when enabled, metrics, and reports belong to a local workspace directory. No cloud storage or account is required.
2. **Reproducible contracts.** Metric definitions, config snapshots, checksums, and seed handling are explicit in code and in exported evidence.
3. **Comparability before comparison.** A metric is not automatically a ranking. The engine records integrity checks and withholds rankings when the comparison is not justified.
4. **Honest failure.** Missing data is `null`/undefined, not zero. Provider errors are isolated per query; fixture and live execution never share a verification claim.
5. **Small, inspectable dependencies.** Python standard library HTTP/SQLite; Pydantic v2 contracts; Typer CLI; Fluent UI React v9 for the browser surface.

Non-goals for a stable v0.1: a hosted service, multi-user tenancy, distributed execution, packaged signed installers, and verified live Microsoft tenant calls. An experimental offline lexical extractive answer baseline is a CLI/API/UI producer; optional LLM judging and answer generation are opt-in CLI experiments with fake-transport evidence only, not product-quality or live verification claims.

## System view

```text
                         local workspace directory
                    ┌────────────────────────────────────┐
                    │ config.toml                         │
                    │ benchmark.sqlite3 (WAL)             │
                    │ datasets/<id>/<version>/…           │
                    │ runs/ exports/ indexes/ logs/       │
                    └────────────────────────────────────┘
                             ▲             ▲
                             │             │
┌──────────────────┐   ┌────┴─────────────┴──────────────┐
│ Fluent UI (SPA)  │   │ Python engine                     │
│ apps/app         │◀──│ cli.py · api.py · runner.py       │
│ React 18 / Vite  │   │ datasets.py · store.py · metrics  │
│ Fluent UI v9     │   │ comparability.py · statistics.py  │
└──────────────────┘   │ analysis.py · reporting.py        │
        ▲              │ providers/{local, copilot, graph, │
        │ static files │            workiq}.py              │
┌───────┴──────────┐   └─────────────┬─────────────────────┘
│ loopback HTTP API │                 │ injectable HttpTransport
│ bearer + Host/    │                 ▼
│ Origin checks     │   Microsoft 365 Copilot Retrieval /
└──────────────────┘   Graph Search / Work IQ MCP (limited live smoke; see LIVE_VALIDATION.md)
```

The browser is served by the same Python process that provides the API (`serve --ui-dir`). The Vite dev server proxies `/api` to a separately running local engine for development. A Tauri 2 shell scaffold under `apps/desktop` attaches to a running local engine URL and is not required for normal use; see [apps/desktop/README.md](../apps/desktop/README.md).

## Modules and responsibilities

| Module | Responsibility |
|---|---|
| `models.py` | Versioned Pydantic contracts: datasets, provider config/capabilities, responses, evaluations, run config, environment snapshots. `extra="forbid"` on contracts. `SCHEMA_VERSION = 1.0`. |
| `workspace.py`, `config.py`, `util.py` | Workspace layout/initialization, `config.toml`, atomic writes, path containment, ids, time parsing, redaction mapping helper. |
| `synthetic.py` | Deterministic synthetic enterprise suite. Contains policy, temporal traps, duplicates, conflicts, multi-hop, multilingual, filtered, and access-controlled queries. |
| `datasets.py` | Validation, content hashing, canonical storage, stats, import/export (canonical dir, JSON/JSONL, BEIR, CSV, Parquet), checksum verification on load. Malformed JSON/JSONL/BEIR/CSV/Parquet shapes, encoding and qrel grades fail as `DatasetValidationError` (G19). |
| `providers/base.py` | Provider contract: validate request, validate filters, execute, describe. The runner owns timing, retries, checkpoints, evaluation, and cost aggregation. |
| `providers/registry.py` | Seven built-in provider definitions/factory plus the explicit trusted plugin registry: `register_provider`, env-module loading (`COPILOT_RAG_PROVIDER_PLUGINS`), capability/factory validation and execution-mode guards. |
| `providers/local_rag.py` | In-process BM25, hashed-vector baseline, RRF hybrid, hybrid + lexical rerank. Local ACL trimming and canonical metadata filters. |
| `providers/copilot_retrieval.py` | Copilot Retrieval v1.0 request body construction, allowlisted KQL filter translation, normalization, best-extract ordering derivation, cost observations. |
| `providers/graph_search.py` | Graph Search `/search/query` adapter for `driveItem`/`listItem`, queryString + KQL, provider order, ordinal-only score policy. |
| `providers/workiq.py` | Work IQ `retrieve` MCP structuredContent validation/normalization, optional live SDK transport, fixture normalization. |
| `providers/filters.py` | Canonical local filters and fail-closed Copilot/Graph KQL allowlists. Rejects quotes, backslashes, newlines, unsupported fields, invalid dates. |
| `providers/resolver.py` | Maps provider URLs/identifiers to corpus document IDs; conservative on ambiguity; canonicalizes URLs. |
| `providers/http.py`, `microsoft_common.py` | Injectable HTTP seam, response wrapper, Retry-After parser, safe short error extraction, typed error mapping, bearer/secret text redaction, token lookup (env, optional keyring). |
| `store.py` | SQLite WAL persistence: runs, run_items, run_events, answer_evaluations, judge_evaluations. Atomic claim/complete/fail/requeue, pause/cancel helpers, progress counts, append-only answer- and judge-evaluation save/list/get with run-delete cascade. |
| `runner.py` | Preflight (optional prebuilt-provider reuse), run creation, provider construction, concurrent checkpointed execution, bounded retries/Retry-After, pause/cancel/resume state machine, environment snapshot. |
| `metrics.py` | Deterministic per-query retrieval metrics with documented null and dedup semantics. |
| `statistics.py` | Seeded bootstrap mean CIs, paired differences, latency summaries, provider summaries, paired comparison series. |
| `comparability.py` | Ten per-run checks covering query/corpus identity, result limit, result unit, filters, access context, corpus binding, index freshness, fixture mode, score semantics disclosure, synthetic disclosure; plus two cross-run checks (selected result unit, selected freshness). |
| `analysis.py` | Read-side models: overview, run detail, query matrix/detail, provider summaries, cost observations, paired comparison (`compare_runs`), public provider config (fixture path reduced to basename). |
| `answer_evaluation.py` | Experimental deterministic grounded-answer artifact evaluation: contract loading, per-claim citation/qrel/quote resolution, reference-token overlap, seeded macro summary, run-context join, coverage/partial rules. No generation or LLM call. |
| `extractive_answers.py` | Experimental deterministic extractive answer *producer*: reads recorded top-K hits, selects query-overlapping sentences by a documented lexical rule, copies clipped quotes and exact in-context `hit_rank` citations into the existing `AnswerArtifactDocument` contract. No provider, LLM, network or storage write. |
| `llm_answer_generation.py` | Experimental optional CLI and stateless API OpenAI-compatible answer producer: consent/endpoint/API-key gates, fixed prompt and single JSON question+evidence message, bounded recorded context with 1-based `hit_rank`, strict `answered`/`abstained` JSON, in-range citation validation, ordinary AnswerArtifactDocument producer metadata/request receipts and optional generation report. No persistence, auto-evaluation or live verification; exposed through CLI, stateless API and the consent-gated Evaluation Lab panel. |
| `llm_judge.py` | Experimental, uncalibrated OpenAI-compatible LLM-judge foundation: consent/endpoint/API-key gates, fixed prompt/rubric metadata, bounded recorded evidence context, strict JSON verdict validation, per-repeat raw outputs/errors, macro metrics, raw modal agreement and defined-case Fleiss κ for claim-verdict repeats. Results persist after opt-in CLI or authenticated consent-gated API creation; list/detail API and the read-only Evaluation Lab expose stored records. The Evaluation Lab also has a consent-gated judge creation form for loaded answers and an LLM answer generator panel; neither has an API-key field. |
| `judge_calibration.py` | CLI-only human-review worksheet and descriptive agreement: rebuilds bounded recorded evidence, verifies answer/evidence provenance, emits blank claim/relevance items with stable ids, validates filled labels and computes coverage, confusion matrices, Cohen's claim κ and quadratic-weighted relevance κ. A second command validates multiple labelled copies and reports pairwise complete-case human agreement (raw/exact/within-one and defined-only κ means) without a consensus label. Both expose seeded paired-item bootstrap intervals for primary coefficients when enough resamples define them. No label collection/persistence, API/UI flow or calibrated-score claim. |
| `reporting.py` | Self-contained HTML with inline SVG and data table, Markdown, JSON, CSV. Escaping, formula mitigation, no raw payloads. Optional supplementary answer/judge evaluation summary section for HTML/Markdown/JSON when stored records exist (CSV remains retrieval-only). |
| `auth.py` | OAuth 2.0 authorization-code + PKCE helper for delegated Graph/Work IQ scopes, loopback callback with optional fixed `--redirect-port` matching a registered URI, optional OS keychain storage. No plaintext token cache. |
| `api.py` | Threading loopback HTTP server, bearer auth, Host/Origin validation, JSON API, job registry, static SPA serving, CSP/security headers, path containment. |
| `cli.py` | Typer CLI commands and stable exit codes. |
| `apps/app` | Vite + React 18 + Fluent UI v9 application: pages, components, charts, typed API client, Zustand UI preferences, tests. |

## Primary execution flow

1. The CLI or API loads a dataset bundle from the workspace. `content_sha256()` hashes canonical document/query/judgment payloads.
2. `preflight_config()` builds providers, validates filters for every filtered query against every provider, and runs the comparability checks. `create_run()` refuses configurations blocked by unsupported filters or result-limit mismatches. Other integrity findings remain recorded; rankings stay withheld.
3. `create_run()` persists a run in `pending` with one `run_items` row per query/provider pair. The config snapshot includes provider configs, seed, K, threshold, concurrency, retry policy, bootstrap count, and dataset checksum.
4. `execute_run()` loads the frozen dataset again and refuses to resume if its content hash differs. It claims pending items atomically (`claim_items`) up to the concurrency limit.
5. Each worker calls the provider with K and the timeout. Transient, retryable errors are retried with bounded exponential backoff; `Retry-After` is honored for throttles; a requested wait above the 300 s budget fails the item without retrying early. Non-retryable and unexpected errors become per-item failures.
6. A successful response is evaluated against qrels at K and stored with latency, retry/throttling counts, and (depending on `store_raw_responses`) raw payload. A failed call is stored with an `ErrorRecord` and no metric value.
7. The loop notices pause/cancel flags in SQLite between claims, lets in-flight calls finish, and drains workers. Resuming claims only pending items; completed items are not re-run. An interrupted `running` item is requeued on resume, so at-least-once provider execution is possible after a crash.
8. Final status is `completed`, `completed_with_errors`, `failed` (all calls failed), or `cancelled`; a paused or interrupted run stays `paused` with pending work.

The API job registry guarantees at most one active job per run within one server process. The CLI and API both call the same runner; the local store is the state authority. The local API's `_run_job` treats a pending-run cancellation that wins a start race as a settled job rather than a job failure.

## Persistence

The workspace store uses SQLite `PRAGMA user_version` as its schema authority (currently `SQLITE_SCHEMA_VERSION = 3`). `RunStore` initializes an empty database, reopens the current version with idempotent same-generation DDL, refuses unversioned databases that already contain objects, and fails closed for newer, negative or unmigrated older versions without restamping. Explicit additive migrations are registered: v1 adds `run_leases` and v2 adds `api_idempotency`; the guard is not a repair or integrity check. Fresh initialization and same-generation DDL run in one explicit transaction (including the new version stamp) with rollback on error. `Workspace.initialize()` runs that guard before writing config/marker metadata, and the package-level `SCHEMA_VERSION` re-exports the model constant. See [SCHEMA_COMPATIBILITY.md](SCHEMA_COMPATIBILITY.md) for the state table and migration checklist.

SQLite schema (WAL):

- `runs`: id, name, config_json, environment_json, status, timestamps, notes
- `run_items`: `(run_id, query_id, provider_id)`, ordinal, status, attempts (claim cycles), timestamps, latency, response_json, evaluation_json, error_json
- `run_events`: append-only sequence, timestamp, kind, JSON payload (created, execution_started, pause_requested, finished, job_failed, …)
- `api_idempotency`: scope, client idempotency key, canonical request SHA-256, response status, response JSON, created_at; durable optional replay for the two run-creating POST routes (schema v3)

Dataset bundles are stored as canonical files under `datasets/<id>/<version>/` with `manifest.json`, `corpus.jsonl`, `queries.jsonl`, and `qrels.jsonl`. The manifest records the content SHA-256; loading verifies it. The store uses a temporary directory and rename for writes. Dataset/version components are validated and path-contained.

Reports and compare JSON are generated on demand from stored evidence; exports do not mutate runs.

## Data contracts that matter

- `RetrievalResponse` records provider/query ids, ranked hits, `ranking_policy`, `score_semantics`, `source_unit`, raw response (or null), usage, cost, diagnostics, request id, retry and throttle counts.
- `RetrievedHit` preserves rank, document id (or null), passage id, title, text, source URL, score and score kind, metadata and native ids. A hit can stay unmapped; it still occupies a rank slot.
- `ProviderCapabilities` declares family, result unit, metadata filter support, pagination, score semantics, permission trimming, cost/freshness metadata, max K, ranking policy, maturity, and `live_verified`.
- `QueryEvaluation` is either `completed` with metrics (values can be null) and diagnostics counts, or `failed` with an `ErrorRecord` and no metric values.
- `AnswerArtifactDocument`/`AnswerArtifact`/`AnswerClaim`/`AnswerCitation` are a separate versioned contract family (`ANSWER_SCHEMA_VERSION = "1.0"`) for imported grounded-answer evaluation. They carry per-query answered/abstained status, claims, 1-based in-context `hit_rank` citations, optional quotes and caller-supplied producer metadata. Duplicate query artifacts, claim ids, citation ranks, empty answered text and schema mismatches are rejected. They do not change the dataset/run schema.
- `RunConfig.unjudged_relevance` accepts only 0. Unjudged documents cannot be configured as relevant.
- `DatasetManifest.schema_version` must equal `SCHEMA_VERSION = "1.0"`; absent values default to it, other versions fail through `DatasetValidationError`. This is separate from the dataset content SHA-256 check.

## Metrics and uncertainty

The exact definitions live in [EVALUATION_METHODOLOGY.md](../EVALUATION_METHODOLOGY.md) and `METRIC_DEFINITIONS` in `metrics.py`. The key invariants:

- mapped duplicate hits keep their rank slot with zero gain after the first occurrence; later hits are not promoted;
- unmapped hits retain their original rank positions;
- precision denominator is K;
- recall-type metrics return `null` when the query has no positive judgment;
- nDCG is exponential gain with log2 discount and an ideal ranking from positive qrels, capped at K;
- failed calls are excluded from metric means but counted in error rate and valid `n`;
- bootstrap CIs are seeded and cover query sampling only;
- paired comparison aligns by query id and uses only queries with a defined metric on both sides. It is right minus left, with `n` per metric.

Comparability is evaluated at preflight/run creation and summarized again for compare. Selected-query scoping applies to filter/access/freshness gates so unselected queries cannot block a subset run. Document-level ACLs trigger the access gate even when selected queries omit an access context. A side's failed integrity check, a cross-run selected-unit/freshness mismatch, fewer than two shared completed query ids, or different K yields `not_comparable`/no paired metrics. Compare's status and rankings flag are derived, not styled copy.

## Deterministic answer-artifact evaluation (experimental CLI, API, Evaluation Lab)

`answers evaluate`, `POST /api/runs/{run_id}/answer-evaluations`, and the Evaluation Lab join one imported `AnswerArtifactDocument` to one provider's recorded top-K context in a stored run and the shared qrels. Every selected query needs an answer artifact and a completed retrieval context by default; `--allow-partial` measures only their intersection and records missing answer/retrieval ids. Unknown answer query ids and unknown providers are rejected. CLI, API and UI all use the same evaluator function.

Successful evaluations are persisted as immutable, append-only records in the workspace SQLite `answer_evaluations` table: fresh `answer_…` id, run/provider ids, evaluator id/version, answer-artifact SHA-256, creation time and full JSON result. `GET /api/runs/{run_id}/answer-evaluations` returns newest-first run-scoped summaries; `GET /api/answer-evaluations/{id}` returns the full result; records cascade-delete with the run. The stored result also carries `evaluation_id` and `evaluated_at`. Answer text and claim text are not retained in stored results (claim ids and citation resolution details are). The API inherits the bearer, Host and Origin checks in the shared loopback server.

The Evaluation Lab selects a run with completed retrieval evidence and a provider, imports an answer-artifact JSON file (1.5 MB browser limit), optionally allows partial coverage, and renders the persisted result: seven metric rows with definitions, mean, seeded 95% CI, valid `n` and missing count; coverage; artifact hash and run snapshot; evaluator/producer metadata; limitations; expandable per-query claim/citation details; stored-evaluation list; and download of the result JSON. Loading/error/empty/validation states are explicit. The semantic-judge boundary is stated in the page, not implied by the presence of numbers; no judge is implemented.

The evaluator `deterministic-citation-reference-v1` reports seven 0–1 metrics with explicit `null` undefined values: citation in-context rate, citation judged-relevant rate, claim citation coverage, claims with a judged-relevant in-context citation, normalized citation-quote match rate, reference token F1 and reference exact match. Citation ranks resolve against the provider's stored top-K hits; qrel relevance uses the run threshold and is a bibliographic proxy. Quote matching is normalized token containment; reference overlap is lexical. None of these is claim entailment, semantic groundedness, faithfulness, answer relevance, or an LLM-judge score, and no composite score or provider ranking is derived. Macro means report valid `n`, missing counts and seeded bootstrap CIs over evaluated answers. Output includes evaluator version/id, artifact SHA-256, run/dataset/K/threshold/seed snapshot metadata, per-claim resolution details, coverage and limitations. See [EVALUATION_METHODOLOGY.md](../EVALUATION_METHODOLOGY.md) and ADR 0005.

## Deterministic extractive answer baseline (experimental CLI, API, Evaluation Lab producer)

`answers generate --run <run-id> --provider <id> [--max-claims 2] [--max-quote-chars 400] [--allow-partial] [--output FILE] [--json]` is an offline answer producer for the existing answer-artifact contract. It reads only the stored run/provider items and dataset queries, slices each response's `hits[:run.k]`, splits hit text into sentences, and selects up to `max_claims` distinct quotes by distinct query-term overlap after a fixed English stopword filter. Ties use fewer quote tokens, lower in-context hit position and earlier sentence position. Each emitted claim is the selected sentence text with one citation whose `hit_rank` is its 1-based position in that context and whose `quote` equals the claim. Long sentences are clipped on a normalized token boundary. If no sentence shares a content query term, the artifact is `abstained`.

The generator requires completed retrieval for every selected query unless `--allow-partial` is passed; partial coverage records `missing_retrieval_ids`/`partial` and never fills missing queries. The document's `producer` records generator id/version/parameters, run/provider snapshots, context basis, coverage and limitations. No timestamp is embedded, so generation repeats deterministically for the same snapshot. CLI `--json` is the pure answer-artifact document; `--output` writes the same document for `answers evaluate` or `answers judge`.

Authenticated `POST /api/runs/{run_id}/extractive-answers` accepts `provider_id` plus optional `max_claims`, `max_quote_chars`, `allow_partial` and returns `{ok: true, ...generation}` with the `document`. It validates types/ranges/providers before calling the same engine and inherits the existing bearer/Host/Origin checks. It writes no generation table or history: POST is compute-only; only a subsequent `POST /api/runs/{run_id}/answer-evaluations` persists a deterministic evaluation. The Evaluation Lab generator control (max claims, max quote chars) uses the selected run/provider and partial toggle, shows answered/abstained/claim counts and explicit lexical-limits copy, loads the returned document into the existing answer-artifact slot, and clears it when provider changes. After success it shows an expandable **Review generated answers** preview (query, status, copied quote, in-context rank) and a client-side **Download generated answers JSON** button saving the exact artifact. Existing Evaluation Lab evaluation/storage flow is otherwise unchanged.

This is lexical extraction, not synthesis: it ignores word order, negation, synonyms, metadata and source authority; abstention does not mean unanswerable. When it emits claims, citation in-context/relevant and quote-match scores are mechanically satisfied by construction and are not answer-quality evidence; reference token F1/exact match are lexical. Semantic estimates require a separately labelled judge CLI. See [EVALUATION_METHODOLOGY.md](../EVALUATION_METHODOLOGY.md).

## Experimental LLM-judge foundation (opt-in CLI and consent-gated API creation, stored records; uncalibrated)

`answers judge` is a separate `llm_judge.py` path that evaluates an imported answer document against the selected run/provider's recorded top-K evidence with one OpenAI-compatible chat-completions endpoint. It is **not** an answer generator and is not part of deterministic answer evaluation, reports, rankings or provider comparisons. It requires full selected-query coverage. Metrics are `faithfulness` (per-answer share of supplied claims judged supported, averaged over valid repeats, then macro across answers) and `answer_relevance` (judge ordinal 0–4 mapped to 0–1, averaged similarly), each summarized with definitions, valid `n`, missing count and seeded bootstrap CIs; undefined values stay null. No separate semantic groundedness or completeness metric exists.

The boundary is enforced before any transport call: `consent_to_send_content=True` or `--allow-content-upload` is required, endpoints must be `https` or loopback-only `http` with no embedded credentials/query/fragment, and a non-loopback endpoint requires an API key from an environment variable (placed only in the Authorization header, not in config/results). The fixed system prompt/rubric (`judge-rubric-v1`) marks payload values as untrusted data, is recorded in `evaluator.prompt`, and is hashed. The user payload is JSON containing question, answer status/text, supplied claims and `E1…En` evidence from recorded hits; each passage is truncated to `max_chars_per_evidence` and later evidence is omitted at `max_context_chars`, with per-answer evidence metadata and omitted ranks recording what was sent. Prompt-level injection containment is not a security boundary.

Judge responses must be one JSON object: exactly one `claim_id` entry per supplied claim with verdict `supported|unsupported|contradicted`, evidence ids valid in the supplied set (required for supported/contradicted), and `answer_relevance.ordinal` 0–4 plus a reason. Invalid JSON/schema, missing/extra/duplicate claims, unknown evidence ids or invalid verdicts/ordinals mark that repeat `invalid_output`; HTTP/network/envelope errors mark it `call_error`. Such repeats are recorded and excluded from means, never coerced. Each repeat stores timestamp, request SHA-256, raw content when available, response id/usage, parsed verdicts/reasons and error details. `repeats` (1–10) send the same request; `seed` is best-effort; raw modal claim/relevance agreement is reported only with ≥2 valid repeats; claim-verdict Fleiss κ (requires ≥2 valid repeats, ≥2 claims and category variation) adds chance-corrected repeat consistency, not human calibration. The result records evaluator id/version/prompt/rubric hashes, `calibration.status=uncalibrated`, aggregation, full judge config (no key), consent confirmation, run snapshot, artifact SHA-256, coverage, results and explicit limitations. `started_at`/`finished_at` are recorded. See [EVALUATION_METHODOLOGY.md](../EVALUATION_METHODOLOGY.md) and ADR 0006.

Successful CLI or authenticated consent-gated `POST /api/runs/{run_id}/judge-evaluations` evaluations persist as immutable, append-only `judge_evaluations` records with fresh `judge_…` ids, run/provider/evaluator/prompt/judge-model identifiers, answers SHA-256, creation timestamp and the full result JSON (raw model responses, prompt/config snapshots, per-repeat statuses and errors; these may echo answer or evidence text). Records cascade-delete with the run. `GET /api/runs/{run_id}/judge-evaluations` lists metadata and summaries without the result body; `GET /api/judge-evaluations/{id}` returns the full record. They inherit bearer/Host/Origin protection. POST requires explicit consent, strict typed config and answer coverage, reads only the fixed `COPILOT_RAG_JUDGE_API_KEY` server variable for remote endpoints, and saves only after the judge call returns. The Evaluation Lab also has a consent-gated judge creation form for the loaded answer artifact (endpoint/model/repeats, explicit consent, full-coverage requirement, no API-key field) that posts to this route and selects the new record. It reads the stored records in a separate **Stored LLM-judge estimates** panel showing uncalibrated/single-judge labels, means, CIs, missing counts, agreement, per-query estimates and limitations. No numeric judge estimate enters a deterministic metric, ranking or composite score.

## Provider request and platform boundaries

- **Local**: builds its index from the exact frozen bundle in-process. ACLs: when `query.access_context` is present, documents with `allowed_principals` are trimmed to principal + groups; absent/empty allowed list semantics are explicit in `Document`. Without a query access context, local providers evaluate an unrestricted view; the access gate treats any document-level ACL in the corpus as ACL-bearing, so that view cannot be assumed equivalent to a remote provider's identity-based trimming.
- **Copilot Retrieval**: `POST https://graph.microsoft.com/v1.0/copilot/retrieval`; one data source; max 25 docs; queryString max 1500; allowlisted KQL only (invalid KQL could otherwise run unfiltered); results/extracts documented unordered → derived score-descending rank using best extract `relevanceScore`; ties retain response order. `billing_mode` only affects cost observations for live calls.
- **Graph Search**: `POST https://graph.microsoft.com/v1.0/search/query`; one request; allowlisted KQL appended to queryString; provider order preserved; score is `None` with `ordinal_rank_only`; page size bounded. Because Graph embeds filters in free-text KQL, filtered query text containing parentheses, quotes, backslashes, newlines, or KQL operator keywords is refused before any request rather than risking an unscoped query. No numeric relevance score or separate cost claim.
- **Work IQ**: MCP `retrieve`; authoritative payload is `structuredContent["application/vnd.ms-workiq.retrieval"]`; validates `stoppedReason`, result shape, capability arguments; preserves grounding passages and sensitivity/content-protection metadata; `limit` applied client-side; policy/consent/billing stops are not retried. The live MCP SDK path is optional and unverified here.

Fixture execution is loaded by the registry from `settings.fixture_path` (resolved relative to the workspace) and uses the same normalizers. Fixture responses never count as observed live API calls or costs. In v0.1, fixture and live runs with Microsoft providers remain "live tenant unverified" in the UI and comparability gate.

A one-off 2026-12-19 tenant smoke ([LIVE_VALIDATION.md](LIVE_VALIDATION.md)) verified delegated PKCE sign-in and Graph Search hits (3 of 4 unfiltered queries, limit 3) in the signed-in Avarante tenant. Copilot Retrieval reached the service but returned HTTP 403 `Authorization Failed - User does not have valid license`; Work IQ was not enabled and had no service principal. This limited evidence does not flip any provider's `live_verified` flag: the UI and comparability gate still conservatively treat Microsoft live runs as live-tenant-unverified pending broad verification.

## API and auth boundaries

- Server binds loopback only (`127.0.0.1`, `localhost`, or `::1`). `serve()` rejects other hosts.
- All `/api/*` requests require `Authorization: Bearer <per-process token>`; comparison uses `hmac.compare_digest`. Static files do not require the token. Launch URL contains `?token=…`; the UI stores it in `sessionStorage`, removes it from the address bar, and never includes it in API query strings.
- An uninitialized loopback workspace is now a valid server start state. All `/api/*` routes still require the bearer token; only `GET /api/workspace/status` and health are available before setup, and other API routes return 409 `WORKSPACE_NOT_INITIALIZED`. `POST /api/workspace/initialize` accepts a validated boolean demo choice/seed, is lock-serialized/idempotent, and uses the shared `bootstrap_workspace` helper. An initialized empty workspace exposes authenticated idempotent `POST /api/workspace/demo-dataset` (seed validated) backed by `seed_demo_dataset`; the no-dataset Overview uses `SeedDemoAction` to load the demo. The Fluent `WorkspaceGate` blocks app routes until status reports initialized.
- Host header must be loopback and, if it has a port, match the server port. POST rejects a present Origin that is not `http://<loopback>:<server-port>`.
- Request bodies must be `application/json` and an object, ≤2,000,000 bytes. Errors use a compact JSON envelope.
- Optional `Idempotency-Key` on `POST /api/benchmarks` and `POST /api/runs/{id}/retry-failed`: same key + canonical payload replays the original 202 response (with `Idempotency-Replayed: true`) and same key + changed payload returns 409 `CONFLICT`. Valid keys are 1–200 visible ASCII characters. The registry is stored in the SQLite `api_idempotency` table (schema v3), so replay survives server restart. A `BEGIN IMMEDIATE` atomic claim makes concurrent same-key submissions from separate server processes return 409 `IDEMPOTENCY_IN_PROGRESS` instead of creating another run; changed payload is 409 `CONFLICT`, and a failed dispatch releases the claim. Pending claims carry an ownership token and can be reclaimed after a 15-minute TTL; completion/release require the current token, preventing a displaced owner from finalizing the reclaimed row.
- Responses set `Cache-Control: no-store` for API, `X-Content-Type-Options: nosniff`, `Referrer-Policy: no-referrer`, `X-Frame-Options: DENY`, and a Permissions-Policy. Index HTML adds a restrictive CSP; API responses are not HTML.
- Static serving resolves within `ui_dir`, falls back to index only for extensionless SPA routes, and returns 404 for missing assets and traversal attempts.
- Server logs are quiet; request paths (which could carry launch tokens) are not logged. Tokens are not printed by doctor JSON, errors, reports, or compare exports.

Threat model limits and reporting are in [SECURITY.md](../SECURITY.md). This is not an audited security boundary against a local attacker with the same OS user account.

## Frontend architecture

- **App shell**: collapsible Fluent navigation, primary routes, status bar (active run, engine state, provider readiness, version), skip link, `<main>` landmark, Ctrl/Cmd+K command palette, Ctrl/Cmd+B sidebar toggle.
- **Data layer**: typed `api/client.ts` using fetch + session bearer; TanStack React Query for cache, polling and invalidation. Active runs and jobs poll; completed data is cached. A `WorkspaceGate` checks workspace status before mounting app routes and offers optional first-run demo seeding.
- **State**: server data in React Query; appearance (`theme`, `density`, `reduceMotion`, sidebar) in persisted Zustand store; `data-theme`/CSS tokens switch Fluent themes.
- **Pages**: Overview, Datasets + detail, Provider Manager, Benchmark Builder, Runs, Run Dashboard, Query Inspector overlay, Compare, Evaluation Lab, Reports, Settings, Results redirect.
- **Charts**: Recharts bar and line components with CSS-variable colors, tooltips, and a data-table alternative. Chart marks are not the only representation of values.
- **Reports**: The HTML preview is a sandboxed iframe (`srcDoc`, `sandbox=""`), and reports are generated by the local engine. Download/open happens client-side via Blob URLs.
- **Design**: neutral Fluent light/dark/high-contrast tokens, no gradients or glass, restrained radii, Segoe UI Variable stack, readable tables. No fake LLM-lab controls or placeholder scores.

The production bundle uses route-level `React.lazy` imports; an `AppShell`-level Suspense fallback keeps navigation mounted while a route loads. The entry is 530.47 kB raw / 160.34 kB zlib-gzip (Vite reports 160.64 kB), with eleven lazily imported page chunks and 17 JS chunks in total. The shared `charts` chunk (417.5 kB raw) is loaded only by pages that use charts. Gate G15 enforces entry ≤600 kB raw / ≤170 kB gzip and ≥10 lazy imports; no wall-clock load benchmark is claimed. See the scorecard.

## Desktop shell (current boundary)

`apps/desktop` contains a Tauri 2 Rust scaffold that opens a webview to a local engine URL supplied at launch. The Tauri process itself does not bundle or launch Python, ship a signed installer, or have a verified packaging pipeline. A separate development-only [desktop_launcher.py](../scripts/desktop_launcher.py) starts the current environment Python engine and the Tauri shell as siblings, validates the printed loopback URL, passes it only through the child environment, and stops the engine on shell exit/failure. It still requires the source checkout/toolchains. The browser app served by the Python engine is the verified desktop-class path today. The scaffold and its verification status are listed in [docs/QUALITY_SCORECARD.md](QUALITY_SCORECARD.md).

## Extension points and deliberate omissions

- Add a core adapter by implementing `Provider` + capabilities and registering a built-in definition/factory; for an external/custom adapter use the public `register_provider` contract and explicit `COPILOT_RAG_PROVIDER_PLUGINS` loading. See [CONTRIBUTING.md](../CONTRIBUTING.md) and [PROVIDER_PLUGINS.md](PROVIDER_PLUGINS.md); plugin top-level import/registration remains trusted in-process code; optional child-process isolation and macOS sandbox confine only factory/query execution. There is no auto-discovery or live-verification claim.
- Do not add raw native scores into comparison metrics. Metrics use qrels and returned order; score diagnostics stay provider-local.
- Deterministic answer-artifact checks (imported answers, citation resolution/qrel relevance, quote containment, lexical reference overlap) are an experimental CLI/API/Evaluation Lab slice. An experimental uncalibrated LLM-judge CLI and consent-gated API (ADR 0006) add consent/endpoint gates, fixed prompt/rubric identity, repeated judgments, raw modal agreement and defined-case claim-verdict Fleiss κ for faithfulness and answer relevance; successful judge evaluations have immutable persisted records, authenticated list/detail API, a consent-gated judge creation panel and a stored-estimates Evaluation Lab panel. No API key is ever entered in the browser.  Human calibration, independent human inter-rater reliability, a separate semantic groundedness/completeness metric and live judge-provider verification remain unimplemented. See the research methodology and [Evaluation Lab page](../apps/app/src/pages/EvaluationLab.tsx).
- A deterministic extractive answer baseline exists as an experimental CLI/API/Evaluation Lab producer. Optional `answers generate-llm` and authenticated stateless `POST /api/runs/{run_id}/llm-answers` add an experimental OpenAI-compatible answer producer using the existing answer-artifact contract; generation is single-call, requires explicit consent/endpoint safety, stores no generation record and has an opt-in consent-gated Evaluation Lab panel that loads its document into the answer-artifact slot. Cloud sync, multi-user servers, billing API reconciliation and automatic tenant index verification remain out of scope for this foundation.

## References

- [docs/research/FEASIBILITY_REPORT.md](research/FEASIBILITY_REPORT.md)
- [docs/research/EVALUATION_METHODOLOGY.md](research/EVALUATION_METHODOLOGY.md)
- [docs/research/RETRIEVAL_PROVIDERS.md](research/RETRIEVAL_PROVIDERS.md)
- [docs/research/API_CAPABILITIES.md](research/API_CAPABILITIES.md)
- [docs/adr](adr/)
- [docs/QUALITY_SCORECARD.md](QUALITY_SCORECARD.md)
