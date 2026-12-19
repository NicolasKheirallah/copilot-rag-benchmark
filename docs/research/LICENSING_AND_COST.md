# Licensing and Cost

- **Status:** Phase 0 research — licensing/cost facts and open items; **not legal advice**
- **Research date:** 2026-12-18 (Europe/Stockholm)
- **Scope:** project licence intent, Microsoft API licensing and pricing facts, Copilot Credits, cost-accounting rules, and dependency-licence notes.

**Evidence rule:** Prices and terms are those visible on the cited official pages on the access date. Live usage was not measured; no tenant was available. Absence of a price in a reviewed page is recorded as **unknown**, not zero. Terms and prices can change; re-fetch before purchase or release.

## Project licence intent

- The Python package metadata checked for this research declares `license = { text = "MIT" }` and an MIT classifier. That is the declared intent, not a completed legal review.
- Before a public release: add the repository-root licence file and third-party notices, confirm copyright holder/year, generate the complete transitive dependency licence inventory, and complete **trademark and name review**. A `pyproject.toml` licence field alone does not satisfy distribution obligations.
- The working name "Copilot RAG Benchmark" uses Microsoft-associated terminology. No claim of Microsoft affiliation, endorsement or certification is made. Whether the name and any marks can be used in public releases requires review; do not use Microsoft logos or product icons.
- Research citations to official docs are not a licence to copy page text, UI, illustrations, APIs, or proprietary SDK binaries. Keep quotations short and attributed; write original code for adapters and metrics.
- **No legal advice:** this document identifies facts and review items, not conclusions of law. Consult qualified counsel for trademark, licence-compatibility and commercial-distribution questions.

## Microsoft API licensing and pricing

### Microsoft 365 Copilot Retrieval API

| Configuration | Documented licensing/cost | Key conditions | Status |
|---|---|---|---|
| Microsoft 365 Copilot add-on user | **No extra cost** for the Retrieval API to users with a Microsoft 365 Copilot add-on licence [R1] | Using the API is subject to the linked Microsoft 365 Copilot APIs Terms of Use (labelled preview on the overview page). This does not make the add-on licence itself free. | Documented; no live tenant verified. |
| Non-Copilot-licensed user via pay-as-you-go | **$0.10 per API call** in the preview price table [R3] | Preview; tenant-level sources only (SharePoint and Copilot connectors); OneDrive unavailable; an Azure subscription/resource group with admin owner or contributor role; Microsoft 365 tenant admin access; **at least one Microsoft 365 Copilot licence in the tenant** before enablement and during use. | Documented preview pricing; subject to change. |
| Pay-as-you-go billing details | Preview price table: meter "Pay as you go Copilot Credit", meter category "Microsoft Copilot Studio", feature tag `m365copilotretrievalapi`, unit `$/API call` [R3] | **No SLA** applies to this preview. Enablement can take about two hours to propagate; the first call may fail. Disablement can also take about two hours; charges can apply during propagation and the first call after disablement may be charged. | Documented; verify current pricing before budget commitments. |

- The overview says non-Copilot-licensed users with paygo enabled can also use the SharePoint tool in Microsoft Foundry through paygo [R1][R3]. That is a Microsoft-product path, not a new benchmark capability.
- "No extra cost" under the add-on licence means **the API carries no separate charge in that configuration**, not that all Microsoft 365 or Copilot costs are zero.
- The pay-as-you-go page says preview pricing may change [R3]. Record the retrieved price date and URL in any cost report.
- The page says pricing is per API call. It does **not** document whether a `$batch` containing multiple subrequests is metered as one call or by subrequest. Do not compute a total from a batch count without confirmation (see [API_LIMITATIONS.md](API_LIMITATIONS.md)).

### Work IQ API / Work IQ MCP `retrieve`

- Work IQ API is **usage-based through Copilot Credits**; the Work IQ API overview points to the Copilot Credits billing overview [W1]. The billing overview lists "Work IQ API for custom apps and agents" among services managed by usage-based billing [L1].
- The Work IQ `retrieve` prerequisites require a usage-based billing plan set up in Copilot Studio with an Azure subscription and resource group assigned, the calling user assigned to a spending policy that includes the Work IQ API, tenant enablement, and delegated `WorkIQAgent.Ask` consent [W4][W5].
- **Actual per-call credit rate and currency price were not given in the reviewed billing overview or retrieve pages.** The billing page links the [Copilot Credits Licensing Guide](https://aka.ms/CopilotCredits/LicensingGuide) for licensing details [L1]. That link redirected to `go.microsoft.com` and its destination content was not verified in this research. Treat the rate as **unknown** until the current guide, tenant agreement or invoice is reviewed.
- Copilot Credits may be purchased or supplied through supported billing mechanisms; the billing overview describes pre-purchase plans, pay-as-you-go and prepaid capacity packs. Eligibility and combination rules are governed by the current licensing guide and tenant agreement. Do not assume this project can buy or resell credits, or that a spending policy limit equals a price quote.
- `retrieve` is **public preview**; Work IQ CLI mentions Work IQ General Availability on 2026-06-16 [W6]. The CLI GA statement is not evidence that the `retrieve` MCP tool is GA. No SLA for `retrieve` was stated in the reviewed retrieve page.

### Microsoft Graph Search

- The reviewed Search API overview and query reference did not state a standalone per-call price for Search [G1][G2].
- **Do not describe Graph Search as free.** Licensing and billing depend on the customer's Microsoft agreements, tenant configuration and the API/permission used. Verify with the tenant's Microsoft licensing contact or agreement before designing a cost claim. Record the answer as **unknown** in the product until confirmed.
- Permission availability is also entity-dependent; permission to call does not establish a price [G1].

### Work IQ CLI package

- The official CLI page calls Work IQ a **proprietary tool** and says use requires accepting an EULA [W6].
- The npm registry page for `@microsoft/workiq` shows License: **SEE EULA** (version 1.0.1 at access), not an open-source licence [W7].
- If the benchmark invokes the CLI as an optional local MCP bridge, that use is subject to its EULA and must be installed by the user or distributed only if the EULA expressly permits it. Do not bundle or redistribute the package without review. The project's MIT intent does not cover Microsoft's package.

### Terms of use referenced by official pages

These links are linked from the cited docs. Their contents were **not fetched or reviewed in this research**; legal review is required before live use.

- [Microsoft 365 Copilot APIs Terms of Use (preview)](https://learn.microsoft.com/en-us/legal/m365-copilot-apis/terms-of-use)
- [Microsoft 365 Copilot Retrieval API pay-as-you-go Terms of Use (preview)](https://learn.microsoft.com/en-us/legal/m365-retrieval-paygo-tou/paygo-retrieval-terms)
- [Microsoft Work IQ APIs Terms of Use](https://learn.microsoft.com/en-us/legal/work-iq-apis/terms-of-use)
- [Copilot Credits Licensing Guide](https://aka.ms/CopilotCredits/LicensingGuide) (link from billing overview)

## Cost accounting specification (project design)

The Phase 0 data contract already distinguishes `UsageObservation.api_calls = None` (not observed) from `0` (observed zero), and `CostObservation.basis` values `measured`, `estimated`, `not_billed`, `unknown`. Preserve that distinction in tables, reports and API responses.

| Case | Allowed report language | Forbidden shortcut |
|---|---|---|
| Copilot Retrieval, add-on user | "Included in the Microsoft 365 Copilot add-on; no separate API charge documented (source/date)." Basis: `not_billed` for the API call only. | "Total cost = $0." Add-on cost and other services are excluded. |
| Copilot Retrieval, paygo user | "Published preview rate: $0.10/API call as of 2026-06-18. Calls observed: N. Estimated API charge: N × $0.10 before billing adjustments." Label as estimate with source/date. | Treating batch count as call count; treating preview price as permanent; hiding unknown meter details. |
| Work IQ | "Usage-based Copilot Credits; price per call not documented in reviewed pages — unknown." If actual credit usage is observed, report credits separately without an invented currency conversion. | "$0" or a made-up credit rate. |
| Graph Search | "Price not established in reviewed pages — verify with Microsoft/tenant agreement." | "Free" because no price is displayed. |
| Local custom RAG | Report measured local latency/CPU/storage if instrumented; licence cost depends on chosen components. | Calling local compute free without measurement. |
| Failed/blocked call | Report as unattempted or failed; if the provider may bill, follow its usage terms and label unknown where needed. | Assuming a failed call is always unbilled. |

Additional rules:

- Every report that shows money includes **price source URL, source last-updated date, retrieval date, quantity basis, and currency**.
- Do not sum prices from different providers into one "benchmark cost" as though they measure the same thing; Microsoft may bill through Azure/tenant agreements, while local costs are user-machine resources.
- Cost and quality are separate outcomes. Do not rank providers by quality/cost ratio unless both quantities are known and the comparison is explicitly defined.
- Copilot Credits pricing can be affected by tenant plan and spending policies; a tenant administrator must verify before enabling. No spend estimate is made in this research.

## Pricing and licensing unknowns

| ID | Unknown | Required action |
|---|---|---|
| L-01 | Work IQ `retrieve` per-call credit rate and currency equivalent | Read current Copilot Credits Guide; confirm with tenant billing admin/invoice; record date. |
| L-02 | Metering of Copilot Retrieval batch subrequests | Confirm with Microsoft/tenant usage; do not infer from `$batch` max 20. |
| L-03 | Graph Search licensing and any charges | Verify with tenant/Microsoft licensing contact; update product if documented. |
| L-04 | Whether current paygo preview or Copilot APIs terms will change | Re-fetch official pages before release; monitor terms; preserve a versioned cost snapshot. |
| L-05 | Third-party dependency obligations beyond listed direct packages | Generate SBOM/transitive licence inventory from locked versions; legal review. |
| L-06 | Trademark/name clearance for "Copilot RAG Benchmark" | Trademark search and counsel review; do not use Microsoft marks in a confusing way. |

## Dependency licence notes

These are licence signals from package pages on the access date, not a legal opinion. Pin exact versions and regenerate notices from the final dependency lock before release.

| Component | Status in this project | Licence evidence found | Action before distribution |
|---|---|---|---|
| Fluent UI React v9 (`@fluentui/react-components`, `@fluentui/react-provider`) | Planned UI dependency | npm pages state **MIT**; package versions shown on 2026-12-18 [P1][P2] | Include MIT notice and licence text; confirm exact installed versions. |
| Tauri | Planned desktop shell | Tauri README: code **MIT or MIT/Apache-2.0 where applicable**; logo is **CC-BY-NC-ND**, separate from code [P3] | Include notices; do not ship logos without permission; verify Rust crates and JS plugins separately. |
| SQLite | Planned local storage | SQLite site: **public domain**; note build scripts may have other licences and are not part of deliverable library [P4] | Keep bundled SQLite copyright/public-domain notice; verify Python's linked SQLite build. |
| Typer | Declared core Python dependency | PyPI: **MIT**, version 0.29.5 on access date [P5] | Include notice; verify locked version. |
| PyArrow | Declared core Python dependency | PyPI: **Apache-2.0**, version 26.0.1 on access date [P6] | Include Apache notice/NOTICE requirements; verify locked version. |
| Pydantic | Declared core Python dependency | PyPI page fetched but licence text was not captured in the truncated result; **verify** | Check PyPI metadata and repository LICENSE for the locked version before release. |
| Python and remaining declared dependencies (`pytest`, `pytest-cov`, `build`, `ruff`; optional `sentence-transformers`, `mcp`, `keyring`) | Development/optional extras in current package metadata | Not individually verified in this research | Record exact version + SPDX licence; include notices where required; audit transitive dependencies. |
| FAISS | Research reference only; not a declared dependency | README says **MIT** [P7] | If later selected, add notice and verify build options. |
| Work IQ CLI / package | Optional external tool if live Work IQ is used; not redistributable by default | Docs: proprietary [W6]; npm: **SEE EULA** [W7] | Do not bundle/redistribute without EULA review; if invoked, prompt user to install/accept EULA as appropriate. |
| Qdrant, Chroma, OpenTelemetry/OpenInference, Ragas, DeepEval, TruLens, Phoenix, LangSmith | Competitive/adjacent research references; not selected project dependencies | Not assessed as distribution dependencies here | Do not copy code or assets from them without licence review; reassess if integrated. |

## Sources

All URLs accessed **2026-12-18 (Europe/Stockholm)** via `web_fetch` unless marked "link only". "Fetched" means HTTP 200. Last-updated dates are as displayed; "not shown" is not a guess.

| Tag | Title | URL | Last updated | Verification status |
|---|---|---|---|---|
| R1 | Overview of the Microsoft 365 Copilot Retrieval API | <https://learn.microsoft.com/en-us/microsoft-365/copilot/extensibility/api/ai-services/retrieval/overview> | 2026-08-20 | Fetched; licensing section and linked preview terms reviewed. |
| R3 | Microsoft 365 Copilot Retrieval API pay-as-you-go consumption (preview) | <https://learn.microsoft.com/en-us/microsoft-365/copilot/extensibility/api/ai-services/retrieval/paygo-retrieval> | 2026-06-18 | Fetched; price table, prerequisites, propagation and no-SLA statements reviewed. |
| G1 | searchEntity: query — Microsoft Graph v1.0 | <https://learn.microsoft.com/en-us/graph/api/search-query?view=graph-rest-1.0> | 2025-07-23 | Fetched; no per-call pricing statement observed. |
| G2 | Use the Microsoft Search API to query data | <https://learn.microsoft.com/en-us/graph/api/resources/search-api-overview?view=graph-rest-1.0> | 2024-05-13 | Fetched; no per-call pricing statement observed. |
| W1 | Work IQ API overview | <https://learn.microsoft.com/en-us/microsoft-365/copilot/extensibility/work-iq/api-overview> | 2026-11-03 | Fetched; usage-based Copilot Credits licensing reviewed. |
| W4 | Use the `retrieve` tool in Work IQ MCP | <https://learn.microsoft.com/en-us/microsoft-365/copilot/extensibility/work-iq/mcp/retrieve> | 2026-11-13 | Fetched; billing-plan prerequisites reviewed; no per-call rate. |
| W5 | Work IQ MCP tool reference | <https://learn.microsoft.com/en-us/microsoft-365/copilot/extensibility/work-iq/mcp/tool-reference> | 2026-11-20 | Fetched; retrieve summary reviewed. |
| W6 | Microsoft Work IQ CLI | <https://learn.microsoft.com/en-us/microsoft-365/copilot/extensibility/work-iq/cli> | 2026-09-25 | Fetched; proprietary/EULA, GA mention and prerequisites reviewed. |
| W7 | `@microsoft/workiq` — npm | <https://www.npmjs.com/package/@microsoft/workiq> | No date shown; accessed 2026-12-18 | Fetched; licence field `SEE EULA` and EULA reference reviewed. |
| L1 | Understand usage-based billing and cost management for Copilot Credits | <https://learn.microsoft.com/en-us/copilot/plan/usage-based-billing-overview-copilot-credits> | 2026-12-10 | Fetched; Work IQ API listed under usage-based services; link to licensing guide captured. |
| L2 | Copilot Credits Licensing Guide (Microsoft `aka.ms` link) | <https://aka.ms/CopilotCredits/LicensingGuide> | Not fetched; redirect to go.microsoft.com was not followed | Link from official billing page; contents not verified. |
| P1 | `@fluentui/react-components` — npm | <https://www.npmjs.com/package/@fluentui/react-components> | No date shown; accessed 2026-12-18 | Fetched; version and MIT licence shown. |
| P2 | `@fluentui/react-provider` — npm | <https://www.npmjs.com/package/@fluentui/react-provider> | No date shown; accessed 2026-12-18 | Fetched; MIT licence shown. |
| P3 | Tauri — repository README | <https://github.com/tauri-apps/tauri> | No date shown; accessed 2026-12-18 | Fetched via raw README; MIT/MIT-Apache-2.0 and logo licence statement reviewed. |
| P4 | SQLite Copyright | <https://www.sqlite.org/copyright.html> | 2026-01-12 | Fetched; public-domain statement reviewed. |
| P5 | Typer — PyPI | <https://pypi.org/project/typer/> | Page data verified 2026-12-18; release 0.29.5 | Fetched; MIT licence expression reviewed. |
| P6 | PyArrow — PyPI | <https://pypi.org/project/pyarrow/> | Release 2026-11-03; page data verified 2026-12-18 | Fetched; Apache-2.0 licence expression reviewed. |
| P7 | FAISS — repository README | <https://github.com/facebookresearch/faiss> | No date shown; accessed 2026-12-18 | Fetched via raw README; MIT-licensed statement reviewed. |

Terms links: [Microsoft 365 Copilot APIs Terms of Use](https://learn.microsoft.com/en-us/legal/m365-copilot-apis/terms-of-use), [Retrieval paygo Terms of Use](https://learn.microsoft.com/en-us/legal/m365-retrieval-paygo-tou/paygo-retrieval-terms), [Work IQ APIs Terms of Use](https://learn.microsoft.com/en-us/legal/work-iq-apis/terms-of-use) — linked from official pages, contents not reviewed in this research.
