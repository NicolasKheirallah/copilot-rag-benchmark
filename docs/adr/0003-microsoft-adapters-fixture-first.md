# ADR 0003: Microsoft adapters are fixture-first and fail closed

- Status: Accepted
- Date: 2026-12-18
- Context: v0.1 foundation

## Context

The Copilot Retrieval API, Graph Search, and Work IQ retrieve differ in maturity, result unit, ordering/score semantics, filters, authentication, licensing, and limits. No tenant credentials were available for this build. A benchmark must not present unvalidated live calls or silently drop filters.

## Decision

- Implement three Microsoft adapters against documentary contracts with injectable HTTP/MCP transport seams:
  - Copilot Retrieval v1.0: documents, best-extract score-derived order because provider result order is documented unordered, allowlisted KQL, limits 25 documents/request and 1,500 query characters, preview maturity.
  - Graph Search v1.0: driveItem/listItem, provider order preserved, no invented numeric score, allowlisted KQL appended to queryString, no claimed per-call price.
  - Work IQ MCP retrieve: validate structuredContent payload, preserve grounding passages and content-protection metadata, treat non-completed stops as errors, optional MCP SDK live path, client-side limit.
- Canonical filters only translate through allowlists; unsupported or unsafe values raise; preflight dry-runs every filtered query against every selected provider. Invalid KQL is not risked as a best-effort filter because documentation warns it can run unfiltered.
- Fixture execution loads raw-shaped local JSON through the same normalizers. Fixture-mode usage is unobserved (`null`), cost is unknown, execution mode is recorded, limitations/report warnings are emitted, and comparability withholds rankings. Fixture execution is adapter validation, never live-performance evidence.
- All Microsoft providers are marked live-verified false in provider declarations and UI. Live transports are implemented but not verified with a tenant in this build. No adapter silently falls back from live to fixture.
- Cost defaults to unknown unless explicitly observed/documented. Local compute reports zero API calls and not-billed compute; no provider is described as free for its license-based API.

## Consequences

- Provider Manager and Benchmark Builder expose requirements, limits, maturity, result unit, and live-unverified status before running.
- A user can exercise request/normalization/error handling offline but must obtain a tenant owner/credentials and evidence before making live claims.
- Work IQ passage results cannot be ranked against document-level providers without a passage-level evaluation contract.
- Documentation must be rechecked when Microsoft preview APIs change. Schema drift is an operational risk.

## Evidence

`src/copilot_rag_benchmark/providers/{copilot_retrieval,graph_search,workiq,filters,resolver,http}.py`, `registry.py`, `tests/test_microsoft_adapters.py`, `tests/test_filters.py`, `API_CAPABILITIES.md`.
