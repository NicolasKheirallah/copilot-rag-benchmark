# Gates: Copilot RAG Benchmark v0.1 implementation

OWNS: **

Scope: Deliver a trustworthy local-first benchmark foundation with sourced Phase 0 research, a tested Python engine and CLI, fixture-backed Microsoft adapters, a Fluent UI application, and evidence for every completion claim.

- [x] G1: The eight Phase 0 research documents exist, cite official sources, and contain no unresolved placeholders
  CHECK: node scripts/verify-docs.mjs
  EXPECT: research document verification passed
  EVIDENCE: exit=0; shell=/bin/sh; cwd=/Users/nicolaskheirallah/Downloads/Copilot-rag-benchmark; path=bfcddaf6cdf4/31 entries; EXPECT=matched; output-sha256=3ef83caa1048bf3c717bd623aee3f98c5753480a0d4f3c30e69c0bec4490dd70; output-bytes=612

- [ ] G2: Python unit, scientific-validation, integration and CLI tests all pass
  CHECK: node scripts/run-python-tests.mjs
  EXPECT: python verification passed
  EVIDENCE: pending

- [x] G3: A clean-workspace CLI workflow initializes, validates a dataset, runs a real local benchmark, resumes safely, compares providers and exports reports
  CHECK: node scripts/verify-cli-demo.mjs
  EXPECT: CLI workflow verification passed
  EVIDENCE: exit=0; shell=/bin/sh; cwd=/Users/nicolaskheirallah/Downloads/Copilot-rag-benchmark; path=bfcddaf6cdf4/31 entries; EXPECT=matched; output-sha256=91f8d4146393b131d1aae4802f5caa7e301be838171c90a59f0eef31a47e79a9; output-bytes=508

- [x] G4: The Fluent UI application passes its tests and production build
  CHECK: node scripts/verify-ui.mjs
  EXPECT: UI verification passed
  EVIDENCE: exit=0; shell=/bin/sh; cwd=/Users/nicolaskheirallah/Downloads/Copilot-rag-benchmark; path=bfcddaf6cdf4/31 entries; EXPECT=matched; output-sha256=5e3aeca7521ac68a794d38c5d9a65a30a87c51afc3ca9c7fbf356b60b6a365f0; output-bytes=4935

- [x] G5: A built browser application served by the local engine completes a benchmark, inspects a query, compares providers, and passes accessibility smoke checks
  CHECK: node scripts/verify-e2e.mjs
  EXPECT: E2E verification passed
  EVIDENCE: exit=0; shell=/bin/sh; cwd=/Users/nicolaskheirallah/Downloads/Copilot-rag-benchmark; path=bfcddaf6cdf4/31 entries; EXPECT=matched; output-sha256=c717ec8646a03703bf5ca790e977076dd7885825680e083a11c1903ba66c383e; output-bytes=3605

- [x] G6: Secret-handling, report-safety and adversarial-input checks pass in the security test slice
  CHECK: node scripts/verify-security.mjs
  EXPECT: security verification passed
  EVIDENCE: exit=0; shell=/bin/sh; cwd=/Users/nicolaskheirallah/Downloads/Copilot-rag-benchmark; path=bfcddaf6cdf4/31 entries; EXPECT=matched; output-sha256=8bad5c6244a75860d2e70441536b28d19046cd6b67650625106879e13c052b3b; output-bytes=967

- [x] G7: Repository documentation, license, contribution paths, CI workflow and quality scorecard are complete and internally consistent
  CHECK: node scripts/verify-project-docs.mjs
  EXPECT: project documentation verification passed
  EVIDENCE: exit=0; shell=/bin/sh; cwd=/Users/nicolaskheirallah/Downloads/Copilot-rag-benchmark; path=bfcddaf6cdf4/31 entries; EXPECT=matched; output-sha256=d039923592a3272c9a893cea5bb018f506f7bb3e0593652d1b92bfbce333653f; output-bytes=289

- [x] G8: Critical review dispositions and remaining limitations are recorded against measured evidence rather than aspiration
  CHECK: node scripts/verify-scorecard.mjs
  EXPECT: quality scorecard verification passed
  EVIDENCE: exit=0; shell=/bin/sh; cwd=/Users/nicolaskheirallah/Downloads/Copilot-rag-benchmark; path=bfcddaf6cdf4/31 entries; EXPECT=matched; output-sha256=59e889732f7adaac835b2f516ff445fffbd3bc281b3fb01bb1d9e4417a210a57; output-bytes=336

- [x] G9: Deterministic grounded-answer artifact evaluation reproduces worked examples, rejects incomplete/invalid contracts, summarizes with seeded bootstrap CIs, and works through the CLI on a real run
  CHECK: node scripts/verify-answer-evaluation.mjs
  EXPECT: answer evaluation verification passed
  EVIDENCE: exit=0; shell=/bin/sh; cwd=/Users/nicolaskheirallah/Downloads/Copilot-rag-benchmark; path=bfcddaf6cdf4/31 entries; EXPECT=matched; output-sha256=182b678139436298a91c639a9abdc664a193a44ee70d42f90f2791cc0412f6e1; output-bytes=784

- [x] G10: Persisted answer evaluations, authenticated answer-evaluation API routes and the Evaluation Lab import/result workflow are verified end to end, including a cached-run-detail provider regression
  CHECK: node scripts/verify-answer-lab.mjs
  EXPECT: answer lab verification passed
  EVIDENCE: exit=0; shell=/bin/sh; cwd=/Users/nicolaskheirallah/Downloads/Copilot-rag-benchmark; path=bfcddaf6cdf4/31 entries; EXPECT=matched; output-sha256=a61255d8f909b0c016865483041a24d027c7e22b4c34c95592ea1faf3f289f1b; output-bytes=1460

- [x] G11: Experimental LLM-judge foundation enforces endpoint safety and explicit consent before transport, strictly validates judge output, reports repeated-judgment means and raw agreement, records context truncation, isolates repeat errors and works through the answers judge CLI with fake transports only
  CHECK: node scripts/verify-llm-judge.mjs
  EXPECT: llm judge verification passed
  EVIDENCE: exit=0; shell=/bin/sh; cwd=/Users/nicolaskheirallah/Downloads/Copilot-rag-benchmark; path=bfcddaf6cdf4/31 entries; EXPECT=matched; output-sha256=6aadf04b739aa74759bc75984fe7fa7984e745b4143142198ddbb9493098750b; output-bytes=796

- [x] G12: Python static lint passes with the configured Ruff rules, including the Typer option-default exception
  CHECK: node scripts/verify-lint.mjs
  EXPECT: python lint verification passed
  EVIDENCE: exit=0; shell=/bin/sh; cwd=/Users/nicolaskheirallah/Downloads/Copilot-rag-benchmark; path=bfcddaf6cdf4/31 entries; EXPECT=matched; output-sha256=8ebfb0b8c2bd06996647c525fb2d12cdd0b5603f0aae5ef00360ff4b5db6608a; output-bytes=186

- [x] G13: Regression gate is direction-aware, fails closed when rankings are withheld, shares one engine decision across CLI/API/Compare lab, and requires conclusive evidence on request
  CHECK: node scripts/verify-regression-gate.mjs
  EXPECT: regression gate verification passed
  EVIDENCE: exit=0; shell=/bin/sh; cwd=/Users/nicolaskheirallah/Downloads/Copilot-rag-benchmark; path=bfcddaf6cdf4/31 entries; EXPECT=matched; output-sha256=b3bd115419f6d0cfe5c58da364ded63c6b5bc7eadd38f1e8c63d3b5359f58e1d; output-bytes=1375

- [x] G14: Opt-in LLM-judge results persist immutably with metadata/detail/cascade, the authenticated judge-evaluation list/detail review API is covered alongside the CLI storage path, and the Evaluation Lab shows stored uncalibrated estimates with per-query detail (consented judge creation itself is G29)
  CHECK: node scripts/verify-judge-persistence.mjs
  EXPECT: judge persistence verification passed
  EVIDENCE: exit=0; shell=/bin/sh; cwd=/Users/nicolaskheirallah/Downloads/Copilot-rag-benchmark; path=bfcddaf6cdf4/31 entries; EXPECT=matched; output-sha256=41010867ee3d5ec13bcf708c34718d31db93a2d300b51a2ae44140f3d621669f; output-bytes=1592

- [x] G15: Production UI stays within the raw/gzip entry-chunk budget with at least ten lazy route chunks after the route-level code-splitting change
  CHECK: node scripts/verify-bundle-budget.mjs
  EXPECT: bundle budget verification passed
  EVIDENCE: exit=0; shell=/bin/sh; cwd=/Users/nicolaskheirallah/Downloads/Copilot-rag-benchmark; path=bfcddaf6cdf4/31 entries; EXPECT=matched; output-sha256=15a75a121e5b04263315e939452126975ff951532c47f30397cb7f14e87ececd; output-bytes=1825

- [x] G16: A deterministic offline extractive answer baseline turns recorded top-K evidence into schema-valid cited answer artifacts with provenance, explicit coverage and abstention, and integrates with answers evaluate
  CHECK: node scripts/verify-extractive-answers.mjs
  EXPECT: extractive answer baseline verification passed
  EVIDENCE: exit=0; shell=/bin/sh; cwd=/Users/nicolaskheirallah/Downloads/Copilot-rag-benchmark; path=bfcddaf6cdf4/31 entries; EXPECT=matched; output-sha256=e0057d4e3eb4456724f77408d1694aeddc66ba57132c6e10f5348f8308ba3d11; output-bytes=860

- [x] G17: The extractive answer baseline is available through an authenticated stateless API and the Evaluation Lab can generate, load and evaluate a document without persistence until evaluation, and clears it on provider change
  CHECK: node scripts/verify-extractive-integration.mjs
  EXPECT: extractive API UI integration verification passed
  EVIDENCE: exit=0; shell=/bin/sh; cwd=/Users/nicolaskheirallah/Downloads/Copilot-rag-benchmark; path=bfcddaf6cdf4/31 entries; EXPECT=matched; output-sha256=c0ed0e80bdb9467cc375f7568274bed0ca8bdacb8472d6b5712f09dec26fecca; output-bytes=1611

- [x] G18: Explicit trusted external provider plugins support public registration, capability/factory/config validation, real CLI env loading, a completed local run and mode-aware API/CLI config builders without claiming live verification
  CHECK: node scripts/verify-provider-plugins.mjs
  EXPECT: provider plugin verification passed
  EVIDENCE: exit=0; shell=/bin/sh; cwd=/Users/nicolaskheirallah/Downloads/Copilot-rag-benchmark; path=bfcddaf6cdf4/31 entries; EXPECT=matched; output-sha256=9497051334aa2e0f038d57bc096cb9e5c453b26539f3c41016a82bf6416bcb32; output-bytes=1023

- [x] G19: Malformed JSON, combined JSONL, BEIR, CSV and Parquet imports fail through DatasetValidationError (no raw parser exceptions), missing or non-finite qrel grades are rejected, and valid export/import round-trips remain intact
  CHECK: node scripts/verify-import-robustness.mjs
  EXPECT: import robustness verification passed
  EVIDENCE: exit=0; shell=/bin/sh; cwd=/Users/nicolaskheirallah/Downloads/Copilot-rag-benchmark; path=bfcddaf6cdf4/31 entries; EXPECT=matched; output-sha256=1319cd1416205f7f85209fd11dd0ed1c04e1d599f7bffd65a30a121c934c72e2; output-bytes=404

- [x] G20: Experimental LLM judge reports Fleiss kappa for claim-verdict repeats only when defined (at least two valid repeats and two claims, category variation), exposes it in the summary/per-query detail and CLI, and the Evaluation Lab labels it as repeat consistency rather than human calibration
  CHECK: node scripts/verify-judge-agreement.mjs
  EXPECT: judge agreement verification passed
  EVIDENCE: exit=0; shell=/bin/sh; cwd=/Users/nicolaskheirallah/Downloads/Copilot-rag-benchmark; path=bfcddaf6cdf4/31 entries; EXPECT=matched; output-sha256=6078d0eabcb24d8151938d6986ecd4d71c93a7ffd79f565dd302efcaa68d0e0d; output-bytes=1544

- [x] G21: Malformed non-string provider keys in API preflight and CLI config files are rejected as a structured ConfigError/HTTP 400, not an uncaught unhashable TypeError/500, while the API and CLI suites continue to pass
  CHECK: node scripts/verify-provider-key-validation.mjs
  EXPECT: provider key request validation passed
  EVIDENCE: exit=0; shell=/bin/sh; cwd=/Users/nicolaskheirallah/Downloads/Copilot-rag-benchmark; path=bfcddaf6cdf4/31 entries; EXPECT=matched; output-sha256=4a625f25e138b03ae07496b0ece35073cac7d0d959c7f36df82c317217e0a294; output-bytes=862

- [x] G22: CLI-only human-review calibration workflow exports a blind judge worksheet with matching answer/evidence provenance, scores filled labels against judge repeat modes using Cohen kappa and quadratic-weighted relevance kappa, reports coverage/confusions, and fails closed on mismatched provenance or invalid labels without persisting calibration results
  CHECK: node scripts/verify-judge-calibration.mjs
  EXPECT: judge calibration workflow verification passed
  EVIDENCE: exit=0; shell=/bin/sh; cwd=/Users/nicolaskheirallah/Downloads/Copilot-rag-benchmark; path=bfcddaf6cdf4/31 entries; EXPECT=matched; output-sha256=84564f84b0ee4a65490601997c97715f5b1b1ed4a45fac9bc81e4c72e119cb2c; output-bytes=885

- [x] G23: SQLite workspace opens fail closed on unknown schema versions/unversioned nonempty databases without silent restamping, fresh/current databases still initialize, and dataset manifests reject unsupported schema versions
  CHECK: node scripts/verify-schema-compatibility.mjs
  EXPECT: schema compatibility verification passed
  EVIDENCE: exit=0; shell=/bin/sh; cwd=/Users/nicolaskheirallah/Downloads/Copilot-rag-benchmark; path=bfcddaf6cdf4/31 entries; EXPECT=matched; output-sha256=aa0062b757ab2a0f94ddf866d47e914ad60293d6c55520d077c39f3c5e649a41; output-bytes=476

- [x] G24: CLI-only multi-annotator calibration agreement validates two or more filled copies of one stored-evaluation worksheet, reports complete-case pairwise human agreement and defined-only mean chance-corrected kappa, and rejects duplicate ids or too few annotators without persisting labels
  CHECK: node scripts/verify-annotator-agreement.mjs
  EXPECT: annotator agreement verification passed
  EVIDENCE: exit=0; shell=/bin/sh; cwd=/Users/nicolaskheirallah/Downloads/Copilot-rag-benchmark; path=bfcddaf6cdf4/31 entries; EXPECT=matched; output-sha256=15f3438bfab7ffa661aa0a22eb969ea4479ee7f8ac8828ce9b551dcb933ae244; output-bytes=955

- [x] G25: An authenticated loopback server can start on an uninitialized workspace, exposes only workspace status/health until setup, gates other API routes with structured 409, validates an idempotent initialize request with optional deterministic demo seed, and the Fluent UI setup gate blocks app routes, creates demo/empty workspaces and handles retry/error
  CHECK: node scripts/verify-workspace-onboarding.mjs
  EXPECT: workspace onboarding verification passed
  EVIDENCE: exit=0; shell=/bin/sh; cwd=/Users/nicolaskheirallah/Downloads/Copilot-rag-benchmark; path=bfcddaf6cdf4/31 entries; EXPECT=matched; output-sha256=8d5fe7ea411a4caf9b2b3466651f106007ec578e9ef13440fd75286e9626e6af; output-bytes=954

- [x] G26: An optional CLI-only OpenAI-compatible answer generator requires explicit consent and endpoint/API-key safety, sends only question and bounded recorded top-K evidence in a fixed JSON boundary, strictly validates answered/abstained JSON and in-context citation ranks, writes an ordinary answer-artifact document plus audit report, and never auto-evaluates or persists results
  CHECK: node scripts/verify-llm-answer-generation.mjs
  EXPECT: llm answer generation verification passed
  EVIDENCE: exit=0; shell=/bin/sh; cwd=/Users/nicolaskheirallah/Downloads/Copilot-rag-benchmark; path=bfcddaf6cdf4/31 entries; EXPECT=matched; output-sha256=95ec61c69a028f703d5e4555e6611d41ce8eb4f03e8b3eea9b9ec444557f458e; output-bytes=862

- [x] G27: The authenticated loopback API exposes a stateless consent-gated `POST /api/runs/{run_id}/llm-answers` that strictly validates generation config, reads only the fixed server-side generation API key, maps upstream/invalid model output to structured 502 errors, returns an ordinary answer-artifact document accepted by the evaluator, and stores no evaluation or generation record
  CHECK: node scripts/verify-llm-answer-api.mjs
  EXPECT: llm answer generation API verification passed
  EVIDENCE: exit=0; shell=/bin/sh; cwd=/Users/nicolaskheirallah/Downloads/Copilot-rag-benchmark; path=bfcddaf6cdf4/31 entries; EXPECT=matched; output-sha256=4ff3d8ce3a0081de466bce226f006628416681608ce3e7125abf91580c920fce; output-bytes=396

- [x] G28: The Evaluation Lab exposes a consent-gated LLM answer-generation panel that requires an endpoint/model plus explicit content-upload confirmation, posts the selected run/provider settings to the stateless API, loads the returned document into the answer-artifact slot with multi-citation review/download and existing evaluation handoff, clears LLM output and consent on provider change, and shows API failure feedback without filling the slot
  CHECK: node scripts/verify-llm-answer-ui.mjs
  EXPECT: llm answer generation UI verification passed
  EVIDENCE: exit=0; shell=/bin/sh; cwd=/Users/nicolaskheirallah/Downloads/Copilot-rag-benchmark; path=bfcddaf6cdf4/31 entries; EXPECT=matched; output-sha256=8dcd06869d948fb9ae075078fc3227d5ec7843eb48498691d75f3d7c7256b600; output-bytes=855

- [x] G29: The authenticated loopback API exposes a consent-gated `POST /api/runs/{run_id}/judge-evaluations` that strictly validates judge config and answer coverage, reads only the fixed server-side judge key, performs two repeated 27-answer fake-transport judgments (54 calls), persists one evaluation readable via existing list/detail APIs, rejects invalid input before transport and never saves incomplete judgments
  CHECK: node scripts/verify-judge-api.mjs
  EXPECT: llm judge API verification passed
  EVIDENCE: exit=0; shell=/bin/sh; cwd=/Users/nicolaskheirallah/Downloads/Copilot-rag-benchmark; path=bfcddaf6cdf4/31 entries; EXPECT=matched; output-sha256=33df967b0815e176764779734006472991d19e97be9093edc6691deb25ba73a3; output-bytes=413

- [x] G30: The Evaluation Lab exposes a consent-gated LLM-judge creation form for the loaded answer artifact: endpoint/model/repeats inputs plus explicit consent enable the POST, full selected-query coverage is required, successful creation stores the evaluation and selects it in the read-only Stored LLM-judge estimates view, and creation stays disabled without an artifact, consent or with partial coverage allowed
  CHECK: node scripts/verify-judge-ui.mjs
  EXPECT: judge creation UI verification passed
  EVIDENCE: exit=0; shell=/bin/sh; cwd=/Users/nicolaskheirallah/Downloads/Copilot-rag-benchmark; path=bfcddaf6cdf4/31 entries; EXPECT=matched; output-sha256=ae1c56a081e3c498bf7ac9bf9111e49ba530a222abd1c8148af46553ca8594c8; output-bytes=726

- [x] G31: The Tauri desktop scaffold passes Rust formatting and clippy (warnings denied), compiles, its loopback-only URL validation Rust test passes, and the development launcher tests prove loopback URL validation, env-only token handoff, timeout handling and engine cleanup
  CHECK: node scripts/verify-desktop.mjs
  EXPECT: desktop scaffold and launcher verification passed
  EVIDENCE: exit=0; shell=/bin/sh; cwd=/Users/nicolaskheirallah/Downloads/Copilot-rag-benchmark; path=bfcddaf6cdf4/31 entries; EXPECT=matched; output-sha256=ca3a04ca8c942111a6913844d6ecd383ef828a29b1c9717baf298faa3564bd3b; output-bytes=1227
