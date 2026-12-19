# Microsoft Retrieval API Capabilities and Adapter Status

This is the implementation-facing capability summary for v0.1.0 (2026-12-18). The sourced, detailed review is [docs/research/API_CAPABILITIES.md](docs/research/API_CAPABILITIES.md), with limitations in [docs/research/API_LIMITATIONS.md](docs/research/API_LIMITATIONS.md) and licensing/cost in [docs/research/LICENSING_AND_COST.md](docs/research/LICENSING_AND_COST.md). Where this summary and the point-in-time research differ, follow current Microsoft documentation and record a dated update.

> **Documentary review + offline adapter tests, not live tenant validation.** No Microsoft tenant credentials were available for this build. No table below is a live-verified performance, permission, rate-limit, or billing claim. “Fixture-tested” means raw-shaped local payloads exercise normalization/error contracts; it says nothing about vendor retrieval quality.

## Provider matrix

| | Copilot Retrieval (`copilot-retrieval`) | Microsoft Graph Search (`graph-search`) | Work IQ retrieve (`workiq-retrieval`) |
|---|---|---|---|
| Surface | `POST https://graph.microsoft.com/v1.0/copilot/retrieval` | `POST https://graph.microsoft.com/v1.0/search/query` | Microsoft Work IQ MCP server `retrieve` tool |
| Lifecycle at research date | Public preview API | v1.0 Search API GA; adapter unverified | Public preview tool; schema may change |
| Adapter state | Implemented + fixture-tested; live transport unverified | Implemented + fixture-tested; live transport unverified | Implemented + fixture-tested; optional MCP live transport unverified |
| Top-K limit | 25 documents/request | Adapter caps requested page size at 1,000; no claimed benchmark max K beyond paging | No documented benchmark top-K; client applies `limit` after normalization |
| Query length | 1,500 characters | Graph Search queryString limits are complex; adapter uses validated canonical query + KQL, no invented universal character cap | Tool schema/server limits; verify at runtime |
| Result unit | Document-level results with one or more extracts → best extract selected; documents are the comparison unit | Document-level resources (driveItem/listItem in this adapter) | Grounding passages/chunks; **not document-granularity** → cross-unit ranking blocked |
| Ordering / score | Results/extracts are documented unordered. Adapter derives document order by best-extract `relevanceScore` (descending, ties preserve response order). Relevance score is normalized 0–1 and provider-local. | Provider relevance order for SharePoint/OneDrive; no numeric score exposed. Adapter preserves returned order and records ordinal rank as diagnostic only. | Adapter preserves returned order when present; optional relevanceScore is preserved with workiq score kind, provider-local |
| Filters | Allowlisted KQL `filterExpression`: title, file_extension, site_id, author, dates (`last_modified_time` with gte/lte), information_protection_label_id. Invalid KQL can run unfiltered per docs → adapter refuses unsafe/unsupported values and unsupported canonical filters. | Allowlisted KQL appended to queryString using documented Search properties: title, author, path, file_extension, dates and label; field support narrower than Copilot. Unsupported canonical filters block preflight. | No metadata-filter implementation. Work IQ capability/argument validation should not be confused with canonical dataset filters. Queries with filters block preflight. |
| Auth | Delegated bearer token. Docs scopes: SharePoint/OneDrive `Files.Read.All` + `Sites.Read.All`; connectors `ExternalItem.Read.All`. App-only unsupported. Env `COPILOT_RAG_GRAPH_TOKEN` or keychain. | Delegated bearer token for the signed-in user; adapter uses `COPILOT_RAG_GRAPH_TOKEN` or keychain. Actual permissions depend on tenant/consent. | Delegated Work IQ token, admin consent, Work IQ license/usage. Env `COPILOT_RAG_WORKIQ_TOKEN` or keychain. `capabilities` arguments validated against allowlisted supported names. |
| Cost observation | Docs (2026-12-18): included with M365 Copilot add-on license or pay-as-you-go preview at $0.10/API call for eligible sources; verify entitlement and current price. Adapter supports `unknown` (default), `payg_preview` estimate, `copilot_license` not-billed; fixture mode is always unknown. | No separate per-call Search API price identified in reviewed public docs. Adapter records cost unknown; never claims free. Verify licensing/metering. | Usage-based Copilot Credits under Work IQ API terms; per-call consumption unknown in reviewed docs. Adapter never invents cost; fixture usage/cost unknown. |
| Live-verified | **No** | **No** | **No** |

All adapters are exposed in Provider Manager with capability chips, credential presence (not values), limits, source links, and a “Live tenant unverified” badge. All three can be selected in the Benchmark Builder; preflight reports readiness advisories and execution fails honestly without credentials rather than inventing results. Default mode for Microsoft providers is live; fixture mode is an explicit adapter-validation path.

## Request shapes and invariants implemented

### Copilot Retrieval

- Endpoint constant `COPILOT_RETRIEVAL_ENDPOINT = https://graph.microsoft.com/v1.0/copilot/retrieval`.
- Body includes `queryString`, `dataSource` (allowlisted default `sharePoint`; separate connector choices need explicit configuration), `maximumNumberOfResults`, optional `filterExpression`, optional `resourceMetadata`.
- Validation rejects `limit > 25` and `len(queryString) > 1500` with typed input errors. The runner passes the shared K; a run requesting K over a selected provider’s documented maximum is blocked at preflight, not silently clamped.
- Normalization preserves raw response, request id (when present), resource/source URLs, extracted text, relevance scores, page numbers/extract metadata, sensitivity label/resource metadata; strips only allowlisted provider highlight markup from display text. Because docs say provider order is unordered, sorting is an explicitly versioned adapter policy (`score_desc_derived`) **only when every returned hit has a numeric relevance score**, with a canonical deterministic tie-break. If any score is missing or non-numeric, the response is `unranked`, array order is preserved and MRR/MAP/nDCG are withheld; `score_kind` is `none` for missing scores and diagnostics report scored/missing counts.
- `normalize_copilot_response` requires `retrievalHits` as a list of objects with list extracts; missing/malformed shapes produce `MALFORMED_PROVIDER_RESPONSE` rather than empty successful results.
- Cost defaults to `basis="unknown"` unless a billing mode is explicitly set. Billing mode affects only live calls; fixture calls never claim pay-as-you-go or license-covered cost.

### Graph Search

- Endpoint constant `GRAPH_SEARCH_ENDPOINT = https://graph.microsoft.com/v1.0/search/query`.
- Request has `requests[0]` with `entityTypes` (`driveItem` default, optionally `listItem`), `from=0`, `size` = max(limit, configured page_size) capped at 1,000, optional fields, and `query.queryString`. Copilot Retrieval canonical filters are supported for SharePoint sources through an allowlisted KQL expression; on the `externalItem` connector source filters are **refused**, because connector queryable fields are deployment-specific and invalid KQL may run unfiltered. Graph Search uses its own allowlisted KQL builder: canonical filters are OR-ed into a grouped expression ANDed with query terms; filtered query text containing parentheses, quotes, backslashes, newlines or KQL operator keywords is refused before transport so it cannot escape the filter scope. Graph currently sends first-page `from=0` only and therefore declares `pagination=false`; cursor/page traversal is not implemented.
- Provider order is preserved; rank ordinal is preserved only as diagnostic metadata (`score=None`, `score_kind="ordinal_rank_only"`). Large result sets/page tokens are not paginated by the v0.1 runner; `moreResultsAvailable` is reported and kept as a limitation.
- Normalization expects `value` (array) → `hitsContainers` (array) → `hits` (array); malformed shapes raise typed provider errors. Summaries/resource names are cleaned of markup; source URLs and resource ids feed the conservative corpus resolver.
- No observed per-call price is claimed; cost basis is `unknown`. Authentication failures and non-retryable bad requests do not retry; throttles use shared Retry-After handling.

### Work IQ retrieve

- Endpoint constant `WORKIQ_MCP_URL = https://workiq.svc.cloud.microsoft/mcp` (preview; verify current).
- The authoritative result payload is `structuredContent["application/vnd.ms-workiq.retrieval"]`, **not** the MCP `content[]` array. Missing/wrong payload shapes raise `MALFORMED_PROVIDER_RESPONSE`.
- Normalization validates `stoppedReason`; non-completed stops (consent, policy, billing, etc.) raise a non-retryable `WORKIQ_RETRIEVAL_NOT_COMPLETED` error carrying the stopped reason/error code/retry hint. A JSON-RPC-level `isError` becomes `WORKIQ_TOOL_ERROR`; no fabricated empty results.
- Results become grounding-passage hits with per-result ids, source URL, title/name, markdown text, optional score (`workiq_relevance_score`), entity type, citations/resource metadata, content-protection and sensitivity-label metadata. Only hits whose `contentProtection.status` is explicitly `allowed` are retained as hits; missing, blocked, failed or unrecognized statuses are withheld before hit storage/extraction and do not consume the allowed top-K budget. Withheld counts/statuses are surfaced diagnostically, and legacy unsafe rows are refused before outbound generation/judging. Result array order is declared `unranked` (not a documented relevance order), so rank-sensitive metrics are withheld.
- Capability arguments are validated for supported capabilities only (`People`, `Meetings`, `OneDriveAndSharePoint`, `Email`, `TeamsMessages`, `GraphConnectors`), with required shapes (e.g. `GraphConnectors` requires non-empty connections; `Dataverse` unsupported; HTTPS URL requirement; nondefault `agentId` cannot be combined with explicit capabilities; GraphConnectors only with `strategy="copilot"`).
- Optional `[mcp]` extra provides the live MCP SDK transport. v0.1 has fixture normalization/transport seam and a live code path, but no live-verified run. Work IQ result unit is passage, so mixed document-level provider comparison blocks ranking. `limit` is applied after allowlist withholding, so only allowed hits consume the requested budget. Work IQ schema-digest/type-drift validation and delegated credential binding remain tracked gaps.

## Authentication and secrets in the adapter layer

- Credentials come from environment variable named by settings (`COPILOT_RAG_GRAPH_TOKEN`, `COPILOT_RAG_WORKIQ_TOKEN`) or optional OS keychain via `[keyring]`; never stored in workspace/provider config or reports.
- `auth.py` includes public-client OAuth 2.0 authorization-code + PKCE (S256) helpers, loopback callback, Graph scopes `Files.Read.All`, `Sites.Read.All`, `ExternalItem.Read.All`, and Work IQ `WorkIQAgent.Ask` + `offline_access`. No client secret and no plaintext cache. `auth login` existence is not evidence a tenant admin consented.
- Verified bearer tokens are never printed. Error bodies are truncated and common bearer/labeled-secret patterns redacted; this is defense in depth, not a guarantee for arbitrary provider text.
- Avoid sending secrets/launch URLs in issue reports or logs. Full rules are in [SECURITY.md](SECURITY.md).

## Raw observable shapes and fixture mode

Fixture responses live in a local JSON file configured by `settings.fixture_path` (relative to the workspace); mapping keys are query IDs. Fixture mode validates adapter serialization/normalization and yields an `execution_mode="fixture"` badge/diagnostic. It is not live evidence:

- usage API calls are recorded as unobserved (`null`) for fixture execution;
- cost basis is `unknown` with an explicit note (even if a live billing mode is configured);
- comparability check `fixture_execution` marks fixture providers, withholds rankings, and limitations/reports carry a fixture warning;
- UI readiness shows live-unverified badges and Provider Manager explicitly says fixture tests are not live vendor verification.

## Known unknowns to validate before any live claim

1. Effective delegated permission trimming vs dataset ACL contexts and exact tenant configuration.
2. Actual query/filter language behavior differences and documented-vs-observed limits (including invalid-KQL unfiltered risk).
3. Current rate limits, Retry-After values, throttling and quota behavior; whether retries/failures are billed.
4. Current entitlement/licensing/pricing (especially Copilot Retrieval preview and Work IQ Copilot Credits); per-call cost for Work IQ.
5. Schema drift/versioning, optional fields, sensitivity-label shapes, content-protection semantics, preview breaking changes.
6. Result ordering, score meaning/calibration, page limits, freshness/indexing state, and whether the provider actually indexes the frozen benchmark corpus (or whether a comparable binding can be established).
7. Admin consent and tenant policy; Work IQ may require admin enablement. Without these, the adapter must fail clearly and not fall back to fixtures implicitly.

These are the reasons every Microsoft adapter is marked live-unverified and why the scorecard lists live tenant validation as remaining work.
