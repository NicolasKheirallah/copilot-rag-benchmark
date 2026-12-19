# Live tenant validation — 2026-12-19 (limited smoke)

This is a sanitized record of the first real Microsoft 365 tenant test of this build. It is intentionally narrow: it establishes whether delegated sign-in and two Microsoft retrieval request paths work against a real tenant. It is **not** a quality evaluation, a provider comparison, or evidence that every Microsoft adapter is live-verified.

## Environment and authorization

- **Date / host:** 2026-12-19, Europe/Stockholm; macOS arm64; repository `.venv` Python 3.11.15.
- **Tenant:** the signed-in Avarante tenant only. Tenant and client GUIDs are intentionally omitted from this repository.
- **App registration:** a private, single-tenant public client named **Copilot RAG Benchmark** was created in that tenant through the already-signed-in Azure CLI. It has no client secret. Its only redirect URI is `http://127.0.0.1:51379/callback` (authorization-code + PKCE, loopback, fixed port).
- **Delegated Microsoft Graph scopes:** `Files.Read.All`, `Sites.Read.All`, `ExternalItem.Read.All` were added and **tenant admin consent was granted to all three**. The sign-in requested `Files.Read.All Sites.Read.All offline_access`.
- **Work IQ:** no service principal for `api://workiq.svc.cloud.microsoft` or a Work IQ display name was present in the tenant's service-principal inventory (677 entries inspected). The public permission documentation says an organization administrator must enable Work IQ before its permissions can be used. It was not enabled, so no Work IQ permission was added, no Work IQ token was requested, and no Work IQ call was made.
- **Browser:** the authorization URLs were opened in the existing signed-in Avarante Chrome profile. The tab opened for this test was closed afterward. No token, authorization code, or tenant content is recorded in this document.

## Delegated OAuth result

`uv run copilot-rag-benchmark auth login --provider graph --data-source sharepoint --tenant-id "$COPILOT_RAG_TENANT_ID" --client-id "$COPILOT_RAG_CLIENT_ID" --redirect-port 51379 --no-browser` printed the authorization URL, accepted the loopback callback in Chrome, exchanged the code using PKCE, and printed `Delegated sign-in completed.` twice across the two sign-in rounds (one initial smoke and one multi-query probe). The token exchange returned a bearer token without printing it. Tokens were kept only in the process that performed the call; no token store or plaintext file was created. The `--redirect-port` option was added for this fixed registered loopback URI and is covered by a unit test.

## Microsoft Graph Search — successful live request path

The real adapter called `POST https://graph.microsoft.com/v1.0/search/query` through its normal `query` path (`GraphSearchProvider.execute`); no fixture transport was used. The provider configuration used `entityTypes` `["driveItem", "listItem"]`, requested size 10, and `limit=3` with no filters. A successful call returned three normalized hits, all with a `null` score (Graph supplies relevance order, not a numeric score) and `ranking_policy="provider_order"`.

| Query text | Returned hits (limit 3) | Provider-reported total | More results available | Wall time (ms) |
|---|---:|---:|---|---:|
| `intranet` | 3 | 49 | yes | 526.3 |
| `policy` | 3 | 158 | yes | 469.3 |
| `welcome` | 3 | 107 | yes | 455.2 |
| `Västerhav` | 0 | 0 | no | 342.3 |

All four calls returned through the adapter without error, each with `usage.api_calls = 1`, a present raw response, and diagnostics recording `execution_mode = live`, `requested_size = 10`, the entity types, and `provider_order_preserved = true`. A preceding default-configuration probe (entity type `driveItem` only, query `Västerhav`, limit 3) also succeeded but returned 0 hits in 479.2 ms. Timings are single-call wall-clock measurements from the probe harness; they are not a benchmark or an SLA claim. Query text, counts and timing are recorded here; tenant titles, URLs, snippets and raw responses are not.

## Microsoft 365 Copilot Retrieval — reached the service, denied by tenant entitlement

One live call used the default `copilot-retrieval` configuration (`dataSource: sharePoint`, resource metadata `title`/`author`, `limit=3`, query `Västerhav`, `billing_mode: unknown`). The service responded **HTTP 403** with the provider message:

> Authorization Failed - User does not have valid license

The adapter correctly raised `ProviderAuthError` (`PROVIDER_AUTH_REQUIRED`) and did not retry, fabricate results, or report a cost. The response shows that the request reached Microsoft's service with a token, but the tenant/user reportedly lacks the Copilot entitlement/licence required for this API. No claim is made about whether the app-specific permission configuration or tenant enablement is otherwise complete. No successful Copilot Retrieval call, hit count, latency or live quality evidence exists.

## Boundaries and what remains unverified

- This is **one tenant, one operator, two sign-in rounds and six live provider calls** (one default Graph Search probe, four multi-entity Graph Search calls, one Copilot Retrieval call). It is not broad live validation.
- **Graph Search live behavior is confirmed only for** the query words above, unfiltered, with combined driveItem/listItem entity types, a page size of 10 and limit 3. Filters, paging behavior in the application, other entity types, ACL/permission trimming, throttling, error handling at scale, and result quality with real qrels remain unverified live.
- **Copilot Retrieval is blocked by** the provider-reported licence message; it is not live-verified. Setting `billing_mode` does not grant a licence and was left `unknown`; no Copilot cost was claimed.
- **Work IQ is not enabled** in this tenant and is not live-verified.
- No benchmark run, comparison, ranking, latency/cost analysis or report was produced from these calls. The synthetic/local verification evidence and deterministic gates remain the basis for the product's measured claims.
- The private app registration and admin consent remain in the tenant. They are tenant configuration, not source-code assets. Tokens and temporary probe files were not persisted; the temporary harness directories and logs were removed after the run.

## Follow-up evidence needed

1. Confirm the operator/tenant has the required Microsoft 365 Copilot licence or eligible entitlement, then rerun the same single bounded Copilot Retrieval call and record the sanitized outcome.
2. Enable Work IQ per its administrator documentation, find its service principal, grant delegated `WorkIQAgent.Ask` with admin consent, and test a minimal `retrieve` call.
3. Only after those prerequisites: run a consented, representative query set through the normal benchmark runner with filters, ACL/access-context cases, recorded request IDs/limits/costs, and real relevance judgments. Keep live evidence separate from synthetic fixtures and never present these six smoke calls as a provider comparison. See [EVALUATION_METHODOLOGY.md](../EVALUATION_METHODOLOGY.md) and [QUALITY_SCORECARD.md](QUALITY_SCORECARD.md).
