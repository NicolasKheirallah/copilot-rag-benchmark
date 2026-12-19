# Copilot RAG Benchmark

Local-first, reproducible retrieval evaluation for Microsoft 365 Copilot Retrieval, Microsoft Graph Search, Work IQ `retrieve`, and custom RAG systems.

[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)

> Status: alpha. The working surface is a Python engine, a CLI, an authenticated loopback API and a Fluent 2 browser application. The latest local verification passed 795 Python tests and 31 gate checks on macOS arm64. A limited tenant smoke reached Microsoft Graph Search and the Work IQ service; it did not establish broad live validation, and Copilot Retrieval returned HTTP 403 because the tenant lacks the required licence. See [docs/LIVE_VALIDATION.md](docs/LIVE_VALIDATION.md).

The current weighted quality assessment is **8.48/10**. The internal target of 9.4 and the stated objective of 9.2 are both unmet. [docs/QUALITY_SCORECARD.md](docs/QUALITY_SCORECARD.md) lists the evidence gaps behind that score, including representative enterprise data, human judge calibration, live tenant coverage, signed packaging and a manual accessibility audit.

## Contents

- [What this is](#what-this-is)
- [Quick start](#quick-start)
- [The evaluation workflow](#the-evaluation-workflow)
- [Metrics and statistical rules](#metrics-and-statistical-rules)
- [Providers and fair comparisons](#providers-and-fair-comparisons)
- [Answer evaluation and judge estimates](#answer-evaluation-and-judge-estimates)
- [The Fluent UI application](#the-fluent-ui-application)
- [Screens](#screens)
- [Data, storage and privacy](#data-storage-and-privacy)
- [Runs, reports and reproducibility](#runs-reports-and-reproducibility)
- [Architecture and project map](#architecture-and-project-map)
- [Verification and development](#verification-and-development)
- [What is not claimed](#what-is-not-claimed)
- [Documentation](#documentation)
- [License and status](#license-and-status)

## What this is

Copilot RAG Benchmark answers one narrow question:

> Given one frozen dataset and a fixed top-K, how do different retrieval providers perform on relevance judgments, filters, access scopes, reliability and cost?

The comparison is only as useful as the evidence behind it. A result page in this tool carries the dataset digest, provider configuration, query-level judgments, retrieved hits, errors, timings, cost unknowns and comparability verdict. When two runs cannot support a paired ranking, the tool withholds that ranking instead of showing a misleading graph.

The project has three layers.

1. A retrieval evaluator runs providers against a versioned dataset, scores the returned order and reports reliability and cost evidence.
2. An optional answer-artifact evaluator checks citations, quoted text and reference overlap for answers supplied by the caller. A deterministic extractive baseline can generate such an artifact without a model.
3. An experimental judge layer asks an OpenAI-compatible endpoint for uncalibrated claim-support and answer-relevance estimates. Human-calibration helpers exist, but no annotator study has been run.

The engine does not need Microsoft credentials, paid model access or network access for its deterministic fixtures and local baselines. Contributors can exercise the same paths offline.

## Quick start

Prerequisites: Python 3.11 through 3.13 with [uv](https://docs.astral.sh/uv/), Node.js 22+, and pnpm 12 for the UI. Rust is needed only for the desktop-shell scaffold.

```bash
uv sync --extra dev

# Create a local workspace and seed the openly labelled synthetic dataset.
uv run copilot-rag-benchmark init --demo

# Run two local reference providers against the same frozen dataset and K.
uv run copilot-rag-benchmark run \
  --provider local-bm25 --provider local-hybrid \
  --k 5 --concurrency 2 --name "First local comparison"

# Export a report. HTML, Markdown, JSON and CSV are supported.
uv run copilot-rag-benchmark report <run-id> --format html
```

The default workspace is `.copilot-rag-benchmark`, which is gitignored. Pass `-w <path>` or set `COPILOT_RAG_BENCHMARK_HOME` to use another directory.

To use the browser application:

```bash
pnpm --dir apps/app install
pnpm --dir apps/app build
uv run copilot-rag-benchmark serve --ui-dir apps/app/dist --port 8791
```

Open the authenticated launch URL printed by the server. It contains a random per-process bearer token. The client keeps that token in `sessionStorage`, removes it from the address bar and sends it only to the local API. Do not paste the URL into shared logs or issue reports. Pass `--no-open` to suppress the browser launch.

### Common commands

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

Run `uv run copilot-rag-benchmark --help` or `<command> --help` for the full command set. Commands that return data accept `--json`; `serve` is a long-running server and does not.

Exit codes: `0` success, `1` unexpected error, `2` usage/config/state error, `3` invalid dataset, `4` benchmark failures, and `5` regression gate failed. With `--allow-partial`, a run that contains some failed calls can exit successfully while still preserving those failures as evidence.

## The evaluation workflow

1. **Create or import a dataset.** The synthetic demo has 52 documents, 27 queries and 99 relevance judgments. It is explicitly labelled `synthetic: true`. Use the CLI or the Datasets page to generate it, then validate it before a benchmark.
2. **Configure providers.** Each provider config names the adapter, settings and execution mode. Local reference retrievers need no credentials. Microsoft and generic adapters can use fixture mode to validate request and response handling before a live call.
3. **Run preflight and the benchmark.** Preflight checks dataset hashes, result limits, filter support and the comparability rules. A run creates one durable item for each query/provider pair, so a paused or interrupted run can resume without repeating completed calls.
4. **Inspect query evidence.** The dashboard, Query Inspector and report share the same evaluation. Retrieval scores, missed judgments, failures, timings and comparability problems stay attached to the query that produced them.
5. **Compare two runs.** A paired comparison checks whether the two runs use the same query set, dataset content, relevance threshold, K and declared context. It reports uncertainty for the difference and withholds rankings when the evidence does not support a direct comparison.
6. **Export or gate.** Write a report for review, or run the compare command in CI with `--fail-on-regression` and `--require-gate-evidence` to turn a metric drop into a non-zero exit.

A run can be paused, cancelled and resumed. Retrying failed queries creates a new immutable run for the affected queries; it does not rewrite the old result.

## Metrics and statistical rules

The retrieval evaluator reports Precision@K, Recall@K, Hit Rate@K, MRR@K, MAP@K, exponential-gain nDCG@K, micro coverage, duplicate rate and missing-source rate. Valid `n`, exclusions and failure counts travel with the values.

Several rules determine what a number means:

- A judgment at or above the configured relevance threshold is relevant. Unjudged documents are treated as non-relevant, not as missing positives.
- Precision divides by K, not by the number of hits returned. Recall-type metrics are undefined for a query with no positive judgment.
- nDCG uses gain `2^grade - 1` and discount `log2(rank + 1)`. Ideal DCG uses all positive grades for the query, capped at K.
- A duplicate mapped hit gets zero gain in its own slot. The first occurrence keeps its slot and gain; later hits are not promoted. Unmapped hits also keep their position.
- Failed calls remain visible in error rates and failure-penalized views. The default metric mean excludes them and reports the valid `n`; it does not silently count them as zero.
- Bootstrap intervals are seeded percentile intervals over queries. They describe query-sampling variability only. They do not cover annotation error, corpus bias, index changes or judge uncertainty.
- "Right minus left" is the paired difference. Native provider scores are local diagnostics and are not compared across providers.

The compare command returns a gate verdict that accounts for metric direction. Missing metric evidence, a withheld ranking or an insufficient evidence set can make the gate inconclusive instead of passed. The exact rules are in [docs/REGRESSION_GATING.md](docs/REGRESSION_GATING.md) and [EVALUATION_METHODOLOGY.md](EVALUATION_METHODOLOGY.md).

## Providers and fair comparisons

Built-in adapters cover local baselines, Microsoft retrieval surfaces and REST or vector-store endpoints.

| Provider family | Adapter and execution model | Verification boundary |
|---|---|---|
| Local reference baselines | BM25, hashed-vector, hybrid RRF and hybrid plus lexical rerank run over the frozen local bundle | Deterministic tests cover the scoring paths; the hashed-vector baseline is lexical feature hashing, not a semantic model |
| Microsoft 365 Copilot Retrieval | `POST /v1.0/copilot/retrieval`; allowlisted KQL filter translation; selected score-derived ordering; documented K/query limits | Fixture tests pass. Live requests returned HTTP 403 because the tenant did not have the required licence; not live-verified |
| Microsoft Graph Search | `POST /v1.0/search/query` for `driveItem` and `listItem`; provider order is preserved and no numeric score is invented | Limited live smoke: four unfiltered queries and one canonical title-filter query returned through the adapter. Broad filters, paging, ACLs, throttling and quality remain unverified live |
| Work IQ `retrieve` | MCP transport with strict validation of structured content, grounding passages, citations, sensitivity metadata and `stoppedReason` | Delegated permission and schema reachability were checked; the service rejected retrieval because the tenant has no Work IQ billing policy. Not live-verified |
| Azure AI Search REST | Configurable index/query field mapping, API key from an environment variable, explicit capabilities and score semantics | Fixture and injected-transport tests; no live index verified |
| Custom REST JSON | Declarative HTTPS JSON or OpenAI-compatible request/response mapping, public-endpoint checks, credential from an environment variable | Fixture and injected-transport tests; no live service verified |
| OpenSearch-compatible REST | BM25 `_search` adapter with mapped source fields and returned order | Fixture tests; no live cluster verified |
| Qdrant REST, Weaviate GraphQL, Chroma REST | Vector-store adapters that use the deterministic local hashing embedding for the query | Fixture tests; collections must use matching vectors; no live store verified |
| pgvector on PostgreSQL | Optional `psycopg` adapter with cosine-distance mapping | Fixture tests; the optional driver and a live database were not verified here |
| Third-party Python plugin | Explicit module path, `register_provider`, capability checks and optional SHA-256 source pin | Reviewed code only. Top-level import/registration remains trusted and in the parent; optional subprocess isolation and a macOS sandbox confine factory and query execution, not import-time code |

Every provider and fixture path declares its capabilities before use. If a query contains filters the selected provider cannot express, preflight blocks the run. Fixture runs have no live-performance claim and their rankings are withheld. Raw provider scores are never compared across providers.

Run `uv run copilot-rag-benchmark providers list` for the current keys, configuration fields and credential requirements. Source limits, licensing notes and cost unknowns are in [API_CAPABILITIES.md](API_CAPABILITIES.md) and [docs/research/API_LIMITATIONS.md](docs/research/API_LIMITATIONS.md).

### Custom adapters and plugins

A custom Python provider registers a factory and capability hook through `register_provider`. Set `COPILOT_RAG_PROVIDER_PLUGINS` to an explicit module list. Loading a plugin executes its top-level code in the parent process, so only reviewed modules belong there. Pinning a module with `COPILOT_RAG_PROVIDER_PLUGIN_SHA256` makes a changed source file fail closed before import.

`COPILOT_RAG_PLUGIN_ISOLATION=1` starts a line-delimited JSON worker for factory construction and queries. On macOS, `COPILOT_RAG_PLUGIN_OS_SANDBOX=1` adds an OS sandbox around that worker. The parent still imports the module to discover its registered factory and capabilities. See [docs/PROVIDER_PLUGINS.md](docs/PROVIDER_PLUGINS.md) for the full boundary and an example.

## Answer evaluation and judge estimates

The answer-artifact evaluator is optional. It accepts an imported answer document with `answered` or `abstained` records, claims, 1-based `hit_rank` citations and optional quotes. It reports citation resolution, judged-relevant citation rates, claim citation coverage, quote containment, reference token F1 and exact match. These are lexical and structural checks. They do not show that a claim is true, entailed or well supported.

```bash
uv run copilot-rag-benchmark answers evaluate \
  --run <run-id> --provider local-bm25 \
  --answers examples/answer-artifacts.example.json \
  --allow-partial --json
```

A deterministic extractive baseline can copy evidence sentences from the saved top-K context so the artifact path can be exercised without a model:

```bash
uv run copilot-rag-benchmark answers generate \
  --run <run-id> --provider local-bm25 \
  --max-claims 2 --max-quote-chars 400 \
  --output extractive-answers.json
```

The generated text is built from copied sentences. Its citation metrics describe the construction, not answer quality.

Two experimental model-backed paths sit beside this evaluator:

- `answers generate-llm` sends the question and a bounded evidence block to one OpenAI-compatible chat-completions endpoint and validates the returned answer artifact. Remote calls require HTTPS plus explicit `--allow-content-upload` consent and a key in `COPILOT_RAG_GENERATION_API_KEY` or a named environment variable. Loopback HTTP endpoints are allowed without remote keys.
- `answers judge` sends the question, answer, claims and bounded evidence to a judge endpoint and records repeated model verdicts. A remote judge uses `COPILOT_RAG_JUDGE_API_KEY`; no key is accepted from browser input or stored in a result. The result carries a prompt hash, config, per-repeat raw output, usages and agreement diagnostics.

No calibrated semantic judge; LLM-judge estimates remain experimental and uncalibrated. These model-backed paths have fake-transport tests only, and no live model provider was called. The Evaluation Lab shows persisted results in a separate read-only stored-estimates panel and labels them as model estimates, not ground truth. A valid JSON schema does not make a judgment correct.

Human calibration helpers exist: `answers calibration-template` creates a blind worksheet from a stored judge result, `answers calibration-score` reports agreement with supplied labels, and `answers calibration-agreement` reports pairwise agreement across reviewers. No labels have been collected. A grounded-answer metric that withstands human validation is still missing. See [docs/LLM_ANSWER_GENERATION.md](docs/LLM_ANSWER_GENERATION.md) and [docs/adr/0006-experimental-llm-judge-foundation.md](docs/adr/0006-experimental-llm-judge-foundation.md).

## The Fluent UI application

The browser application uses Fluent UI React v9 and Fluent 2 layout and theme tokens. It is not affiliated with or endorsed by Microsoft and does not use Microsoft logos. The current screenshot index is in [docs/screenshots](docs/screenshots/README.md).

### Screens

These captures come from the Playwright flow against the synthetic demo dataset and local reference providers. The LLM generation and judge views use a fake loopback endpoint, so they show the review and consent flow rather than model quality.

![Overview page with a synthetic-data warning, latest benchmark summary and quality trend](docs/screenshots/overview.png)

*Overview: the synthetic-data warning is part of the page, not a footnote.*

![Run dashboard showing a comparable run and provider metrics with confidence intervals](docs/screenshots/run-dashboard.png)

*Run dashboard: comparability, provider metrics, intervals and query-level evidence.*

![Query Inspector dialog showing ranked retrieved evidence, relevance grades and source links](docs/screenshots/query-inspector.png)

*Query Inspector: the Evidence tab connects each ranked hit to its judgment and source details.*

![Paired comparison showing metric differences, confidence intervals and power planning](docs/screenshots/compare.png)

*Compare: paired metric differences with bootstrap intervals and the power/MDE planning section expanded.*

![Evaluation Lab showing a stored deterministic answer-artifact evaluation and citation metrics](docs/screenshots/evaluation-lab.png)

*Evaluation Lab: a stored deterministic answer evaluation, its coverage and citation metrics.*

![Reports page showing a script-free HTML report preview and export controls](docs/screenshots/reports.png)

*Reports: HTML preview, export controls and the comparability warning shown in the report itself.*

The rest of the gallery, including the fake-endpoint LLM generation and judge views and the report supplement, is in [docs/screenshots/README.md](docs/screenshots/README.md).

The app has twelve routes:

- Overview: recent activity, metric and latency trends, and provider readiness.
- Datasets: inventory, query and document explorer, relevance coverage, validation, synthetic generation, JSON download and canonical JSON import.
- Provider Manager: declared capabilities, settings, limits, auth and cost notes, and live-unverified badges.
- Benchmark Builder: guided run configuration with a preflight comparability check.
- Runs: filterable history and live progress for active or paused runs.
- Run Dashboard: progress, metrics, charts, reliability and cost evidence, method notes and per-query results.
- Query Inspector: retrieved evidence, judgments, metrics, trace details and raw payload tabs when raw response storage was enabled.
- Compare: paired comparison with intervals, a direction-aware regression gate and query-level disagreements.
- Evaluation Lab: answer import, deterministic metrics, stored evaluations, per-query citation details, extractive or model generation and consent-gated judge requests.
- Reports: preview and download as HTML, Markdown, JSON or CSV.
- Settings: light, dark, system and high-contrast themes, density, reduced motion and workspace privacy defaults.
- Results: redirect to the latest completed run, or show an empty state.

`serve` can also start against a path that has not been initialized. After the authenticated session attaches, a first-run WorkspaceGate offers one button to create the workspace, optionally with the synthetic demo. Other API routes return `409 WORKSPACE_NOT_INITIALIZED` until setup. The action is idempotent on retry and uses the same bootstrap helper as the CLI.

The responsive Playwright projects cover desktop, tablet and mobile layouts. Current checks include zero axe violations in the tested states, color contrast, no horizontal document overflow, skip-link focus and reading order. No manual screen-reader audit has been completed, so this is not a WCAG conformance claim.

## Data, storage and privacy

All runs use a local workspace. One SQLite database holds checkpoints, run records, reviews, idempotency claims and evidence indexes. The store reads SQLite `user_version` as its schema authority and refuses a newer or unversioned nonempty database instead of restamping it. See [docs/SCHEMA_COMPATIBILITY.md](docs/SCHEMA_COMPATIBILITY.md).

The dataset layer supports canonical JSON bundles, JSONL, combined JSON, BEIR, CSV directories and Parquet directories. Import validation rejects malformed records before they become run evidence. The Datasets page can download the canonical bundle and import a canonical JSON bundle up to 2 MB; the CLI covers the other formats and replace imports.

The security model is local and explicitly bounded:

- The API binds to loopback and requires a per-process bearer token. Host and Origin checks reject unexpected callers. The server sets CSP and no-store headers and checks static paths for traversal.
- Provider credentials come from documented environment variables, delegated OAuth with PKCE, or the optional keyring extra. Provider configs and reports never store secret values. Redaction covers common free-form credential shapes, but it is best-effort.
- Outbound answer generation and judging require workspace policy and explicit request consent. Loopback model endpoints are allowed without sending a server API key. Work IQ hits with disallowed or missing content protection do not enter stored results or model context.
- HTML reports are script-free. Markdown and HTML escape untrusted text, CSV neutralizes formula-leading cells and reports omit raw provider payloads by default.
- `backup-encrypt` and `restore-decrypt` create or restore an authenticated chunked AES-256-GCM archive for a stopped workspace. This optional backup path is not in-place encryption. Live SQLite data and raw responses remain plaintext unless the host disk provides encryption.
- `snapshot-sign` and `snapshot-verify` add optional shared-key HMAC evidence to declared snapshot metadata. This is not a public-key signature or a trusted release identity.

Read [SECURITY.md](SECURITY.md) and [docs/engineering/SECURITY_REVIEW.md](docs/engineering/SECURITY_REVIEW.md) for the threat model and remaining operational risks.

## Runs, reports and reproducibility

Every run freezes the dataset id/version and content SHA-256, provider configs, K, relevance threshold, seed, bootstrap count, concurrency and retry policy. The environment snapshot, config time, events, per-item timestamps, latency, errors, evaluations, hits and optional raw responses are stored. A resume rechecks the dataset content hash and manifest provenance.

Reports include the comparability verdict, metric definitions, limitations, valid `n`, intervals, failure states and cost unknowns. When stored answer or judge evaluations exist, HTML, Markdown and JSON add them in a separate supplementary section with identity, coverage and caveats. CSV stays retrieval-only. Raw provider payloads remain in the local Query Inspector unless raw storage was enabled.

HTTP report exports render the selected format once into a size-bounded temporary file, reject an over-limit report before sending headers, then send fixed-size byte chunks with the exact UTF-8 `Content-Length`. The browser UI can preview all four formats. `report --format` writes them from the CLI.

`experiment-export` writes a portable lineage manifest and `experiment-verify` checks its content digest and optional HMAC. Snapshot metadata can declare corpus and index identity for a paired comparison. A mismatch blocks the comparison rather than treating the two runs as equivalent.

## Architecture and project map

The Python evaluation engine has no dependency on the desktop UI. The CLI and loopback API both call it. The React app displays API responses and does not recompute retrieval scores in the browser. A small Tauri 2 Rust shell can open a configured local engine URL. The Python engine and the shell currently start as sibling processes through a development launcher.

```text
src/copilot_rag_benchmark/   Python engine, CLI, providers, API, reporting
  providers/                 local, Microsoft, REST and vector-store adapters
apps/app/                    React, Fluent UI React v9, Vite, Vitest, Playwright
apps/desktop/                Tauri 2 shell scaffold and development launcher
docs/research/               source notes and feasibility research
docs/adr/                    architecture decision records
docs/screenshots/            captured product views
scripts/                     verification entry points and generators
tests/                       Python tests and deterministic fixtures
examples/                    example configurations and fixtures
```

The engine modules cover datasets, validation, metrics, statistics, runner and store, analysis, reporting, judge evaluation, evaluation workflow, plugin loading, OAuth transports and the local API. See [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) for the boundary details and [docs/FEATURES.md](docs/FEATURES.md) for the feature inventory.

## Verification and development

Run the main checks from the repository root:

```bash
uv run pytest -q
uv run ruff check . --no-cache
node scripts/verify-cli-demo.mjs
node scripts/verify-project-docs.mjs
node scripts/verify-scorecard.mjs
node scripts/verify-desktop.mjs

pnpm --dir apps/app test
pnpm --dir apps/app typecheck
pnpm --dir apps/app build
pnpm --dir apps/app exec playwright test
```

The measured snapshot on macOS arm64 used Python 3.11.15, Node 22.23.2 and pnpm 12.29.0:

| Check | Result |
|---|---|
| Python tests | 795 passed, including 250 randomized metric-oracle cases and cancellation, deadline, adaptive-throttling, parser-fuzz, snapshot, ledger, HMAC, plugin and workflow regressions |
| Python coverage | 88% combined statement/branch coverage over 11,245 statements; enforced 87.5% floor passed |
| Python lint | Ruff clean |
| UI unit tests | 18 files, 116 tests passed |
| UI typecheck and production build | Passed |
| Browser E2E and axe smoke | 8 tests passed: 4 desktop flows plus 4 responsive tablet/mobile tests. Manual screen-reader audit remains open |
| CLI workflow | Passed on a clean temporary workspace: init, validate, local benchmark, resume refusal, paired compare, four reports and dataset export |
| Desktop scaffold | Offline Rustfmt, clippy with warnings denied, `cargo check`, one Rust loopback URL test, six launcher tests, debug build and release build passed. The release binary is about 3.2 MB |
| Documentation | Project docs and scorecard verification passed |

The CI workflow declares Linux and Windows jobs and was validated statically. No hosted run has been observed, and local evidence here is macOS arm64 only. Treat Windows and Linux runtime support as provisional until CI artifacts exist.

The program registry has 221 items. Its entries document an optional advanced synthetic profile, index-snapshot identity checks, SQLite migrations for reviews and judge overrides, an optional encrypted stopped-workspace backup, provider-plugin subprocess isolation, and a Tauri scaffold whose offline debug and release builds succeed. Tests and caveats for those entries are recorded in [docs/QUALITY_SCORECARD.md](docs/QUALITY_SCORECARD.md) and [GATES.md](GATES.md).

Optional extras: `uv sync --extra embeddings` for Sentence Transformers, `--extra mcp` for Work IQ's transport SDK, and `--extra keyring` for OS credential storage. The Sentence Transformers path has not been exercised with real model weights.

## What is not claimed

- **Broad live Microsoft 365 validation.** In one tenant, delegated PKCE sign-in worked. Graph Search returned hits for four unfiltered queries and accepted one canonical title filter. Work IQ delegated permission and MCP schema reachability were checked, but the tenant lacks a billing policy for retrieval. Copilot Retrieval returned HTTP 403 for missing licence entitlement. No live benchmark, provider ranking or quality result was produced.
- **Windows or Linux test parity.** CI jobs are defined but not observed. All local test evidence here comes from macOS arm64.
- **A calibrated semantic judge.** LLM judge outputs are uncalibrated single-judge estimates. The calibration worksheet and agreement scorer exist but no human labels were collected. There is no validated grounded-answer score or complete semantic completeness metric.
- **Semantic local embeddings by default.** The hashed-vector baseline uses lexical feature hashing. The optional Sentence Transformers backend has only fake-runtime tests and no verified model weights.
- **Signed desktop distribution.** The Tauri scaffold compiles. It does not bundle the Python sidecar, include a signed installer, open a verified native window here, or pass clean-machine verification. The browser app served by the local engine is the tested desktop-class path.
- **Production assurance.** There is no SLA, compliance certification, independent security audit or fresh online dependency advisory run.
- **Ground truth from synthetic data.** Synthetic results exercise the system. They do not show real organization or vendor performance.

Read the rest of [docs/QUALITY_SCORECARD.md](docs/QUALITY_SCORECARD.md) for the measured evidence behind each gap.

## Documentation

- [docs/QUALITY_SCORECARD.md](docs/QUALITY_SCORECARD.md): weighted assessment, counts, phase evidence and gaps
- [EVALUATION_METHODOLOGY.md](EVALUATION_METHODOLOGY.md): metric and statistical definitions
- [API_CAPABILITIES.md](API_CAPABILITIES.md): provider limits, sources and licensing notes
- [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md): modules, boundaries and data flow
- [docs/FEATURES.md](docs/FEATURES.md): feature inventory and status
- [docs/ROADMAP.md](docs/ROADMAP.md): delivered work and next priorities
- [docs/LIVE_VALIDATION.md](docs/LIVE_VALIDATION.md): sanitized tenant smoke record
- [docs/PROVIDER_PLUGINS.md](docs/PROVIDER_PLUGINS.md): plugin contract and isolation boundary
- [docs/REGRESSION_GATING.md](docs/REGRESSION_GATING.md): compare gate semantics
- [EVALUATION_METHODOLOGY.md](EVALUATION_METHODOLOGY.md): human-review and evaluation contracts
- [docs/engineering/SECURITY_REVIEW.md](docs/engineering/SECURITY_REVIEW.md): privacy and security boundaries
- [CONTRIBUTING.md](CONTRIBUTING.md): development workflow and review expectations

## License and status

Original code and documentation are [MIT](LICENSE). Microsoft API names, behavior and documentation remain subject to Microsoft's terms. Third-party dependencies keep their own licenses. This project is not affiliated with or endorsed by Microsoft. Product naming is provisional and should receive trademark review before distribution.

Contributions are welcome under [CONTRIBUTING.md](CONTRIBUTING.md) and the [Code of Conduct](CODE_OF_CONDUCT.md). For known gaps, see [docs/ROADMAP.md](docs/ROADMAP.md) and [docs/QUALITY_SCORECARD.md](docs/QUALITY_SCORECARD.md).
