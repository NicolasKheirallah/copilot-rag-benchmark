# Feasibility Report

- **Status:** Phase 0 research conclusion — **conditional go** to a Phase 1 walking-skeleton implementation
- **Research date:** 2026-12-18 (Europe/Stockholm)
- **Scope:** stack and architecture feasibility for a local-first Copilot RAG benchmark desktop + CLI; evidence boundary; risks; exit criteria.

**Evidence rule:** This is a research-phase report. No application, build, test, benchmark or live-tenant result is claimed here. "Documented" refers to official docs; "live tenant verified: no" applies to all Microsoft API statements (no credentials in this project). Stack and exit criteria are **project decisions**.

## Decision

**Proceed to a narrow Phase 1 walking skeleton**, with a first gate on the Python sidecar packaging risk, **provided** the product is framed as a local-first, evidence-labelled retrieval benchmark rather than a general LLM-evaluation platform.

| Decision | Choice | Basis / constraint |
|---|---|---|
| Primary product form | Local desktop app + CLI over one Python engine | Matches local-first scope; CLI supports automation and reproducible runs. |
| Desktop shell | **Tauri 2** | Tauri documents a Rust-based app framework using the OS webview and supporting any frontend compiling to HTML/JS/CSS [T1]. Smaller system-webview packaging is its stated design. |
| UI | **React + TypeScript + Fluent UI React v9** | React is compatible with Tauri's frontend model [T1]; Fluent v9 provides `FluentProvider`, theme tokens and accessible component defaults. Use semantic HTML tables for the main data surface. |
| Engine | **Python ≥3.11** package + CLI, shared by desktop and CLI | Existing package metadata targets ≥3.11. Python suits deterministic metrics, data validation, CLI and optional embeddings. Single implementation avoids metric drift. |
| Storage | **SQLite** local database plus filesystem artifacts for datasets, judgments, captures and reports | Python's `sqlite3` documents a lightweight disk-based database that does not require a separate server process [S1]. Local-first; no database service. |
| UI ↔ engine transport | **Owned, on-demand local Python sidecar** with an authenticated **127.0.0.1 loopback bridge** for UI sessions; CLI can call the same engine directly | Avoids an always-on service and cloud backend. Rejects binding beyond loopback or exposing the bridge to the network. This is a design requirement, not an implemented server. |
| Cloud backend | **None** | Datasets, qrels, runs, reports and raw responses are local by default. Outbound network exists only in explicit live/fixture adapters; live calls require user action. |
| Microsoft access | Copilot Retrieval, Graph Search, Work IQ MCP `retrieve` adapters. Fixture-first; live is opt-in and never assumed by the product | Delegated auth; tenant/admin prerequisites; preview status; no app-only Work IQ. See [API_CAPABILITIES.md](API_CAPABILITIES.md). |
| Evaluation | Deterministic retrieval metrics (P@K, R@K, HR@K, MRR, MAP, nDCG, coverage, duplicate/missing-source rates) with query-level macro and bootstrap CIs | Defined in [EVALUATION_METHODOLOGY.md](EVALUATION_METHODOLOGY.md). Answer-level judge metrics are separate and deferred. |
| Licence | Project code: **MIT intent**; trademark and dependency review before release | The package metadata declares MIT; final licence, notices and name clearance are not completed. Not legal advice. |
| Research conclusion | **Conditional go**; unresolved API pricing/authorization/schema and sidecar details stay explicit | No claim that the product already works or has passed tests. |

## Proposed architecture

```
┌─────────────────────────────┐
│ Tauri 2 desktop shell       │
│ React + TypeScript          │
│ Fluent UI React v9          │
└──────────────┬──────────────┘
               │ authenticated loopback HTTP to owned sidecar
┌──────────────▼──────────────┐
│ Python engine (sidecar)     │
│  run orchestration / metrics│
│  dataset validation / store │
│  provider adapters          │
└──────┬───────────────┬──────┘
       │               │
  SQLite + local    outbound only when user
  files/artifacts   configures a live provider
       │               │
       │         Copilot Retrieval / Graph Search /
       │         Work IQ MCP (delegated, previews)
       └─ optional local custom-RAG adapter
```

- **Single engine, two entry points.** CLI and desktop call the same run/evaluation code paths. No second metric implementation in TypeScript.
- **No always-on daemon.** The desktop owns the lifetime of any Python sidecar it starts; the process ends with the app/run as designed. CLI local runs need not start a server. The loopback bridge exists only while a UI session needs it.
- **Network boundary is explicit.** Engine-side data logic has no implicit cloud dependency. Live adapters use per-user delegated credentials and explicit provider configuration; local/fixture runs make no Microsoft calls.
- **Local store.** SQLite holds relational state (datasets, runs, queries, results, evidence metadata, schema version); raw captures are separate files only when enabled. Do not store tokens in either. Do not commit real tenant content as fixtures.
- **Security posture (requirements).** Bind loopback only, ephemeral port, per-launch random token checked on every request, reject cross-origin browser requests, no wildcard CORS, no remote control, CSP constraints in the webview, sanitize log output, user-controlled raw-capture toggle. These are design requirements; no implementation test is claimed.

## Why this stack

| Choice | Positive evidence / fit | Costs and limits |
|---|---|---|
| Tauri 2 | Tauri docs describe a framework for small fast desktop/mobile binaries, any HTML/JS/CSS frontend, Rust backend, and using the system webview [T1]. It supports external binaries ("sidecars") with `externalBin` config and target-triple-suffixed files [T2]. | System-webview differences across OS versions; Rust toolchain/tooling; sidecar packaging is our risk; Fluent UI browser webview compatibility must be tested. |
| React/TS + Fluent v9 | Fluent package guidance shows `FluentProvider` at the root and theme tokens; accessible components are a reasonable base. React is common and supported by Tauri's generic frontend model [T1][F1]. | Fluent is not an accessibility guarantee; custom charts/tables need review. Large component bundle, version pinning and theme testing required. |
| Python engine + CLI | One deterministic implementation for UI, CLI and tests; Python has mature numerical/data libraries and optional embedding support; existing package skeleton uses Python ≥3.11. | Packaging into a sidecar is the hard part; GIL/performance less relevant than distribution risk at benchmark scale. Do not make heavyweight embedding dependencies mandatory for a fixture/local-token baseline. |
| SQLite | In-process, no separate server (Python docs) [S1]; easy schema/version management and single-file backup; good for local desktop scale. | Concurrent writers need a clear single-writer policy; schema migrations must be versioned; do not put secrets or huge raw blobs in SQLite by default. |
| Loopback bridge | Standard local IPC; supports a browser/webview UI and streaming/polling; decouples UI from engine process. | Must be locked down against local web and other-process access; port lifecycle and crash recovery need tests. A stdio/JSON-RPC alternative was considered; loopback is the initial proposal, to be validated by a spike. |

## Options rejected or deferred

| Option | Decision | Reason |
|---|---|---|
| **Always-embedded local server** (long-lived HTTP server started unconditionally by the app, local-daemon model, or cloud-hosted API) | **Rejected as the default architecture** | An always-on local listener increases attack surface and lifecycle failure modes (port conflicts, orphan/stale process, firewall prompts, stale code/version drift). A hosted backend conflicts with local-first/privacy and raises cost/identity scope. Use an on-demand, owned sidecar with authenticated loopback while the UI needs it, and no cloud backend. |
| Electron with bundled Chromium | Not selected for this phase | Tauri's system-webview model fits the small local-client goal without an additional browser runtime [T1]. Electron was not evaluated in depth here; revisit only if webview compatibility or sidecar ecosystem becomes a blocker. |
| Pure Rust engine with no Python | Deferred | Would duplicate CLI/evaluation logic and lose Python data/embedding ecosystem; Rust remains for Tauri shell and OS integration. |
| External database/server (Postgres etc.) | Rejected for local-first core | Unneeded server process and operational burden; SQLite suffices for a local single-user benchmark. |
| Live tenant access required for first usable release | Rejected | Tenant/admin consent, credentials, preview terms and billing prerequisites are not guaranteed. Fixture and local custom-RAG modes should make the product usable first. |
| Arbitrary downloaded provider plugins | Deferred/rejected for Phase 1 | Untrusted code execution in a local benchmark with secrets; built-in adapters only. See [RETRIEVAL_PROVIDERS.md](RETRIEVAL_PROVIDERS.md). |
| Full observability/evaluation platform | Out of scope | Keep tracing/manifest minimal; do not rebuild OpenTelemetry/OpenInference or broad LLM-judge suites. |

## What is fixture-only or unverified at research date

- **Microsoft APIs:** all three surfaces are documented-only. No tenant calls, no OAuth consent, no admin enablement, no live result counts, no live 429s, no live ACL/security-trimming checks. `live_verified=false` for all.
- **Fixtures:** the research defines fixture-based tests but does not claim the repository's fixture directory is populated or validated. Any future fixture is a documented-shape test, not tenant evidence.
- **Work IQ `retrieve`:** public-preview tool; exact live schema, effective caps, latency, relevance score semantics and Copilot Credit rate are unknown.
- **Copilot Retrieval pricing:** $0.10/API-call preview price is documented, but actual metering/batch accounting and preview continuity are not verified.
- **Graph Search licensing:** no per-call price found; unknown, not free.
- **Custom local RAG:** reference adapter design only; no baseline, index, embedding model or benchmark has been built.
- **Metrics:** formulas are project definitions and have not been run; planned tests are not test results.
- **UI:** design plan only; no FluentProvider implementation, no keyboard/screen-reader/contrast/reduced-motion tests, no WCAG conformance claim.
- **Build/test status:** no app build, automated test, packaging check or benchmark run is claimed by this report. `GATES.md` and other implementation evidence must be evaluated separately.

## Risks and mitigations

Likelihood/impact are qualitative Phase 0 judgments, not measured probabilities.

| ID | Risk | L / I | Why it matters | Mitigation / gate |
|---|---|---|---|---|
| R1 | **Python sidecar packaging** is unreliable or too large across OS/CPU targets | High / High | Tauri supports `externalBin`, but requires correctly named target-triple binaries; PyInstaller-style Python bundles add dynamic libraries, optional ML dependencies, code-signing/notarisation and startup-size issues [T2]. | Make a packaging spike the first Phase 1 gate. Build on primary dev OS; package a minimal Python engine; launch it from a packaged app without system Python; measure size/startup; test one second OS. Keep heavy embedding extras optional/lazy. If gate fails, explicitly reconsider stack; do not hide system-Python dependence. |
| R2 | Preview/schema drift breaks adapters | High / Medium | Work IQ `retrieve` is preview and `tools/list` is authoritative; Microsoft endpoints may change; beta routes can change. | Contract tests from documented shapes; validate at runtime; archive schema digest; typed `protocol_error`; prefer v1.0; surface preview badges; re-fetch sources before releases. |
| R3 | Invalid KQL runs unfiltered and silently changes scope | High / High | Could compare scoped results that are actually unfiltered, invalidating conclusions and access expectations. | Typed filter AST; allow-list only; fail-closed preflight; never send raw KQL; explicit `filter_state`; dedicated negative tests. See [API_LIMITATIONS.md](API_LIMITATIONS.md). |
| R4 | Tenant/admin prerequisites block live use | High / Medium | Work IQ needs tenant enablement, Copilot Studio billing plan, admin consent, delegated scope; Copilot Retrieval paygo also needs Azure resource and tenant Copilot licence. | Fixture/local modes must stand alone. Preflight wizard explains required roles and cannot bypass them. Treat live mode as optional; never store admin secrets. |
| R5 | Cost uncertainty and accidental spend | Medium / High | Preview pricing; unknown Work IQ credit rate; Graph Search unknown; batch metering unclear. | Show documented price or "unknown"; preflight confirmation; per-run call caps; no fake estimates; record usage. No spend happens in local/fixture mode. |
| R6 | Invalid cross-provider comparison | High / High | Different units, unordered envelopes, ordinal ranks, missing scores, unjudged hits, missing source mappings and different query semantics can create false conclusions. | Common judged dataset, K and unit; declared ranking policies; score-kind separation; missing/unjudged policies; CIs and coverage; exclude structurally ineligible providers from a K comparison. |
| R7 | Local bridge vulnerable to cross-origin/local attacks | Medium / High | A loopback HTTP server is reachable by other local processes/web pages if poorly configured. | Bind 127.0.0.1; ephemeral port; high-entropy per-launch bearer token; strict origin/host checks; no wildcard CORS; CSP; no long-lived daemon; adversarial tests in Phase 1. Consider stdio bridge if tests show weakness. |
| R8 | Tenant data exposure via raw captures/logs | Medium / High | Raw provider responses can contain sensitive content, IDs and metadata; local storage is not automatically safe. | Opt-in raw capture; warn in UI; exclude tokens; redact logs; local encryption/OS file permissions considered; never commit captures or use real tenant content as public fixtures. |
| R9 | Optional dependencies explode bundle size/complexity | Medium / Medium | `sentence-transformers`/PyTorch can make sidecar huge; pyarrow adds weight. | Core fixture/metadata mode must not require ML extras. Lazy-install optional embedding extras only when a custom-RAG adapter needs them; document the footprint. |
| R10 | Trademark/name or licence review delays release | Medium / Medium | "Copilot" name could imply affiliation; third-party licences/notices require completeness. | Early counsel/trademark review; SBOM/licence inventory; no Microsoft logos; MIT intent and notices before public release. |
| R11 | Scope creep into a general eval platform | High / Medium | Competing with mature evaluation/observability suites would dilute focus and delay proof. | MVP acceptance is judged retrieval comparability across designated providers + local custom RAG; answer-level judges, telemetry platform and many integrations are later. |
| R12 | Webview/OS differences break Fluent UI or file dialogs | Medium / Medium | Tauri uses the system webview; browser-engine behaviour can vary by platform. | Pin supported Tauri/webview versions; CI/smoke matrix on target OSes; test theme, keyboard and focus; keep semantic HTML fallbacks. |

## Phase 0 exit and Phase 1 gates

### Phase 0 — research (this package)

- [x] Eight research documents written with status, research date, scope, official source URLs, access date, last-updated date where shown, and verification status.
- [x] Capability and limitation matrices distinguish documented facts, unknown/not documented, and live-unverified status.
- [x] Clear project decisions on provider boundary, fail-closed filters, ranking policies, metric definitions, licensing treatment, local architecture, and design/accessibility direction.
- [x] Open questions and unknown prices/limits are recorded rather than invented.

**Evidence boundary:** these ticks mean the research package was written and source-checked; they do not mean the application or APIs have been tested. Final link and unresolved-marker verification must be run independently.

### Phase 1 — walking skeleton (planned; not yet met)

1. **Sidecar spike passes:** a packaged Tauri 2 app on the primary development platform starts a bundled Python engine sidecar without a system-Python requirement, passes a health check, reports its version, and cleanly stops. Record bundle size/startup time; repeat for at least one additional supported OS. If this fails, report it as a gate failure and revisit architecture before feature work.
2. **One engine, two clients:** a fixture dataset can be initialized, validated and run via CLI and desktop; both produce identical saved results for the same seed/config. CLI supports init/validate/run/resume/compare/export as planned in repository gates.
3. **Metric correctness:** unit tests verify every formula against hand computations, including duplicates, missing source, unjudged, failed queries, zero-relevant and bootstrap paired resampling.
4. **Provider contracts in fixture mode:** adapters for Copilot Retrieval, Graph Search and Work IQ `retrieve` parse documented response shapes and reject malformed/unordered/filter/unknown cases. Tests prove invalid filters stop before a call. No live-verification claim.
5. **Local-first security:** no tokens in SQLite/logs/reports; loopback auth/origin checks; opt-in raw capture; report includes provenance and evidence badges.
6. **UI accessibility smoke test:** keyboard-only run setup and results inspection, visible focus, screen-reader smoke check, chart table alternative, reduced-motion behaviour, 200% text/resize and narrow-width reflow. Fix blocking issues before claiming an accessible MVP.
7. **Review/licence:** package licence, third-party notices, name/trademark review and README scope/limitations reviewed.

### Phase 2 — opt-in live-tenant validation (separate gate)

Requires explicit user/organisation approval, credentials and budget. Exit evidence should include documented scope/consent, request IDs, test dates, observed limits/latency, live ACL tests with controlled principals, cost/usage observations, and any deviations from documentation. A live smoke is not a security certification or a performance benchmark.

## Unresolved items to track

| Item | Impact | Resolution path |
|---|---|---|
| Exact PyInstaller-style packaging approach and supported OS/architectures | Go/no-go for desktop distribution | Phase 1 sidecar spike; record artifacts and hashes; no silent system-Python fallback. |
| Whether to use loopback HTTP or stdio JSON-RPC for engine IPC | Security, streaming, lifecycle | Threat-model both; choose after spike; loopback is current design assumption. |
| Work IQ per-call Copilot Credit rate and actual usage | Cost claims/budgets | Current Copilot Credits Licensing Guide, tenant admin/invoice review. |
| Graph Search licensing/per-call cost | Cost claims | Tenant/Microsoft licensing confirmation. |
| Copilot Retrieval batch metering and current preview terms | Cost/precision | Official terms and tenant usage observation. |
| Work IQ `retrieve` effective limits, latency, score semantics and schema changes | Adapter limits/comparability | Live observations; schema digest; update docs. |
| Live tenant permissions/consent, ACL behaviour and freshness | Security/validity | Controlled tenant validation in Phase 2. |
| Canonical source crosswalk across providers | Evaluation validity | Dataset schema + adjudicated mapping; tests with ambiguous names. |
| Exact supported OS/webview matrix | QA and packaging | Define after sidecar spike; test targets in CI. |
| Final decision on optional local embedding backend/vector index | Scope/size | Keep out of Phase 1 critical path; evaluate measured need. |
| Trademark/name and third-party licence review | Public release | Legal/licensing review; notices/SBOM. |

## Recommendation

**Conditional go.** The local-first evaluation problem is feasible with the proposed stack, and the research identifies concrete differentiation and measurable gates. The largest technical uncertainty is not the metric logic; it is packaging and operating the Python sidecar safely across desktop targets, followed by unverified live Microsoft preview/authorization/cost behaviour. Start Phase 1 with the sidecar spike and fixture-first contract tests; do not claim live-tenant verification, tenant security, or benchmark results until evidence exists.

## Sources

All URLs accessed **2026-12-18 (Europe/Stockholm)** via `web_fetch`; fetched means HTTP 200. Last-updated dates shown where the page displays one.

| Tag | Title | URL | Last updated | Verification status |
|---|---|---|---|---|
| T1 | What is Tauri? | <https://v2.tauri.app/start/> | 2026-11-05 | Fetched; system webview, frontend flexibility, Rust backend, platform and security overview reviewed. |
| T2 | Embedding External Binaries — Tauri | <https://v2.tauri.app/develop/sidecar/> | Not shown on fetched page | Fetched; `externalBin`, sidecar purpose, target-triple naming, Python CLI/API server/PyInstaller examples reviewed. |
| T3 | Tauri Architecture | <https://v2.tauri.app/concept/architecture/> | Not shown on fetched page | Fetched; webview/Rust message-passing architecture reviewed. |
| T4 | Tauri — repository README | <https://github.com/tauri-apps/tauri> | Not shown; accessed 2026-12-18 | Fetched via raw README; code licence MIT/MIT-Apache-2.0 and logo licence reviewed. |
| F1 | `@fluentui/react-components` — npm README | <https://www.npmjs.com/package/@fluentui/react-components> | Not shown; version 9.75.3 on access | Fetched; FluentProvider root/theme example reviewed. |
| F2 | Fluent UI React — Theming (source doc) | <https://raw.githubusercontent.com/microsoft/fluentui/master/apps/public-docsite-v9/src/Concepts/Theming.mdx> | Not shown; accessed 2026-12-18 | Fetched; tokens, FluentProvider, themes and focus guidance reviewed. |
| S1 | Python `sqlite3` — DB-API 2.0 interface | <https://docs.python.org/3/library/sqlite3.html> | Current 3.15.3 docs; no page date shown | Fetched; lightweight disk-based/no separate server and sqlite3 API reviewed. |
| S2 | SQLite Copyright | <https://www.sqlite.org/copyright.html> | 2026-01-12 | Fetched; public-domain statement reviewed. |
| R1 | Overview of the Microsoft 365 Copilot Retrieval API | <https://learn.microsoft.com/en-us/microsoft-365/copilot/extensibility/api/ai-services/retrieval/overview> | 2026-08-20 | Fetched; permissions, licensing, semantic-index limits reviewed. |
| R3 | Microsoft 365 Copilot Retrieval API pay-as-you-go consumption (preview) | <https://learn.microsoft.com/en-us/microsoft-365/copilot/extensibility/api/ai-services/retrieval/paygo-retrieval> | 2026-06-18 | Fetched; prerequisites, price, propagation, no-SLA statement reviewed. |
| G2 | Use the Microsoft Search API to query data | <https://learn.microsoft.com/en-us/graph/api/resources/search-api-overview?view=graph-rest-1.0> | 2024-05-13 | Fetched; capabilities/limits reviewed for feasibility. |
| W1 | Work IQ API overview | <https://learn.microsoft.com/en-us/microsoft-365/copilot/extensibility/work-iq/api-overview> | 2026-11-03 | Fetched; delegated auth/OBO, app-only unsupported, Copilot Credits reviewed. |
| W2 | Work IQ MCP overview | <https://learn.microsoft.com/en-us/microsoft-365/copilot/extensibility/work-iq/mcp/overview> | 2026-11-18 | Fetched; preview and OAuth discovery reviewed. |
| W3 | Work IQ API permissions reference | <https://learn.microsoft.com/en-us/microsoft-365/copilot/extensibility/work-iq/permissions> | 2026-10-30 | Fetched; delegated scopes/admin consent reviewed. |
| W4 | Use the `retrieve` tool in Work IQ MCP | <https://learn.microsoft.com/en-us/microsoft-365/copilot/extensibility/work-iq/mcp/retrieve> | 2026-11-13 | Fetched; preview, permissions, billing prerequisites, schema authority reviewed. |
| A1 | Web Content Accessibility Guidelines (WCAG) 2.2 | <https://www.w3.org/TR/WCAG22/> | 2024-12-12 | Fetched; W3C Recommendation and success-criteria framework reviewed. |

Internal references: [API_CAPABILITIES.md](API_CAPABILITIES.md), [API_LIMITATIONS.md](API_LIMITATIONS.md), [RETRIEVAL_PROVIDERS.md](RETRIEVAL_PROVIDERS.md), [EVALUATION_METHODOLOGY.md](EVALUATION_METHODOLOGY.md), [COMPETITIVE_ANALYSIS.md](COMPETITIVE_ANALYSIS.md), [LICENSING_AND_COST.md](LICENSING_AND_COST.md), [FLUENT_DESIGN.md](FLUENT_DESIGN.md).
