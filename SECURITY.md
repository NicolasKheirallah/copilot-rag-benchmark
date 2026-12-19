# Security Policy

## Reporting a vulnerability

This is a local-first alpha project maintained by volunteers. **Do not open a public issue containing live credentials, tenant data, raw provider payloads, or a working exploit against a real tenant.** If the repository has a private security reporting channel enabled (e.g. GitHub private vulnerability reporting), use it. Otherwise contact the maintainers listed in the repository profile and share a minimal redacted description; agree on a private channel before sending detailed evidence.

Include: affected version/commit, platform, a concise threat scenario, minimal reproduction with synthetic data, impact, and whether a token or real tenant content may be involved. Do not paste real access/refresh tokens, launch URLs from a production workspace, or personal data.

There is no bug bounty or guaranteed response time. Supported version: the current `0.1.x` alpha only, with no security warranty (see [LICENSE](LICENSE)).

## Threat model and current controls

The tool is designed for one local user/session on a workstation. It is not a multi-tenant service or a hardened boundary against another process running as the same OS user. Browser processes/extensions and local users with file access are outside the boundary.

### Local API and browser session

- The HTTP server binds loopback addresses only; `serve()` rejects non-loopback host bindings.
- `/api/*` requires a random per-process bearer token checked with `hmac.compare_digest`. The launch URL carries that token as `?token=`; the client stores it in `sessionStorage` and removes it from the address bar. The token is not a user password and changes when the server process restarts.
- Host headers are restricted to loopback and matching server port. POST requests reject a present Origin outside `http://<loopback>:<server-port>`.
- POST bodies must be `application/json`, a JSON object, and ≤2,000,000 bytes. Unknown routes are JSON errors.
- API responses use `no-store`, `nosniff`, `Referrer-Policy: no-referrer`, `X-Frame-Options: DENY` and Permissions-Policy. HTML index adds CSP restricting script/style/frame/object sources; the app has no remote script or asset dependencies.
- Static serving is path-contained and does not serve files outside `ui_dir`; traversal attempts return 404. SPA fallback applies only to extensionless routes; missing assets return 404.
- Server request logging is intentionally quiet so request paths with launch tokens do not appear in terminal logs. `doctor` reports credential presence, not token values.

Use `--no-open` in automation and avoid pasting launch URLs into screenshots, tickets, shell histories, or shared logs. A malicious webpage cannot read the bearer token from another origin, but an XSS bug in the local UI or a malicious browser extension could. The UI renders React-escaped text; there is no `dangerouslySetInnerHTML`.

### Credentials and provider calls

- No plaintext token cache or secret fields in workspace config/provider config. Credential lookup order: documented environment variable (`COPILOT_RAG_GRAPH_TOKEN`, `COPILOT_RAG_WORKIQ_TOKEN`) then optional OS keychain via the `[keyring]` extra. A missing optional keyring is treated as no credential.
- OAuth helpers use authorization-code + PKCE (S256, random verifier/state) for delegated scopes, with a loopback callback. No client secret is used in the public-client flow and no token is printed.
- HTTP clients use fixed HTTPS Microsoft endpoints and explicit timeouts. The injectable transport is for offline tests; tests never require live network.
- Error messages from Microsoft response bodies are truncated and bearer/labeled-secret patterns are redacted. Full provider bodies are not echoed into error messages. This is defense in depth, not a proof that arbitrary provider text is safe; treat error text as untrusted content.
- Raw provider payloads may contain tenant excerpts and sensitivity labels. They are stored locally only when `store_raw_responses=true` and never included in exported reports. `fixture_path` is reduced to a basename in public config views. Protect workspace backups accordingly.

### Reports and exports

- HTML reports are self-contained and contain no scripts, remote assets, or active forms. Dataset/provider text is HTML-escaped. Markdown renderer escapes raw HTML/table/line injection and works on an escaped copy; JSON is parsed as data. CSV string cells leading with `= + - @`, tab or CR are prefixed with `'` to reduce spreadsheet formula injection. CSV/JSON consumers must still treat exports as untrusted input.
- Compare JSON export and reports exclude raw payloads and launch tokens. Only the loopback API's explicit query-detail endpoint returns raw payloads to the authenticated local UI.
- Synthetic and fixture warnings, limitations, and withholding of unsupported rankings are part of generated reports and UI, not optional footnotes.

### Input and parsing

- Microsoft KQL filter generation only uses allowlisted fields and rejects quotes, backslashes, newlines, oversized values, invalid dates, and unsupported operators. This addresses the documented risk that invalid KQL may run unfiltered.
- Dataset import/validation checks duplicate ids, qrel references/conflicts, ACL/qrel consistency, empty collections, checksum consistency on load, and path-safe dataset/version identifiers. Imported archives are not extracted.
- Work IQ tool arguments are validated against allowlisted capability shapes. Copilot/Graph URLs and parameters are fixed, and data-source choices are allowlisted.
- MCP/Work IQ and Microsoft adapters are not live-verified. Treat schema drift and transport-level update messages as a supply-chain/API risk and re-test before live use.

## Known limitations and out-of-scope risks

- No independent security audit, penetration test, fuzzing campaign, SBOM, or SLSA provenance is claimed.
- No tenant live verification: permission scope against dataset ACL contexts is a known comparability gap, not something this alpha proves.
- Local files are not encrypted; OS account/file-permission security protects the workspace. The SQLite DB, raw payloads, exports, and config are readable to processes under the same user.
- No automatic redaction of sensitive content in datasets or raw payloads; the operator must curate data and workspace access.
- The Tauri shell scaffold is not a signed/packaged security boundary. Treat desktop packaging as future work.
- Denial-of-service limits cover body size/auth/job count but not large imported corpora or exhaustive malformed-input fuzzing.
- No rate-limit or billing guarantees; respect tenant policies and confirm current Microsoft terms.
- LLM-judge input is treated as untrusted JSON with a fixed system prompt and no tools; structural adversarial tests are recorded, but prompt injection can still bias semantic verdicts. This is not a security guarantee.
- The optional `answers generate-llm` CLI and authenticated stateless `POST /api/runs/{run_id}/llm-answers` route use the same consent/endpoint/API-key boundary, do not add tools, and validate answer JSON/citation ranks. The route reads only the fixed `COPILOT_RAG_GENERATION_API_KEY` server variable; a request cannot choose an env-var name. The Evaluation Lab panel requires explicit content-upload confirmation before calling that route and never requests a key. They have only fake-transport evidence; generated content may be wrong or prompt-injected and is not a security or quality guarantee.
- The authenticated judge-creation API `POST /api/runs/{run_id}/judge-evaluations` requires explicit consent and strict config, reads only the fixed `COPILOT_RAG_JUDGE_API_KEY` server variable for remote endpoints, rejects missing/partial answer coverage before transport, and saves only after the judge call returns. It still has fake-transport evidence only and inherits the prompt-injection residual risk.
- The shared urllib transport rejects HTTP redirects (a 3xx response becomes a typed HTTP error) instead of following them and replaying Authorization to another URL. Generator transport failures are wrapped as typed upstream errors (HTTP 502 at the API).

## Dependency and supply-chain posture

Python dependencies are pinned in `uv.lock`; Node dependencies in `apps/app/pnpm-lock.yaml`. Keep them updated and review releases for security fixes. Microsoft API behavior and statuses change; the source links cited in API_CAPABILITIES.md are point-in-time. Optional `[embeddings]`, `[mcp]`, and `[keyring]` extras are not exercised by the default gate run unless explicitly installed.

### Local advisory audit — 2026-12-19

- Python: export the frozen lock with `uv export --frozen --no-hashes --no-emit-project --no-emit-workspace --no-emit-local --all-groups --all-extras -o REQUIREMENTS`, then run `uvx pip-audit --requirement REQUIREMENTS --vulnerability-service osv`. The first pass found `pyarrow 20.0.0` under PYSEC-2026-113 (CVE-2026-25087); the constraint is now `pyarrow>=23.0.1,<24` and the lock resolves 23.0.1. The rerun over 83 resolved packages reported no known vulnerabilities.
- Node: `pnpm --dir apps/app audit --json` on the production tree found four `react-router-dom 6.30.6` advisories including a high ReDoS; the fixed line begins at 7.18.3. The app is on 7.18.8. The dev-inclusive audit also found Vitest 3.2.7/tinypool advisories; Vitest is on 4.1.12, whose type contract requires the config import from `vitest/config`. The full audit then reported zero advisories.
- `node scripts/audit-dependencies.mjs` reproduces both checks (pinned `pip-audit 2.10.1`, OSV, and `pnpm audit` for production and full graphs). The workflow `.github/workflows/ci.yml` has a `dependency-audit` job that invokes it. GitHub-hosted CI execution has **not been observed** from this build, so the recorded audit remains a local point-in-time result—not an SBOM/SLSA claim, guarantee against future advisories or independent security review.

## Disclosure handling

We will acknowledge a report when feasible, request redacted reproduction details, and document a fix in the changelog/scorecard. Until a fix is available, avoid discussing exploitable specifics publicly. If real tenant credentials were exposed, revoke/rotate them through Microsoft Entra immediately; this project cannot revoke tokens.
