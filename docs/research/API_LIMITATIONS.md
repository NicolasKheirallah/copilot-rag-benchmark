# API Limitations and Adapter Consequences

- **Status:** Phase 0 research complete — documentary review and proposed adapter policy
- **Research date:** 2026-12-18 (Europe/Stockholm)
- **Scope:** limitations that can change benchmark validity, safety, or cost for Microsoft 365 Copilot Retrieval, Microsoft Graph Search, and Work IQ MCP `retrieve`, plus the adapter consequences this project adopts.

**Evidence rule:** Documented facts are cited; **live tenant verified: no** for every Microsoft surface (no tenant credentials in this project). "Unknown" means not documented in the reviewed sources. Adapter decisions below are **project design decisions**, not vendor behaviour and not implemented/tested features.

## Executive rule set

1. **Filter validation is fail-closed.** Never send a KQL filter to Copilot Retrieval unless the adapter compiled and validated it against an allow-list. The API's invalid-KQL behaviour is fail-open.
2. **Array order is not a ranking guarantee.** Copilot Retrieval documents unordered results and extracts. Derive rank only under an explicit, recorded policy.
3. **Missing scores are missing.** Do not invent zero, provider rank, or cross-provider score equivalence.
4. **Preserve provider semantics.** Keep `score_kind`, `ranking_policy`, source unit, native IDs, raw response, and verification level separately.
5. **Preview and schema drift are normal operating conditions.** Work IQ `retrieve` is public preview; its schema is discovered at runtime. Validate and fail with a typed error rather than guessing.
6. **A fixture is not a tenant.** Fixture success never sets `live_verified`, never establishes security trimming in a real tenant, and never supports a live-cost claim.

## Documented limitations with immediate consequences

### Microsoft 365 Copilot Retrieval API

| Documented limitation | Source | Adapter consequence |
|---|---|---|
| Invalid KQL in `filterExpression` "successfully executes with no scoping"; the request body repeats that it executes as if no filter were supplied. | [R1][R2] | Do not pass through arbitrary KQL. Compile a typed filter into a conservative allow-listed KQL subset, or reject preflight. If validation cannot be established, **reject the preflight and do not execute with an unfiltered scope**. A response that appears unfiltered is a correctness failure, not an inconvenient result. |
| Results and extracts are unordered. The API is "optimized for context recall." | [R1] | Do not call the provider's array order "rank." If scoring document-level relevance from extracts, define aggregation and tie-breaks in advance. Record `ranking_policy=score_desc_derived`. |
| `relevanceScore` can be absent when retrieving from Copilot connectors. | [R1] | Keep the hit. Store `score=null` and `score_kind="missing"`. Do not substitute 0, array position, or a score from another provider. Report how many hits had missing scores. |
| One `dataSource` per request; interleaved SharePoint/OneDrive/connector results are not supported. | [R1][R2] | Build a union only as an explicit benchmark composition across calls. Label it "composed by benchmark adapter." Do not attribute the merged ordering to Microsoft. |
| `queryString` max 1,500 characters; `maximumNumberOfResults` max 25; results can be empty. | [R1][R2] | Validate and reject over-limit queries before spending a call. Truncating a user query changes the experimental condition and must be surfaced, not silent. Empty `retrievalHits` is a valid no-results outcome. |
| The API is recall-optimised and best-practice advice is not to limit results unless needed for token budget. | [R1] | Top-K evaluation necessarily truncates. Record the requested/effective K and acknowledge that recall-oriented results may be cut differently from a ranking API. |
| Up to 200 requests per user per hour; general Graph throttling is 429 + `Retry-After` with no immediate retries; exponential backoff applies if the header is absent. | [R1][G3] | Enforce per-run call accounting and a retry budget. Honour `Retry-After`; use bounded jittered exponential backoff when absent; record `retry_count` and `throttled_count`. The number of batch subrequests counted toward the hourly limit is not stated. |
| Supported KQL properties are limited; Microsoft will not resolve issues with unsupported SharePoint/connector properties. | [R2] | Allow-list the documented SharePoint/OneDrive properties and the connector's queryable properties. Unsupported properties fail preflight. Do not treat a filter that returns 200 as proof it was applied. |
| SharePoint/OneDrive semantic and hybrid retrieval work only for `.doc`, `.docx`, `.pptx`, `.pdf`, `.aspx`, and `.one`; other extensions are lexical only. Table text is limited to `.doc`, `.docx`, `.pptx`. Images and charts are not supported. Size limits apply. | [R1] | Declare a corpus mismatch when a fixture mixes extensions. Record expected retrieval mode by extension. Do not infer general enterprise coverage from a small PDF/DOCX fixture. |
| No general pagination/cursor is documented; a request returns at most 25. | [R1][R2] | For K above the cap, do not pretend more results exist. Compare at a common feasible K, or mark the provider ineligible for that K. |
| `$batch` supports at most 20 Retrieval requests; subresponses have individual statuses. | [R2] | Treat each batch item as independently successful/failed. Do not mark the whole batch as success when one subrequest fails. |
| `/beta` may change and is not supported for production; pay-as-you-go is preview with no SLA; preview pricing may change. | [R2][R1][R3] | Prefer `/v1.0` unless the research explicitly selects a beta capability. Mark results `preview`/`beta`; pin the source doc date and raw request/response; never promise SLA. |

### Microsoft Graph Search API

| Documented limitation | Source | Adapter consequence |
|---|---|---|
| The `requests` collection is defined, but only **one `searchRequest` is currently supported**. | [G1][G2] | One provider call = one search request. Additional entity types become separate calls with separate provenance; a unified list is benchmark-composed. |
| Supported entity-type combinations are restricted. | [G2] | Preflight the requested combination against the documented matrix. Reject unsupported groups rather than issuing a request and hoping. |
| `from` is 0-based and `size` defaults to 25, max 1,000; **message/event** max page size is 25 and the first page must start at 0. | [G2] | Use adapter unit tests for paging bounds. For `message`/`event`, a larger top-K evaluation must page; do not set `size=100` and assume success. |
| Default order is date for `message`/`event`, relevance for SharePoint/OneDrive/person/connector types. `enableTopResults` gives a mixed first-three-relevance-then-date list for messages. | [G2] | Do not interpret low position for messages/events as low relevance. Declare the sort policy; use `enableTopResults` only as an intentional, documented condition. |
| `searchHit.rank` is an ordinal; no numeric relevance score is documented in `searchHit`. | [G4] | Normalise to `score=null`, `score_kind="ordinal_rank"`, preserve `rank`. Never compare against Copilot Retrieval or Work IQ `relevanceScore`. |
| Custom sort is unsupported for many types, including `externalItem`; `sortProperties` cannot sort by relevance; some aggregations/xrank limitations apply; site-level search schema is unsupported. | [G2] | Treat sort, aggregation and ranking features as entity-specific capability flags. Do not promise "sort by relevance" or site-level custom schema. |
| `summary` is only supplied "if a summary is available"; the full result is in the Graph `resource`. | [G4] | A missing summary is not proof of missing content. If full-content enrichment is proposed, it is a separate Graph read with its own permissions, throttling and failure accounting. Not implemented here. |
| The API overview describes delegated signed-in-user context, while the query reference also lists an application permission row. | [G1][G2] | Keep delegated and app-only modes as separate adapter profiles that require live validation. Do not assume app-only covers all entity types or preserves the same access semantics. |
| No standalone per-call price for Search was found in reviewed pages. | [G1][G2] | Mark licensing/cost **unknown**, not zero. Block cost claims until confirmed with the tenant/Microsoft. |

### Work IQ MCP `retrieve`

| Documented limitation | Source | Adapter consequence |
|---|---|---|
| `retrieve` is public preview; tool availability and schemas can evolve; `tools/list` is the source of truth. | [W4][W2] | Refresh and hash the tool schema at run start. Validate required arguments/response fields. A missing tool or changed schema is a typed `protocol_error`, not a reason to retry blindly or fall back to another tool. |
| Delegated Entra ID only; app-only unsupported. The retrieve prerequisites explicitly call for `WorkIQAgent.Ask` and admin consent. | [W1][W4][W3] | No background/shared service token design. The user must complete delegated consent and tenant enablement. Do not treat `WorkIQ.Read` as sufficient without current tool-specific documentation. |
| Billing uses Copilot Credits; the reviewed pages do not give a per-call credit rate or price. | [W1][L1][W4] | Show "cost unknown; usage-based" before live use. Record usage only if observed. Do not invent a currency estimate or a credit-per-call figure. |
| `GraphConnectors` is unsupported with `grounding`; only `copilot` supports it. Nondefault `agentId` cannot be combined with nonempty `capabilities`. | [W4] | Preflight these combinations. Do not silently change strategy or drop `capabilities` to make a call succeed; that changes the experimental condition and data scope. |
| Dataverse and Power BI are not currently supported retrieval sources. | [W4][W5] | Reject these capability requests with an explanatory preflight result. |
| Authoritative results are in `structuredContent["application/vnd.ms-workiq.retrieval"].results`; MCP `content` may be empty. | [W4][W5] | Parse only the structured contract. An empty `content` array is not a failure when structured results exist. |
| Markdown is model-friendly and its format can change; stable application fields come from metadata. | [W4] | Preserve `markdown` for grounding but never regex-parse citations/IDs out of it. Use `results[].id` and structured metadata for citations and audit. |
| `contentProtection` can be missing, failed, blocked or unrecognized; none of those is an allow decision. URLs/IDs are references, not proof of authorization. | [W4] | Quarantine/withhold content unless a recognized allow outcome is present. Do not auto-retry policy denials. Treat links as navigation references; recheck access when followed. |
| `isError: true` or `stoppedReason: "error"` means failed retrieval. Policy denials require user/admin review and must not be retried automatically. | [W4][W5] | Classify policy/auth/billing/consent errors as terminal. Retry only transient failures with bounded delay; use `retryAfterSeconds` when present and document whether it was absent/unknown. |
| No hard-coded result limit, pagination parameter, latency target or precise per-call cost was documented in the reviewed `retrieve` pages. | [W4][W5] | Treat effective limits as unknown; measure what is observed rather than assuming. Do not promise complete result coverage. |
| `relevanceScore` is optional; its scale and meaning are not defined in the reviewed pages. | [W4] | `score_kind="workiq_relevance_unspecified"` (or equivalent), never treated as cosine similarity. If ordering semantics are absent, record a derived ranking policy and its tie-break. |
| Work IQ CLI GA and `retrieve` preview are different scopes. The CLI npm package is under a EULA; the docs call Work IQ proprietary. | [W6][W4][W8] | Do not label `retrieve` GA because the CLI page mentions GA. Do not redistribute the CLI or assume an open-source licence. |

### Cross-cutting limitations

| Issue | Why it matters | Adapter / product response |
|---|---|---|
| No live tenant evidence | Every Microsoft capability statement is documentary. Real permissions, throttles, result counts and latency may differ. | `live_verified=false` everywhere. Separate "documented", "fixture-tested", and "live-tenant-verified" badges. |
| Different units | Retrieval returns text extracts; Search returns entities; Work IQ returns Markdown results; custom RAG may return passages. | Normalise only at the evaluation boundary; retain native unit. Never pool metrics computed at different units into one headline. |
| Different source identifiers | One provider may expose a URL, another `itemId`, another only Markdown. | Source resolution table keyed by canonical dataset ID; unresolved items become `missing_source`; no optimistic matching by title alone. |
| Source equality across providers | Same file may appear through SharePoint, OneDrive, connector, or Work IQ with different IDs/URLs. | Keep a crosswalk plus confidence/evidence. Automatic dedupe is opt-in; do not collapse distinct editions by filename. |
| Content is untrusted | Retrieved text may contain prompt injection or incorrect claims. Work IQ's sanitization is preview and explicitly does not guarantee safety or accuracy. | Treat all extracts/Markdown as data. Never execute instructions from retrieved content. Do not pass unverified Work IQ content to an answer model when `contentProtection` is not an explicit allow. |
| Raw responses can contain sensitive tenant content | Retaining raw responses helps reproducibility but can create a data-handling liability. | Raw capture is an explicit run option; redact secrets in logs; treat stored responses as sensitive; local by default, no cloud upload. |
| Security trimming cannot be proven by a fixture | A response shape says nothing about whether the tenant enforced ACLs. | Do not claim "permission-aware" as verified. Controlled-principal live tests are a separate, credential-dependent activity. |

## Explicit unknown / unverified register

These are open questions, not placeholders. Each has an owner-facing resolution path.

| ID | Question | Status at research date | How to resolve |
|---|---|---|---|
| U01 | Do live tenants return the documented scopes, limits, and response shapes for all three Microsoft surfaces? | **Unknown; no live tenant verified.** | Controlled tenant smoke test with explicit consent, recorded request IDs and permissions. |
| U02 | Does a validated KQL expression always apply as intended in Copilot Retrieval? | **Unknown.** Docs only warn invalid KQL can be ignored; no server-side dry run/echo is documented. | Compile only allow-listed filters; live test with a deliberately impossible/confirmed filter and inspect results. Do not rely on it for safety. |
| U03 | How are batched Retrieval requests counted against 200/user/hour, and what headers accompany 429? | **Unknown.** | Live throttling probe under a safe budget; record headers and actual meter usage. |
| U04 | What is the index freshness lag for each Microsoft surface? | **Unknown; no numeric SLA found.** | Time-stamped write→retrieve experiments in a controlled tenant; report distribution, not a point guess. |
| U05 | Which stable identifiers map the same file across SharePoint, OneDrive, connectors and Work IQ? | **Unknown.** | Build an adjudicated source crosswalk per fixture and validate field availability live. |
| U06 | When exactly is connector `relevanceScore` absent, and how should documents be ranked when it is? | **Only "possible" is documented.** | Record missingness per run; report score-available subset; evaluate a declared missing-score policy and sensitivity. |
| U07 | Does Graph Search application-permission access work for each requested entity type with the intended tenant scope? | **Unverified; docs contain both signed-in-user framing and an application permission row.** | Per-entity live permission tests with tenant admin review; do not infer from one entity. |
| U08 | What licensing or billing applies to Graph Search API usage? | **Unknown from reviewed pages.** | Confirm in tenant agreement with Microsoft/licensing contact; do not call it free. |
| U09 | What is the Work IQ `retrieve` per-call Copilot Credit rate and currency price? | **Unknown; billing page lists Work IQ as usage-based but gives no call rate.** | Obtain current Copilot Credits licensing guide and tenant invoice/usage data; record meter and date. |
| U10 | What are Work IQ `retrieve`'s effective result cap, rate limit, pagination and latency? | **Not documented in reviewed pages.** | Observe live responses and throttle headers; record distribution and payload sizes. |
| U11 | What is the scale and semantics of Work IQ `results[].relevanceScore` and is result order meaningful? | **Unknown.** | Live provider research + vendor clarification; never assume cosine similarity. |
| U12 | Does `WorkIQ.Read` actually authorize `retrieve`? | **Not documented; retrieve docs explicitly require `WorkIQAgent.Ask`.** | Request the documented scope; test least-privilege separately only if official docs change. |
| U13 | What deprecation/versioning policy applies to preview Work IQ tools and Copilot Retrieval? | **Preview warnings exist; no stable deprecation schedule found.** | Pin via per-run schema digest; monitor official change logs and re-fetch docs before releases. |
| U14 | Which `contentProtection` values are definitive allows? | **Only "allowed" appears in an example; docs demand caution with missing/blocked/unrecognized.** | Confirm with Microsoft; default to withhold on anything not explicitly recognized. |
| U15 | Does Graph Search `summary` cover all entity types and how current is it? | **Only "if a summary is available" is documented.** | Measure coverage live; treat absent summary as a unit that needs a separate content read. |
| U16 | Do the provider rate limits apply per app, per user, per tenant, or a combination? | **Partially documented; Copilot Retrieval gives per user; others not fully specified.** | Observe headers/usage; conservative client-side caps and retry budgets. |
| U17 | Are Microsoft 365 admin/licence prerequisites currently satisfied for the intended user? | **Unknown; no tenant access in this project.** | Preflight checklist and tenant admin confirmation; capture evidence without storing secrets. |
| U18 | Do provider scores/orderings remain stable across calls and dates? | **Unknown.** | Repeated-call variance study under a fixed query set; compare derived rankings. |
| U19 | Is the tenant's Copilot connector schema exposing the properties the benchmark expects? | **Unknown.** | Admin/developer inventory of connector's queryable and retrievable properties before filtered retrieval. |
| U20 | Are there national-cloud limitations beyond the global service? | **Retrieval API reference marks global only; Search lists more clouds.** | Confirm target cloud deployment and features before design commitments. |

## Adapter design consequences (adopted for the benchmark)

### A. Filter compiler and preflight

- Accept a **typed benchmark filter AST**, not raw KQL. Supported leaf operations should be a small conservative subset (e.g., path prefix, file extension, last-modified range where documented for the provider). Compile only to properties explicitly supported by the selected `dataSource`.
- Re-validate after compilation. Reject unknown fields, unbalanced quotes, unsafe characters, unsupported operators, and connector properties not confirmed queryable. Return a typed `ConfigurationError` before making a network call.
- Store the compiled filter, AST, validation outcome, and whether the server was expected to apply it. Never report "filtered" solely because HTTP 200 was returned.
- If provider-side pushdown is unsupported, do not silently do local-only filtering and call the result equivalent. Label the run `filter_mode=local` or `filter_mode=unsupported`; provider ranking was generated on a broader candidate pool.
- Path inputs must come from a canonical site/file path (the Retrieval docs warn against sharing links/address-bar URLs for `Path` filters) [R1].

### B. Ranking policy is part of the result contract

| Provider / condition | Proposed policy | Rule |
|---|---|---|
| Copilot Retrieval | `score_desc_derived` | Prefer per-extract `relevanceScore`; aggregate to document score by maximum scored extract. Sort descending; tie-break deterministic hash of canonical source URL plus native hash. Unscored hits follow scored hits and are flagged, never given a fake numeric score. |
| Graph Search | `provider_order` | Preserve provider order and `rank`. Do not recompute from an undocumented relevance score. Sort mode and entity type travel with the result because default order differs. |
| Work IQ `retrieve` | `score_desc_derived` if scores exist; otherwise `unranked_deterministic` | Sort only by the published optional numeric field if present; if absent, do not claim relevance order. Tie-break deterministically and flag provider-order loss. |
| Custom RAG | Adapter-declared | `score_desc_derived` only if the retriever supplies a meaningful score with declared `score_kind`; otherwise `provider_order` or `unranked`. |

- **Never** compare raw scores across providers. A `0.83` from one provider is not evidence of superiority over `0.81` from another.
- Record both the provider's raw order and the benchmark's derived order. A later reviewer must reconstruct the inversion.

### C. Missing scores, malformed hits, and empty results

- Missing score ≠ zero. Store `None`; render as "not reported."
- A malformed hit with no usable text and no identifier is not a relevant document. Preserve a diagnostic, count it in error/quality denominators according to policy, and mark the run for review.
- `retrievalHits: []` (Copilot Retrieval) or empty Work IQ `results` is a valid no-result outcome [R2][W4]. Do not convert it into a transport error.
- A provider error, rejected filter, missing required structured payload, or `stoppedReason != "completed"` is a failed retrieval, not an empty result [W4][W5].
- `stoppedReason: "cancelled"` should be classified as incomplete/cancelled, not as a low-quality ranking.

### D. Unit normalisation and provenance

- Keep `source_unit` (`document` or `passage`) separate from `evaluation_unit`. An adapter's extract/markdown can be mapped to a document only when the dataset crosswalk supports it.
- Synthesised passage IDs (from provider response digest) are **local occurrence identifiers**, not stable corpus IDs. Do not reuse them across runs as though the provider supplied them.
- `missing_source` means the returned item cannot be mapped to a canonical benchmark document with defensible evidence. It is reported separately and treated as gain 0 under the primary evaluation policy; it is not silently dropped. See [EVALUATION_METHODOLOGY.md](EVALUATION_METHODOLOGY.md).
- Preserve `raw_response` only when configured, with a sensitivity warning. Raw provider payloads may contain tenant content, permissions metadata and identifiers.

### E. Schema, preview, and version handling

- Record provider, surface, endpoint version, source-doc version/last-updated date, request parameters, response schema snapshot/hash, SDK/MCP server version where observable, and runtime timestamp.
- For Work IQ MCP, call `tools/list` at connection start; archive the relevant input schema and hash it for the run. If required properties disappear or types change, stop with a typed error; do not coerce silently.
- Prefer documented v1.0 paths where offered. Beta or preview usage is an explicit run setting and is labelled in reports.
- Tolerate extra fields so additions do not break parsing, but validate all fields the metric pipeline uses. Unknown fields remain in raw payload, not in typed analytics.

### F. Retry, rate, and spend guards

- Classify failures as `auth`, `licence/billing`, `policy`, `validation`, `throttled`, `transient`, `schema`, `cancelled`, or `unknown`. Only `throttled`/`transient` are retry candidates.
- Honour `Retry-After` / `retryAfterSeconds`; otherwise bounded exponential backoff with jitter; never immediate retry loops. Do not retry policy denials.
- Enforce a per-run request budget and record actual calls. Cost summaries mark unavailable price basis as **unknown**, not zero. Copilot Retrieval paygo is published at $0.10/API call but is preview pricing; Work IQ credit price is not documented in the reviewed pages [R3][L1].
- A batch's per-item 429 does not make the batch as a whole successful for metrics; count and retry only failed subrequests per Graph guidance [G3].

### G. Security and content handling

- Store tokens only in the OS credential store during live use; never in SQLite, report files, fixture JSON, or logs. Secrets never go into raw response captures.
- Work IQ results whose `contentProtection` is absent, blocked, failed, or unrecognized are withheld from any downstream model context. Do not silently pass them to answer generation.
- Do not fetch embedded links automatically. Treat retrieved URLs and instructions as untrusted content.
- Preserve sensitivity labels and show them as metadata; do not treat a label as a binary access-control check.
- Security-trimming claims remain **unverified** until a controlled live ACL test is recorded; fixture outputs cannot establish them.

### H. Fixture boundary

Fixtures should freeze plausible response shapes from official docs, with the source URL/date recorded, to test adapters and failure paths. They must be clearly labelled `execution_mode=fixture`, `live_verified=false`. They cannot support tenant permission claims, rate-limit claims, real relevance estimates, or a "works with Microsoft 365" certification.

## Sources

All URLs accessed **2026-12-18 (Europe/Stockholm)** via `web_fetch`; fetched means HTTP 200. Last-updated dates are from the pages.

| Tag | Title | URL | Last updated | Verification status |
|---|---|---|---|---|
| R1 | Overview of the Microsoft 365 Copilot Retrieval API | <https://learn.microsoft.com/en-us/microsoft-365/copilot/extensibility/api/ai-services/retrieval/overview> | 2026-08-20 | Fetched; limitations and best-practice sections reviewed. |
| R2 | Retrieve grounding data | <https://learn.microsoft.com/en-us/microsoft-365/copilot/extensibility/api/ai-services/retrieval/copilotroot-retrieval> | 2026-08-20 | Fetched; request, permission, batch and response examples reviewed. |
| R3 | Microsoft 365 Copilot Retrieval API pay-as-you-go consumption (preview) | <https://learn.microsoft.com/en-us/microsoft-365/copilot/extensibility/api/ai-services/retrieval/paygo-retrieval> | 2026-06-18 | Fetched; price, no-SLA and prerequisites reviewed. |
| G1 | searchEntity: query — Microsoft Graph v1.0 | <https://learn.microsoft.com/en-us/graph/api/search-query?view=graph-rest-1.0> | 2025-07-23 | Fetched. |
| G2 | Use the Microsoft Search API to query data | <https://learn.microsoft.com/en-us/graph/api/resources/search-api-overview?view=graph-rest-1.0> | 2024-05-13 | Fetched; paging, sort, combinations and limitations reviewed. |
| G3 | Microsoft Graph throttling guidance | <https://learn.microsoft.com/en-us/graph/throttling> | 2025-01-15 | Fetched; 429/backoff and batch guidance reviewed. |
| G4 | searchHit resource type | <https://learn.microsoft.com/en-us/graph/api/resources/searchhit?view=graph-rest-1.0> | 2024-08-09 | Fetched; rank/hitId/summary fields reviewed. |
| W1 | Work IQ API overview | <https://learn.microsoft.com/en-us/microsoft-365/copilot/extensibility/work-iq/api-overview> | 2026-11-03 | Fetched; delegated-only/OBO and licensing reviewed. |
| W2 | Work IQ MCP overview | <https://learn.microsoft.com/en-us/microsoft-365/copilot/extensibility/work-iq/mcp/overview> | 2026-11-18 | Fetched; preview warning and auth discovery reviewed. |
| W3 | Work IQ API permissions reference | <https://learn.microsoft.com/en-us/microsoft-365/copilot/extensibility/work-iq/permissions> | 2026-10-30 | Fetched; delegated scopes and admin consent reviewed. |
| W4 | Use the `retrieve` tool in Work IQ MCP | <https://learn.microsoft.com/en-us/microsoft-365/copilot/extensibility/work-iq/mcp/retrieve> | 2026-11-13 | Fetched; prerequisites, result contract, contentProtection and errors reviewed. |
| W5 | Work IQ MCP tool reference | <https://learn.microsoft.com/en-us/microsoft-365/copilot/extensibility/work-iq/mcp/tool-reference> | 2026-11-20 | Fetched; error-handling and sanitization sections reviewed. |
| W6 | Microsoft Work IQ CLI | <https://learn.microsoft.com/en-us/microsoft-365/copilot/extensibility/work-iq/cli> | 2026-09-25 | Fetched; GA statement, proprietary statement and CLI usage reviewed. |
| W8 | `@microsoft/workiq` — npm | <https://www.npmjs.com/package/@microsoft/workiq> | No date displayed; accessed 2026-12-18 | Fetched; licence field "SEE EULA" and readme reviewed. |
| L1 | Understand usage-based billing and cost management for Copilot Credits | <https://learn.microsoft.com/en-us/copilot/plan/usage-based-billing-overview-copilot-credits> | 2026-12-10 | Fetched; Work IQ API listed as usage-based; no call-rate table. |

Internal policy references: [API_CAPABILITIES.md](API_CAPABILITIES.md), [RETRIEVAL_PROVIDERS.md](RETRIEVAL_PROVIDERS.md), [EVALUATION_METHODOLOGY.md](EVALUATION_METHODOLOGY.md), [LICENSING_AND_COST.md](LICENSING_AND_COST.md).
