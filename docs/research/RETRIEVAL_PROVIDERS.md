# Retrieval Providers and Adapter Framework

- **Status:** Phase 0 design — proposed framework, not implemented code
- **Research date:** 2026-12-18 (Europe/Stockholm)
- **Scope:** common retrieval-provider boundary, capability declarations, provider-specific adapter behaviour, local custom-RAG reference design, and plugin boundaries.

**Evidence rule:** Microsoft behaviour is documented-only and **live tenant verified: no** (no credentials in this project). Ranking policies, interface fields, preflight rules and plugin boundaries are **project design decisions**. References to existing data-contract field names describe the checked-in Phase 0 skeleton, not evidence that an adapter implements them. No benchmark, test or build result is claimed.

## Design goals

1. **Comparable, not identical.** Run the same judged query set and evaluation units across providers while preserving each provider's real limits, query semantics and result units. Do not flatten away differences to manufacture a single score.
2. **Declare before you call.** Every adapter publishes a capability declaration. Unsupported or unknown capabilities fail preflight; they are never inferred from a hopeful request.
3. **Evidence travels with results.** Record source document, endpoint version, observed schema, raw ordering, derived ranking policy, native score semantics, verification level, time, usage and errors.
4. **Local first, explicit network.** The Python engine has no implicit cloud backend. Only an adapter performs network I/O, after user-approved configuration and credential resolution.
5. **Fail closed on scope and safety.** Invalid filters, unsupported source combinations, non-allow `contentProtection`, and app-only-only auth paths stop before data is used.

## Provider boundary (project design)

```
Benchmark query + dataset + run config
                │
        Provider adapter
   ┌────────────┼──────────────┐
   │ preflight  │ request map  │ response map
   └────────────┼──────────────┘
                ▼
      RetrievalResponse (normalised)
       + raw response + diagnostics
                ▼
      Evaluation engine (separate)
```

- **Input:** benchmark query text (unchanged for the provider condition), requested evaluation unit, `top_k`, typed filter AST, source-scope settings, access context for local test corpora, and non-secret provider config. Credentials resolve inside the adapter boundary, not in the engine or SQLite.
- **Output:** a `RetrievalResponse` carrying ranked `RetrievedHit`s, `ranking_policy`, `score_semantics`, `source_unit`, latency, observed usage/cost, raw response (when enabled), diagnostics, request ID and retry/throttle counts. A failure produces a typed `ErrorRecord`; it is not disguised as an empty result.
- **Existing skeleton vocabulary to keep stable:** `ProviderCapabilities` has fields including `provider_id`, `family`, `document_retrieval`, `passage_retrieval`, `metadata_filters`, `pagination`, `relevance_scores`, `score_semantics`, `citations`, `permission_trimming`, `cost_metadata`, `freshness_metadata`, `streaming`, `max_top_k`, `result_unit`, `ranking_policy`, `auth_requirements`, `licensing`, `maturity`, `live_verified`; `RetrievalResponse` has `hits`, `ranking_policy`, `score_semantics`, `source_unit`, `latency_ms`, `retrieved_at`, `raw_response`, `usage`, `cost`, `diagnostics`, `request_id`, `retry_count`, `throttled_count`. This document treats these as proposed implementation vocabulary.
- **Gap to resolve before coding:** the current `result_unit` enum is only `document|passage`. Work IQ returns mixed, provider-defined Markdown results (files, email, meetings and more) that do not fit that binary cleanly. The implementation should add an explicit native-unit field or extend the enum rather than silently calling every Work IQ result a "passage." This is a design finding, not an implemented change.

## Capability declarations

### Evidence vocabulary

| Level | Meaning | What it may support |
|---|---|---|
| **Documented** | An official page states the behaviour; URL and last-updated date are recorded. | Research and preflight assumptions, never a live-performance claim. |
| **Fixture-tested** | Adapter passes local contract tests against frozen response shapes derived from docs. | "Handles the documented shape." Not tenant behaviour or quality. |
| **Live smoke** | A real tenant call succeeded with recorded permission context and sanitised evidence. | "Observed once"; not general security or performance validation. |
| **Controlled live validation** | Live tests with controlled principals, datasets, filters and repeated runs. | Stronger operational/security claims within the tested scope. |

At research date, all Microsoft rows are **Documented only**; `live_verified=false`. No fixture-tested claim is made here.

### Initial capability declarations (proposed values)

| Declaration | Copilot Retrieval | Graph Search | Work IQ MCP `retrieve` | Custom local RAG |
|---|---|---|---|---|
| `family` | `microsoft-365` | `microsoft-365` | `microsoft-365` | `custom-rag`/`fixture` as applicable |
| Native result unit | Document hit containing extracts | Entity/search hit (with optional summary) | Provider-defined result carrying Markdown | Adapter-defined document or passage |
| `document_retrieval` / `passage_retrieval` | Yes / yes at extract level, subject to corpus mapping | Yes / no (entity/document scope only) | Yes after mapping / not guaranteed | Configurable per adapter |
| General metadata filtering | Validated KQL allow-list only; not arbitrary | KQL in query terms; no general filter-AST parity | Capability-level scope, not arbitrary metadata predicates | Adapter-declared typed filters |
| `pagination` | No documented cursor; max 25 per call | Yes, `from`/`size`; entity-specific caps | No documented pagination in reviewed pages | Adapter-declared |
| `relevance_scores` | Yes, but may be missing for connectors | No numeric score; ordinal `rank` | Optional; semantics undocumented | Only if retriever supplies a meaningful score |
| `score_semantics` | Normalised cosine similarity 0–1 per extract | `ordinal_rank` plus sort policy | `unspecified` | Adapter string, e.g. BM25 or cosine |
| Source citations/links | `webUrl`, optional page numbers; app builds citations | `summary`/Graph resource; app builds citations | Inline Markdown citations plus structured metadata | Source URI + canonical ID |
| `permission_trimming` | `provider` (documented only) | `provider` (documented only) | `provider` (documented only) | `local` for synthetic ACLs; never called tenant security |
| `cost_metadata` / `freshness_metadata` | Public price exists for paygo; no per-response cost; no numeric freshness SLA | Price/freshness not established | Usage-based credits, rate unknown; no numeric freshness SLA | Measured locally only if instrumented |
| `streaming` | No | No | Streamed events are not the `retrieve` contract described | Adapter-specific |
| `max_top_k` | 25 | `size` max 1,000 per page; message/event 25 per page; total availability not established | Unknown/not documented | Adapter/config limit |
| `maturity` | `preview` (v1.0 route exists; API terms/paygo labelled preview) | `ga` (v1.0 reference reviewed) | `preview` (retrieve tool) | `reference`; local implementation not built |
| `live_verified` | **false** | **false** | **false** | Not applicable; false |

## Adapter behaviour by provider

### Microsoft 365 Copilot Retrieval adapter

**Map the request**

- Require natural-language query text and exactly one `dataSource` (`sharePoint`, `oneDriveBusiness`, `externalItem`). Reject queries over 1,500 characters; reject `top_k > 25`.
- Validate `filterExpression` only from a typed filter AST. Use only documented properties for the selected source; connector properties must be confirmed queryable. A filter that cannot be compiled safely is a preflight error. Never send raw user KQL.
- Fill `maximumNumberOfResults` with the effective K; keep `resourceMetadata` requests within retrievable fields; `includeThumbnails` optional and recorded because it changes payload/page-number availability.
- For connectors, record the `connectionId` selection; do not mix connection scopes silently.

**Map the response**

- Parse `retrievalHits`; flatten/retain `extracts` with their text, native extract order, optional `relevanceScore`, optional page numbers, and any returned metadata/label.
- Preserve `webUrl` → canonical source mapping. Never infer document identity from title only. Record `resourceType` and `resourceMetadata` separately from canonical dataset fields.
- Because results/extracts are unordered, apply the declared derived policy: sort extracts by numeric score descending where available; aggregate document score by a declared rule (proposed: maximum scored extract); tie-break deterministically by canonical source + extract digest; unscored hits follow and are flagged. Retain raw order for audit.
- Treat `retrievalHits: []` as valid empty. Treat HTTP errors, invalid payloads, unusable hit shapes and filter-protocol violations as typed failures.
- Preserve `sensitivityLabel`; do not convert it into an access decision.

**Batch and throttle**

- A batch may contain at most 20 requests; parse each subresponse separately. For benchmark accounting, do not assume how many batch items count toward 200 requests/user/hour.
- Honour `Retry-After`; bounded jittered backoff when absent. Record retry and throttle counts. Only retry transient/throttled failures.

**Do not promise**

- Multi-source interleaving in one call; total result counts; stable rank; presence of `relevanceScore` for connector extracts; token-level completeness; image/chart retrieval.

### Microsoft Graph Search adapter

**Map the request**

- Build one `searchRequest`. `entityTypes` are explicit per run or per provider variant; verify the combination against the compatibility matrix.
- Decide and record the query mode: plain KQL `queryString`, `queryTemplate`, or both. Do not generate provider-specific query rewrites silently; if a rewrite is an experimental condition, it must be the same declared transformation across compared systems or a separately labelled variant.
- Choose `from`/`size` within documented caps. For `message`/`event`, use 25 or less per page and start at `from=0`. Paging is explicit; do not set `size=100` for those types.
- Select and record sort policy. Preserve default entity-dependent sort unless an intentional experiment changes it. For `message`, `enableTopResults` must be a declared condition, not a hidden tweak.
- Request only fields needed; invalid or non-retrievable fields can be silently ignored. Treat missing requested fields as "not returned", not failure unless the metric requires them.

**Map the response**

- Keep every hit's native `rank`, `hitId`, `summary`, `resource`, `contentSource`/`resultTemplateId` when present. Do not treat `rank` like a calibrated score.
- The evaluation unit is the entity/document hit. `summary` is not guaranteed; full text enrichment through another Graph read is a separate operation with its own permissions and call accounting, and is not part of this Phase 0 adapter.
- Preserve provider order and sort policy. Do not compare `rank` with other providers' numeric scores.
- Respect entity-specific fields and IDs; `hitId` format varies. Use Graph resource IDs and content source to build a canonical source crosswalk where possible.

**Do not promise**

- Search-all-entities in one request; one universal sort; relevance sorting for connectors; a numeric relevance score; Search being a chunk-extraction endpoint; free usage.

### Work IQ MCP `retrieve` adapter

**Connect and preflight**

- Connect to `https://workiq.svc.cloud.microsoft/mcp` using the MCP client with OAuth protected-resource discovery and delegated user auth. No app-only/service-token mode [W2][W1].
- Confirm the tenant prerequisites and documented delegated scope: `WorkIQAgent.Ask` is stated for `retrieve`; admin consent is required. Do not substitute `WorkIQ.Read` without current official tool-scope documentation [W4][W3].
- Call `tools/list`, confirm `retrieve` exists, archive the relevant schema and a digest for the run. Validate the local request builder against that live schema; don't hard-code a stale schema [W4].
- Set `strategy` explicitly. Use `grounding` for Microsoft 365 indexed content, `copilot` when connected sources are needed. `GraphConnectors` requires `copilot`. Do not combine a nondefault `agentId` with nonempty `capabilities`.
- Translate the benchmark source scope to `capabilities` and their documented scope fields (`items_by_url`, SharePoint IDs, shared mailbox, connections, etc.). Do not invent filter capabilities absent from the schema.

**Call and parse**

- Call `retrieve` with `query` plus validated arguments. Treat HTTP transport, MCP `isError`, and the structured `stoppedReason` separately; any `isError: true` or `stoppedReason: "error"` is failed retrieval. `cancelled` is cancelled, not empty [W4][W5].
- Read the payload only from `structuredContent["application/vnd.ms-workiq.retrieval"]`. Do not fall back to `content` when `content` is empty; that is documented as possible while results exist [W4].
- For each `results[]` entry, retain `id`, `markdown`, optional source metadata and `relevanceScore`, native order, and `resourceMetadata`. Keep citations within the Markdown separate from metadata. Never regex-parse Markdown for stable IDs.
- `contentProtection`: only a recognized explicit allow outcome may pass to an answer context. Missing/failed/blocked/unrecognized is withheld and recorded. Do not auto-retry policy denials [W4].
- Because no ordering semantics are documented for the results array, a default benchmark view should sort by numeric score if supplied (with declared tie-break), otherwise label the list `unranked` and use deterministic display order. Record both provider order and derived order.

**Limits, usage, failure**

- Do not hard-code an undocumented result cap or pagination; record actual `resultCount` and any truncation metadata if a later schema exposes it.
- Do not estimate Copilot Credits per call. Record what is observed; label cost unknown until a published rate or tenant usage evidence is available.
- For transient failures, use `retryAfterSeconds` when supplied; otherwise bounded backoff. Preserve `conversationId` when present for correlation, but do not imply state is a benchmark requirement.

**Do not promise**

- That every Work IQ data type (e.g., Planner) is reachable through `retrieve`; that Dataverse/Power BI work; that result Markdown is stable; that every result is a file/document; that score equals cosine similarity.

### Local custom-RAG adapter (reference design)

- Accept a pre-built local retriever behind the same provider interface. Do not embed a vector database decision in the interface: lexical, dense or hybrid retrieval are different adapter implementations with their own declared parameters.
- Record corpus hash, index version, tokenizer/model revision, chunking boundaries, embedding model and distance/similarity, filter handling, and build timestamp. If any is missing, mark that part of the run's comparability as unverified.
- A deterministic lexical baseline is sensible first: BEIR's authors report BM25 as a robust baseline across heterogeneous zero-shot retrieval [B1]. This is motivation for a baseline, not a claim about this project's measured results.
- Return only canonical dataset IDs that the adapter can substantiate; keep native IDs separately. Missing source mapping is reported, not guessed.
- Compute local ACL filtering only over synthetic benchmark data and label it `permission_trimming=local`. Never display it as Microsoft 365 security.

## Source mapping and evaluation-unit policy

| Step | Rule |
|---|---|
| Canonicalise returned source | Use stable native IDs and URLs with recorded evidence (e.g., URL normalisation plus provider ID). Do not match by title alone. |
| Ambiguous match | Leave unmapped and count a missing-source candidate; show both candidates to the reviewer rather than auto-selecting. |
| Duplicate detection | Deduplicate only at the declared evaluation unit using exact canonical ID mapping. Similar text is not proof of same source. |
| Cross-provider equivalence | Treat same file across providers as one dataset document only with a documented crosswalk; keep provider-specific native IDs on the hit. |
| Unit mismatch | If a provider returns a passage and the dataset is document-judged, evaluate at document level only when mapping is justified. Otherwise mark the run out-of-scope for that headline metric. |
| Metrics | Compute per query on the mapped unit, then macro average; record mapping counts and missing-source rate. See [EVALUATION_METHODOLOGY.md](EVALUATION_METHODOLOGY.md). |

## Plugin and trust boundaries

1. **Phase 1 built-ins only.** Provider adapters ship in the project tree; no arbitrary third-party adapter code is loaded from a workspace, dataset or remote URL. A "plugin" is an internal interface plus a declarative provider manifest, not an execution sandbox.
2. **Manifest fields (future external adapters, if any):** provider ID, family, entry point, protocol/version, declared capabilities, config schema, auth requirements, licence and required permissions. Manifest claims are untrusted until validated against the implementation and test evidence.
3. **No engine-side extension tricks.** Datasets and fixtures are data; they cannot define executable retrieval expressions, shell commands, or KQL that bypasses the filter compiler.
4. **Secret boundary.** Adapter obtains credentials from the operating-system secret store or a user-provided session; nothing secret is written to config files, fixtures, SQLite, diagnostics or report artefacts. Logs include request IDs, not tokens.
5. **Network boundary.** Only adapters make outbound calls. Local mode makes none. The local loopback boundary requires an explicit per-launch auth token, loopback binding and origin checks; this is a security design requirement, not a claim about a built server.
6. **Evaluation separation.** Adapters cannot write qrels/relevance judgments or mutate the benchmark truth set. Evaluation consumes adapter output and dataset; it is not a provider callback.
7. **Version gate.** Add a provider protocol version; unknown capability or manifest versions fail closed. Breaking adapter changes require a schema/protocol version bump and a migration note.

## Preflight checklist

- [ ] Dataset ID, version, corpus hash and judgment coverage are present.
- [ ] Provider is enabled in the run; `execution_mode` is `local`, `fixture`, or `live` and visible in UI/report.
- [ ] Requested unit and top-K are supported by the capability declaration; provider limits are not exceeded silently.
- [ ] Filter AST compiles for the selected provider/source; unsupported filters fail rather than being dropped.
- [ ] Source scope is valid (Copilot Retrieval one source; Graph Search entity combination; Work IQ strategy/capability/agent rules).
- [ ] Credentials are available for live mode, but absent from config, fixtures and reports.
- [ ] Auth mode is delegated; no unsupported app-only or unconsented scope is attempted.
- [ ] Cost basis is shown: published per-call price only where documented; otherwise "unknown". No estimated Work IQ credit cost is fabricated.
- [ ] Preview/beta status, source doc date and schema snapshot are recorded.
- [ ] The run has a deterministic seed, query list, retry budget and an explicit error policy.

## Sources

All URLs accessed **2026-12-18 (Europe/Stockholm)** via `web_fetch`; fetched means HTTP 200. Last-updated dates are from the pages.

| Tag | Title | URL | Last updated | Verification status |
|---|---|---|---|---|
| R1 | Overview of the Microsoft 365 Copilot Retrieval API | <https://learn.microsoft.com/en-us/microsoft-365/copilot/extensibility/api/ai-services/retrieval/overview> | 2026-08-20 | Fetched; one-source, unordered, score, limits and licensing reviewed. |
| R2 | Retrieve grounding data | <https://learn.microsoft.com/en-us/microsoft-365/copilot/extensibility/api/ai-services/retrieval/copilotroot-retrieval> | 2026-08-20 | Fetched; request/response contract, KQL properties and batch max reviewed. |
| R3 | Microsoft 365 Copilot Retrieval API pay-as-you-go consumption (preview) | <https://learn.microsoft.com/en-us/microsoft-365/copilot/extensibility/api/ai-services/retrieval/paygo-retrieval> | 2026-06-18 | Fetched; price and prerequisites reviewed. |
| G1 | searchEntity: query — Microsoft Graph v1.0 | <https://learn.microsoft.com/en-us/graph/api/search-query?view=graph-rest-1.0> | 2025-07-23 | Fetched. |
| G2 | Use the Microsoft Search API to query data | <https://learn.microsoft.com/en-us/graph/api/resources/search-api-overview?view=graph-rest-1.0> | 2024-05-13 | Fetched; entity combos, paging, sorting and limits reviewed. |
| G3 | Microsoft Graph throttling guidance | <https://learn.microsoft.com/en-us/graph/throttling> | 2025-01-15 | Fetched. |
| G4 | searchHit resource type | <https://learn.microsoft.com/en-us/graph/api/resources/searchhit?view=graph-rest-1.0> | 2024-08-09 | Fetched. |
| W1 | Work IQ API overview | <https://learn.microsoft.com/en-us/microsoft-365/copilot/extensibility/work-iq/api-overview> | 2026-11-03 | Fetched; protocols, auth and licensing reviewed. |
| W2 | Work IQ MCP overview | <https://learn.microsoft.com/en-us/microsoft-365/copilot/extensibility/work-iq/mcp/overview> | 2026-11-18 | Fetched; authentication discovery and preview note reviewed. |
| W3 | Work IQ API permissions reference | <https://learn.microsoft.com/en-us/microsoft-365/copilot/extensibility/work-iq/permissions> | 2026-10-30 | Fetched. |
| W4 | Use the `retrieve` tool in Work IQ MCP | <https://learn.microsoft.com/en-us/microsoft-365/copilot/extensibility/work-iq/mcp/retrieve> | 2026-11-13 | Fetched; schema/strategy/result/error contract reviewed. |
| W5 | Work IQ MCP tool reference | <https://learn.microsoft.com/en-us/microsoft-365/copilot/extensibility/work-iq/mcp/tool-reference> | 2026-11-20 | Fetched; retrieve summary and error handling reviewed. |
| B1 | BEIR: A Heterogenous Benchmark for Zero-shot Evaluation of Information Retrieval Models | <https://arxiv.org/abs/2104.08663> | v4 2021-10-21 | Fetched; abstract and benchmark framing reviewed. |

Internal references: [API_CAPABILITIES.md](API_CAPABILITIES.md), [API_LIMITATIONS.md](API_LIMITATIONS.md), [EVALUATION_METHODOLOGY.md](EVALUATION_METHODOLOGY.md), [FEASIBILITY_REPORT.md](FEASIBILITY_REPORT.md).
