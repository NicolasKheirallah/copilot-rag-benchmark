# Changelog

All notable changes are documented here. This project follows a human-readable changelog; the alpha does not promise SemVer compatibility before 1.0.

## [Unreleased]

### Live validation — bounded Graph Search matrix excluding Work IQ (2026-12-19)

- Added one-token matrix of five real Graph Search calls: driveItem-only and combined unfiltered queries; canonical title and file_extension filters individually (2 hits each) and together (0 hits), all successful with provider_order and one API call. No Work IQ retry, licence or model-provider claim added; throttling/ACL/cursor/quality remain unverified. Updated LIVE_VALIDATION.md and RAG-PROVIDER-011 evidence text; gates pass.

### Documented — plugin isolation timeout excludes request-lock queue wait (2026-12-19)

### Fixed — plugin wall-clock timeout excludes request-lock queue wait (2026-12-19)

### Fixed — timeout-terminated plugin workers now close all pipe handles (2026-12-19)

### Fixed — architecture extension guidance reflects optional plugin isolation boundary (2026-12-19)

### Verified — Tauri scaffold offline release-profile build succeeds (2026-12-19)

### Fixed — README Tauri evidence row reflects fresh offline build and desktop verifier (2026-12-19)

### Verified — Tauri scaffold offline debug build produces native binary (2026-12-19)

### Fixed — refresh stale Tauri offline-build claims with fresh desktop verifier evidence (2026-12-19)

### Fixed — architecture review cancellation and idempotency risks reflect delivered controls (2026-12-19)

### Fixed — refresh remaining plugin-isolation statements in architecture review, gap map, roadmap and features (2026-12-19)

### Fixed — refresh stale provider capability matrix and encrypted-backup runbook claims (2026-12-19)

### Fixed — refresh stale security-review residual claims for encrypted backups, plugin isolation and SBOM evidence (2026-12-19)

### Fixed — compare capability probe now closes temporary providers (2026-12-19)

### Fixed — provider lifecycle cleanup for partial construction and preflight ownership (2026-12-19)

### Fixed — scorecard header reflects generated 8.48 weighted assessment (2026-12-19)

### Fixed — HTTP report export renders once through a bounded temporary file (2026-12-19)

- Replaced two-pass content-length calculation with one render to SpooledTemporaryFile; exact UTF-8 Content-Length and chunked body, size guard before headers. Python790 /11218. See Phase4.213.

### Fixed — execute_run now explicitly closes providers in a finally block (2026-12-19)

- Added Provider.close() no-op hook; execute_run closes all constructed providers (worker cleanup) on success/pause/cancel/exception. See Phase4.212.

### Fixed — plugin isolation timeout poisoning, UTF-8 pipes and parent-import boundary disclosure (2026-12-19)

- Requests serialized; timeout kills worker; explicit UTF-8; no provider-retaining pump closure. Docs disclose parent top-level import remains unconfined. See Phase4.211.

### Hardened — subprocess plugin worker timeout cleanup and request serialization (2026-12-19)

- SubprocessPluginProvider now serializes requests with an RLock, uses UTF-8 piped protocol streams, terminates timed-out workers, closes worker pipes after shutdown and rejects reuse after worker exit; worker reconfigures stdin/stdout UTF-8. Test covers timeout kill and reuse rejection. Full verification: 789 Python tests passed, 87.68% exact coverage over 11,198 statements (1,116 miss, 4,072 branch, 574 partial), Ruff clean; no change to live-blocked evidence items.

### Live validation — Work IQ permission path, filtered Graph probe and model-provider boundary (2026-12-19)

- Recorded a sanitized follow-up live probe: added delegated WorkIQAgent.Ask to the benchmark app registration with tenant-wide delegated grant; installed the declared optional mcp SDK in the local venv; Work IQ PKCE sign-in, MCP initialize/tools-list/retrieve schema validation succeeded, and the retrieve call returned typed isError text `The caller tenant does not have a billing policy configured for WorkIQ.` Copilot Retrieval recheck again returned HTTP 403 `Authorization Failed - User does not have valid license`; visible Copilot benefit SKU is suspended. Graph Search live probes succeeded for an unfiltered combined driveItem/listItem query (3 hits, 611.6 ms) and one canonical title filter (2 hits, moreResultsAvailable true, 488.6 ms).
- No live judge/generator model validation: no model-provider endpoint/key was configured and no Azure OpenAI resource exists; a plain-text `OK` response from a CLI-token probe was rejected as non-OpenAI evidence. Updated docs/LIVE_VALIDATION.md and registry descriptions for RAG-PROVIDER-003/008/011 and RAG-EVAL-016; those evidence items remain live_blocked pending licence/billing-policy/model endpoint and broader Microsoft validation. No production code or test-count change.

### Added — streamed HTML report rendering across HTTP and CLI (2026-12-19)

- Converted HTML f-string template to _iter_html literal/expression yields and iter_html_report bounded chunk splitter; render_html joins for compatibility. HTTP report?format=html and CLI report now stream HTML like Markdown/JSON/CSV, with existing security headers, cap/HEAD behavior and atomic temp-file writes preserved. Tests verify bounded HTML chunks and exact equivalence. Registry RAG-STORE-008 advanced to remediated for generator-based all-format report output; render_* compatibility wrappers and pre-template section helpers still materialize strings.
- Full verification: 788 Python tests passed, 87.66% exact coverage over 11,176 statements (1,115 miss, 4,062 branch, 573 partial), Ruff clean; weighted self-assessment 8.48/10 vs ≥9.4 target — not met.

### Added — streamed CSV reports and atomic chunked CLI export (2026-12-19)

- Added iter_csv_report(detail, chunk_chars) producing bounded CSV chunks while preserving formula-injection escaping/order; HTTP report?format=csv now pre-counts and streams text/csv with existing headers/413 behavior, render_csv joins for compatibility. CLI report command writes JSON/Markdown/CSV via atomic_write_text_chunks (temp file, fsync, atomic replace) with byte-count receipt; HTML remains whole renderer. Tests cover CSV chunk bounds/exact output/header, report API formats and CLI receipts. Registry RAG-STORE-008 remains partial only because HTML renderer materializes its full template string.
- Full verification: 787 Python tests passed, 88.83% exact coverage over 11,081 statements (963 miss, 4,054 branch, 570 partial), Ruff clean; weighted self-assessment 8.48/10 vs ≥9.4 target — not met.

### Added — incremental Markdown report rendering and HTTP streaming (2026-12-19)

- Converted Markdown report renderer to an incremental line generator (_iter_markdown / iter_markdown_report with bounded chunk_chars), preserving render_markdown output exactly. HTTP report?format=md/markdown pre-counts then streams bounded text/markdown chunks with existing 413/HEAD headers. Tests verify chunk bound, exact equality, invalid chunk size and existing API report formats. Registry RAG-STORE-008 remains partial: HTML/CSV renderers and CLI writers still materialize full strings.
- Full verification: 786 Python tests passed, 87.79% exact coverage over 11,036 statements (1,086 miss, 4,038 branch, 571 partial), Ruff clean; weighted self-assessment 8.48/10 vs ≥9.4 target — not met.

### Added — optional macOS OS sandbox for isolated provider plugin workers (2026-12-19)

- Extended opt-in plugin isolation with COPILOT_RAG_PLUGIN_OS_SANDBOX=1 on macOS: child worker launches through sandbox-exec deny-default profile (allow process/read/sysctl/mach-lookup, /dev/null writes), denying plugin filesystem writes and network access. Real child-process test proves allowed query runs while write and outbound socket attempts are denied by OS; child/process failure paths tested. Scope is macOS-only, sandbox-exec is deprecated platform tooling, reads remain allowed, Linux/Windows confinement absent; static source policy/pinning remain defense-in-depth. Registry RAG-PROVIDER-022 advanced to remediated within declared macOS scope.
- Full verification: 785 Python tests passed, 88.06% exact coverage over 11,004 statements (1,053 miss, 4,024 branch, 559 partial), Ruff clean; weighted self-assessment 8.48/10 vs ≥9.4 target — not met.

### Added — opt-in child-process execution for provider plugins (2026-12-19)

- Added plugin_worker.py/plugin_subprocess.py and registry integration for COPILOT_RAG_PLUGIN_ISOLATION=1: plugin factory/provider executes in a child Python process over line-delimited JSON RPC; typed startup/query/protocol/timeout errors, wall-clock allowance, stdout isolation, bounded stderr diagnostics and close/termination cleanup. Tests cover real child-process query, child runtime error, typed worker startup failure and proxy protocol errors. RAG-PROVIDER-022 remains partial: process separation is not an OS sandbox; filesystem/network privileges are inherited and static import policy is not confinement. Extra verification: expanded workspace encryption refusal/CLI tests cover malformed archives/WAL/symlinks and JSON roundtrip, restoring coverage headroom.
- Full verification: 784 Python tests passed, 87.78% exact coverage over 10,992 statements (1,082 miss, 4,020 branch, 568 partial), Ruff clean; weighted self-assessment 8.48/10 vs ≥9.4 target — not met.

### Added — optional pgvector PostgreSQL adapter, completing named vector-store adapter set (2026-12-19)

- Added providers/pgvector.py registered as built-in pgvector (custom-rag family): optional lazy psycopg driver, parameterized cosine-distance SQL over configured table/columns, deterministic hashing query vector dimensions, fixture and fake-driver tests, env-only DSN never leaked, fail-closed missing-driver/DSN/query/malformed/config contracts; no filters/pagination and no live PostgreSQL/pgvector verified. Provider definitions/count fixtures cover 14 built-ins.
- Registry RAG-PROVIDER-030 advanced to remediated for fixture-tested integration adapters across OpenSearch, Elasticsearch-compatible, Qdrant, Weaviate, Chroma and pgvector stores; live service validation and filter mapping remain out of scope.
- Full verification: 780 Python tests passed, 88.08% exact coverage over 10,836 statements (1,034 miss, 3,988 branch, 549 partial), Ruff clean; weighted self-assessment 8.48/10 vs ≥9.4 target — not met.

### Added — Chroma v2 REST retrieval adapter (2026-12-19)

- Added providers/chroma.py registered as built-in chroma-rest (custom-rag family): public HTTPS validation, tenant/database/collection identifiers, deterministic local hashing query embedding dimensions, live lookup of collection id then POST query to UUID endpoint, fixture/injected transport, documents+metadatas+distances normalization→1-distance provider score, env bearer token, fail-closed malformed/config/auth contracts; no filters/pagination or live Chroma verified. Fixture and injected live-transport tests cover collection lookup/query URL, dimensions, secret non-disclosure and config validation; provider-definition/count fixtures updated to 13 built-ins. Registry RAG-PROVIDER-030 remains partial: OpenSearch/Elasticsearch, Qdrant, Weaviate and Chroma covered; only pgvector remains absent.
- Full verification: 777 Python tests passed, 87.82% exact coverage over 10,739 statements (1,051 miss, 3,954 branch, 556 partial), Ruff clean; weighted self-assessment 8.45/10 vs ≥9.4 target — not met.

### Added — expanded encrypted-backup malformed/config/CLI verification (2026-12-19)

- Added encrypted-archive refusal tests for destination inside existing/source, active WAL/SHM files, symlinks, bad header, trailing data and truncated final records, plus CLI backup-encrypt/restore-decrypt JSON roundtrip and missing-key failures. No production-code change; workspace_encryption coverage increased and overall exact coverage remains safely above enforced floor. Registry RAG-SEC-017 remains partial only for in-place/live encryption.
- Full verification: 774 Python tests passed, 87.78% exact coverage over 10,625 statements (1,048 miss, 3,910 branch, 546 partial), Ruff clean; weighted self-assessment 8.44/10 vs ≥9.4 target — not met.

### Added — Weaviate GraphQL nearVector retrieval adapter (2026-12-19)

- Added providers/weaviate.py registered as built-in weaviate-rest (custom-rag family): nearVector GraphQL query using deterministic local hashing embeddings, property mapping (id/title/content/url), `_additional.id` fallback and distance→1-distance provider score, public-HTTPS validation, env bearer token, fixture/injected transport, fail-closed malformed/config contracts; no filters/pagination or live Weaviate verified. Fixture tests and provider-definition/count fixtures updated to 12 built-ins. Registry RAG-PROVIDER-030 remains partial: OpenSearch/Elasticsearch, Qdrant and Weaviate covered; Chroma and pgvector remain absent.
- Full verification: 772 Python tests passed, 87.51% exact coverage over 10,625 statements (1,073 miss, 3,910 branch, 550 partial), Ruff clean; weighted self-assessment 8.44/10 vs ≥9.4 target — not met.

### Added — Qdrant REST vector-search adapter (2026-12-19)

- Added providers/qdrant.py registered as built-in qdrant-rest (custom-rag family): points/query with deterministic hashing query embedding (configurable dimensions) and payload field mapping, public-HTTPS endpoint validation, bearer env auth, fixture/injected transport, provider-order score normalization, fail-closed fixture/malformed/config contracts; no filter/pagination or live cluster verified. Fixture tests and provider-definition/count fixtures updated to 11 built-ins. Registry RAG-PROVIDER-030 remains partial: OpenSearch/Elasticsearch and Qdrant covered; Weaviate, Chroma and pgvector remain absent.
- Full verification: 770 Python tests passed, 87.92% exact coverage over 10,519 statements (1,024 miss, 3,868 branch, 530 partial), Ruff clean; weighted self-assessment 8.43/10 vs ≥9.4 target — not met.

### Added — OpenSearch/Elasticsearch-compatible REST retrieval adapter (2026-12-19)

- Added `providers/opensearch.py` registered as built-in `opensearch-rest` (custom-rag family): public HTTPS endpoint validation, lowercase index + safe field mapping, bearer env token, `_search` multi_match request, fixture/injected transport, provider-order hits with `_score`, declared limitations (no filters/pagination, no live cluster verified). Fixture tests cover normalization/order/score/cost/diagnostics, missing fixture, malformed response, invalid config, endpoint SSRF rejection and provider definitions; provider-count fixtures updated to 10.
- Registry RAG-PROVIDER-030 advanced to partial: OpenSearch/Elasticsearch covered; Qdrant, Weaviate, Chroma and pgvector remain absent. Full verification: 768 Python tests passed, 87.75% exact coverage over 10,411 statements (1,033 miss, 3,824 branch, 533 partial), Ruff clean; weighted self-assessment 8.42/10 vs ≥9.4 target — not met.

### Added — complete local implementation integration map against reviewed evaluation tools (2026-12-19)

- Extended docs/research/COMPETITIVE_ANALYSIS.md with an implementation integration map linking every cited competitor/adjacent category (Ragas/DeepEval/TruLens, Phoenix/LangSmith, BEIR/trec_eval, provider signals, Qdrant/FAISS/Chroma, SentenceTransformers, OTel/OpenInference and security/release infrastructure) to current local code, tests and evidence with explicit non-claims; bounded to the already-cited 2026-12-19 spot-check without new external fetch or competitor runs. Registry RAG-ARCH-017 advanced to remediated for local refresh/integration-map scope; full fresh refresh of historical Phase0 docs and external product validation remain outside it.
- No Python/UI code changes this round; verification remains 766 Python tests, 88.04% exact coverage over 10,316 statements, 118 UI tests, 60 warnings/Ruff clean; weighted self-assessment 8.40/10 vs ≥9.4 target — not met.

### Added — opt-in static source policy for provider plugins (2026-12-19)

- Added `providers/plugin_policy.py` and registry integration: with `COPILOT_RAG_PLUGIN_CONFINEMENT=1` plugin source is AST checked before import against an allowlist of pure modules/copilot types; non-allowlisted imports, relative imports and common dynamic-escape calls (`__import__`, eval, exec, compile, open, input, breakpoint) fail closed and provenance records confinement when enabled. Tests cover safe/unsafe policies, syntax errors and opt-in env. Explicit limitation: static review is not an OS sandbox/subprocess confinement; RAG-PROVIDER-022 remains partial.
- Full verification: 766 Python tests passed, 88.04% exact coverage over 10,316 statements (996 miss, 3,786 branch, 519 partial), Ruff clean; weighted self-assessment unchanged 8.40/10 vs ≥9.4 target — not met.

### Added — optional AES-256-GCM encrypted stopped-workspace backups (2026-12-19)

- Added workspace_encryption.py and CLI backup-encrypt/restore-decrypt: stopped workspace directories stream through tar into chunked AES-256-GCM archive with scrypt-derived key, random salt/nonces, chunk-index AAD and authenticated EOF; restore refuses existing destination and uses safe tar filter, detects wrong passphrase/tampering. Env-only passphrase never printed; refuses active SQLite WAL/SHM and symlinks. Tests cover multi-chunk roundtrip/integrity, ciphertext opacity, wrong passphrase, tamper and config refusals. Registry RAG-SEC-017 advanced to partial only: live SQLite/provider files remain plaintext at rest; this protects stopped backups/exports.
- Full verification: 764 Python tests passed, 87.83% exact coverage over 10,276 statements (1,015 miss, 3,764 branch, 524 partial), Ruff clean; weighted self-assessment 8.40/10 vs ≥9.4 target — not met.

### Added — optional offline digest pinning for sentence-transformers embeddings (2026-12-19)

- Extended SentenceTransformerEmbedder with optional `embedding_model_path` + `embedding_model_sha256`: deterministic SHA-256 over sorted relative paths and file contents (excluding `model_digest.sha256`, rejecting symlinks), fail-closed mismatch/config errors, local path loaded with `local_files_only=true` to prevent network model download, and retriever settings forwarding. Fake module test covers digest/offline kwarg/encode/tamper/config validation. Registry RAG-PROVIDER-020 remains partial: actual sentence-transformers weights/runtime/cold-start/quality are still unverified locally; code/digest path is now covered.
- Full verification: 763 Python tests passed, 88.16% exact coverage over 10,126 statements (972 miss, 3,722 branch, 508 partial), Ruff clean; weighted self-assessment 8.40/10 vs ≥9.4 target — not met.

### Added — streaming JSON report rendering over authenticated HTTP downloads (2026-12-19)

- Added `reporting.iter_json_report` using `JSONEncoder.iterencode` with bounded <=65,536-char chunks; oversized encoder tokens are split, newline emitted separately and `render_json` is now `join(iter_json_report)`. HTTP report?format=json pre-counts UTF-8 bytes from the iterator (retaining 413/Content-Length semantics/HEAD) then streams chunks via `_send_text_stream` without materializing the full JSON string; Markdown/HTML/CLI remain whole-string. Tests verify chunk bounds, exact output equality, JSON parsing and invalid chunk size; existing report/API tests pass. Registry RAG-STORE-008 remains partial because Markdown/HTML/CLI rendering is not yet streaming.
- Full verification: 762 Python tests passed, 87.94% exact coverage over 10,099 statements (993 miss, 3,706 branch, 510 partial), Ruff clean; weighted self-assessment 8.39/10 vs ≥9.4 target — not met.

### Added — broader normalized tokenizer control-delimiter hardening (2026-12-19)

- Extended shared pre-send guard for judge and generator payloads: added Mistral/instruction/tool delimiters, sentencepiece/control tokens (EOT/BOS/EOS/PAD/UNK/MASK/FILL/FILL_ME/s tags) and reserved/unused placeholders; detection normalizes NFKC and strips Unicode format controls (zero-width/BOM) before matching. Rejects rather than strips and still fails closed before transport. Tests cover fullwidth/zero-width obfuscation, broader forms, nested fields, benign ASCII angle text and existing transport-free paths; docs state residual unseen-tokenizer risk without claiming universal proof. Registry RAG-EVAL-020 advanced to remediated for bounded known-family hardening.
- Full verification: 761 Python tests passed, 87.91% exact coverage over 10,057 statements (992 miss, 3,684 branch, 507 partial), Ruff clean; weighted self-assessment unchanged 8.38/10 vs ≥9.4 target — not met.

### Added — cooperative server-side cancellation for long-running LLM generation and judge requests (2026-12-19)

- Added `LLMRequestRegistry` (request-id validation, 32-active cap, duplicate conflict, finish cleanup, cancel_all on server close) and authenticated `POST /api/llm-requests/{request_id}/cancel`. LLM generation and judge API payloads accept optional `request_id`; handlers execute inside `cancellation_scope(token)` so the existing token-aware HTTP transport aborts sockets/read waits cooperatively. Cancelled work returns 409 `LLM_REQUEST_CANCELLED`, does not save partial judge output, and clears the active registry in `finally`. Concurrent API test verifies generation waits on token, cancel endpoint returns 200, worker ends 409 and registry empties; unit tests cover registry validation/wakeup/cleanup.
- Evaluation Lab sends unique request_id on LLM generation/judge calls; Stop waiting captures active ids, aborts fetch and issues server cancellation (best effort, ignoring finished requests). UI tests updated request payload expectations; 118 tests pass/typecheck/build pass. Registry RAG-UX-013 advanced to remediated for progress + cooperatively cancellable requests; cancellation is best effort (response may complete while finalizing/saving), progress is elapsed not server percentage and no partial-output recovery is claimed.
- Full verification: 760 Python tests passed, 87.91% exact coverage over 10,053 statements (992 miss, 3,684 branch, 507 partial), Ruff clean; weighted self-assessment 8.38/10 vs ≥9.4 target — not met.

### Added — in-app human adjudication/annotation interface for stored judge estimates (2026-12-19)

- Evaluation Lab's Stored LLM-judge estimates now include an explicit opt-in Human adjudication and annotation panel backed by GET/POST `/api/judge-evaluations/{id}/overrides`. It loads append-only original/effective per-query metrics, reviewer/decision, history and limitations; form supports query selection, locally asserted reviewer id, confirm or override decision, optional human faithfulness/answer_relevance only on override, required rationale. Append refreshes report and discloses that original judge estimates are unchanged and annotations are not consensus truth. Added client methods/types and UI regression (118 Vitest tests across 18 files; typecheck/build pass). Registry RAG-EVAL-017 advanced to remediated for local annotation UI/audit trail; human calibration data remains RAG-EVAL-010 external.
- Python verification unchanged this round: 757 tests, 87.93% exact coverage over 9,975 statements; weighted self-assessment 8.34/10 vs ≥9.4 target — not met.

### Added — incremental bounded rendering for large corpus and query tables (2026-12-19)

- Dataset corpus and RunDashboard query explorer now render at most 100 rows initially from filtered results, show rendered/total counts, and offer explicit "Show 100 more" controls instead of mounting every row; dataset search resets the window to 100, query filters reset their window. DatasetDetail test covers 250 documents: initial 100/250, load to 200 and 250, control removal at exhaustion, search reset to 10/10 then reset to 100/250. All 117 Vitest tests, TypeScript typecheck and production Vite build pass. Registry RAG-UX-023 advanced to remediated for bounded incremental rendering; fixed window size is not profiling-derived virtualization or a performance SLA.
- Full verification: 757 Python tests pass (87.93% exact coverage over 9,975 statements); 117 UI tests across 18 files pass; UI typecheck/build pass; Ruff clean; weighted self-assessment 8.33/10 vs ≥9.4 target — not met.

### Added — seeded bootstrap uncertainty for uncalibrated judge metrics and agreement (2026-12-19)

- Extended `summarize_judge_evaluations` with deterministic seeded 95% percentile bootstrap CIs for agreement means (claim-verdict agreement, answer-relevance ordinal agreement and Fleiss kappa when defined), resampling evaluated answers rather than correlated repeats. Single/empty samples leave bounds null. Metrics retain existing query-level CIs. Added explicit uncalibrated uncertainty metadata: method, samples, 95% level, `calibrated_confidence_or_probability=false`, `human_calibration_performed=false`, `small_sample_warning` under five answers and a note that intervals describe sampling variability, not truth probability/inter-human agreement. Tests verify determinism, interval bounds and undefined single-answer behavior; methodology doc explains scope. Registry RAG-EVAL-015 advanced to remediated for empirical uncalibrated uncertainty; human-calibrated confidence remains RAG-EVAL-010 external.
- Full verification: 757 Python tests passed, 87.93% exact coverage over 9,975 statements (984 miss, 3,656 branch, 499 partial), Ruff clean; weighted self-assessment 8.31/10 vs ≥9.4 target — not met.

### Added — optional shared-key HMAC attestation for declared index snapshot metadata (2026-12-19)

- Added `index_attestation.py` and CLI `snapshot-sign` / `snapshot-verify`: canonical HMAC-SHA256 over purpose + provider_id + snapshot_id + snapshot_sha256 with >=32-byte key read only from an environment variable and never printed; verification uses constant-time comparison and rejects malformed/mismatched metadata. ProviderConfig accepts optional `index_snapshot_signature` (`hmac-sha256:<64hex>`) only alongside paired snapshot fields; API parsing and config_public/report disclosures propagate presence while explicitly labeling it shared-key supplied, not independent or provider-identity verified. Preflight/cross-run comparability unchanged. Tests cover key/provider/id/digest binding, malformed inputs, model constraints, summary limitations and CLI sign/verify/reject. Registry RAG-DATASET-020 advanced to remediated for optional locally verifiable attestation metadata; public-key provider identity attestation and freezing remote index state remain external.
- Full verification: 755 Python tests passed, 87.88% exact coverage over 9,970 statements (987 miss, 3,656 branch, 502 partial), Ruff clean; weighted self-assessment 8.28/10 vs ≥9.4 target — not met.

### Added — bounded multi-cycle SQLite contention soak evidence (2026-12-19)

- Added `scripts/sqlite_soak_probe.py`, repeating complete contention probes in independent temporary workspaces and checking writer/reader counts, integrity, WAL, payload/item roundtrips, worker errors and live threads each cycle; preserves machine-specific per-cycle latency summaries. Max workload 7-cycle run: 19.058s, 5,600/5,600 completed writer runs, 4,238 reader snapshots, zero failures/alive threads/errors, writer p95 69.0–104.1ms and reader p95 75.6–101.9ms per cycle (docs/audit/SQLITE_SOAK_2026-12-19.json). Added wrapper aggregation/failure tests.
- Registry: RAG-STORE-010 advanced to remediated within bounded same-host sustained-contention scope; production SLA, cross-host/network-filesystem, power-loss and crash-recovery qualification are not claimed. Full verification: 752 Python tests passed, 87.94% exact coverage over 9,904 statements (975 miss, 3,634 branch, 498 partial), Ruff clean; weighted self-assessment 8.26/10 vs ≥9.4 target — not met.

### Added — controlled judge evidence-order, claim-position and prompt-variant perturbations (2026-12-19)

- Added `JudgeModelConfig.prompt_variant` (`standard` default / `strict` conservative system instructions, same output schema and parser). `_judge_messages` records exact prompt SHA-256 and reversed claim arrays when requested; persisted judge provenance records `evaluator.prompt.prompt_variant` and `answer_order` (default `original`); judge ensemble identities expose both variant/digest and `distinct_prompt_variants`.
- Added CLI flags `--prompt-variant` and `--reverse-answer-order` (alongside existing `--reverse-evidence-order`), and authenticated judge API fields `prompt_variant`, `answer_order`, `evidence_order` with value validation. Tests verify equivalent payload aside from system identity, payload claim reversal, config validation, ensemble identity and defaults unchanged. These remain controlled perturbation probes only, not calibrated/live sensitivity studies.
- Registry: RAG-EVAL-014 advanced to remediated. Full verification: 751 Python tests passed, 87.86% exact coverage over 9,904 statements (983 miss, 3,634 branch, 498 partial), Ruff clean; weighted self-assessment 8.24/10 vs ≥9.4 target — not met.

### Fixed — cooperative cancellation interrupts blocked TCP connect (2026-12-19)

- Cancellable socket-creation loop registers socket abort before connect; blocked-connect regression. DNS resolution remains uninterruptible. Python747/88% (87.90)/9,890. See Phase4.210.

### Added — authenticated read-only multi-judge disagreement API (2026-12-19)

- Added `GET /api/runs/{run_id}/judge-ensemble?evaluation_ids=ID1,ID2`: requires at least two unique stored judge evaluation ids belonging to that run (404 otherwise; malformed/ambiguous contexts 400), normalizes older stored identity fields, and returns the descriptive disagreement summary (metric spread/disagreement, claim modal disagreement, distinct models/prompts, repeat statuses) without majority consensus, network calls or mutation. Tests cover API valid context, invalid id count and missing run. RAG-EVAL-013 advanced to remediated for CLI/API inspection; no in-app panel is claimed.
- Full verification: 747 Python tests passed, 88.13% exact coverage over 9,890 statements (956 miss, 3,626 branch, 487 partial), Ruff clean; weighted self-assessment 8.23/10 vs ≥9.4 target — not met.

### Added — bounded coverage-guided parser fuzzing with line-tracing feedback (2026-12-19)

- Added `scripts/coverage_guided_fuzz.py`: traces executed Python lines in the judge and answer-generation parsers plus accepted/rejected outcome signatures; inputs that add coverage or new signatures seed the corpus. Determininistic 400-iteration campaign at seed 20261219 grew parser line coverage 61→63 (+2 new lines), kept a 9-entry corpus and produced 1 judge accepted/399 typed rejections, 8 generator accepted/392 typed rejections, 0 unexpected exceptions (docs/audit/GUIDED_FUZZ_CAMPAIGN_2026-12-19.json). `tests/test_coverage_guided_fuzz.py` verifies deterministic feedback stats and zero exceptions. Scope is parser line tracing only, not whole-project branch coverage or sanitizer fuzzing.
- Registry: RAG-ARCH-013 advanced to remediated (bounded metric mutation + parser line-guided fuzzing). Full verification: 745 Python tests passed, 87.90% exact coverage (976 miss, 3,604 branch, 489 partial), Ruff clean; weighted self-assessment 8.21/10 vs ≥9.4 target — not met.

### Added — bounded AST mutation probe over retrieval metrics with survivor-guided regression (2026-12-19)

- Added `scripts/mutation_probe.py`: generates deterministic arithmetic/comparison/boolean operator mutants from `metrics.py` (48 candidates), selects a rule-stratified sample of 16, compiles each in a temporary package copy and runs focused metric tests. Initial run killed 15 and exposed one real test gap (`and`→`or` in `failed_query_evaluation` error-shape check); added a code-only-error regression to `tests/test_metrics.py`, after which rerun killed 16/16 (score 1.0, zero timeouts). Evidence: `docs/audit/MUTATION_PROBE_2026-12-19.json`; helper test covers deterministic mutant generation/application.
- RAG-ARCH-013 remains partial: bounded metric mutation testing now exists alongside parser fuzz contracts, but whole-project mutation testing and coverage-guided/feedback-driven fuzzing remain absent. Full verification: 744 Python tests passed, 87.90% exact coverage (976 miss, 3,604 branch, 489 partial), Ruff clean; weighted self-assessment 8.20/10 vs ≥9.4 target — not met.

### Docs — Phase 4.209 integrated verification: snapshot/review/plugin/workflow hardening and Node SBOM scope (2026-12-19)

- Cross-run index snapshot gate, review POST idempotency and after validation, plugin source pinning, evaluation workflow, required-fact lexical coverage; Node SBOM inventory-only wording. Python742/88% (87.88)/9840.

### Added — optional human-authored required-fact lexical coverage for answers (2026-12-19)

- Added optional Query.required_facts (trimmed, duplicate/blank/unreadable/max-length validated, max 100) and deterministic `required_fact_coverage`: share of supplied facts whose normalized contiguous token sequence appears in answer text; undefined without facts, abstained answers score 0 when facts exist. Diagnostics include required_facts_total/matched; API/CLI/summary/workflow propagate automatically.
- Explicitly lexical phrase presence, not semantic completeness: negation is ignored, paraphrases may miss, and no human calibration or semantic truth is claimed. Tests cover partial coverage, abstention, undefined/no-facts, negation limitation, and invalid/duplicate facts. RAG-EVAL-012 advanced to remediated within this scoped metric; human rubric/semantic study remains external.
- Verification: 742 Python tests passed, 87.87% exact coverage over 9,840 statements (978 miss, 3,604 branch, 489 partial), Ruff clean; weighted self-assessment 8.19/10 vs ≥9.4 target — not met.

### Added — read-only end-to-end evaluation workflow CLI/API (2026-12-19)

- Added `evaluation-workflow RUN_ID --provider ID [--answers-sha256] [--json]` and authenticated `GET /api/runs/{run_id}/evaluation-workflow?provider_id=...` joining stored retrieval metrics/latency/throughput/cost, answer artifact/producer, deterministic answer/citation checks, and uncalibrated judge estimates with usage-token coverage and append-only human-annotation counts. Multiple answer hashes require explicit selection; unknown provider/hash and nonterminal runs fail closed. Stages remain separate with no composite score; unrecorded generation/judge monetary costs stay null. Tests cover stage joining, ambiguity, usage completeness, missing stages, CLI and API; no live generation/judge call or dedicated UI workflow.
- Registry: RAG-EVAL-022 advanced to remediated. Verification: 740 Python passed, 87.82% exact coverage over 9,815 statements (979 miss, 3,592 branch, 490 partial), Ruff clean; weighted self-assessment 8.18/10 vs ≥9.4 target — not met.

### Docs — Node SBOM scope clarified as inventory-only without dependency edges (2026-12-19)

- Generator now emits explicit scope and dependency-edges properties instead of implying a graph; distribution artifact test asserts the disclosure.

### Added — append-only human judge override ledger, schema v5, CLI and API (2026-12-19)

- Added `JudgeOverride` plus SQLite schema v5 `judge_overrides` table and additive v1–v4 migrations (existing runs unchanged). CLI `judge-override`/`judge-overrides` and authenticated `GET/POST /api/judge-evaluations/{id}/overrides` append confirm/override records (POST idempotency supported) without ever mutating stored judge evaluations. Records snapshot original metrics/evaluation identity, reviewer/rationale, optional finite human faithfulness/answer_relevance (0–1) and timestamp. Confirm forbids replacement scores; override requires at least one score; rationale required. Annotated report preserves originals, applies only the latest record per query to effective estimates, keeps full history and discloses that annotations are not consensus truth and reviewer identity is locally asserted. No UI; UI remains open under RAG-EVAL-017.
- Registry: RAG-EVAL-021 advanced to remediated. Verification: 737 Python passed, 87.82% exact coverage over 9,725 statements (968 miss, 3,556 branch, 488 partial), Ruff clean; weighted self-assessment 8.17/10 vs ≥9.4 target — not met.

### Hardened — opt-in plugin source pinning, cross-run snapshot comparison and review idempotency (2026-12-19)

- Provider plugins: added optional `COPILOT_RAG_PROVIDER_PLUGIN_SHA256` pre-import source pinning. When set, every requested module requires a unique lowercase SHA-256 pin; malformed/missing/unrequested pins, invalid module names, unreadable/namespace modules, hash mismatch or mismatched cached provenance fail closed before import. Verified source digest/origin/integrity is exposed in provider definitions (`sha256-pinned`/`unpinned-trusted`); this is integrity pinning, not runtime sandboxing (RAG-PROVIDER-022 remains partial). Tests cover pinned provenance and all rejection gates. RAG-SEC-023 advanced to remediated.
- Cross-run comparisons now include `cross_run_index_snapshot` (warning/blocks_ranking): live providers declaring conflicting or partial index snapshot identity are not comparable; local/non-live and undeclared-snapshot legacy runs remain explicitly limited without false failure. Dataset review POST now supports Idempotency-Key replay (2xx completion) and rejects `after` payloads on non-edit actions without recording.
- Verification: 732 Python tests passed, 87.73% exact coverage over 9,586 statements (displayed 88%; threshold 87.5 passed), Ruff clean; weighted self-assessment 8.15/10 vs ≥9.4 target — not met.

### Verified — offline Tauri scaffold build/tests and enforced Python coverage floor (2026-12-19)

- Offline Cargo cache was available in this environment: `cargo check --offline`, `cargo test --offline` (loopback HTTP-only URL validation test passed), `cargo build --offline` in `apps/desktop/src-tauri`, and `node scripts/verify-desktop.mjs` (launcher loopback validation, env-only handoff and cleanup tests) all passed. RAG-ARCH-004 advanced to remediated for the local scaffold/development launcher only; bundled runtime, installer/signing/notarization, updater and clean-VM evidence remain open under RAG-ARCH-005.
- Added coverage enforcement to `scripts/run-python-tests.mjs` and the CI Python test command: `--cov=copilot_rag_benchmark --cov-report=term --cov-fail-under=87.5`. Local runner passed with exact total coverage 87.63% (displayed 88%, 728 tests). Hosted CI execution was not independently observed. RAG-ARCH-012 advanced to remediated.
- Registry/docs refreshed: within-scorecard dimensions updated (verified 109, remediated 71, hardened 5; weighted 8.14/10 vs ≥9.4 target — not met).

### Added — declarative custom REST / OpenAI-compatible retrieval adapter (2026-12-19)

- Added built-in `custom-rest` adapter: generic POST/GET or `openai-compatible` POST (`model`/`input`/`top_k`), explicit safe query/top and nested response field mapping, optional env-backed auth header, fixture mode, shared transport timeout/body/cancellation and 429 Retry-After handling, typed malformed-payload/id failures and fail-closed filters/pagination. Live endpoints require plain HTTPS and reject credentials/fragments, local/internal hostnames and private/loopback/link-local/reserved resolutions; egress controls still advised against DNS rebinding. No live external service was exercised.
- Added 15 adapter tests; built-in provider count is now 9. Registry: RAG-PROVIDER-028 advanced to remediated. Full verification: 728 Python passed, 88% over 9,494 statements (961 miss, 3,454 branch, 477 partial), Ruff clean; weighted self-assessment 8.12/10 vs ≥9.4 target — not met.

### Added — built-in Azure AI Search REST adapter with SSRF/auth/normalization tests (2026-12-19)

- Added `azure-ai-search` built-in key (`providers/azure_search.py`) with configured endpoint/index/API version/query type and safe field/API-key-env mapping. Live requests POST only to plain HTTPS `*.search.windows.net` origins, send `api-key` from a named env var without logging/storing it, share timeout/cancellation/body caps and Retry-After error mapping, preserve returned order and optional finite scores, and fail closed on metadata filters or malformed payloads. Semantic top caps at 50; simple/full at 1000; pricing unknown; fixtures validate payload shape only; no live Azure service was verified.
- Added 13 focused adapter tests; updated built-in provider counts to 8. Registry: RAG-PROVIDER-029 advanced to remediated. Full verification: 713 Python passed, 88% over 9,317 statements (928 miss, 3,382 branch, 467 partial), Ruff clean; weighted self-assessment 8.10/10 vs ≥9.4 target — not met.

### Added — optional HMAC experiment-manifest signing and verification (2026-12-19)

- `experiment-export --sign --signing-key-env NAME` attaches HMAC-SHA256 over canonical manifest content; keys are read only from the named environment variable, must be at least 32 UTF-8 bytes, and are never serialized. Content `manifest_sha256` excludes signature metadata so unsigned and signed forms bind the same content.
- `experiment-verify PATH [--require-signed]` validates schema/content digest/signature kind/key/constant-time HMAC and fails closed (exit 2) on tamper, stale rehash, wrong/missing key or missing required signature. HMAC is shared-key authentication, not public-key identity or trusted timestamp; independent attestation remains external.
- Registry: RAG-STORE-013 advanced to remediated. Full verification: 700 Python passed, 88% over 9,214 statements (934 miss, 3,342 branch, 466 partial), Ruff clean; weighted self-assessment 8.07/10 vs ≥9.4 target — not met.


### Added — deterministic Node SBOM and collected third-party licence/notice texts (2026-12-19)

- Added `scripts/generate_node_sbom.py` producing CycloneDX 1.5 `docs/audit/sboms/node-20.cdx.json` (292 npm components, unique bom-refs/purls, deterministic serial, protocol evidence properties; no package integrity hashes or signature claimed).
- Added `scripts/generate_licence_bundles.py` producing `THIRD_PARTY_LICENSES.txt` and `docs/audit/licenses/LICENSE_BUNDLE_2026-12-19.json`: 306 third-party package versions / 317 full root or packaged licence/notice files with SHA-256, 1,057,262 bytes, excluding the first-party project. Eight Node packages ship no root licence text and are explicitly listed unresolved; optional Python extras, legal review, upstream integrity and signing are not claimed.
- Updated `THIRD_PARTY_NOTICES.md` to link the companion bundle and explicit limits. Registry: RAG-SEC-016 and RAG-ARCH-015 advanced to remediated (honest limits retained). Full Python verification: 698 passed, 88% over 9,141 statements (932 miss, 3,306 branch, 459 partial), Ruff clean; weighted self-assessment 8.05/10 vs ≥9.4 target — not met.


### Fixed — duplicate index_snapshot comparability check removed; final verification at 696 Python tests / 9,141 statements (2026-12-19)

- Removed duplicated evaluate_comparability index_snapshot block; retained intended check. Fresh counts: 696 passed, 88% / 9,141 (miss 925, branch 3,306, partial 460). See Phase4.208.

### Added — advanced synthetic profile and declared index-snapshot comparability (2026-12-19)

- Added opt-in `include_advanced` / `--advanced` synthetic challenge profile: adversarial untrusted-injection note, effective-date policy transition, counterfactual EU/US pair and explicitly unanswerable query with only zero-grade qrels. Default 52 documents / 27 queries / 99 judgments and hashes remain unchanged.
- Added paired caller-declared `index_snapshot_id` and SHA-256 `index_snapshot_sha256` on ProviderConfig, public config and Markdown/HTML/RunDashboard display, with preflight/cross-run mismatch blocking. These remain declared provenance, not cryptographic remote attestation.
- Registry: RAG-DATASET-017 advanced to remediated; RAG-DATASET-020 remains honestly partial with snapshot provenance progress. Fresh verification: 696 Python passed, 88% statement/branch coverage over 9,141 statements; Ruff clean; UI 116/18, typecheck and full Python+UI suites passed. Weighted quality self-assessment 8.02/10 vs ≥9.4 target — not met.


### Docs — correct verified Python counts after integrated cancellation/throttling/review-ledger work (2026-12-19)

- 695 passed, 85% over 9,112 statements (miss 1,087; branch 3,294; partial 545); see Phase4.207.

### Added — append-only human review queue and annotation history (2026-12-19)

- Added `AnnotationReview` ledger and SQLite schema v4 `annotation_reviews` (additive v1/v2/v3→v4 migrations preserving runs). Every review records dataset version/content hash, query/judgment target identity and target hash, reviewer, action accept/edit/reject, rationale, before payload, validated proposed edited payload and timestamp; prior rows are immutable.
- Added `datasets review-queue`, `review-record`, `review-history` CLI commands and authenticated `/api/datasets/{id}/review-queue`, `/review-history`, `POST /reviews` endpoints. Queue status is bound to current content/target hashes; editing dataset content resets prior decisions to pending. Edit/reject require rationale; edits validate models and forbid identity changes; immutable dataset files are never silently mutated.
- Registry: RAG-DATASET-015 and RAG-DATASET-018 moved from missing to remediated. Tests: 694 Python passed; coverage 88% over 9,105 statements; weighted quality assessment **8.00/10 vs ≥9.4 target — not met**. UI and Playwright unchanged from prior checkpoint.


### Changed — MoSCoW completion round: transport cancellation, adaptive throttling, dataset diagnostics (2026-12-19)

- **Total-deadline HTTP/transport hardening:** added an absolute per-request watchdog and deadline-aware HTTP/HTTPS connection classes so slow/dripping headers or bodies cannot outlive the request budget; preserved 16 MiB body cap, remaining-budget socket timeouts and HTTP-date Retry-After. OS DNS resolution inherits the platform resolver.
- **Cooperative in-flight cancellation:** added `CancellationToken` and a context-propagated cancellation scope. Runner cancel interrupts blocking header/body reads through socket shutdown (including a duplicated response descriptor for body reads), returns `REQUEST_CANCELLED` without counting cancelled calls as provider failures, and atomically finalizes unfinished items as cancelled while completed evidence stays intact. Custom providers can use `current_cancellation()`.
- **Adaptive per-provider concurrency:** added an AIMD in-flight limiter (`throttling.py`): rate-limit errors halve only that provider's new-work allowance (floor 1); healthy streaks restore it to global concurrency. Durable capacity-aware `claim_items` skips capped providers without blocking other providers.
- **Dataset diagnostics:** validation now warns/errors on expected answers without positive qrels, supporting-evidence unknown/inaccessible/duplicate documents, undeclared language values, duplicate normalized titles, and reports unjudged documents and binary-only grade distributions.
- **Registry/docs:** RAG-PROVIDER-025, RAG-RUNNER-012, RAG-RUNNER-013 and RAG-DATASET-008 advanced to remediated. Weighted quality assessment **7.97/10 vs ≥9.4 target — not met**. Measured: **687 Python tests passed**, **88%** statement/branch coverage over 8,877 statements (baseline 83%); Ruff clean; UI remains 116 tests / 18 files and 8 Playwright tests from the prior checkpoint (UI code unchanged this round).


### Fixed — second review: budget-neutral evidence reversal, ensemble counts, live-region/abort copy, stale UX state and docs (2026-12-19)

- Reversed evidence reuses exact bounded excerpt set; context_policy conditional. Per-query claims_compared sums to top-level. aria-hidden ticker + static status; judge abort says server may save evaluation; reset stale abort state. Counts Python675. See Phase4.206.

### Added — judge-ensemble identities expose evidence_order provenance (2026-12-19)

- Ranked/reversed perturbation comparisons are self-describing via identities; test/docs updated. See Phase4.205.

### Docs — correct stale UX-13 progress/cancel and UX-14 responsive-a11y audit claims (2026-12-19)

- UX audit and LLM generation docs now describe elapsed/client stop-waiting/beforeunload and tablet/mobile axe; open manual limits stay. See Phase4.204.

### Added — beforeunload warning during pending long LLM requests (2026-12-19)

- preventDefault while pending, cleanup after abort; SPA navigation/server cancellation still open. See Phase4.203.

### Docs — dated official-docs competitive spot-check for five sources; RAG-ARCH-017 partial (2026-12-19)

- Ragas, DeepEval, Phoenix, LangSmith, Foundry visible facts + limits; no parity claim. See Phase4.202.

### Added — DeepSeek-style full-width control-delimiter guard and tokenizer-hardening limits doc (2026-12-19)

- Shared known-family guard extends to <｜...｜>; nested-field test. RAG-EVAL-020 partial. Python673. See Phase4.201.

### Added — opt-in reversed evidence-order perturbation for judge evaluations (2026-12-19)

- evidence_order provenance + validated judge_answers_for_run option; CLI --reverse-evidence-order; reversal request tests. RAG-EVAL-014 partial. Python672. See Phase4.200.

### Tests — judge-creation cancel-waiting path now covered by pending UI test (2026-12-19)

- AbortSignal, neutral stopped notice, server caveat, no duplicate call. UI116/18. See Phase4.199.

### Added — client-side abort/cancel-waiting for pending LLM generation and judge requests (2026-12-19)

- Per-request AbortSignal + Stop waiting button + neutral server-continuation notice. RAG-UX-013 still partial. UI115/18. See Phase4.198.

### Added — accessible elapsed-time notice for long-running Evaluation Lab LLM operations (2026-12-19)

- useElapsedSeconds hook + role=status notice; honest no-cancel/no-recovery copy. RAG-UX-013 partial. UI114/18; refreshed stale counts. See Phase4.197.

### Tests — judge ensemble refusal and human-output branch coverage (2026-12-19)

- Duplicate ids, malformed query id, single-judge claim branch and CLI text path. Python671; miss884/partial424. See Phase4.196.

### Added — multi-judge disagreement summary and judge-ensemble CLI (2026-12-19)

- Descriptive per-query metric spreads + modal claim disagreements over persisted judge docs sharing context; no consensus truth score. RAG-EVAL-013 partial. Python670. See Phase4.195.

### Fixed — independent review: manifest fixture paths/terminal determinism, symlink-safe backup config validation, probe handshake, corrected docs claims (2026-12-19)

- Shared provider sanitizer for manifests; terminal-only export. Backup preserves symlinks and validates regular parsed config/db. Probe reader-ready handshake. DATA_INTEGRITY generator restored; actionlint/machine wording and README counts corrected. Python667. See Phase4.194.

### Docs — correct stale desktop-only axe and 4-flow claims after responsive tests (2026-12-19)

- Both scorecards now match 8 E2E tests (4 desktop + 4 responsive tablet/mobile). Manual AT audit stays open. See Phase4.193.

### Tests — tablet/mobile Playwright accessibility checks and color-contrast coverage (2026-12-19)

- Two responsive projects, 4 new tests; E2E now 8. RAG-UX-022 partial (manual AT review still missing). See Phase4.192.

### Tests — bounded SQLite contention probe and evidence (2026-12-19)

- 6 writer/4 reader connections, 48 completed sequences, 66 reader snapshots, 1MiB payload, 16×27 provider items, no errors. RAG-STORE-010 partial. Python664. See Phase4.191.

### Fixed — backup/restore refuse database-only snapshots without config.toml (2026-12-19)

- Config-presence guard on both operations with refusal/no-destination test. Python662. See Phase4.190.

### Added — built-in stopped-workspace backup/restore snapshot commands (2026-12-19)

- backup/restore use validated sibling-temp copy + rename; refuse overwrite/inside-source; CLI receipts. RAG-STORE-009 verified. Python661. See Phase4.189.

### Added — reusable local regression-gate GitHub Action and scheduled workflow template (2026-12-19)

- Composite action wraps compare CLI/JUnit/SARIF with env-passed inputs; template baseline artifact convention. Static actionlint/YAML + tests only; RAG-CLI-012 partial. Python657. See Phase4.188.

### Fixed — experiment manifest privacy: provider notes and host fields no longer serialize (2026-12-19)

- Provider notes removed after redaction; environment omits host machine/timezone; tests inject a note and verify absence. Phase4.187.

### Added — portable unsigned experiment lineage manifest and CLI export (2026-12-19)

- experiment_manifest.py + experiment-export; links runs/dataset/provider/evaluator digests, report snapshot, dataset groups; unsigned/no raw. RAG-STORE-013 partial. Python655. See Phase4.186.

### Docs — RAG-SEC-019 corrected to verified for known control-token rejection (2026-12-19)

- Known ChatML/Llama/Gemma delimiters recursively rejected pre-send in judge/generator fields; model-specific unknown tokens remain RAG-EVAL-020. missing→verified. See Phase4.185.

### Added — JUnit XML and SARIF 2.1 regression-gate outputs (2026-12-19)

- ci_formats from same gate decision; CLI --junit-output/--sarif-output; mappings/tests/docs. RAG-CLI-010 Verified. Python653. See Phase4.184.

### Docs — RAG-STORE-009 corrected to Partial after integrity audit and runbook (2026-12-19)

- Read-only integrity command/tests and stopped-workspace rollback runbook exist; built-in atomic snapshot/restore still open. missing→partial. See Phase4.183.

### Docs — RAG-EVAL-015 corrected to Partial for repeat agreement diagnostics (2026-12-19)

- Repeat outcomes and modal/Fleiss agreement exist but no calibrated confidence/human uncertainty. missing→partial. See Phase4.182.

### Docs — RAG-EVAL-012 corrected to Partial for lexical reference metrics (2026-12-19)

- reference_token_f1/reference_exact_match exist as explicitly lexical-only signals; semantic required-fact coverage absent. missing→partial. See Phase4.181.

### Docs — RAG-EVAL-011 corrected to Partial based on existing judge faithfulness metric (2026-12-19)

- Existing labelled claim-support faithfulness has evaluator/prompt provenance and repeats but no human calibration; status missing→partial. See Phase4.180.

### Tests — bounded deterministic judge/generator output-parser fuzz campaign (2026-12-19)

- 2000 shared malformed/mutation inputs,0 unexpected exceptions; JSON/MD evidence + 200-case regression; not coverage-guided/no mutation score. RAG-ARCH-013 partial. Python651. See Phase4.179.

### Added — dataset validation warnings for normalized duplicate text and query-title overlap (2026-12-19)

- validate_bundle adds DUPLICATE_DOCUMENT_TEXT, DUPLICATE_QUERY_TEXT and AMBIGUOUS_QUERY_TITLE_MATCH warnings; focused test. RAG-DATASET-008 still Needs improvement. Python650; coverage8330/miss866. See Phase4.178.

### Added — consolidated third-party licence inventory and consistency test (2026-12-19)

- THIRD_PARTY_NOTICES.md from Node/Python pinned inventories lists 287 Node entries/292 pairs and23 Python distributions grouped by licence, with explicit non-legal-notice limits. SEC-016/ARCH-015 remain Partial. Python649. See Phase4.177.

### Added — OpenAPI 3.1 local API publication and contract tests (2026-12-19)

- docs/api/openapi.json + generator covers31 paths/33 ops, bearer auth, params/report formats/idempotency headers; docs/API README + tests. RAG-ARCH-003 Verified with generic success schema scope. Python648. See Phase4.176.

### Security — control-token guard traverses tuples; RAG-SEC-018 scoped Verified (2026-12-19)

- Four nested-shape tests found tuple recursion gap; guard now walks tuples. RAG-SEC-018 Verified for prompt/control boundary; tokenizer-specific hardening remains RAG-EVAL-020. Python646. See Phase4.175.

### Added — local unsigned build provenance snapshot and validation (2026-12-19)

- generator + JSON/MD with 9 input and 21 output SHA-256 hashes, toolchain, revision e877ffc and explicit non-attestation limits. RAG-ARCH-015 Partial. Python642. See Phase4.174.

### Tests — HTTP transport boundary contracts without network (2026-12-19)

- tests/test_http_contracts.py: pre-read size refusal, deadline/oversize, network wrap, form encoding, non-object JSON, naive retry-after, redacted message, require_success. Python641; coverage87% miss874 partial416. See Phase4.173.

### Tests — no-live auth failure-path contracts and coverage hardening (2026-12-19)

- tests/test_auth_contracts.py covers scope/provider rejection, malformed/missing token exchange, loopback bind/timeout/state/error/missing-code, keyring fallback/malformed values. Python635; coverage87% miss894 partial420. See Phase4.172.

### Tests — utility branch coverage and live count corrections (2026-12-19)

- tests/test_util.py: streaming hash, UTC parse, path escape, atomic write mode/cleanup, chunks, tuple redaction. Python630; coverage87% (was86%). Fixed stale live scorecard/README counts. See Phase4.171.

### Added — capped recall@K normalized to attainable ceiling plus RunDashboard chart (2026-12-19)

- capped_recall@k = top-K relevant/min(R,K); undefined R=0; definitions/summary/report/failure eligibility and Capped recall chart tab/test. RAG-METRIC-016 Verified. Python623; UI113; Vite160.64. See Phase4.170.

### Added — Compare category-clustered bootstrap switch and diagnostics (2026-12-19)

- UI types/client clusterBy param, disclosure Switch requests category clusters and renders clusters/CI/n/max/singletons; UI test. RAG-STATS-014 Verified. UI112; bundle530.47/160.34. See Phase4.169.

### Added — Compare CLI --cluster-by category with validation (2026-12-19)

- category-only cluster bootstrap option forwarded to compare_runs; JSON per-metric cluster_bootstrap. Existing CLI test asserts available summary and invalid label. UI still open; RAG-STATS-014 Partial. Totals branch2976. See Phase4.168.

### Added — Compare API opt-in cluster_by=category bootstrap (2026-12-19)

- compare_runs cluster_by category maps query categories to cluster labels; per-metric cluster_bootstrap with default unchanged; unsupported labels400. Not UI/CLI wired. RAG-STATS-014 Partial. Python622; coverage8295. See Phase4.167.

### Added — standalone cluster-aware paired bootstrap helper (2026-12-19)

- clustered_paired_bootstrap_difference resamples whole caller-supplied clusters, reports CI/cluster diagnostics/low-cluster warning and validates missing labels; singleton clusters match ordinary paired bootstrap. Not API/UI wired. RAG-STATS-014 partial. Python621; coverage8285. See Phase4.166.

### Added — R-Precision selectable in Run Dashboard quality chart (2026-12-19)

- ChartMetric/CHART_METRICS r_precision tab with capped definition; UI test selects and asserts title. UI111; Vite160.62. See Phase4.165.

### Added — read-only workspace integrity command and backup/restore runbook (2026-12-19)

- integrity CLI/Workspace.integrity_report: read-only SQLite schema/integrity/FK/table checks, exit3 failures; restored demo dataset copy tested, corrupt DB fails. DATA_INTEGRITY v3 fix + stopped-workspace runbook. RAG-ARCH-014 Verified. Python620; coverage8253. See Phase4.164.

### Added — capped R-Precision@K metric integrated and rank-gated (2026-12-19)

- r_precision@k = precision among top min(R,K) ranked slots; undefined R=0/unranked; definitions/summary/report/failure eligibility + tests. RAG-METRIC-015 Verified. Python619; coverage8221. See Phase4.163.

### Changed — HTTP reports stream UTF-8 chunks without a full bytes copy (2026-12-19)

- _utf8_chunks/_utf8_length and _send_text; 64Ki-char slices, encoded-length guard, chunk writes; Unicode test. RAG-STORE-008 Partial (renderer still whole string). Python618; coverage8214. See Phase4.162.

### Added — Compare page equivalence-margin input and TOST results (2026-12-19)

- TOST disclosure validates positive margin, re-requests compare with equivalenceMargin, displays equivalent + p/CI/n and clear. UI test covers invalid no-request and valid. RAG-STATS-015 Verified. UI110; bundle530.43/160.32. See Phase4.161.

### Added — Compare CLI --equivalence-margin with validation (2026-12-19)

- positive finite margin forwarded to compare_runs; JSON includes per-metric TOST. Existing CLI test asserts margin1 result and zero invalid. UI/gate/report still open; RAG-STATS-015 Partial. See Phase4.160.

### Added — opt-in Compare API equivalence_margin adds paired TOST results (2026-12-19)

- Compare API equivalence_margin positive finite; per-metric equivalence TOST summary; default unchanged; invalid400. Not UI/CLI/gate wired. RAG-STATS-015 Partial. Python617; coverage8193. See Phase4.159.

### Added — standalone paired TOST equivalence helper (2026-12-19)

- paired_tost_equivalence(differences, margin, alpha=.05): two one-sided normal-approx p-values,1-2alpha CI, equivalent verdict, assumptions/degenerate guards; tests. Not wired to Compare UI/API/gate. RAG-STATS-015 partial. Python616; coverage8181. See Phase4.158.

### Added — Compare guidance for effect size, p-values and uncertainty (2026-12-19)

- Reading effect sizes and uncertainty disclosure explains d_z limits, no universal thresholds, p-value meaning and CI scope. UI test asserts; RAG-STATS-016 Verified. UI109; gate gzip160.30. See Phase4.157.

### Verified — RAG-CLI-009 Linux/Windows evidence gap closed by narrowing platform claims (2026-12-19)

- README explicitly limits local evidence to macOS arm64; Windows/Linux provisional/no hosted CI observed. Corrected stale README UI count to109. No code change. See Phase4.156.

### Security — LLM answer generator shares strengthened boundary and control-token guard (2026-12-19)

- Generation prompt explicitly bars payload overrides; question/evidence uses recursive control-token guard; test asserts no transport. RAG-SEC-018 remains Partial. Python615; coverage8159. See Phase4.155.

### Changed — external-index reproducibility limitation labelled in Overview readiness (2026-12-19)

- Provider readiness caveat states configuration reproducibility only; index state/freshness/service version/trimming cannot be frozen; UI test asserts. RAG-STORE-012 Verified label scope. UI109; bundle160.29 gate gzip. See Phase4.154.

### Verified — RAG-CLI-008 GitHub Actions workflow definition closure (2026-12-19)

- Workflow definition/actionlint validation verified; hosted matrices still unobserved and tracked by RAG-CLI-009. No code change. See Phase4.153.

### Verified — RAG-SEC-015 dependency advisory scanning in CI closure (2026-12-19)

- CI dependency-audit job invokes validated script; local pinned pip-audit OSV/prod+full pnpm audit all no known vulnerabilities; external hosted-CI and point-in-time limits explicitly retained. See Phase4.152.

### Verified — local large-report export load probe (2026-12-19)

- 540 query ids x2 local providers: JSON17.84MiB/0.252s, MD0.11MiB/0.281s, HTML0.19MiB/0.002s, peak RSS250.8MiB; record added. Streaming still open, RAG-STORE-008 Partial. See Phase4.151.

### Verified — RAG-DATASET-019 structured datasheet metadata closure (2026-12-19)

- Strict optional datasheet contract, synthetic auto-population and stats/UI presence status verified; legacy/external absence disclosed. No code change. See Phase4.150.

### Added — dataset stats and Dataset Explorer expose structured datasheet presence (2026-12-19)

- datasheet_present stat; subtitle datasheet present/not supplied; Python/UI tests. RAG-DATASET-019 Partial. Python614; UI109. See Phase4.149.

### Added — synthetic datasets auto-populate structured datasheet metadata (2026-12-19)

- metadata.datasheet now truthful template/no-real-data/annotation/limitations/licence for generated datasets; test. Imported datasets still optional; RAG-DATASET-019 Partial. Python614; coverage8158. See Phase4.148.

### Added — optional strict structured dataset datasheet metadata contract (2026-12-19)

- metadata.datasheet DatasetDatasheet requires collection/consent/annotation_protocol/limitations, optional reconciled license; manifest.datasheet accessor; tests. RAG-DATASET-019 remains Partial (optional, no UI). Python613; coverage8158. See Phase4.147.

### Added — normalized Python runtime licence inventory (2026-12-19)

- 23 installed .venv distributions metadata; metadata-only, optional extras/licence texts/Node SBOM absent. RAG-SEC-016 Partial. See Phase4.146.

### Added — path-free normalized Node third-party licence inventory (2026-12-19)

- 287 entries / 292 name-version pairs from pnpm licenses list --json; metadata only, no licence texts/Node SBOM. RAG-SEC-016 remains Partial. See Phase4.145.

### Added — reproducible Python CycloneDX SBOM with disclosed incomplete graph (2026-12-19)

- python-3.11.cdx.json: CycloneDX1.7,114 components, cyclonedx-py9.0.2, SHA recorded; node SBOM/licence notices absent; RAG-SEC-016 Partial. See Phase4.144.

### Verified — CI workflow static validation with actionlint (2026-12-19)

- actionlint1.7.12 exited0 on ci.yml; recorded hash/jobs/scope limits. Hosted GitHub matrices still unobserved so RAG-CLI-008 stays Partial. See Phase4.143.

### Verified — fresh local dependency advisory audit passed (2026-12-19)

- node scripts/audit-dependencies.mjs: pinned OSV pip-audit, prod/full pnpm audit all no known vulnerabilities; durable evidence added. GitHub-hosted CI execution still unverified, so RAG-SEC-015 stays Partial. See Phase4.142.

### Security — bounded HTTP report downloads with structured 413 guard (2026-12-19)

- MAX_REPORT_BYTES=64 MiB returned as REPORT_TOO_LARGE before sending headers; test asserts guard and normal Content-Length. RAG-STORE-008 Partial (streaming/load evidence still open). Python612; coverage8142. See Phase4.141.

### Removed — dead RunConfig.metrics knob with backward-compatible legacy reads (2026-12-19)

- Field removed from model/JSON schema; before-validator strips legacy metrics; dumps omit; computation unchanged. SCHEMA_COMPATIBILITY migration note and test. RAG-ARCH-008 Verified. Python611; coverage8139. See Phase4.140.

### Security — LLM-judge rejects known model control-token delimiters in untrusted payload fields (2026-12-19)

- Recursive pre-send guard for <|...|>, [INST], system and turn token delimiters, plus explicit prompt statement that payload cannot override instructions/schema. Test asserts no transport. RAG-SEC-018 remains Partial due unknown tokenizer/endpoint behavior. Python610; coverage8134. See Phase4.139.

### Verified — RAG-PROVIDER-002 capability declarations and contract metadata closure (2026-12-19)

- Verified explicit capabilities, versioned contract metadata and observed capability checks; scope excludes universal live/tokenizer verification. No code change. See Phase4.138.

### Added — versioned capability-contract metadata in provider definitions (2026-12-19)

- capability_contract block documents runtime_validation and the four runtime_validated_fields for every provider; registry tests assert. RAG-PROVIDER-002 still Needs improvement (manual metadata). Coverage8120. See Phase4.137.

### Added — observed provider capability-contract check (2026-12-19)

- provider_capabilities(config) plus run-comparability check validates source unit, allowed ranking policy, no numeric scores when unsupported, and max-top-K against completed responses; violations block ranking. Direct test and full suite pass. RAG-PROVIDER-002 still Needs improvement (metadata static). Python609; coverage8119. See Phase4.136.

### Changed — explicit cross-query micro-coverage labelling and swapped-retrieval regressions (2026-12-19)

- Run Dashboard clarifies coverage is set-union micro, not per-query recall, and can remain high with swapped documents. New Python and UI tests; RAG-METRIC-010 Verified. Python608; UI108; gate gzip160.30. See Phase4.135.

### Verified — RAG-METRIC-009 micro document coverage closure (2026-12-19)

- Verified union micro coverage, failure-penalized coverage, labelling and empty-union undefined behavior from existing tests. No code change. See Phase4.134.

### Verified — RAG-METRIC-012 undefined-versus-zero representation closure (2026-12-19)

- RAG-METRIC-012 Verified via null/zero audit and latency-chart regression; no outstanding numeric-coercion defect. No code change. See Phase4.133.

### Verified — RAG-STATS-013 paired power guidance and simulation closure (2026-12-19)

- RAG-STATS-013 Verified via helper/API/CLI/Compare UI paths and documented limits; dedicated Compare surfaces are the paired presentation. No code change. See Phase4.132.

### Added — Compare page opt-in simulation-based power check (2026-12-19)

- Switch in Power & MDE disclosure re-requests compare with power_simulation=1 and renders seeded effect rows with MC power CI, analytic power and tolerance. New UI test. UI107; bundle530.34/160.29 (Vite160.58). Reports remain unwired. See Phase4.131.

### Added — CLI compare --power-simulation flag (2026-12-19)

- compare_command exposes --power-simulation and forwards to compare_runs; JSON output includes per-metric summary; default output unchanged. CLI test confirms opt-in and equal difference. Compare page/report remain unwired. See Phase4.130.

### Added — opt-in Compare API power simulation summary (2026-12-19)

- compare_runs power_simulation=False; ?power_simulation=1 adds per-metric deterministic paired_power_simulation summary without changing defaults/differences. API test confirms additive/repeatable. Not UI/CLI/report wired. Python607; coverage8082. See Phase4.129.

### Added — deterministic simulation-based paired power planning helper (2026-12-19)

- statistics.paired_power_simulation seeded Monte Carlo over effect grid using observed paired SD, Wilson CI, analytic comparison and tolerance; tests for analytic agreement/reproducibility/invalid/degenerate. Not yet Compare/UI/report wired; RAG-STATS-013 Needs improvement. Python606; coverage8078. See Phase4.128.

### Changed — threshold-sensitivity Run Dashboard panel loads lazily when opened (2026-12-19)

- useQuery enabled only after details onToggle opens; test confirms no call while closed and request+caveat after click. UI106; Vite160.57. See Phase4.127.

### Verified — RAG-METRIC-014 threshold sensitivity documented across API, reports and UI (2026-12-19)

- EVALUATION_METHODOLOGY explains helper + run endpoint, JSON/MD/HTML/RunDashboard surfaces, completed-only caveat, configured-threshold primary and CSV exclusion; RAG-METRIC-014 Verified. No code changed. See Phase4.126.

### Added — Run Dashboard threshold-sensitivity auxiliary panel (2026-12-19)

- Typed client method calls /api/runs/<id>/threshold-sensitivity; collapsed panel shows caveat/method/primary threshold, per-threshold/provider mean+n table, loading/error/retry. Test asserts API call and content. UI106; bundle530.29/160.27 (Vite160.56); RAG-METRIC-014 remains Needs improvement. See Phase4.125.

### Added — accessible HTML threshold-sensitivity report section (2026-12-19)

- render_html emits caveated "Threshold sensitivity (auxiliary)" table when detail field present; test asserts heading/method/caption. CSV/UI remain unwired; 604 Python, coverage8041. RAG-METRIC-014 Needs improvement. See Phase4.124.

### Added — Markdown reports render threshold-sensitivity auxiliary table (2026-12-19)

- render_markdown emits caveated table with method, primary threshold/k, per-provider completed n and metric means when opt-in detail present; report test asserts presence/absence. Live Python count corrected to604. Coverage8028. RAG-METRIC-014 still Needs improvement (HTML/CSV/UI). See Phase4.123.

### Added — opt-in threshold sensitivity in JSON reports (2026-12-19)

- build_run_detail include_threshold_sensitivity flag False by default; API/CLI report builders enable; render_json exports when present; normal run detail unchanged. Test asserts report field and absence from polling. 602 Python. RAG-METRIC-014 Needs improvement. See Phase4.122.

### Added — threshold sensitivity endpoint for completed run responses (2026-12-19)

- GET /api/runs/{id}/threshold-sensitivity?thresholds=1,2 returns completed-only per-provider threshold recomputation with CIs, primary flag and ITT caveat; invalid values400. 602 Python, coverage8014; RAG-METRIC-014 remains Needs improvement. See Phase4.121.

### Added — archived dataset revision download from Dataset Explorer; RAG-DATASET-014 verified (2026-12-19)

- export?revision=<sha> returns verified archived bundle with archive-specific filename; Dataset Explorer per-revision Download archived JSON with busy/error states; API/UI tests. RAG-DATASET-014 verified; unbounded retention/pre-existing over­write limitations disclosed. 602 Python,105 UI; bundle530.20/160.25 (Vite160.54). See Phase4.120.

### Added — archived dataset revision detail by API SHA (2026-12-19)

- GET /api/datasets/{id}?version=...&revision=<sha> returns checksum-verified archived full detail; missing/invalid digest 404. Test asserts archived seed preserved vs current replacement. UI copy clarifies API vs CLI. 602 Python; RAG-DATASET-014 Partial. See Phase4.119.

### Added — Dataset Explorer read-only archived revision history (2026-12-19)

- api.datasetHistory + DatasetDetailPage collapsed "Archived revision history (N)" lists archived manifests with SHA/created time, current SHA and loading/error/retry states. Component test calls endpoint. UI105; bundle529.74/160.20 (Vite160.49); RAG-DATASET-014 Partial. See Phase4.118.

### Fixed — complete stale-data retention sweep and re-verify RAG-UX-021 (2026-12-19)

- Added retained-data warnings + invalidate→reject tests for Providers, Datasets list/detail, Settings overview and BenchmarkBuilder datasets/providers. Full ErrorBlock/isError sweep now only shows deliberate fail-closed WorkspaceGate statusQuery and per-payload BenchmarkBuilder preflightQuery; RAG-UX-021 re-verified after Phase4.116 withdrawal. UI104. See Phase4.117.

### Corrected — RAG-UX-021 restored to Partial after broader retention audit (2026-12-19)

- Earlier Verified claim scoped only to selected pages. Full isError sweep found missed fatal branches in Settings overview, BenchmarkBuilder datasets/providers, Datasets list/detail and Providers; RAG-UX-021/UX-10 reopened and gap list documented. No code change this phase. See Phase4.116.

### Added — CLI dataset history inspection (2026-12-19)

- `datasets history <id> [--version] [--json]` prints archived manifests oldest-first and current/revision digests, matching the API payload. CLI lifecycle test extended for replace/history/404. 602 Python tests; RAG-DATASET-014 remains Partial. See Phase4.115.

### Added — read-only dataset history API (2026-12-19)

- GET /api/datasets/{id}/history?version=... returns current_sha256 plus archived manifests oldest-first; auth/version errors covered by extended dataset API test. 602 tests; RAG-DATASET-014 remains Partial. See Phase4.114.

### Added — immutable dataset revision history on replace (2026-12-19)

- DatasetStore.replace now archives prior canonical version under .history by SHA before swap; list_history/load_history verified; dedupe identical content, tamper/missing/path tests. 602 Python tests; RAG-DATASET-014 remains Partial (no API/UI/prune/migration). See Phase4.113.

### Verified — RAG-UX-021 stale-data retention closed with WorkspaceGate fail-closed exception (2026-12-19)

- Marked RAG-UX-021 verified after all evidence-bearing views received retained-data invalidate→reject tests and warnings; documented intentional WorkspaceGate security boundary; UX-10 resolved. Registry verified85/partial11; UI99. See Phase4.112.

### Fixed — ResultsRedirect keeps cached lookup on failed runs refresh (2026-12-19)

- ResultsRedirect runsQuery errors with cached data now redirect to cached latest completed run or show InlineNotice+Retry over retained empty state; no-data errors unchanged. Test invalidates empty list and rejects. UI99; only WorkspaceGate statusQuery remains; RAG-UX-021 Partial. See Phase4.111.

### Fixed — Compare keeps eligible run choices on failed runs refresh (2026-12-19)

- Compare runsQuery.isError with cached data now shows InlineNotice with Retry over retained selectors/comparison; no-data errors unchanged. Test invalidates/rejects after successful compare. UI98; remaining ResultsRedirect + WorkspaceGate branches documented; RAG-UX-021 Partial. See Phase4.110.

### Fixed — Evaluation Lab keeps run providers on failed run-detail refresh (2026-12-19)

- runQuery.isError with cached data now shows InlineNotice with Retry over retained provider selector; no-data error gets Retry too. Test invalidates/rejects and asserts option retained. UI97; sweep found remaining Compare runsQuery, ResultsRedirect runsQuery, WorkspaceGate statusQuery branches; RAG-UX-021 remains Partial. See Phase4.109.

### Fixed — Stored judge list and detail survive failed background refreshes (2026-12-19)

- StoredJudgeEstimates listQuery/detailQuery isError with cached data now shows InlineNotice with Retry over retained judge selector/metrics; no-data errors unchanged. Two direct tests invalidate/reject and assert warnings plus prior content. UI96; RAG-UX-021 remains Partial. See Phase4.108.

### Fixed — Evaluation Lab retains stored answer-evaluation detail through background refresh failure (2026-12-19)

- answerEvaluation detailQuery.isError with cached data now shows an InlineNotice with Retry while stored EvaluationResultPanel/partial coverage remains; no-data errors unchanged. Test invalidates and rejects, then asserts warning+heading+coverage. UI94; Vite report gzip160.47; RAG-UX-021 remains Partial. See Phase4.107.

### Fixed — Evaluation Lab retains stored-evaluations list through background refresh failure (2026-12-19)

- evaluationsQuery.isError with cached data now shows an InlineNotice with Retry while list/empty state remains; no-data errors unchanged. Test waits for activation then invalidates/rejects. UI93; Vite report gzip160.46; RAG-UX-021 remains Partial. See Phase4.106.

### Fixed — Evaluation Lab retains loaded runs list on background refresh error (2026-12-19)

- runsQuery.isError with cached data now shows an InlineNotice with Retry over retained Evaluation Lab workflow/run selector; no-data ErrorBlock unchanged. Test covers success→invalidate→reject; UI92; RAG-UX-021 remains Partial. See Phase4.105.

### Fixed — Query Inspector keeps same-query evidence on failed progress-token refresh (2026-12-19)

- Guarded placeholderData + last-successful QueryDetail ref keyed by queryId prevents cross-query leakage and shows InlineNotice with Retry while evidence stays visible on isError; no-data errors remain ErrorBlock. Test covers success→refreshToken advance→reject; UI91; RAG-UX-021 remains Partial. See Phase4.104.

### Fixed — Reports keeps cached preview after failed manual refresh (2026-12-19)

- Report reportQuery errors with cached data now show a warning with Retry over the retained preview; Download/Open remain disabled and no-data errors use ErrorBlock. Extended existing failed-refresh test to assert cached srcdoc remains. UI90; RAG-UX-021 remains Partial. See Phase4.103.

### Fixed — Reports retains report-ready runs through background refresh failure (2026-12-19)

- Reports runsQuery.isError with cached data now shows an InlineNotice with Retry over retained list/populated layout; no-data ErrorBlock unchanged. Test covers success→invalidate→reject; UI90; RAG-UX-021 remains Partial. See Phase4.102.

### Fixed — Runs keeps the loaded list during background refresh errors (2026-12-19)

- runsQuery.isError with cached data now shows an InlineNotice with Retry over retained Runs content rather than ErrorBlock; no-data errors unchanged. Test covers success→invalidate→reject; UI89; RAG-UX-021 remains Partial. See Phase4.101.

### Fixed — Overview keeps loaded data on background refetch errors (2026-12-19)

- overviewQuery.isError with cached data now shows an InlineNotice with Retry over the retained dashboard (including dataset-empty), rather than replacing it with ErrorBlock; test covers success→invalidate→reject. UI88; RAG-UX-021 remains Partial. See Phase4.100.

### Noted — undefined-versus-zero fallback audit records safe contexts (2026-12-19)

- Reviewed remaining numeric ??0/or0 sites in charts, Compare, Overview, Runs, Datasets, EvaluationLab; all guarded/count/scale defaults. No code change. RAG-METRIC-012 remains Needs improvement; docs Phase4.99.

### Fixed — threshold-sensitivity helper validates raw thresholds before sorting (2026-12-19)

- threshold_sensitivity_evaluations now rejects non-integer/bool/<1 thresholds with ValueError before set/sort (text thresholds no longer raise TypeError). Added regression. Python600; UI87;31 gates. Phase4.98.

### Added — auxiliary threshold-sensitivity evaluator (2026-12-19)

- metrics.threshold_sensitivity_evaluations validates/dedupes integer thresholds >=1 and returns QueryEvaluation per threshold via primary evaluator; tests show precision shift and nDCG stability, undefined empty sets. Not wired into primary runs/reports/UI; RAG-METRIC-014 still Needs improvement. Python600; UI87;31 gates. Phase4.97.

### Fixed — missing latency no longer drawn as zero-ms bar (2026-12-19)

- ProviderLatencyChart's chart rows now preserve null p50/p95 via buildLatencyChartData instead of coercing them to 0; regression covers null stays null and defined 0 stays 0. UI87 across17 files; no Python count change. See Phase4.96.

### Added — maximum-K and 1,001-result truncation boundary regression (2026-12-19)

- tests/test_metrics.py checks K=1000 with two returned hits and a provider response with 1,001 hits truncated before metrics/diagnostics; relevant doc beyond cap cannot score. RAG-METRIC-022 Verified. Python599; UI86;31 gates. See Phase4.95.

### Added — automatic client Idempotency-Key reuse for benchmark and retry submissions (2026-12-19)

- apiPost accepts optional Idempotency-Key. startBenchmark and retryFailed now use apiPostWithIdempotency to reuse a generated key after network failure/IDEMPOTENCY_IN_PROGRESS and clear after success or deterministic4xx. Two client tests; RAG-CLI-011 Verified. No dedicated replay toast.
- UI86 across17 files; Python598; bundle529.60 kB raw /160.18 kB gate gzip (Vite160.47). Phase4.94.

### Changed — ownership tokens and TTL recovery for stale idempotency claims (2026-12-19)

- Pending claims carry an ownership token; after 15m an expired claim can be reclaimed with a new token. Old owner cannot complete/release reclaimed claim. RAG-RUNNER-014 Verified; CLI/client automatic idempotency key remains Partial. Tests cover takeover and retired token.
- Python 598 passed, 86% over 7,871 statements (miss907, branch2778, partial409); UI84; 4 Playwright; 31 gates. See Phase4.93.

### Added — real-browser assertion for Compare power/MDE planning disclosure (2026-12-19)

- Compare Playwright flow opens Power & MDE planning, asserts generated MDE text is visible and reruns axe smoke. Counts unchanged. See Phase4.92.

### Added — Compare page power/MDE planning disclosure with explicit caveats (2026-12-19)

- PowerGuidance types; collapsed Power & MDE planning section in Compare displaying observed-n MDE, required pairs, implied power or unavailable reason; existing tests assert values. Coverage text notes gate decisions do not use this planning aid.
- Phase4.91; UI84/17; Python598; 31 gates. See STATISTICAL_METHODS.

### Added — compare metrics expose additive power_guidance metadata (2026-12-19)

- Every paired_bootstrap_difference result, including the undefined no-pairs path, now includes power_guidance from paired_power_guidance; existing difference, CI, p-value and gate behavior unchanged. Documented in STATISTICAL_METHODS; assertions in the bootstrap test. See Phase4.90.

### Added — approximate paired power/MDE planning helper (2026-12-19)

- statistics.paired_power_guidance reports normal-approximation MDE at observed n, required pairs for observed mean effect, observed d_z and implied power, with explicit assumptions and degenerate-input handling; documented; RAG-STATS-013 Missing→Needs improvement.
- Python 598 passed, 86% over 7,861 statements (miss908, branch2774, partial410); UI84; 4 Playwright; 31 gates. See Phase4.89.

### Changed — atomic durable Idempotency-Key claims and in-progress semantics (2026-12-19)

- RunStore.claim_idempotency_request now uses BEGIN IMMEDIATE to atomically reserve keys across server processes; concurrent same-payload request gets 409 IDEMPOTENCY_IN_PROGRESS, changed payload 409 CONFLICT, successful dispatch completes the row, failed dispatch releases it. Added queue-full release and two-connection state-machine tests. Stale pending claims after abrupt crash still require manual cleanup; RAG-RUNNER-014 stays Partial.
- Python 597 passed, 86% over 7,836 statements (miss901, branch2764, partial411); UI84; 4 Playwright; 31 gates. See Phase4.88.

### Added — SQLite schema v3 durable Idempotency-Key store (2026-12-19)

- New api_idempotency table stores scope/key/request SHA-256/status/response JSON/created_at; API replay reads it after restart instead of memory. Explicit additive v1→v3 and v2→v3 migrations preserve runs and stamp3; tests cover both paths and persistence. SCHEMA_COMPATIBILITY, ARCHITECTURE, DATA_INTEGRITY updated.
- Python 596 passed, 86% over 7,812 statements (miss897, branch2758, partial410); UI84 across17; 4 Playwright; 31 gates. RAG-RUNNER-014 stays Partial (same-process serialization; cross-process concurrent race not claimed). See Phase4.87.

### Added — optional process-local Idempotency-Key for benchmark and retry-failed submissions (2026-12-19)

- POST /api/benchmarks and POST /api/runs/{id}/retry-failed replay the same 202 run_id/job_id response with Idempotency-Replayed:true for repeated key+canonical payload; changed payload with the same key returns 409 CONFLICT; blank/oversize keys 400. Registry is process-local, not restart-persistent. Documented in ARCHITECTURE; RAG-RUNNER-014 Partial.
- Python 595 passed, 86% over 7,796 statements (miss904, branch2752, partial408); UI84; 4 Playwright; 31 gates. See Phase 4.86.

### Added — E2E checks of Provider Manager readiness labels from real API data (2026-12-19)

- First Playwright flow now asserts Runnable now and Setup required alongside Live tenant unverified/Fixture mode available. Counts unchanged; docs Phase4.85.

### Added — fake MCP SDK live-path coverage for Work IQ schema validation (2026-12-19)

- New integration test exercises real _call_live coroutine: invalid required-field schema blocks call_tool; valid schema calls retrieve once and returns payload plus 64-char schema digest; no warning regression after adding fake body close.
- Python 594 passed, coverage 86% over 7,761 statements (miss903, branch2736, partial406); UI84 across17; 4 Playwright; 31 gates. See Phase 4.84.

### Fixed — HTTP error body resets preserve status; unknown provider-selection fields rejected (2026-12-19)

- UrllibTransport HTTPError body reads now catch TimeoutError/OSError resets and return the original status/headers with empty body instead of leaking a raw socket exception; ProviderError limits still propagate. Added deterministic 302 reset regression.
- API per-provider selections now reject unknown keys (e.g. execution_mod typo) as CONFIG_ERROR; documented fields remain.
- Python 593 at 86% over 7,761 statements; UI84 across17 files; 4 Playwright; 31 gates. See Phase 4.83.

### Fixed — unknown API benchmark payload fields return structured ConfigError (2026-12-19)

- build_config_from_payload (POST /api/benchmarks and /preflight) now rejects unknown top-level keys via an explicit allowlist with "Unknown benchmark payload field(s)" and HTTP400 CONFIG_ERROR; documented fields remain accepted. Added preflight regression.
- Python 592 at 86% over 7,754 statements; UI84 across17 files; 4 Playwright; 31 gates. See Phase 4.82.

### Fixed — v2.0 duplicate-slot methodology wording in user-visible reports and docs (2026-12-19)

- Replaced stale "mapped duplicates removed after first occurrence" copy in Markdown/HTML report methodology, README, EVALUATION_METHODOLOGY, ARCHITECTURE, FEATURES and ADR-0002 with the actual zero-gain slot rule: first occurrence keeps slot/gain, duplicates stay in their slots with zero gain, later hits are not promoted. Clarified retrieved_ids is a deduplicated diagnostic list.
- Added report assertions and a docs-verifier guard. Counts unchanged; all31 gates reverified. See Phase 4.81.

### Fixed — CLI config files return structured validation errors instead of Pydantic tracebacks (2026-12-19)

- run --config now rejects unknown top-level keys and wraps ProviderConfig/RunConfig validation errors as ConfigError with field location; invalid execution_mode/provider key type/k type return CONFIG_ERROR JSON exit2 with no traceback. Added direct builder and CLI JSON regressions.
- Python 592 at 86% over 7,750 statements; UI84 across17 files; 4 Playwright; 31 gates. Registry RAG-CLI-003 Verified; docs regenerated. See Phase 4.80.

### Changed — Provider Manager and Builder readiness badges use actual readiness fields (2026-12-19)

- Provider Manager cards now use runnable_now, live_verified and execution_modes for badges; credential facts show only when credential_env exists; summary counts runnable_now. Builder uses the same data-driven readiness badges. Added Provider Manager regression (17 files / 84 UI tests) and updated E2E badge text. Registry RAG-UX-017 Verified & docs regenerated. See Phase 4.79.

### Changed — active-run report previews and downloads are labelled interim (2026-12-19)

- Reports now show an Interim progress snapshot badge and notice for nonterminal runs, prepend it to the preview subtitle, and download run_<id>-interim-report.<ext>; terminal runs keep the existing report filename and labels.
- Extended active→completed Reports test with label presence/removal and filename helper assertions. Registry RAG-UX-015 Verified; audit docs regenerated. See Phase 4.78.

### Added — Work IQ live retrieve schema validation and diagnostic digest (2026-12-19)

- Live tools/list inputSchema now validated before call_tool: malformed/missing properties, unsupported declared types, unknown configured args, newly required args and configured type mismatches fail closed. Tests cover these cases plus canonical SHA-256 digest and live diagnostics `live_schema_sha256` (raw_response unchanged). Registry RAG-PROVIDER-015 Verified; audit docs regenerated.
- Python 591 at 86% over 7,736 statements; UI 83 across 16 files; 4 Playwright; 31 gates. Bundle 529.14 raw / 159.92 zlib-gzip (Vite 160.22). See Phase 4.77.

### Changed — lexical reference metric naming corrected (2026-12-19)

- Removed the misleading SQuAD-style claim from reference_token_f1's evaluator definition and EVALUATION_METHODOLOGY; it is a normalized-token multiset F1 (NFKC + case-fold + alphanumeric token runs), not SQuAD article/punctuation normalization. No numeric behavior changed.
- Registry RAG-EVAL-003 is now Verified (77 verified / 19 needs); generated audit docs updated. Counts unchanged: Python 589 at 86% over 7,683 statements, UI 83 across 16 files, 4 Playwright, 31 gates. See Phase 4.76.

### Fixed — over-budget Retry-After no longer retries early (2026-12-19)

- Runner now shares MAX_RETRY_AFTER_SECONDS = 300.0 and refuses to retry when an explicit server wait exceeds it, recording a PROVIDER_RATE_LIMITED failure that says the wait exceeded the budget and no retry was attempted. New regression asserts one call, completed_with_errors, zero retry/throttle counts and the message; unit boundary coverage preserves exactly 300.0.
- Python 589 at 86% over 7,683 statements; UI 83 across 16 files; 4 Playwright flows; 31 gates. Bundle 529.14 raw / 159.92 zlib-gzip (Vite 160.22). Audit generator/registry docs updated. See Phase 4.75.

### Changed — follow-up hardening from audit residuals (2026-12-19)

- **Independent metric validation:** added `tests/test_metric_randomized.py` with 250 deterministic randomized cases against a separately written slot-model oracle covering K, thresholds, graded qrels, duplicates/unmapped hits, rate diagnostics and all ranking policies.
- **Credential and error hygiene:** free-form provider-message redaction now covers Basic/Bearer schemes, camelCase/snake/kebab token/secret/API-key/password forms and quoted values; messages are redacted before truncating to 300 characters. `resolve_token` now binds explicitly to the provider and uses OS-keyring fallback only for its canonical environment variable, so a custom missing `token_env` cannot borrow another provider's keyring token.
- **HTTP hardening:** `parse_retry_after` accepts HTTP-date values with past-date clamping and invalid-date handling; bounded response reads set the remaining deadline as the socket timeout for each body read. Total connect/header deadline and cooperative in-flight cancellation remain open.
- **Provider honesty:** Graph Search now declares `pagination=false` because the adapter intentionally fetches only the first page and reports `moreResultsAvailable`; cursor traversal remains unimplemented. Removed unused `RunStore.reset_failed_items`.
- **UI race fix:** Evaluation Lab answer-file reads use a monotonic generation guard so stale completions/errors cannot overwrite a newer selection, reset, generated result or unmounted view; deferred-read regression test added.
- **Registry/scorecard/docs:** 221-item registry now records five remediations and three hardened items from this round (`57 remediated`, `5 hardened`); weighted quality assessment **7.87/10 vs ≥9.4 target — not met**. Measured: Python **588 passed**, coverage **86%** over 7,677 statements (baseline 83%), Ruff clean; UI **16 files / 83 tests**, typecheck/build pass. E2E remains 4 flows (run separately after doc refresh if app code unchanged). See generated audit docs and `docs/QUALITY_SCORECARD.md`.


### Changed — autonomous audit and remediation program (2026-12-19)

- **Metrics v2.0:** unranked responses withhold MRR/MAP/nDCG; duplicate/unmapped hits keep zero-gain rank slots instead of promoting later results; ranked policy and observed-policy checks added; Copilot missing scores yield unranked and externalItem connector filters are refused; Work IQ array order is declared unranked and only explicit allowed `contentProtection` results become hits.
- **Statistical validity and gate:** paired comparisons/gate use intent-to-treat failure penalties with structural eligibility, matched attempted query sets, symmetric seeding/sample budgets, paired sign-flip p-values, Cohen's d_z and Holm-adjusted p-values. Regression gate now distinguishes detected, non-inferior within tolerance and inconclusive; strict CLI/API evidence flags fail closed.
- **Lifecycle and persistence:** SQLite schema v2 adds cross-process run leases with heartbeat, atomic persisted finalization and orphan cancellation recovery; checkpoint persistence errors pause the run rather than misclassifying a provider failure. Datasets use advisory/file locks and atomic replacement; manifest provenance digest is frozen per run.
- **Provenance and interchange:** CSV/Parquet/BEIR exports carry provenance sidecars; imports validate them; native Parquet empty ACL lists remain deny-all; malformed supporting-evidence fields return typed DatasetValidationError; run config records metric version and manifest digest.
- **Privacy/output safety:** non-loopback model generation/judging requires workspace `allow_external_content_upload=true` plus per-request consent; loopback endpoints receive no server API key; recursive provider-setting redaction; safe external URL rendering; CSV formula neutralization after leading whitespace; bounded HTTP response bodies.
- **UI trust:** nonterminal runs withhold rankings; trend series expose dataset snapshot/synthetic/sample identity; run tables show valid n/missing/ITT denominators; provenance labels are neutral; privacy/judge copy is accurate; responsive/collapsed nav keeps names and route changes set title/focus/announcement; negative ETA clamps; RunDashboard/Compare retain data on background refetch errors; Compare withholds better/worse wording when rankings are blocked.
- **Tests and docs:** Python 333 passed (289 baseline), coverage 85% (83% baseline), Ruff clean; UI 82 passed across 16 files, typecheck/build pass; 4 Playwright flows pass with 12 comparability checks. New 221-item traceable registry and required product/benchmark/engineering/design/planning documents generated by `scripts/generate_audit_docs.py` with weighted assessment **7.76/10 vs ≥9.4 target (not met)** and explicit live/data/calibration/packaging gaps. Performance probe median 0.0597 s vs 0.0615 s baseline on the same local 54-pair synthetic run (within noise). No Rust/Tauri build claim (offline Cargo cache blocked).


### Changed — relevance-threshold prefilter for automatic baseline selection (2026-12-19)

- Run-list summaries and RunListItem now expose relevance_threshold; automatic Overview baseline selection requires an equal threshold before calling compare_runs, while compare_runs retains the blocking same_relevance_threshold check.
- Extended fallback test to include a threshold-2 candidate that is skipped without a compare call. Python 289 at 86% over 7,115 statements; UI 81 across 16 files; 4 Playwright; 31 gates. Bundle unchanged. See Phase 4.74.


### Added — overview summary contract assertions (2026-12-19)

- Existing overview API test now asserts latest_run selected_query_count=0, dataset_query_count=27 and absence of full query_ids for a normal unrestricted run.
- Counts unchanged; 31 gates reverified. See Phase 4.73.


### Added — real-browser theme switching, persistence and axe coverage (2026-12-19)

- Extended first Playwright flow to Settings: Dark theme attribute and axe, reload persistence, High contrast attribute and axe, return to Light.
- Playwright 4 passed (10.3 s); counts unchanged: UI 81, Python 289 at 85% / 7,115 statements, 31 gates. Bundle unchanged. See Phase 4.72.


### Added — zero-judgment relevance coverage test (2026-12-19)

- Added Datasets detail test covering a query with no judgments: "No judgments recorded", zero-positive warning, and missing-positive filtering remaining at 1 of 1.
- UI 81 across 16 files; Python 289 at 85% / 7,115 statements; 4 Playwright; 31 gates. Bundle unchanged. See Phase 4.71.


### Changed — run-list summaries expose selected_query_count instead of full query_ids arrays (2026-12-19)

- RunStore.list_runs returns a deduplicated selected_query_count; Overview/Runs indicators consume it. Run detail config keeps query_ids for the dashboard subset notice.
- Retry API test asserts summary counts and no query_ids payload. Counts unchanged: 289 Python at 85% / 7,115 statements, 80 Vitest across 16 files, 4 Playwright, 31 gates. Bundle dimensions unchanged; Vite 160.05. See Phase 4.70.


### Fixed — benchmark creation no longer leaves a pending run when job submission is rejected (2026-12-19)

- `/api/benchmarks` now cancels/deletes its newly created pending run if the local job queue rejects submission, matching retry-failed cleanup.
- Added API regression asserting 409 and unchanged run list. Python 289 at 85% over 7,115 statements; UI 80 across 16 files; 4 Playwright; 31 gates. See Phase 4.69.


### Fixed — POSIX launcher process-group cleanup covers shell descendants (2026-12-19)

- Spawn engine/shell in POSIX sessions; stop TERM→KILL the whole group and also clean up after normal shell exit, covering cargo-run descendants. Windows keeps direct-child terminate/kill. Direct launch_desktop startup_timeout now rejects non-finite values.
- Added POSIX-only sleeping-descendant test (launcher tests 6) and direct timeout guard assertion. Python 288 at 85% over 7,110 statements; UI 80 across 16 files; 4 Playwright; 31 gates. See Phase 4.68.


### Docs — relevance-threshold/fallback fairness and filter conjunction coverage (2026-12-19)

- Documented the same_relevance_threshold blocking rule and newest-usable automatic baseline selection in EVALUATION_METHODOLOGY, guarded by the docs verifier.
- Extended Datasets relevance-filter test with filter clearing, query id/text/category search, and search + missing-positive conjunction. Counts unchanged; 31 gates reverified. See Phase 4.67.


### Fixed — independent review: launcher parsing, retry cleanup, baseline comparability and subset count (2026-12-19)

- Desktop launcher rejects non-finite timeouts and backslash/control-character Local URLs; shell interruption cleanup now covers the whole post-spawn window.
- Retry-failed default naming uses source.config.name; queue rejection cancels/deletes the just-created pending retry run instead of leaving an orphan; tests cover default name and queue rejection.
- Auto-regression baseline selection iterates past unusable newer candidates; compare_runs now blocks rankings when relevance thresholds differ.
- Run summaries include query_ids; overview includes dataset_query_count; subset indicators use unique selected counts and no longer warn for all-query selections. Added Overview/Runs subset indicator tests.
- Python 287 at 85% over 7,110 statements; UI 80 across 16 files; 4 Playwright; 31 gates. Bundle unchanged; Vite 160.05. See Phase 4.66.


### Fixed — explicit grade-0 judgments are now visible in relevance coverage rows (2026-12-19)

- Relevance rows show all judgments sorted by grade/document id; grade-0 uses a neutral badge explicitly labeled “non-relevant”; queries with none say “No judgments recorded.” Header is “Judged documents (grade).”
- Extended Datasets test asserts the visible grade-0 badge after search. Counts unchanged: 77 Vitest, 285 Python at 85% / 7,094 statements, 4 Playwright, 31 gates. Bundle dimensions unchanged; Vite reports 160.04 with new hash. See Phase 4.65.


### Added — real-browser relevance-filter coverage (2026-12-19)

- Extended the Datasets Playwright flow to zero one imported query’s grades (still 99 judgments), assert 27 of 27 coverage rows, missing-positive isolation to 1 of 27, no-match empty state and axe smoke on the filtered relevance tab.
- Playwright 4 passed; UI unit 77; Python 285 at 85% / 7,094 statements; 31 gates. Bundle unchanged. See Phase 4.64.


### Added — searchable relevance coverage and missing-positive isolation (2026-12-19)

- Dataset detail relevance tab now has search over query id/text/category/all judged document ids and a “Missing positive judgment only” checkbox, Showing X of Y count, and an empty state.
- Added a Datasets detail test for grade-0 document search, missing-positive filtering and no-match state. UI 77 across 15 files; Python 285 at 85% / 7,094 statements; 4 Playwright; 31 gates. Bundle dimensions unchanged; Vite reports 160.05 kB gzip (new hash). See Phase 4.63.


### Added — retry-failed guard and browser-error test hardening (2026-12-19)

- Runner tests verify nonterminal run refusal and changed-dataset-snapshot refusal for create_retry_failed_run.
- RunDashboard test verifies a failed retry request leaves the original source visible, shows the API error, and does not navigate.
- Python 285 passed at 85% / 7,094 statements; Vitest 76 across 15 files; 4 Playwright; 31 gates. Bundle unchanged. See Phase 4.62.


### Added — explicit query-subset disclosure for retried runs (2026-12-19)

- RunDetail config now types optional `query_ids`; RunDashboard shows an info notice for subset runs: selected vs dataset query count, all providers only on that subset, not a full-dataset benchmark, comparisons limited to shared completed queries.
- Added RunDashboard test; UI 75 across 15 files; Python 284 at 85% / 7,094 statements; 4 Playwright; 31 gates. Bundle dimensions unchanged. See Phase 4.61.


### Added — retry failed queries as a new immutable run (2026-12-19)

- Added `create_retry_failed_run` and authenticated `POST /api/runs/{run_id}/retry-failed`: copies the source config/snapshot, selects sorted failed-call query ids, adds source lineage in notes, creates a fresh run, submits a job and leaves the failed source untouched. All providers rerun for selected queries, including previously successful calls.
- Added CLI `runs retry-failed <run-id> [--name] [--allow-partial] [--json]` and RunDashboard warning/button that navigates to the new run.
- Added API integration test, CLI test and two UI tests. Python 284 passed at 85% over 7,094 statements; Vitest 74 across 15 files; 4 Playwright; 31 gates. Entry 528.62 kB raw / 159.76 kB zlib-gzip, inside G15. See Phase 4.60.


### Fixed — automatic regression baseline selection now requires the frozen dataset content digest (2026-12-19)

- `RunStore.list_runs` exposes `dataset_sha256`; overview regression-alert candidate selection now requires it to match the latest run's snapshot before calling compare, so explicitly replaced dataset versions no longer suppress an older compatible baseline.
- Added a three-real-local-run API regression test with a compare spy; full suite 282 passed at 85% over 7,044 statements; 72 Vitest, 4 Playwright, all 31 gates. See Phase 4.59.


### Changed — Rust formatting and clippy gate for Tauri scaffold (2026-12-19)

- `verify-desktop.mjs` (G31 and three-OS desktop CI) now runs `cargo fmt --check` and clippy with all targets and warnings denied before cargo check/Rust unit test/launcher tests.
- All 31 gates reverified; counts unchanged (281 Python, 72 Vitest, 4 Playwright); bundle unchanged. See Phase 4.58.


### Added — real-API Playwright coverage for Datasets generate/download/import (2026-12-19)

- Added a fourth Playwright flow: Overview → Datasets; generate a distinct dataset version via the UI; accessible smoke of controls; detail; real canonical JSON download and count assertions; change only id/version; import via file input; open imported detail; axe smoke.
- All four Playwright flows pass together (10.4 s); 72 Vitest across 15 files; 281 Python at 85% / 7,044 statements; 31 gates pass. Bundle unchanged 528.55 kB raw / 159.75 kB zlib-gzip, inside G15. See Phase 4.57.


### Added — contextual remediation guidance for provider errors (2026-12-19)

- Added shared `errorRemediation(code)` guidance for actual provider error vocabulary and an honest unknown-code fallback.
- QueryInspector shows “Next step” under Evidence and Trace errors; RunDashboard failure breakdown rows show the same guidance by code without copying extra messages.
- Added known-code/fallback unit test plus QueryInspector/failure-breakdown assertions. UI tests 72 across 15 files; Python 281 at 85% / 7,044 statements; 3 Playwright flows; 31 gates pass. Entry 528.55 kB raw / 159.75 kB zlib-gzip (Vite 160.04), inside G15. See Phase 4.56.


### Added — three-OS CI definition for G31 desktop scaffold/launcher checks (2026-12-19)

- Added a desktop CI job matrix over Ubuntu/Windows/macOS that installs Linux Tauri/WebKit dependencies and runs `node scripts/verify-desktop.mjs` after uv sync; docs verifier requires this job definition. CI remains unobserved; this is not cross-platform execution evidence.
- 281 Python tests at 85% over 7,044 statements; 71 Vitest; 31 gates pass. See Phase 4.55.


### Added — gate G31 for the desktop scaffold and launcher (2026-12-19)

- Added `scripts/verify-desktop.mjs`: cargo check for the Tauri scaffold, its Rust loopback URL-validation unit test, and the five desktop launcher tests (URL validation, env-only handoff/cleanup, early exit, timeout, empty-command refusal).
- Approved G31 in GATES.md; ledger now reports 31/31 gates met. This verifies compile/unit/process-safety, not GUI/installer/signing packaging. Updated scorecard gate counts, definition of done, scripts index, Tauri feature row and changelog.


### Fixed — desktop launcher failure-path hardening (2026-12-19)

- Rejects empty engine/shell commands before spawning; guarantees engine cleanup if shell creation is interrupted; adds non-sensitive progress messages without printing the URL/token.
- Extends launcher test to the empty-command guard; architecture/development docs link the launcher and distinguish it from distribution. 281 Python tests at 85% over 7,044 statements; 71 Vitest; 30 gates pass. See Phase 4.53.


### Added — development-only desktop engine/shell launcher (2026-12-19)

- Added `scripts/desktop_launcher.py`: starts the current-environment Python engine, validates only a loopback-http `Local URL:` line, passes the URL/token solely through the Tauri shell child environment without printing or forwarding engine output, and stops the engine on shell exit, Ctrl+C, timeout or failure.
- Supports `--workspace`, positive `--timeout`, and shell command override; 5 fake-subprocess tests cover URL validation, env-only handoff/cleanup, invalid URL refusal, early exit, timeout and command construction.
- Explicitly a source-checkout development tool, not bundled/signed desktop packaging. 281 Python tests at 85% coverage over 7,044 statements; 71 Vitest tests; 30 gates pass. See Phase 4.52.


### Added — safe failure breakdown in run summaries, dashboard, reports and CLI (2026-12-19)

- Provider summaries now expose failed-call categories grouped by error code, error class and retryability with counts; message text is never copied and missing error records fall back to UNKNOWN_ERROR.
- RunDashboard Reliability & cost adds an accessible Failure breakdown table and no-failures state; Markdown/HTML reports and CLI `runs show` surface the same aggregation while messages stay in Query explorer.
- Added deterministic and real-failure aggregation tests, report assertions, two RunDashboard UI tests and CLI workflow assertions. 276 Python tests at 85% coverage over 7,044 statements; 71 Vitest tests across 15 files; 3 Playwright flows; all 30 gates pass. Bundle 525.74 kB raw / 158.56 kB zlib-gzip, inside G15. See Phase 4.51.


### Added — explicit overall quality-target assessment (2026-12-19)

- Added a dimension table assessing the objective's ≥9.2/10 target against current measurable evidence; the status is "not met / not independently scored", with blocking gaps for semantic calibration, broad live validation, desktop packaging, off-platform CI and independent security/accessibility review.
- No unresolved critical defect is claimed absent; no decimal score is fabricated. Scorecard verifier now requires the target assessment. 275 Python tests at 85% over 6,996 statements; 69 Vitest tests; 30 gates pass. See Phase 4.50.


### Fixed — stale methodology scope and missing observed-throughput definition (2026-12-19)

- Evaluation methodology now describes retrieval plus the delivered experimental answer-evaluation and consent-gated judge layers accurately, and replaces "judge uncertainty not implemented" with the separate judge bootstrap/repeat-agreement boundary.
- Replaced "No throughput/concurrency scaling is claimed" with the observed-throughput formula/window, null semantics and explicit non-comparability boundaries. Added docs-verifier guards. 275 Python tests at 85% over 6,996 statements; 69 Vitest tests; all 30 gates pass. See Phase 4.49.


### Fixed — stale limitation claims about browser onboarding and judge UI (2026-12-19)

- Scorecard no longer says first-run workspace/dataset setup starts in CLI after G25 onboarding exists; records current dataset interchange boundary (browser canonical JSON ≤2 MB; other formats/replace remain CLI).
- README now states judge results are uncalibrated, experimental and available through the consent-gated API/UI (with stored estimates), instead of implying there are no UI judge scores or only CLI support.
- Added verifier guards against both stale phrases. 275 Python tests at 85% over 6,996 statements; 69 Vitest tests; 30 gates pass. See Phase 4.48.


### Added — Overview throughput trend by provider and top-K (2026-12-19)

- Added completed/terminal calls-per-second and window fields to overview performance_trend, with latest-provider throughput already exposed.
- Generalized PerformanceTrendChart value formatting props with latency defaults preserved; added Overview Throughput trend using per-provider/execution-mode/top-K series separation, calls/s labels and explicit concurrency/retry/pause caveats.
- Added Overview API assertions and a chart formatting/series test. 275 Python tests at 85% coverage over 6,996 statements; 69 Vitest tests across 15 files; 3 Playwright flows; all 30 gates pass. Bundle 525.74 kB raw / 158.56 kB gzip, inside G15. See Phase 4.47.


### Added — CLI throughput parity and zero-window safety (2026-12-19)

- `runs show` text output now prints observed completed/terminal calls per second, window seconds and call counts plus the concurrency/retry/pause caveat; JSON already carried structured throughput and is asserted in the CLI workflow test.
- Guarded absent/non-positive windows and missing rates so CLI prints an unknown reason instead of formatting `None`; covered counts/rates from the real CLI workflow.
- 275 Python tests at 85% coverage over 6,996 statements; 68 Vitest tests; 3 Playwright flows; all 30 gates reverified. See Phase 4.46.


### Added — observed call throughput with explicit timing-window semantics (2026-12-19)

- Added per-provider `throughput` in run detail/overview: window seconds, completed and terminal calls/sec, covered counts and definition from timestamped completed/failed calls. Window includes run concurrency, retries, pause gaps and scheduling; unknown stays None, not zero.
- Added RunDashboard “Observed call throughput” table and throughput columns plus caveat in Markdown/HTML reports.
- Added deterministic throughput unit test, real-run assertions, report assertions and a RunDashboard tab test. 275 Python tests at 85% coverage over 6,987 statements; 68 Vitest tests across 15 files; 3 Playwright flows; all 30 gates pass. Bundle 525.74 kB raw / 158.56 kB zlib-gzip, inside G15. See Phase 4.45.


### Added — canonical dataset JSON import API and Datasets upload (2026-12-19)

- Added authenticated `POST /api/datasets/import` accepting a full canonical DatasetBundle with strict request/contract/semantic validation, located CONFIG_ERROR/DATASET_INVALID responses before write, 409 conflict without explicit replace, recomputed content SHA-256 and preserved synthetic/provenance flag.
- Added Datasets-page **Import dataset JSON** upload with 2 MB local limit, FileReader JSON parse guard, pending lock, inline API failure feedback, success counts/provenance notice, dataset list invalidation and Open imported dataset.
- Added 1 API import test and 2 Datasets import UI tests. 274 Python tests at 85% coverage over 6,966 statements; 67 Vitest tests across 15 files; 3 Playwright flows; all 30 gates pass. Bundle 525.74 kB raw / 158.56 kB zlib-gzip (Vite 158.85), inside G15. See Phase 4.44.


### Added — authenticated dataset JSON download in the explorer (2026-12-19)

- Added `GET /api/datasets/{dataset_id}/export?version=<version>` returning the canonical versioned dataset bundle as a JSON attachment with 401 auth, 404 missing dataset/version and 400 unsupported-format errors; files include Content-Disposition/root header/type protections. JSONL/BEIR/CSV/Parquet exports stay in the CLI.
- Added **Download dataset JSON** on the dataset detail page with displayed-version fetch, blob and safe filename, pending state, object-URL revocation and inline error feedback.
- Added 1 API export test and 1 DatasetDetail UI test. 273 Python tests at 85% coverage over 6,937 statements; 65 Vitest tests across 15 files; 3 Playwright flows; all 30 gates pass. Bundle 525.67 kB raw / 158.54 kB zlib-gzip (Vite 158.83), inside G15. See Phase 4.43.


### Added — authenticated synthetic dataset generation API and Datasets UI (2026-12-19)

- Added `POST /api/datasets/generate` with strict seed/dataset_id/version/replace validation, unknown/bool-type rejection, 409 conflict without replace, explicit replace semantics, deterministic 52/27/99 counts and checked content SHA-256 response. Existing CLI generation remains.
- Added a Datasets-page generator form with client validation, explicit replace checkbox, pending locks, API error feedback, success counts/open-generated-dataset link and dataset list invalidation. Replaced the stale “use CLI to generate” guidance.
- Added 1 API integration test and a new Datasets UI test file with 2 tests. 272 Python tests at 85% coverage over 6,925 statements; 64 Vitest tests across 15 files; 3 Playwright flows; all 30 gates pass. Bundle 525.24 kB raw / 158.47 kB zlib-gzip (Vite 158.76), inside G15. See Phase 4.42.


### Fixed — report supplement audit: summary-only projection and metadata hardening (2026-12-19)

- JSON reports no longer leak answer-artifact `producer` metadata (generator endpoint/config, per-query request receipts/response ids) from stored answer evaluations. `attach_evaluation_supplement` now projects an explicit allow-list of identity, evaluator/provider/coverage/summary fields and safe artifact fields only; a regression test injects producer endpoint/receipts and asserts they are omitted.
- Coverage facts now report `partial` when counts/missing ids indicate it, `coverage not recorded` for missing/invalid counts, and never claim full from absent metadata.
- Non-dict `summary` no longer crashes Markdown/HTML report exports; HTML fact pairs are wrapped so labels/values stay paired across responsive layouts; evaluation-id headings no longer break on backticks.
- 271 Python tests at 85% coverage over 6,896 statements; 62 Vitest tests; 3 Playwright flows; all 30 gates pass; bundle unchanged. See Phase 4.41.


### Fixed — failed Reports refresh no longer leaves stale actions enabled (2026-12-19)

- Download and Open in tab now also disable on `reportQuery.isError`; a refetch that rejects after cached data existed shows the error block with no stale download/open action. Open in tab also disables while fetching.
- Added a Reports UI test (62 Vitest tests total) covering cached report → manual refresh rejection → error visible → Download/Open disabled, Refresh retry still available. 270 Python tests at 85% coverage over 6,867 statements; 3 Playwright flows; all 30 gates pass. Bundle 525.17 kB raw / 158.45 kB zlib-gzip, inside G15. See Phase 4.40.


### Added — Reports refresh control and evaluation-supplement copy (2026-12-19)

- Added a **Refresh report** button to the Reports preview toolbar. It refetches the current format, disables itself while fetching with **Refreshing report…**, and disables Download buttons during the refresh so stale previews cannot be downloaded as current.
- Changed “What every report includes” to “What reports include” and listed stored answer/judge evaluation summaries as a separate supplement for HTML/Markdown/JSON only.
- Added a Reports UI test for the manual refresh path; 61 Vitest tests across 14 files, 270 Python tests, 3 Playwright flows, all 30 gates pass. Bundle is 525.17 kB raw / 158.44 kB zlib-gzip (Vite 158.73), inside G15. See Phase 4.39.


### Fixed — Reports evaluation supplement freshness and browser coverage (2026-12-19)

- Revisited Reports after a stored judge evaluation in the completed-run Playwright flow; it now shows both deterministic and uncalibrated LLM-judge supplement sections. The HTML report is fetched and loaded as a main document for the standard 13-rule axe smoke.
- Fixed a stale report cache exposed by that flow: Reports had a 10s staleTime and no evaluation-version key, so an earlier pre-evaluation preview was reused. Answer-evaluation and judge-creation success now invalidate `["report"]` queries, and Reports always revalidates on mount (`staleTime: 0`) so CLI/API-created evaluations are picked up too. The active-run progress re-keying test still passes.
- No count changes: 270 Python tests at 85% coverage over 6,867 statements, 60 Vitest tests across 14 files, 3 Playwright flows, all 30 gates pass. Bundle unchanged at 524.80 kB raw / 158.29 kB zlib-gzip. See Phase 4.38 in the scorecard.


### Added — stored evaluation summaries in technical reports (2026-12-19)

- HTML, Markdown and JSON run reports now include a separate **Supplementary answer-artifact evaluations** section when stored deterministic answer evaluations or uncalibrated LLM-judge estimates exist. It shows identity, coverage and summary metrics only, states that evaluations do not change retrieval rankings or form a composite score, and excludes full result bodies/raw judge outputs. CSV remains retrieval-only; reports without evaluations are unchanged.
- Wired the supplement into both CLI `report` and authenticated report API exports. New reporting/API/CLI tests cover HTML/Markdown/JSON inclusion, CSV exclusion, JSON summary shape without `result`/`raw_content`, and escaping of untrusted labels. 270 Python tests at 85% coverage over 6,867 statements; 60 Vitest tests; 3 Playwright flows; all 30 gates pass.
- Updated README, features, architecture, changelog and Phase 4.37 scorecard evidence.


### Fixed — independent LLM-path security audit and hardening (2026-12-19)

- Blocked URL-redirect credential leaks: the shared urllib transport now returns 3xx responses as HTTP errors instead of following them and replaying Authorization to another URL. Added a real loopback server regression proving a 302 is never followed.
- Closed a concurrent-generation lock escape: the LLM action now also requires extractive generation to be idle, both LLM and judge inputs/consent lock via the shared pending state during any generation/evaluation request, and answers-document changes reset judge consent/creation state.
- Wrapped generator transport `ProviderError` as typed `LLMGenerationCallError` (API 502 `LLM_GENERATION_CALL_FAILED`) and moved CLI output/report collision rejection before network work.
- Fixed context-budget accounting to include evidence titles (a long title can consume the remaining budget), and enabled strict validation (`strict=True`) for generator and judge model output so string/float/bool ranks or ordinals are rejected.
- Scoped stored judge selection to the current run, gated detail rendering on current-list membership, and made creation focus one-shot via a ref so manual selection survives list refetch.
- Updated runtime limitation strings and stale docs that said generation had no UI, no browser judge call existed, response errors were written to reports, or reports were written on failed generation. Refreshed counts to 269 Python tests / 6,784 statements at 84% coverage and 60 Vitest tests across 14 files; 3 Playwright flows; all 30 gates pass; bundle unchanged at 524.80 kB raw / 158.29 kB zlib-gzip. See Phase 4.36 in [docs/QUALITY_SCORECARD.md](docs/QUALITY_SCORECARD.md).

- Complete live tenant validation for Microsoft adapters (limited Graph Search sign-in smoke done; Copilot licence and Work IQ enablement pending); live-provider verification for generated answers and LLM judges; human calibration/semantic groundedness; verified desktop packaging. See [docs/ROADMAP.md](docs/ROADMAP.md).

### Added — Playwright judge-creation flow and saved-record metadata fix (2026-12-19)

- Extended the fake loopback endpoint to answer both generation and judge requests. The completed-run Playwright flow now fills judge endpoint/model/repeats 2, verifies consent-gated enabling, waits for a real judge-creation POST returning 201, checks the stored notice/faithfulness detail, runs axe smoke, takes a screenshot, and asserts 81 total server requests (27 generation + 54 judge).
- Fixed a real API response bug found by that flow: `save_judge_evaluation` lacked list metadata (`summary`, `coverage`, `provider`, `answer_artifact`, evaluator object) expected by the frontend after 201, causing a blank page. The saved record now includes those fields; the API test asserts them.
- Updated README, development docs (including a stale “two Chromium flows” statement), changelog and Phase 4.35 scorecard. 3 Playwright flows, 57 Vitest tests across 14 files, 257 Python tests with 84% coverage over 6,773 statements and all 30 gates pass; bundle unchanged at 524.80 kB raw / 158.29 kB zlib-gzip.
- Scope: fake loopback endpoint only; no live provider; the judge remains uncalibrated and the flow reuses the existing local run/answer artifact.


### Added — Evaluation Lab consent-gated LLM-judge creation form (2026-12-19)

- Added a **Run the LLM judge on the loaded answer artifact (experimental)** panel: endpoint URL, model identifier, repeats (1–10) and explicit content-upload consent. It requires the currently loaded answer document and full selected-query coverage (Allow partial coverage disables it) and never has an API-key field.
- The form posts to `POST /api/runs/{run_id}/judge-evaluations`; success caches/prepends the new evaluation and selects it in the Stored LLM-judge estimates panel. Inputs/consent lock while pending; editing the endpoint clears consent and prior success; new answer uploads clear judge consent. Copy distinguishes the creation form from the read-only stored-estimates view.
- Added 2 Evaluation Lab UI tests and gate G30 (`scripts/verify-judge-ui.mjs`), updated old pre-judge assertions, README, architecture, features, roadmap, methodology, development docs, changelog and Phase 4.34 scorecard. 57 Vitest tests across 14 files, 257 Python tests, 3 Playwright flows and all 30 gates pass; bundle 524.80 kB raw / 158.29 kB zlib-gzip inside G15.
- Scope: component-test verified only; no Playwright judge-creation flow yet and no live judge provider. Judge remains uncalibrated; after form submission a browser-triggered judge call now exists via the consent-gated API.
- The generation model field label became "LLM model identifier" (was "Model identifier") so it no longer collides with the new "Judge model identifier" in strict accessible-label queries; this was caught by the Playwright G5 flow and fixed before the final all-green rerun.


### Added — consent-gated LLM-judge evaluation creation API (2026-12-19)

- Added authenticated `POST /api/runs/{run_id}/judge-evaluations`: strict JudgeModelConfig and answer-document validation, required explicit consent, optional `bootstrap_samples` 0–20000, fixed server `COPILOT_RAG_JUDGE_API_KEY` only. It judges every selected answer, persists one immutable evaluation on success (201, returning the stored evaluation), and refuses invalid/partial input before transport with no partial save.
- Added one comprehensive API test and gate G29 (`scripts/verify-judge-api.mjs`) covering 401/no-consent/strict-config/remote-no-key refusals before transport, a 27-answer 2-repeat fake-transport evaluation (54 calls), list/detail readback, no partial save and missing-run 404. Updated the old read-only POST-404 assertion.
- Updated README, architecture, features, roadmap, methodology, security, development docs, scorecard and verifier. 257 Python tests passed with 84% coverage over 6,773 statements; UI 55 tests across 14 files; 3 Playwright flows; all 29 gates reverified. Bundle unchanged at 524.72 kB raw / 158.28 kB zlib-gzip.
- Scope: fake-transport-only, uncalibrated judge via synchronous API; no browser-triggered judge UI/API-key field, live-provider verification, claim extraction, calibration or second-rubric evidence.


### Fixed — revoke LLM consent on endpoint edits and lock pending inputs (2026-12-19)

- Editing the Evaluation Lab LLM endpoint now clears the explicit consent checkbox, disables Generate with LLM endpoint, and resets the prior success review; the existing generated document remains available for evaluation until regenerated.
- Endpoint/model/temperature/max-token inputs and the consent checkbox now lock while an LLM request is pending, preventing a returned document from corresponding to unconfirmed edited settings. Model/temperature/max-token edits clear the prior success review too.
- Extended the deferred-request UI test and added an endpoint-edit consent-revocation test. Updated guide and Phase 4.32 scorecard; 55 Vitest tests across 14 files, 256 Python tests, 3 Playwright flows and all 28 gates pass. Bundle remains 524.72 kB raw / 158.28 kB zlib-gzip inside G15.
- Scope: UI consent/pending-input hardening only; no API/engine change.


### Fixed — lock Evaluation Lab context controls during in-flight requests (2026-12-19)

- Run and provider selects and the answer-artifact file input now lock while an extractive/LLM generation or evaluation request is pending. This prevents changing context mid-flight and loading a returned document under a different selected provider.
- Added a deferred-promise Evaluation Lab UI test proving controls disable while the LLM request is pending and re-enable after success with the document loaded. Updated the LLM guide and Phase 4.31 scorecard evidence; 54 Vitest tests across 14 files, 256 Python tests, 3 Playwright flows and all 28 gates pass. Bundle 524.72 kB raw / 158.28 kB zlib-gzip remains inside G15.
- Scope: UI race-hardening only; no API/engine change and no claim against programmatic/external context mutation.


### Added — Playwright coverage of LLM answer generation with a fake loopback endpoint (2026-12-19)

- Extended the completed-run Playwright flow with a temporary Node HTTP OpenAI-compatible server on an ephemeral loopback port. It returns valid one/two-citation answers and records 27 requests; cleanup runs in `finally`.
- The flow now verifies the LLM panel's consent gate, real `/api/runs/{run_id}/llm-answers` 200, loaded notice and source, 27/27 generated answers and claims, two-citation review, axe smoke, screenshot, JSON download, Evaluate answers 201 and stored generator metadata.
- Updated scorecard Phase 4.30, guide/README scope and verifier assertion. 3 Playwright flows, 53 Vitest tests across 14 files, 256 Python tests and 28 gates pass; bundle unchanged (524.72 kB raw / 158.29 kB gzip). No new gate: G5 runs the browser suite.
- Scope: fake loopback endpoint only, no live model claim; the flow reuses the completed local run and no external network.


### Added — consent-gated Evaluation Lab LLM answer-generation panel (2026-12-19)

- Evaluation Lab now has a **Generate answers with a configured LLM endpoint** panel: endpoint URL, model, temperature, max-token inputs and an explicit content-upload consent checkbox. The button stays disabled until valid fields and consent; it posts the selected run/provider to `POST /api/runs/{run_id}/llm-answers` without accepting an API key or env-var name.
- On success the returned document fills the answer-artifact slot with an LLM source label, generated/answered/abstained/claim counts, an all-citation review, JSON download and existing Evaluate answers handoff. Provider changes clear LLM output and consent; API errors show inline without filling the slot. No generation record or auto-evaluation is stored.
- Added three Evaluation Lab UI tests and gate G28 (`scripts/verify-llm-answer-ui.mjs`), updated hero copy and current docs. 256 Python tests remain passing with 84% coverage over 6,737 statements; 53 Vitest tests across 14 files and 3 Playwright flows pass; entry is 524.72 kB raw / 158.29 kB zlib-gzip (Vite 158.58), within G15; all 28 gates reverified.
- Scope: UI component tests only (no Playwright flow with a model endpoint), fake-transport evidence only, synchronous with no progress/cancel, and no live-provider reuse/calibration claim.


### Added — stateless authenticated LLM answer-generation API (2026-12-19)

- Added `POST /api/runs/{run_id}/llm-answers`: normal bearer auth plus Host/Origin checks, required boolean `allow_content_upload: true`, strict typed generation config, unknown-field rejection and required completed selected-query context. For remote endpoints the server reads only fixed `COPILOT_RAG_GENERATION_API_KEY` (requests cannot choose an env-var name); loopback HTTP needs no key. The response returns `api_key_used` plus the in-memory document/report, stores nothing and does not auto-evaluate. Upstream HTTP and invalid model output map to structured 502 codes.
- Added one comprehensive API test in `tests/test_api.py`, gate G27 (`scripts/verify-llm-answer-api.mjs`) and current docs updates. 256 Python tests passed with 84% coverage over 6,737 statements; UI 50 tests across 14 files; 3 Playwright flows; all 27 gates reverified.
- Scope: synchronous single-call, fake-transport only; no live model, no UI/browser generation control, no repeat variance, no generated-artifact persistence or calibration claim.


### Added — optional CLI LLM answer generation with strict evidence-bound output (2026-12-19)

- Added experimental `llm_answer_generation.py` and `answers generate-llm`: opt-in OpenAI-compatible chat-completions calls after explicit consent, HTTPS-or-loopback endpoint validation, remote API-key requirement from the environment. Fixed `llm-answer-v1` system prompt and one JSON message contain only question and bounded recorded evidence with 1-based context `hit_rank`, title/text/truncation metadata; no tools/functions/retrieval loop.
- Strict `answered`/`abstained` JSON and citation validation (non-empty answered text, every claim cites at least one unique in-range rank, abstained empty); structured `INVALID_LLM_GENERATION_OUTPUT`, HTTP and malformed-response errors. Successful output becomes an ordinary AnswerArtifactDocument with claim ids, citations, prompt/config hashes, per-query request/response receipts and optional report (raw outputs, usage, SHA-256, evidence metadata).
- Added 11 tests in `tests/test_llm_answer_generation.py`, gate G26 (`scripts/verify-llm-answer-generation.mjs`), and [docs/LLM_ANSWER_GENERATION.md](docs/LLM_ANSWER_GENERATION.md); updated README, architecture, features, roadmap, methodology, security, development docs and scorecard. 255 Python tests passed with 84% coverage over 6,703 statements; UI 50 tests across 14 files; 3 Playwright flows; all 26 gates reverified.
- Scope: fake-transport single-call evidence only; no live provider verification, no UI/API generation flow, no persistence or auto-evaluation, no repetition-variance/calibration claim. Valid generated JSON can still be wrong or prompt-injected.


### Added — load deterministic demo from an empty initialized workspace (2026-12-19)

- Added authenticated idempotent `POST /api/workspace/demo-dataset` (requires initialized workspace; validates unknown fields and seed range; setup lock) and factored shared `seed_demo_dataset` used by `bootstrap_workspace`.
- Replaced the terminal-only no-dataset Overview copy with a `SeedDemoAction` button: calls the route, shows pending/error feedback and invalidates overview/datasets queries.
- Extended API onboarding tests for pre-init 409, invalid/unknown seed rejection, creation, idempotence and dataset count; added 2 SeedDemoAction component tests included in G25. Reworked the onboarding Playwright flow to create an empty workspace and then load the demo from Overview. 244 Python tests passed with 84% coverage over 6,489 statements; 50 Vitest tests across 14 files, 3 Playwright flows, typecheck/build and all 25 gates pass; entry 524.63 kB raw / 158.27 kB gzip is inside G15. Scope is the known synthetic demo only, not a general download/import UI.


### Added — adversarial judge prompt-boundary tests and documentation (2026-12-19)

- Added two tests to `tests/test_llm_judge.py`: injected instruction overrides, fake role messages, tool tags, JSON-delimiter breakouts and newlines in every untrusted field stay inside a single five-field JSON user message; the system message stays byte-identical, roles stay system→user, newlines stay escaped and no tools/functions/tool_choice field appears. A fake model response adding a claim or invented evidence id `E999` becomes `invalid_output` with null metrics.
- Documented the structural invariants and residual prompt-injection risk in EVALUATION_METHODOLOGY and SECURITY; updated scorecard limitation wording and Phase 4.25 evidence. 244 Python tests passed; 84% coverage over 6,477 statements; UI 48 tests across 13 files; 3 Playwright flows; all 25 gates were reverified. G11 already runs the whole judge suite, so no new gate.
- This validates containment/structure, not model obedience; prompt injection can still bias semantic verdicts. No resistance-rate or security-guarantee claim is made.


### Added — isolated Playwright onboarding flow and accessibility smoke (2026-12-19)

- Added a third Playwright test that spawns an intentionally uninitialized engine on a second loopback port, opens its authenticated launch URL, verifies the first-run setup gate and token stripping, runs axe smoke with zero violations, creates the demo workspace in-browser and confirms Overview with the expected 27 queries / 52 documents / 99 judgments; cleanup kills the server and removes its workspace.
- Updated README, development docs, changelog and scorecard E2E counts to 3 flows. 242 Python tests, 48 Vitest tests across 13 files and 3 Playwright tests pass; all 25 gates were reverified. No new gate: G5 runs the full E2E suite and G25 covers API/component onboarding.
- Scope: Chromium at 1440×1000; the demo path is browser-tested, the empty-workspace alternative remains API/component tested; no manual screen-reader or full WCAG claim.


### Added — first-run workspace setup from the browser (2026-12-19)

- `serve` can start on an uninitialized local path. The existing per-process bearer token still guards all `/api/*` requests. `GET /api/workspace/status` reports initialized state, health remains available, and every other API route returns structured 409 `WORKSPACE_NOT_INITIALIZED` until setup; reads never create the database.
- `POST /api/workspace/initialize` validates unknown fields, boolean `seed_demo` and the seed range, serializes concurrent starts, is idempotent on retries and uses a shared `bootstrap_workspace` helper also used by CLI `init`. It can create an empty workspace or seed the deterministic synthetic demo.
- Added a `WorkspaceGate` above app routes: loading/error/retry states, local-only explanation, checked-by-default demo choice, explicit create action, setup failure message and status refetch on success. Existing initialized workspaces pass straight through.
- Added 2 API tests and 3 UI component tests, gate G25 (`scripts/verify-workspace-onboarding.mjs`), and updated feature/architecture/roadmap/development/README/scorecard docs. 242 Python tests passed (84% over 6,477 statements); 48 Vitest tests across 13 files pass; typecheck/build pass (entry 524.58 kB raw / 158.25 kB gzip, still inside G15); all 25 gates were reverified. This is not remote onboarding or an auth bypass.


### Fixed — atomic SQLite schema DDL with rollback on injected failure (2026-12-19)

- `_execute_schema_script` now wraps fresh schema creation (including the `PRAGMA user_version = 1` stamp) and same-generation idempotent DDL in an explicit `BEGIN IMMEDIATE … COMMIT` transaction with rollback on error. A mid-script failure can no longer leave an unversioned half-schema or a partial table from a reopen attempt.
- Added two injected-SCHEMA failure tests: failed fresh init leaves zero objects/version 0 and can retry cleanly; failed current-version DDL leaves no partial table and keeps version 1. Updated schema policy/architecture/development/changelog/scorecard. 240 Python tests passed; 84% coverage over 6,441 statements; UI remains 45 tests; Ruff clean; all 24 gates reverified.
- Scope remains no automatic repair/retry, backup or cross-version migration; persistent failures surface to the caller.


### Changed — schema-guard-first workspace init and single schema constant (2026-12-19)

- `Workspace.initialize()` now invokes the `RunStore` schema guard before creating `config.toml`/`.workspace.json`; a newer or unmigrated database cannot cause partial setup metadata writes. Directory creation still precedes validation.
- Replaced the duplicate package-level `SCHEMA_VERSION = "1.0"` literal with an explicit re-export from `models.SCHEMA_VERSION`, so the public constant cannot drift from the dataset contract.
- Added two assertions to the existing G23 test files and updated schema-policy, architecture, development, scorecard and changelog docs. 238 Python tests passed; 84% coverage across 6,431 statements; UI remains 45 tests; Ruff is clean and all 24 gates were reverified.


### Added — concurrency-aware synthetic local scale probe (2026-12-19)

- `scripts/performance_probe.py` now accepts `--concurrency` 1–32 (default 1), sets `RunConfig.concurrency`, records `workload.concurrency`, and emits v2 report id `synthetic-local-scale-v2`. The new `run_benchmark_pairs_per_second` object reports per-trial `pairs_per_run / wall-clock seconds`, median/min/max and the definition (inclusive of runner/store/reporting overhead, local engineering measurement only).
- Added two tests covering a real concurrency-4 local run, derived throughput fields and out-of-range CLI rejection. Updated development/scripts/README/roadmap/changelog/scorecard. 236 Python tests passed; coverage remains 84% over 6,431 statements; UI remains 45 tests and all 24 gates were reverified. No new gate: the probe is optional engineering measurement, not a threshold; single local runs are not performance claims.
- Remaining probe work: separate UI/HTTP latency, SQLite-contention decomposition, many-provider and larger-corpus measurements.


### Added — bootstrap uncertainty intervals for calibration coefficients (2026-12-19)

- `answers calibration-score` and `answers calibration-agreement` now accept `--bootstrap-samples` (default 1000; 0 disables). They run a seeded (20260717) paired-item percentile bootstrap and report 95% intervals for claim-verdict Cohen's κ and answer-relevance quadratic-weighted κ (both per annotator pair). Each interval records low/high, total/defined/undefined samples and threshold_met; `low`/`high` are null for n<2, disabled samples, or fewer than 95% defined resamples. The top-level `bootstrap` object records seed, confidence, required defined share and method.
- Added a deterministic bootstrap test (point-estimate containment, repeated-seed equality, n<2/all-undefined/samples=0 null bounds) plus CLI metadata assertions; existing G22/G24 cover the new code. Updated methodology, README, features, architecture, roadmap, ADR 0006 addendum, development docs, changelog and scorecard.
- 234 Python tests passed with 84% coverage over 6,431 statements; UI remains 45 tests; Ruff is clean and all 24 gates were reverified. Intervals cover item-resampling variability for labelled subsets only; no human annotations have been collected and the judge remains uncalibrated and single-judge.


### Added — pairwise multi-annotator calibration agreement (2026-12-19)

- Added `answers calibration-agreement <evaluation-id> --labels-file A.json --labels-file B.json [...]`. It validates every filled worksheet with the calibration-score provenance/expected-item/label rules, enforces unique annotator ids (blank ids fall back to `annotator_N`) and nonempty label sets, and reports pairwise complete-case n plus raw, exact, within-one and chance-corrected κ (Cohen for claim verdicts, quadratic-weighted for relevance). Summary fields average only defined κ values and report how many pairs were defined; missing labels are never imputed.
- Added a 3-annotator CLI test covering differing pair n, defined and undefined κ, summary means, duplicate-id/single-file rejection and no persistence; gate G24 (`scripts/verify-annotator-agreement.mjs`) runs it. Updated validation/methodology/roadmap/ADR/feature/scorecard docs, including explicit no-consensus/no-confidence-interval/no-study boundaries.
- 233 Python tests passed with 84% coverage over 6,375 statements; UI remains 45 tests; Ruff is clean and all 24 gates were reverified. No human annotations have been collected and the judge remains uncalibrated and single-judge.


### Fixed — fail-closed SQLite schema-version guard and dataset manifest version validation (2026-12-19)

- `RunStore` no longer restamps `PRAGMA user_version` on every open. It initializes an empty database, reopens current schema-1 databases with same-generation DDL, refuses unversioned databases that already contain objects, and raises `ConfigError` for newer, negative or unmigrated older versions without restamping or adopting tables. The connection is closed on failure. WAL is enabled after the guard. No migration is registered and this is not an integrity checker or backup.
- `DatasetManifest.schema_version` now rejects any value other than `SCHEMA_VERSION = "1.0"` (absent values still default), wrapped by the canonical loader as `DatasetValidationError`.
- Added [docs/SCHEMA_COMPATIBILITY.md](docs/SCHEMA_COMPATIBILITY.md) with the state table and migration checklist, nine new tests, gate G23 (`scripts/verify-schema-compatibility.mjs`), and architecture/feature/roadmap/README/scorecard updates. 232 Python tests passed with 84% coverage over 6,294 statements; UI remains 45 tests; all 23 gates were reverified.


### Added — human-review judge calibration worksheet and agreement scorer (2026-12-19)

- Added experimental CLI `answers calibration-template <evaluation-id> --answers <artifact.json> --output <worksheet.json>`. It validates the exact answer-artifact hash and query coverage against a stored judge evaluation, reconstructs bounded judge-visible evidence from recorded context and verifies its metadata, then writes blank claim-verdict and answer-relevance items with questions, answers, claim text, rubric, stable ids and null labels. Judge verdicts/reasons are omitted from items (procedural blinding, not cryptographic).
- Added `answers calibration-score <evaluation-id> --labels-file <filled.json>`. It validates provenance, item kinds and label domains; supports unlabeled items; reports coverage, confusion matrices, raw/exact/within-one agreement, claim-verdict Cohen's κ and quadratic-weighted answer-relevance κ, disagreements and limitations. Undefined coefficients stay `null`; scores are not persisted and there is no API/UI flow or confidence interval.
- Added three tests and gate G22 (`scripts/verify-judge-calibration.mjs`), plus methodology, README, feature/architecture/roadmap, ADR 0006 addendum and scorecard updates. No human labels have been collected, so the judge remains explicitly uncalibrated and single-judge; this workflow does not establish inter-annotator reliability, ground truth or a calibrated score.
- 223 Python tests passed with 84% coverage over 6,266 statements; UI remains 45 tests; all 22 gates were reverified.

### Added — reproducible dependency-advisory audit script and CI job (2026-12-19)

- Added `scripts/audit-dependencies.mjs`: exports the frozen Python lock (all groups/extras), runs pinned `pip-audit 2.10.1` against OSV, then runs `pnpm --dir apps/app audit --prod` and the full `pnpm audit`. The local run passed all three checks.
- Added a `dependency-audit` job to `.github/workflows/ci.yml` invoking that script, and extended the docs gate's CI assertions to require it. CI execution on GitHub-hosted runners has still **not been observed**; results are point-in-time, network-dependent advisory lookups and this is not a gate, SBOM/SLSA guarantee or independent security review.
- Updated SECURITY.md, DEVELOPMENT, scripts README, feature inventory, roadmap, changelog and scorecard for the audit automation.

### Verified after dependency-audit automation

- 220 Python tests passed; 84% coverage over 6,011 statements. UI remains 45 tests across 12 files; the dependency-audit script exited 0 locally with no known vulnerabilities in Python OSV and both Node graphs.
- All 21 gates were reverified; no provider, LLM or judge endpoint was called.

### Security — dependency advisory audit and upgrades (2026-12-19)

- Ran a point-in-time Python lock audit via `uv export --frozen --all-groups --all-extras` → `pip-audit --vulnerability-service osv`: `pyarrow 20.0.0` was flagged (PYSEC-2026-113 / CVE-2026-25087, fixed in 23.0.1). Raised the requirement to `pyarrow>=23.0.1,<24`, relocked to 23.0.1 and re-audited all 83 resolved packages: no known vulnerabilities.
- Ran `pnpm --dir apps/app audit --json`: production tree flagged four `react-router-dom 6.30.6` advisories including a high-severity ReDoS (fixed line ≥7.18.3). Upgraded to 7.18.8. The dev-inclusive audit then flagged Vitest 3.2.7/tinypool advisories; upgraded to Vitest 4.1.12 and changed the config type import to `vitest/config` for v4. Both production-only and full audits now report zero advisories.
- The rebuild entry became 509.91 kB raw / 154.62 kB zlib-gzip (Vite reports 154.90 kB) with 11 lazy page chunks and 18 JS chunks; still under G15 (600/170 kB). Frozen lockfiles, SECURITY.md's new audit section, the feature matrix, architecture/roadmap notes and scorecard are updated. Audit results are point-in-time, not continuous CI scanning, an SBOM/SLSA guarantee or an independent security review.

### Verified after dependency remediation

- 220 Python tests passed; 84% coverage over 6,011 statements. UI 45 tests across 12 files, typecheck, production build and two Chromium E2E flows passed; `pnpm audit` reported zero advisories after both upgrades. Ruff passes.
- All 21 gates were reverified; no provider, LLM or judge endpoint was called.

### Fixed — invalid provider-plugin env uses the CLI error envelope (2026-12-19)

- After adding the plugin loader, `providers list --json` was the only CLI command callback not wrapped in the shared `_errors` context manager. A missing `COPILOT_RAG_PROVIDER_PLUGINS` module printed a Python traceback and exited 1; `providers show` already returned the structured `CONFIG_ERROR` envelope.
- Wrapped `providers list` and added a real-CLI `tests/test_provider_plugins.py` regression: missing module yields `{"ok": false, "error": {"code": "CONFIG_ERROR", ...}}` on stdout, exit 2, and no stderr traceback. Existing gate G18 runs this suite, so no new ledger gate was added.
- Updated plugin guide, development guide, feature note, changelog and scorecard. Valid plugin listing, example-adapter loading and all other CLI/API error paths are unchanged.

### Verified after provider-plugin env error fix

- 220 Python tests passed; 84% combined statement/branch coverage over 6,011 statements. Ruff and UI typecheck pass; UI remains at 45 tests across 12 files.
- All 21 gates were reverified; no provider, LLM or judge endpoint was called.

### Fixed — non-string provider keys return a structured 400 instead of 500 (2026-12-19)

- A malformed-request sweep found list/dict provider selections (`{"provider": ["local-bm25"]}`, `{"provider": {"local-bm25": "x"}}`, and the API `key` fallback) raised an unhashable-type `TypeError` in the benchmark config builder; real API preflight returned HTTP 500.
- API and CLI config-file paths now require a string provider key before membership lookup and raise `ConfigError`. Preflight returns HTTP 400 `CONFIG_ERROR`; the CLI rejects array/table provider values. A broader sweep of top-level config fields/provider subfields found no other non-domain exception in that slice (not exhaustive fuzzing).
- Added three parameterized real-server API cases and one CLI config-file case, gate **G21** (`scripts/verify-provider-key-validation.mjs`), a feature matrix note and scorecard/phase updates.

### Verified after provider-key request validation

- 219 Python tests passed; 84% combined statement/branch coverage over 6,010 statements. Ruff and UI typecheck pass; UI remains at 45 tests across 12 files.
- All 21 gates were reverified; no provider, LLM or judge endpoint was called.

### Added — chance-corrected claim-verdict repeat agreement via Fleiss' κ (2026-12-19)

- Added `llm_judge.fleiss_kappa` and per-answer `claim_verdict_fleiss_kappa` for claim-verdict repeats. It uses claims as items, valid repeats as raters and verdict categories; it is computed only with at least two valid repeats, at least two claims, equal ratings per claim and category variation. Otherwise it is `null`, never silently 0 or 1. Raw modal agreement and answer-relevance ordinal agreement remain unchanged; answer relevance has no chance-corrected coefficient.
- Judge summaries now include `claim_verdict_fleiss_kappa_mean` and `claim_verdict_fleiss_kappa_n` for defined answers. CLI output and the Evaluation Lab stored-estimates panel show the chance-corrected claim-verdict mean and explicitly label it repeat consistency, not human calibration or inter-rater reliability. The UI detail also shows per-query κ.
- Added a known-example/undefined-design test plus repeated-judgment, summary and Evaluation Lab assertions, gate **G20** (`scripts/verify-judge-agreement.mjs`), the methodology formula/guards and an explicit boundary that no confidence interval, independent-human-rater study, calibration labels or live judge provider exists.

### Verified after Fleiss' kappa reporting

- 215 Python tests passed; 84% combined statement/branch coverage over 6,006 statements. Ruff and UI typecheck pass; UI remains at 45 tests across 12 files.
- All 20 gates were reverified; no provider, LLM or judge endpoint was called.

### Fixed — malformed dataset imports fail closed (2026-12-19)

- A targeted malformed-export probe found raw exceptions escaping the import boundary: non-array JSON top-level collections (`TypeError`), invalid UTF-8 JSON/CSV (`UnicodeDecodeError`), non-object BEIR metadata (`AttributeError`), extreme BEIR grades (`OverflowError`), CSV qrel grades (`ValueError`), invalid Parquet qrels and corrupt Parquet reads (`ValidationError`/library exception). An explicit non-object JSON manifest was also silently ignored, and unknown combined-JSONL `record_type` rows were silently dropped.
- Added parsed-shape guards and shared numeric qrel-grade handling. Missing, blank, non-numeric, `NaN` and infinite grades now raise `DatasetValidationError` instead of escaping or silently becoming grade 0. CSV/TSV decode/parser errors, JSON manifest/array shape errors, BEIR metadata errors, unknown JSONL record types and Parquet read/qrel errors are wrapped. Valid round-trips are unchanged.
- Added eight `tests/test_import_robustness.py` mutation regressions and gate **G19** (`scripts/verify-import-robustness.mjs`), plus feature, architecture, roadmap, development and scorecard notes. This is deterministic mutation coverage, not a coverage-guided fuzz campaign.

### Verified after malformed-import hardening

- 214 Python tests passed; 84% combined statement/branch coverage over 5,979 statements. Ruff passes; UI remains at 45 tests across 12 files with no UI code change.
- All 19 gates were reverified; no provider, LLM or judge endpoint was called.

### Added — trusted external provider plugin contract (2026-12-19)

- Exported `register_provider(key, definition=..., capabilities=..., factory=...)` and `load_provider_plugins()` from `copilot_rag_benchmark.providers`. `COPILOT_RAG_PROVIDER_PLUGINS` accepts comma-separated importable module names; modules are trusted in-process code, imported once on first registry use. No workspace scanning, installation, sandbox or signature boundary is implied.
- Registration validates key syntax, built-in/duplicate collisions, execution modes, family/limits/default settings, capability type and capability provider id. Provider creation validates the factory result is a `Provider` with the requested config and matching capability provider id. Plugin listings always report `live_verified=false`.
- API and CLI config builders now use `default_execution_mode` rather than a `local-` key prefix; local defaults get the dataset hash corpus binding and complete indexing status. Overview keeps `built_in` at seven and adds `available` (built-ins plus loaded plugins). Provider definitions gained `default_execution_mode`.
- Added a working test-only example at `examples/provider_plugins/echo_provider.py`, the guide [docs/PROVIDER_PLUGINS.md](docs/PROVIDER_PLUGINS.md), a trust-boundary limitation, a provider-plugin feature row, gate **G18** (`scripts/verify-provider-plugins.mjs`) and five `tests/test_provider_plugins.py` cases (registration/listing, completed run, env loader via CLI, invalid registration/factory/config, API/CLI config-builder mode handling). The example is an echo, not a quality-bearing retriever.
- Not provided: plugin install/management UI, browser-level plugin flow, auto-discovery/version compatibility, sandbox/process isolation, signatures or unregister/reload API. Provider metadata remains author-declared.

### Verified after provider plugin contract

- 206 Python tests passed; 84% combined statement/branch coverage over 5,916 statements. Ruff passes; UI remains at 45 tests across 12 files with no UI code change.
- All 18 gates were reverified; no provider, LLM or judge endpoint was called.

### Added — reproducible synthetic local scale probe (2026-12-19)

- Added `scripts/performance_probe.py`, which clones the deterministic synthetic corpus to 52/520/5,200 documents while keeping 27 queries and judgments fixed, runs `run_benchmark` with `local-bm25` + `local-hybrid` (k=5, concurrency=1), and reports per-trial wall time, median/min/max and process peak RSS. Use `--json` for a machine-readable report; default is 100 copies / 3 trials / 1 warm-up.
- Local macOS arm64/Python 3.11.15 median of three trials: **0.0634 s at 52 documents, 0.4484 s at 520, 4.7657 s at 5,200**; process peak RSS **46.1 → 66.6 → 371.8 MiB**. This is a synthetic, single-process engineering baseline only—not quality evidence, concurrent load evidence, an enterprise scalability claim or a performance SLA.
- Documented how to run it in DEVELOPMENT and scripts README, linked the measured table in the quality scorecard, narrowed the performance limitation accordingly and updated the roadmap cross-cutting work.

### Verified after local scale probe

- No Python test count change: 201 tests passed, 84% coverage over 5,825 statements; UI remains 45 tests across 12 files; Ruff passes.
- All 17 gates were reverified; no provider, LLM or judge endpoint was called.

### Changed — run preflight reuses built providers (2026-12-19)

- Profiling a two-provider local benchmark found each `run_benchmark` constructed providers three times: create-run preflight, `execute_run` setup, then a final validation preflight that discarded the already-built instances. `preflight_config` now accepts an optional `providers` mapping after verifying configured id/order and each provider's config; `execute_run` passes its built instances to that validation.
- A regression test asserts two provider constructions per successful `run_benchmark` instead of three; another verifies prebuilt results equal a normal preflight and rejects mismatched ids/order or config. This removes one redundant local provider/index build per run without changing comparability, filter checks or API/UI behavior.
- Measured five-trial direct construction of `local-bm25` plus `local-hybrid` was ~10.5 ms median on this machine; whole 27-query runs were ~65–75 ms and noisy, so no wall-clock speedup percentage is claimed. Large-corpus load/memory evidence remains future work.

### Verified after preflight provider reuse

- 201 Python tests passed; 84% combined statement/branch coverage over 5,825 statements. Ruff passes. UI remains at 45 tests across 12 files; no UI/API/schema change.
- All 17 gates were reverified; no live provider, LLM or judge endpoint was called.

### Added — generated-answer review, download and real-browser evaluation flow (2026-12-19)

- The Evaluation Lab's extractive-baseline success state now includes an expandable **Review generated answers** preview: query text, answered/abstained status and each copied quote with its in-context `hit_rank`. This makes the generated artifact inspectable before evaluation instead of showing only counts.
- Added **Download generated answers JSON**, a client-side download of the exact answer-artifact document (including generator/run/provider producer metadata) for inspection or CLI reuse. Generated answers remain unstored until an evaluation is submitted; changing provider still clears them.
- Extended the Chromium Playwright flow to generate extractive answers against the real engine, download and parse the artifact, verify the generator identity and 27 answers, expand the generated-answer preview, submit the evaluation, and confirm the stored producer metadata. This supplements the mocked component tests with a real API/browser path.
- Updated README, methodology, architecture, features, roadmap, scorecard and changelog. No new database schema, metric, provider or gate count was introduced.

### Verified after generated-answer review additions

- 199 Python tests passed with 84% coverage over 5,817 statements; 45 UI tests across 12 files passed; typecheck and production build pass.
- The two Playwright flows (including the new generate → download → review → evaluate steps) and accessibility smoke checks pass. All 17 gates were reverified; no live provider, LLM or judge endpoint was called.

### Added — extractive baseline API and Evaluation Lab workflow (2026-12-19)

- Added authenticated `POST /api/runs/{run_id}/extractive-answers` with optional `max_claims` (1–5, default 2), `max_quote_chars` (20–2000, default 400) and `allow_partial` (default false), using the same generator engine as the CLI. It returns `{ok: true, ...generation}` including the answer-artifact document, coverage and provenance. Invalid types/ranges/providers return 400, an unknown run 404 and missing bearer auth 401. Generation is stateless: no generation table, row or history is written; only a later answer-evaluation submission persists a record.
- Added the Evaluation Lab **Generate offline extractive baseline answers** panel with max-claims and max-quote inputs. It uses the selected run/provider and partial-coverage toggle, reports answered/abstained/claim counts and coverage, loads the returned document into the existing answer-artifact slot, and lets the existing **Evaluate answers** workflow store a deterministic evaluation. Changing provider clears a loaded generated document. Copy explains lexical extraction vs LLM synthesis and that structural citation/quote scores are mechanically satisfied by construction.
- Added gate **G17** via `scripts/verify-extractive-integration.mjs`; updated README, architecture, methodology, features, roadmap, development docs and scorecard.

### Verified after extractive API/UI integration

- 199 Python tests passed; 84% combined statement/branch coverage over 5,817 statements. The new API test covers auth, validation, stateless response, schema/document validity, evaluation handoff and no implied generation history.
- UI 45 Vitest tests across 12 files passed. Two new Evaluation Lab tests cover generate → API parameters → loaded artifact → evaluate submission, and clearing generated answers when the provider changes. Typecheck and build pass.
- All 17 gates were reverified; no live provider, LLM or judge endpoint was called.

### Added — deterministic extractive answer baseline (2026-12-19)

- Added `extractive_answers.py` and the CLI command `answers generate --run <id> --provider <id> [--max-claims N] [--max-quote-chars N] [--allow-partial] [--output FILE] [--json]`. It reads a completed run/provider's recorded top-K hits and writes a standard `AnswerArtifactDocument` (accepted by `answers evaluate` and `answers judge`) with no network, provider, LLM or judge call.
- For each selected query, the baseline splits hit text into sentences, selects up to `--max-claims` (default 2) distinct quotes by query-term overlap after a fixed English stopword filter (ties: fewer quote tokens, lower context position, earlier sentence), clips long sentences on a token boundary (`--max-quote-chars`, default 400), and emits claims whose text equals a verbatim quote with a citation to the exact 1-based `response.hits[:run.k]` position. No matching sentence yields an explicit `abstained` artifact.
- `document.producer` records the generator id/version/parameters, run/provider snapshot, context rank basis, stopword filter, coverage and limitations. No timestamp is embedded so repeated generation over the same snapshot is identical. Full retrieval coverage is required by default; `--allow-partial` records missing retrieval ids. `--json` emits the pure answer-artifact document and `--output` writes the same document.
- The boundary is explicit: lexical sentence extraction is not LLM synthesis. It ignores word order, negation, synonyms, metadata and source authority; abstention does not mean unanswerable. On emitted claims, citation in-context/relevant and quote-match structural scores are mechanically satisfied by construction and are not answer-quality evidence; reference overlap is lexical. No API endpoint, persistence table, UI generation control or quality/comparison claim was added.
- Added gate **G16** via `scripts/verify-extractive-answers.mjs`; updated README, methodology, architecture, features, roadmap, development docs, ADRs and scorecard.

### Verified after extractive-answer baseline

- 198 Python tests passed; 84% combined statement/branch coverage over 5,797 statements. Nine new `tests/test_extractive_answers.py` tests cover selection/tie order, context-rank mapping, token-boundary clipping, duplicate removal, abstention, invalid parameters, full/partial coverage, provenance, repeated-generation determinism and the CLI generate → evaluate workflow. Ruff passes.
- UI remains 43 Vitest tests across 12 files; no UI or API generation surface changed. All 16 gates were reverified; no provider, LLM or judge endpoint was called.

### Changed — route-level UI code splitting and enforceable bundle budget (2026-12-19)

- Converted all twelve page routes in `apps/app/src/App.tsx` to named-export `React.lazy` imports. A Suspense boundary around `AppShell`'s `Outlet` keeps navigation mounted and shows the accessible `LoadingBlock` while a page chunk loads.
- Production build now emits a **492.73 kB raw / 148.71 kB zlib-gzip entry** (down from 1,181.78 kB raw / 328.24 kB gzip), **11 lazily imported page chunks** and **18 JS chunks total**. The shared charts chunk (416.30 kB raw) is loaded only by chart-using routes. This is a bundle-size measurement, not a wall-clock load benchmark; the first route still loads its shared chart chunk.
- Added gate **G15** via `scripts/verify-bundle-budget.mjs`: rebuilds the production UI, reads the entry script named by `index.html`, asserts entry ≤600 kB raw / ≤170 kB gzip and ≥10 lazy page imports, and reports exact measured sizes. Updated scorecard, architecture, roadmap, features and scripts documentation.

### Verified after bundle splitting

- UI 43 Vitest tests across 12 files, typecheck, production build and both Playwright flows (including accessibility smoke checks) passed; 189 Python tests remain unchanged and passing. All 15 gates were reverified. No load-time or large-corpus performance claim is made.

### Added — persisted LLM-judge estimates, read-only API and Evaluation Lab panel (2026-12-19)

- Added the SQLite `judge_evaluations` table and append-only `RunStore` helpers, creating a fresh `judge_…` record for each completed `answers judge` result. Records include evaluator and prompt versions, judge model, answers SHA-256, creation time, the full result (raw model responses, config/prompt/rubric snapshots and repeat details) and a `evaluation_id`/`evaluated_at`; they cascade-delete with the run. Refused/no-result invocations do not write a record; invalid/call-error repeats in a completed result remain part of its evidence.
- `answers judge` now auto-stores its result after a completed opt-in evaluation and reports the evaluation id/time in JSON and text output. Workspace/API detail may contain answer or evidence text echoed in raw model output; docs call this out as sensitive local data.
- Added authenticated read-only routes: `GET /api/runs/{run_id}/judge-evaluations` (newest-first metadata/summary/coverage/evaluator rows without `result`) and `GET /api/judge-evaluations/{id}` (full record). Missing runs/records return 404, missing auth 401, and there is no POST/PUT or browser-triggered judge call.
- Added a separate **Stored LLM-judge estimates (experimental)** panel to the Evaluation Lab: record selector, uncalibrated/single-judge warning, faithfulness/answer-relevance means with CIs, valid n/missing, repeat/agreement counts, per-query estimates and stored limitations. It never calls a judge endpoint and has no endpoint/API-key field; deterministic metrics remain separate. Evaluation Lab copy now distinguishes deterministic checks from stored judge estimates and states the calibration/coverage boundaries.
- Documented the store/API/UI boundary across evaluation methodology, architecture, features, roadmap, README and development docs; added gate **G14** (`scripts/verify-judge-persistence.mjs`).

### Verified after judge-persistence integration

- 189 Python tests passed; 84% combined statement/branch coverage over 5,674 statements. New `tests/test_judge_persistence.py` covers append-only records, metadata/detail shape, caller-dict non-mutation and cascade deletion; extended CLI auto-store and read-only API tests cover auth/404/POST refusal and metadata/detail separation.
- UI 43 Vitest tests passed across 12 files, including the new Evaluation Lab stored-judge panel and read-only per-query path; typecheck and production build pass. All 14 gates were reverified; no judge endpoint was called.

### Added — engine-shared regression gate, Compare lab panel and CI guidance (2026-12-19)

- Moved the regression decision into `analysis.regression_gate`, shared by the CLI, loopback API and Compare lab. It now handles metric direction correctly: higher-is-better metrics regress only below the tolerance with an upper CI bound below zero; `duplicate_rate`/`missing_source_rate` regress only on an increase above tolerance with a lower CI bound above zero. Results include direction, n, delta, both CI bounds, rule and caveat.
- Gates now refuse to decide when the comparison withholds rankings or the metric is absent (`not_evaluated`), and report `insufficient_evidence` when paired n<2 or CI is unavailable. Neither is a pass. New CLI `--require-gate-evidence` exits 5 unless the decision is conclusively `no_regression_detected`; existing `--fail-on-regression` triggers exit 5 on `regression_detected`.
- Extended `GET /api/compare` with optional `gate_metric` and `max_drop` (default `0.02` when a gate metric is given), returning a `regression_gate` object. Malformed/out-of-range tolerance or tolerance without a metric returns HTTP 400 `INVALID_PARAMETER`; responses without gate parameters are unchanged.
- Added a **Regression gate** panel to the Compare lab: pick a paired metric and tolerance, evaluate on demand through the API, and view decision badge, direction, paired n, delta/CI, rule, caveat and comparability status. Invalid tolerance stays client-side; the evaluated gate is included in Export comparison JSON. See [docs/REGRESSION_GATING.md](docs/REGRESSION_GATING.md) for the decision table, API contract, CLI exit codes and CI workflow example.
- Added a CI workflow step in the guide using both `--fail-on-regression` and `--require-gate-evidence`; it is deliberately fail closed on non-conclusive gates.

### Verified after regression-gate integration

- 187 Python tests passed; 84% combined statement/branch coverage over 5,620 statements. This includes 9 new `tests/test_regression_gate.py` cases and compare API/CLI test additions.
- UI 42 Vitest tests passed across 12 files, including the new Compare gate-form path; typecheck and production build succeed.
- `node scripts/verify-regression-gate.mjs` passes and gate **G13** is added; all 13 gates reverified.

### Changed — clean Python static analysis, CI lint and gate G12 (2026-12-19)

- Cleared the 124 Ruff findings recorded at the prior snapshot. Safe fixes removed unused imports/annotations and modernized typing/import order; manual fixes removed unused variables and a loop-captured synthetic query-builder closure while preserving dataset construction, replaced redundant exception-suppression blocks with `contextlib.suppress`, made the unequal-length `zip` explicit (`strict=False`), and simplified equivalent branches.
- Typer option declarations keep their supported call-expression default style through a scoped `[tool.ruff.lint.per-file-ignores]` B008 exception for `src/copilot_rag_benchmark/cli.py`; all other files obey the configured E, F, I, UP, B and SIM rules.
- Added `uv run ruff check .` to the Python CI job and new gate **G12** at `scripts/verify-lint.mjs` (marker `python lint verification passed`). `GATES.md`, `scripts/README.md` and the scorecard now track twelve gates.

### Verified after static-analysis cleanup

- `uv run ruff check . --no-cache` → All checks passed!; `node scripts/verify-lint.mjs` passes.
- 178 Python tests passed; 83% combined statement/branch coverage over 5,583 statements (down from 5,609 because cleanup removed code). UI tests, typecheck, build and E2E are unchanged. Ruff is a lint gate, not a type checker.

### Added — limited live tenant smoke and fixed redirect-port PKCE (2026-12-19)

- New `auth login --redirect-port` option (and `login_with_pkce(redirect_port=...)`) pins the loopback callback to a fixed port so it can match a registered redirect URI. `0` remains an ephemeral port; out-of-range values and an unavailable fixed port raise a clear `ConfigError`. The fixed-port flow is covered by a unit test.
- A private, single-tenant, secretless public-client app registration was created in the signed-in Avarante tenant with redirect URI `http://127.0.0.1:51379/callback`; tenant admin consent was granted for delegated Microsoft Graph `Files.Read.All`, `Sites.Read.All` and `ExternalItem.Read.All`. No tenant/client GUID, token, title, URL, snippet or raw response was written to the repository.
- Limited live smoke (one tenant, six provider calls, one-off harness; not a CI gate): delegated authorization-code + PKCE sign-in succeeded and Graph Search returned real hits for 3 of 4 unfiltered queries (limit 3; provider-reported totals 49/158/107; one query returned 0). Copilot Retrieval reached Microsoft's service but returned HTTP 403 `Authorization Failed - User does not have valid license`; no hits or cost. Work IQ was not enabled in the tenant (no service principal), so no permission/token/call was attempted.
- Boundary: no live benchmark, qrels, provider comparison, filter/ACL/paging/throttling/quality evidence or cost claim was produced. Graph Search is only smoke-verified; Copilot Retrieval and Work IQ remain live-unverified. See [docs/LIVE_VALIDATION.md](docs/LIVE_VALIDATION.md).

### Verified after the live tenant smoke

- 178 Python tests passed; 83% combined statement/branch coverage over 5,609 statements. The new fixed redirect-port PKCE test passes.
- UI 41 Vitest tests in 12 files, typecheck, production build and two Chromium E2E flows remain passing; lint at that snapshot was not clean (124 findings, 94 auto-fixable; cleaned in the section above). The live smoke is not a CI gate.

### Added — experimental uncalibrated LLM-judge CLI foundation (2026-12-19)

- New `llm_judge.py` module and `copilot-rag-benchmark answers judge` command, separate from deterministic answer evaluation. It sends an imported answer artifact, supplied claims and a bounded view of the selected run/provider's recorded top-K evidence to one OpenAI-compatible chat-completions endpoint.
- Safety gates: explicit `--allow-content-upload`/`consent_to_send_content` is mandatory before any transport call; endpoints allow HTTPS or loopback HTTP only and reject embedded credentials/query/fragment; non-loopback endpoints require an API key from an environment variable (default `COPILOT_RAG_JUDGE_API_KEY`) placed only in the Authorization header, never printed or recorded.
- Fixed `judge-rubric-v1` system prompt treats payload values as untrusted data; recorded prompt text/rubric and SHA-256. Bounded evidence uses recorded top-K order with per-passage truncation and omitted-rank evidence metadata. Judge output is strict JSON: one verdict per supplied claim (`supported|unsupported|contradicted`, valid evidence ids for supported/contradicted), plus answer-relevance ordinal 0–4. Invalid output and HTTP/network/envelope errors are recorded per repeat and excluded, never coerced.
- Two uncalibrated model-estimated metrics with definitions, valid `n`, missing counts and seeded bootstrap CIs: `faithfulness` (supported supplied claims per valid repeat, mean per answer, macro across answers) and `answer_relevance` (ordinal mapped to 0–1, averaged similarly). Repeats 1–10, raw outputs, response ids/usage, request SHA-256, timestamps, repeat statuses and raw modal agreement are recorded; agreement is not chance-corrected or human calibration. Results are explicitly single-judge and uncalibrated.
- Boundary: no persistence/API/UI for judge results, no answer generation, no claim extraction, no separate groundedness/completeness metric, no provider comparison or leaderboard, no human calibration or live-provider verification. Only fake/loopback transports were exercised. See ADR 0006.

### Verified after the Phase 4.3 slice

- 177 Python tests passed; 83% combined statement/branch coverage over 5,603 statements.
- New `tests/test_llm_judge.py` covers endpoint validation, consent/API-key gates (no transport call before consent), prompt/payload identity, strict output/evidence/claim validation, repeated-judgment averaging and raw agreement, context-budget truncation/omission, per-repeat error isolation, full-coverage run joining and the CLI with an injected transport. No live LLM judge was called.

### Added — persisted answer evaluations, authenticated API and Evaluation Lab (2026-12-19)

- New SQLite `answer_evaluations` table in `RunStore`: append-only immutable records with fresh `answer_…` ids, run/provider/evaluator ids and version, answer-artifact SHA-256, creation time and full result JSON. Successful CLI evaluations now auto-store and include `evaluation_id`/`evaluated_at`; saved records list newest-first, read by id, and cascade-delete with their run.
- New authenticated routes: `POST /api/runs/{run_id}/answer-evaluations` (201 stored record; 400 validation/coverage errors; no partial writes), `GET /api/runs/{run_id}/answer-evaluations` (run-scoped summaries), and `GET /api/answer-evaluations/{id}` (full record; 404 unknown). API inherits bearer, Host and Origin protections.
- New **Evaluation Lab** workflow: choose a run with completed retrieval evidence and a provider, import a `schema_version` 1.0 answer-artifact JSON file (1.5 MB browser limit), optionally allow partial coverage, and view the stored deterministic evaluation: seven metrics with definitions, mean, seeded 95% CI, valid n and missing; coverage; artifacts/run metadata; limitations; expandable per-query claim-id/citation details; prior stored evaluations for the run; and Download evaluation JSON. Loading, empty, validation and error states are explicit.
- Browser-only changes include a new API client/types for answer evaluations, updated Evaluation Lab route copy/command palette text, and a cached-provider regression: derive the effective provider from the selected run's provider list instead of an effect that could be cleared by the run-reset effect.
- Boundary unchanged: no answer generation or semantic/LLM judge. Stored results include claim ids and citation resolution details but not answer text or claim text; producer metadata is caller-supplied and unverified. Deterministic structural/lexical metrics are not claim entailment, groundedness, faithfulness or answer relevance.

### Verified after the Phase 4.2 slice

- 160 Python tests passed; 83% combined statement/branch coverage over 5,281 statements.
- 41 Vitest tests in 12 files passed; UI typecheck and production build succeed.
- 2 Chromium Playwright flows passed with axe smoke, including a real Evaluation Lab import → API submission → stored full-coverage result → result accessibility check in the builder flow.

### Verified after the Phase 4.1 slice

### Added — experimental deterministic answer-artifact evaluation (2026-12-19)

- New separately versioned answer-artifact contract family (`ANSWER_SCHEMA_VERSION = "1.0"`): answered/abstained artifacts, claims, 1-based in-context `hit_rank` citations with optional quotes, unique claim ids/citation ranks/query artifacts, caller-supplied producer metadata. Existing dataset/run schema remains `1.0`.
- New CLI `copilot-rag-benchmark answers evaluate --run … --provider … --answers … [--allow-partial] [--output] [--json]` joins imported answer artifacts to one provider's recorded top-K context in a stored run plus qrels. Full coverage is required by default; `--allow-partial` evaluates the intersection and records missing answer/retrieval ids; unknown queries/providers are rejected.
- Deterministic evaluator `deterministic-citation-reference-v1` reports seven metrics with definitions, valid `n`, missing counts and seeded bootstrap CIs: `citation_in_context_rate`, `citation_relevant_rate`, `claim_citation_coverage`, `claim_relevant_citation_rate`, `citation_quote_match_rate`, `reference_token_f1`, `reference_exact_match`. Undefined values are `null`, never zero; claims/citations/quotes are supplied by the caller.
- Output includes evaluator id/version, answer-artifact SHA-256, run/dataset/K/threshold/seed snapshot metadata, per-claim citation resolution details, coverage and explicit limitations. `examples/answer-artifacts.example.json` demonstrates the format.
- Boundary: this is structural citation/qrel and lexical reference-overlap evaluation only. It does not generate answers, call an LLM, verify claim entailment, or compute semantic groundedness/faithfulness/answer relevance. This initial slice was CLI-only; the Phase 4.2 section above adds API, persistence and Evaluation Lab access.

### Verified after the Phase 4.1 slice

- 158 Python tests passed; 82% combined statement/branch coverage over 5,211 statements.
- New `answers evaluate` tests cover contract rejection/loader errors, worked-example citation/qrel/quote metrics, undefined/abstained behavior, lexical token F1, seeded summary, full/partial coverage, unknown-provider rejection and CLI JSON/file output.

### Fixed by independent multi-agent review (2026-12-19)

- Cross-run comparison now checks selected-provider result unit and freshness and requires at least two shared completed queries; document-level ACLs can no longer bypass the access gate; equal remote freshness values compare correctly; selected-query preflight scoping is respected; unknown estimated cost stays `None`; run-list progress agrees with run progress.
- Runner/store: conditional item writes on the claim `attempts` token prevent an in-flight worker from reopening a cancelled item; pause during retry backoff requeues instead of failing; retry/throttle counters survive on failed evaluations (additive defaulted fields; old rows read 0); list progress includes failures.
- Metrics/datasets/resolver/reports: evaluator slices to K before dedup/counts; JSONL import honors caller identity and exported JSON dirs autodetect; resolver prefers direct metadata and continues past ambiguous URLs; CSV count columns are populated; Markdown link/image/backtick injection neutralized; absolute fixture paths removed from report/run-detail JSON.
- Security: filtered Graph Search query text containing KQL operators/grouping punctuation is refused before transport and at preflight; Work IQ error messages redact bearer-like secrets; CSP applies to every HTML response; NUL-byte static paths return clean 404; PKCE loopback callback ignores wrong-state callbacks without consuming the flow and now captures on the class read by the login loop; E2E startup diagnostics scrub tokens.
- UI: all-failed runs expose QueryExplorer error diagnostics; stale/invalid bearer tokens reopen a reconnect gate instead of trapping the tab on 401; Builder late defaults no longer overwrite edits or force raw-storage privacy defaults; active-run polling refreshes open Inspector/Reports/Compare and hides stale downloads; quality trends separate provider identity/execution mode/K; 900–1024 px tab/heading overflow and blank collapsed command trigger fixed; bogus compare coverage row removed; Resume shows only for paused runs; `?query=` stays URL-synced and tokens are stripped on direct deep links.
- Workflow/docs: `.copilot-rag-benchmark/` is gitignored; `doctor` no longer creates a missing workspace; README fixture recipe now uses a selected unfiltered query and documents the filter contract; the docs gate now actually checks local Markdown links (114 links across 29 files); packageManager is declared; `--json` wording is accurate.

### Verified after review

- 150 Python tests passed; 82% combined statement/branch coverage over 4,960 statements.
- 36 Vitest tests in 11 files passed; UI typecheck and production build succeed.
- 2 Playwright flows passed against the local engine, including direct `/compare?token=…` address-bar token stripping and the existing axe smoke checks.
- A clean temporary-workspace CLI fixture smoke completed one selected unfiltered Copilot fixture call (rankings withheld) and still refused a selected unsupported-filter query; the standard clean-workspace CLI workflow gate was rerun.
- Full review dispositions and residuals are in [docs/QUALITY_SCORECARD.md](docs/QUALITY_SCORECARD.md).

## [0.1.0] — 2026-12-18

### Added

- Greenfield Python package `copilot-rag-benchmark` with Pydantic v2 contracts and versioned schema `1.0`.
- Local workspace (`.copilot-rag-benchmark`), config, atomic writes, SQLite WAL persistence, path safety, dataset checksum verification.
- Deterministic synthetic enterprise retrieval suite: 52 documents, 27 queries, 99 judgments with temporal, duplicate, conflicting, multi-hop, multilingual, filtered, and ACL scenarios; always labelled synthetic.
- Dataset validation and canonical/JSON/JSONL/BEIR/CSV/Parquet import/export with tests.
- Retrieval metrics: Precision@K, Recall@K, Hit Rate@K, MRR@K, MAP@K, exponential-gain nDCG@K, micro coverage, duplicate rate, missing-source rate. Explicit missingness, dedup, unmapped-slot, and failure semantics.
- Seeded percentile bootstrap CIs, paired comparisons, latency summaries, and per-query evidence exports.
- Checkpointed concurrent runner with bounded retries/Retry-After, per-item failure isolation, pause/resume/cancel, and requeue semantics.
- Providers: BM25, hashed-vector baseline, hybrid RRF, hybrid+lexical rerank (local); Copilot Retrieval v1.0, Graph Search, Work IQ MCP retrieve (fixture-tested; live transports implemented but unverified).
- Comparability gates covering query/corpus identity, result limit, result unit, filters, access context, corpus binding, freshness, fixture execution, score semantics, and synthetic disclosure. A blocked configuration refuses to start; integrity limitations withhold rankings.
- Typer CLI: `init`, `run`, `compare`, `report`, `doctor`, `serve`, provider/dataset/run subcommands, `auth login`; exit codes 0–5 and JSON output.
- Authenticated loopback API with per-process bearer token, Host/Origin validation, JSON body limits, CSP and security headers, SPA static serving, job registry, and raw-safe reports.
- Self-contained HTML report with inline SVG + accessible data tables; Markdown, JSON, CSV reports. HTML/Markdown escaping and CSV formula mitigation.
- Fluent 2 / Fluent UI React v9 browser application: twelve routes, guide builder with preflight, run dashboard, Query Inspector, compare page with paired intervals and disagreements, reports preview, dataset explorer, provider manager, settings/themes, command palette.
- Research docs, ADRs, architecture/feature/roadmap/contributor/security documentation, examples, CI workflow, issue/PR templates, and gate verification scripts.

### Verified

- 122 Python tests passed; 79% statement/branch coverage in the local coverage run.
- 12 Vitest tests passed; production UI build succeeded.
- 2 Playwright flows passed against a real local engine, including builder→run→Query Inspector→compare→reports and axe accessibility smoke checks (13 rule families).
- Clean-workspace CLI gate passed: init, dataset validation, 54-call local benchmark, terminal resume refusal, paired compare, four report formats, dataset export.
- Security-focused slice passed: PKCE/OAuth helpers, secret-redaction patterns, KQL injection rejection, HTML/Markdown/CSV report safety, API auth/Host/Origin/path traversal checks, fixture/raw omission.
- All eight Phase 0 research documents passed source/placeholder verification.
- Tauri 2 shell scaffold (`apps/desktop/src-tauri`) passed `cargo check` and one Rust loopback-URL validation unit test. No native window launch, Python bundling, installer, signing, or multi-OS packaging was verified.

### Fixed during the foundation build

- Ranking helpers now preserve rank slots for unmapped hits (previously a later mapped hit could be promoted).
- Resolver now marks canonical-URL ambiguity instead of picking the first corpus document.
- Fixture executions no longer report live API calls or inferred billing costs as observed usage.
- API job cancellation races settle as a legitimate cancelled job rather than a spurious job failure.
- Markdown reports now escape untrusted inline text against raw HTML/table/line injection; CSV cells mitigate formula injection.
- Fluent portal-provider styling no longer covers the application with a full-page background; the shell has a single `<main>` landmark and hidden duplicate headings were replaced with labels.
- Compare selections no longer write the launch token back into the address bar.
- Report rendering tests cover HTML, Markdown, JSON, and CSV outputs and assert raw-payload omission; review dispositions are recorded in the quality scorecard.

### Known limitations

- Live Microsoft tenant behavior, effective permissions, billing, and schema drift are unverified.
- No grounded-answer/citation/faithfulness/LLM-judge metrics; Evaluation Lab explains planned guardrails.
- Tauri 2 shell scaffold compiles and its URL-validation unit test passes, but it is not a packaged installer, does not bundle Python, and has no verified native GUI distribution.
- macOS was the only locally executed platform; Windows/Linux are CI targets, not local evidence.
- Accessibility checks are automated smoke checks, not a full conformance audit.
- Synthetic/fixture results are not vendor or enterprise performance evidence.

See [docs/QUALITY_SCORECARD.md](docs/QUALITY_SCORECARD.md) for detailed evidence and reproducible commands.
