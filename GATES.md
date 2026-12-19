# Gates: Copilot RAG Benchmark v0.1 implementation

OWNS: **

Scope: Deliver a trustworthy local-first benchmark foundation with sourced Phase 0 research, a tested Python engine and CLI, fixture-backed Microsoft adapters, a Fluent UI application, and evidence for every completion claim.

- [x] G1: The eight Phase 0 research documents exist, cite official sources, and contain no unresolved placeholders
  CHECK: node scripts/verify-docs.mjs
  EXPECT: research document verification passed
  EVIDENCE: exit=0; shell=/bin/sh; cwd=/Users/nicolaskheirallah/Downloads/Copilot-rag-benchmark; path=bfcddaf6cdf4/31 entries; EXPECT=matched; output-sha256=3ef83caa1048bf3c717bd623aee3f98c5753480a0d4f3c30e69c0bec4490dd70; output-bytes=612

- [x] G2: Python unit, scientific-validation, integration and CLI tests all pass
  CHECK: node scripts/run-python-tests.mjs
  EXPECT: python verification passed
  EVIDENCE: exit=0; shell=/bin/sh; cwd=/Users/nicolaskheirallah/Downloads/Copilot-rag-benchmark; path=bfcddaf6cdf4/31 entries; EXPECT=matched; output-sha256=bfa742bccbff5b73d47365e4ea30746d4029156f278b3e032beba400659706f2; output-bytes=1413

- [x] G3: A clean-workspace CLI workflow initializes, validates a dataset, runs a real local benchmark, resumes safely, compares providers and exports reports
  CHECK: node scripts/verify-cli-demo.mjs
  EXPECT: CLI workflow verification passed
  EVIDENCE: exit=0; shell=/bin/sh; cwd=/Users/nicolaskheirallah/Downloads/Copilot-rag-benchmark; path=bfcddaf6cdf4/31 entries; EXPECT=matched; output-sha256=224128bb0ab2e4021426db46da0b4493eb7e7cf0ce9e31c77cb1edba01d2c1ba; output-bytes=508

- [x] G4: The Fluent UI application passes its tests and production build
  CHECK: node scripts/verify-ui.mjs
  EXPECT: UI verification passed
  EVIDENCE: exit=0; shell=/bin/sh; cwd=/Users/nicolaskheirallah/Downloads/Copilot-rag-benchmark; path=bfcddaf6cdf4/31 entries; EXPECT=matched; output-sha256=941b84c1302ca92a381d16be09a7882487f3392b7390340b68877b80c5a6eb42; output-bytes=5447

- [x] G5: A built browser application served by the local engine completes a benchmark, inspects a query, compares providers, and passes accessibility smoke checks
  CHECK: node scripts/verify-e2e.mjs
  EXPECT: E2E verification passed
  EVIDENCE: exit=0; shell=/bin/sh; cwd=/Users/nicolaskheirallah/Downloads/Copilot-rag-benchmark; path=bfcddaf6cdf4/31 entries; EXPECT=matched; output-sha256=5b1c5e694fdc2a7ce3cefeb1bc0e67d96eba387a82f7468dcbab576bdd015253; output-bytes=3605

- [x] G6: Secret-handling, report-safety and adversarial-input checks pass in the security test slice
  CHECK: node scripts/verify-security.mjs
  EXPECT: security verification passed
  EVIDENCE: exit=0; shell=/bin/sh; cwd=/Users/nicolaskheirallah/Downloads/Copilot-rag-benchmark; path=bfcddaf6cdf4/31 entries; EXPECT=matched; output-sha256=5c1dfab5052889cc581c94665fcfdda6591a4196ee6736c7a1f20a5fa68f91c5; output-bytes=967

- [x] G7: Repository documentation, license, contribution paths, CI workflow and quality scorecard are complete and internally consistent
  CHECK: node scripts/verify-project-docs.mjs
  EXPECT: project documentation verification passed
  EVIDENCE: exit=0; shell=/bin/sh; cwd=/Users/nicolaskheirallah/Downloads/Copilot-rag-benchmark; path=bfcddaf6cdf4/31 entries; EXPECT=matched; output-sha256=b289f12e9cfe6157b5be94caf057506fcf18bcc6fc330097e2d6f9f25e725e16; output-bytes=289

- [x] G8: Critical review dispositions and remaining limitations are recorded against measured evidence rather than aspiration
  CHECK: node scripts/verify-scorecard.mjs
  EXPECT: quality scorecard verification passed
  EVIDENCE: exit=0; shell=/bin/sh; cwd=/Users/nicolaskheirallah/Downloads/Copilot-rag-benchmark; path=bfcddaf6cdf4/31 entries; EXPECT=matched; output-sha256=59e889732f7adaac835b2f516ff445fffbd3bc281b3fb01bb1d9e4417a210a57; output-bytes=336

- [x] G9: Deterministic grounded-answer artifact evaluation reproduces worked examples, rejects incomplete/invalid contracts, summarizes with seeded bootstrap CIs, and works through the CLI on a real run
  CHECK: node scripts/verify-answer-evaluation.mjs
  EXPECT: answer evaluation verification passed
  EVIDENCE: exit=0; shell=/bin/sh; cwd=/Users/nicolaskheirallah/Downloads/Copilot-rag-benchmark; path=bfcddaf6cdf4/31 entries; EXPECT=matched; output-sha256=7e71f5a3545036baee23476ca51af5aed158ec5711acb74e73d6a331f90a2dbf; output-bytes=784

- [x] G10: Persisted answer evaluations, authenticated answer-evaluation API routes and the Evaluation Lab import/result workflow are verified end to end, including a cached-run-detail provider regression
  CHECK: node scripts/verify-answer-lab.mjs
  EXPECT: answer lab verification passed
  EVIDENCE: exit=0; shell=/bin/sh; cwd=/Users/nicolaskheirallah/Downloads/Copilot-rag-benchmark; path=bfcddaf6cdf4/31 entries; EXPECT=matched; output-sha256=2188c4aedec3d6fa66577d7f919b9a0cb077d555f6534e76c17196182e9edae4; output-bytes=1756

- [x] G11: Experimental LLM-judge foundation enforces endpoint safety and explicit consent before transport, strictly validates judge output, reports repeated-judgment means and raw agreement, records context truncation, isolates repeat errors and works through the answers judge CLI with fake transports only
  CHECK: node scripts/verify-llm-judge.mjs
  EXPECT: llm judge verification passed
  EVIDENCE: exit=0; shell=/bin/sh; cwd=/Users/nicolaskheirallah/Downloads/Copilot-rag-benchmark; path=bfcddaf6cdf4/31 entries; EXPECT=matched; output-sha256=7414046832a5ae0844e287a51e91459fa250ded9cda50b82678e5d70f676ecb2; output-bytes=796

- [x] G12: Python static lint passes with the configured Ruff rules, including the Typer option-default exception
  CHECK: node scripts/verify-lint.mjs
  EXPECT: python lint verification passed
  EVIDENCE: exit=0; shell=/bin/sh; cwd=/Users/nicolaskheirallah/Downloads/Copilot-rag-benchmark; path=bfcddaf6cdf4/31 entries; EXPECT=matched; output-sha256=8ebfb0b8c2bd06996647c525fb2d12cdd0b5603f0aae5ef00360ff4b5db6608a; output-bytes=186

- [x] G13: Regression gate is direction-aware, fails closed when rankings are withheld, shares one engine decision across CLI/API/Compare lab, and requires conclusive evidence on request
  CHECK: node scripts/verify-regression-gate.mjs
  EXPECT: regression gate verification passed
  EVIDENCE: exit=0; shell=/bin/sh; cwd=/Users/nicolaskheirallah/Downloads/Copilot-rag-benchmark; path=bfcddaf6cdf4/31 entries; EXPECT=matched; output-sha256=bfb7b8e5b343c1d34dde226e691dd1a59a0cc8b20abdf9388192b8ee4f445237; output-bytes=1376

- [x] G14: Opt-in LLM-judge results persist immutably with metadata/detail/cascade, the authenticated judge-evaluation list/detail review API is covered alongside the CLI storage path, and the Evaluation Lab shows stored uncalibrated estimates with per-query detail (consented judge creation itself is G29)
  CHECK: node scripts/verify-judge-persistence.mjs
  EXPECT: judge persistence verification passed
  EVIDENCE: exit=0; shell=/bin/sh; cwd=/Users/nicolaskheirallah/Downloads/Copilot-rag-benchmark; path=bfcddaf6cdf4/31 entries; EXPECT=matched; output-sha256=eb342626949f74d4a3f429014d7b7a22a71869214a97787cd7ff80661cb81e2b; output-bytes=1592

- [x] G15: Production UI stays within the raw/gzip entry-chunk budget with at least ten lazy route chunks after the route-level code-splitting change
  CHECK: node scripts/verify-bundle-budget.mjs
  EXPECT: bundle budget verification passed
  EVIDENCE: exit=0; shell=/bin/sh; cwd=/Users/nicolaskheirallah/Downloads/Copilot-rag-benchmark; path=bfcddaf6cdf4/31 entries; EXPECT=matched; output-sha256=0e8358d6091a7228a8c7515ff96a892f5dc270f2a81a1af50ed7c08ef42d52c2; output-bytes=1825

- [x] G16: A deterministic offline extractive answer baseline turns recorded top-K evidence into schema-valid cited answer artifacts with provenance, explicit coverage and abstention, and integrates with answers evaluate
  CHECK: node scripts/verify-extractive-answers.mjs
  EXPECT: extractive answer baseline verification passed
  EVIDENCE: exit=0; shell=/bin/sh; cwd=/Users/nicolaskheirallah/Downloads/Copilot-rag-benchmark; path=bfcddaf6cdf4/31 entries; EXPECT=matched; output-sha256=bb060981556dfc512813fc3cc140f66603044a12f1386e8af5e8ae7122d42994; output-bytes=860

- [x] G17: The extractive answer baseline is available through an authenticated stateless API and the Evaluation Lab can generate, load and evaluate a document without persistence until evaluation, and clears it on provider change
  CHECK: node scripts/verify-extractive-integration.mjs
  EXPECT: extractive API UI integration verification passed
  EVIDENCE: exit=0; shell=/bin/sh; cwd=/Users/nicolaskheirallah/Downloads/Copilot-rag-benchmark; path=bfcddaf6cdf4/31 entries; EXPECT=matched; output-sha256=56763e64b80688bc659f709553124490a13ac62fb79068500b4cccdc1239ff61; output-bytes=2319

- [x] G18: Explicit trusted external provider plugins support public registration, capability/factory/config validation, real CLI env loading, a completed local run and mode-aware API/CLI config builders without claiming live verification
  CHECK: node scripts/verify-provider-plugins.mjs
  EXPECT: provider plugin verification passed
  EVIDENCE: exit=0; shell=/bin/sh; cwd=/Users/nicolaskheirallah/Downloads/Copilot-rag-benchmark; path=bfcddaf6cdf4/31 entries; EXPECT=matched; output-sha256=783a27681b0827c4399a7529e2758151a22d72d92aa97b816a3621ce8e48bbbb; output-bytes=1023

- [x] G19: Malformed JSON, combined JSONL, BEIR, CSV and Parquet imports fail through DatasetValidationError (no raw parser exceptions), missing or non-finite qrel grades are rejected, and valid export/import round-trips remain intact
  CHECK: node scripts/verify-import-robustness.mjs
  EXPECT: import robustness verification passed
  EVIDENCE: exit=0; shell=/bin/sh; cwd=/Users/nicolaskheirallah/Downloads/Copilot-rag-benchmark; path=bfcddaf6cdf4/31 entries; EXPECT=matched; output-sha256=f4a033b779f36bc7e1c64edecff2cfd2102004d32db6a06ded725e45845ad553; output-bytes=404

- [x] G20: Experimental LLM judge reports Fleiss kappa for claim-verdict repeats only when defined (at least two valid repeats and two claims, category variation), exposes it in the summary/per-query detail and CLI, and the Evaluation Lab labels it as repeat consistency rather than human calibration
  CHECK: node scripts/verify-judge-agreement.mjs
  EXPECT: judge agreement verification passed
  EVIDENCE: exit=0; shell=/bin/sh; cwd=/Users/nicolaskheirallah/Downloads/Copilot-rag-benchmark; path=bfcddaf6cdf4/31 entries; EXPECT=matched; output-sha256=d0fe0710ee83a76e588b7a9eeff64f28c4761cd7b7b82e94eaa607eb6fcefab8; output-bytes=1941

- [x] G21: Malformed non-string provider keys in API preflight and CLI config files are rejected as a structured ConfigError/HTTP 400, not an uncaught unhashable TypeError/500, while the API and CLI suites continue to pass
  CHECK: node scripts/verify-provider-key-validation.mjs
  EXPECT: provider key request validation passed
  EVIDENCE: exit=0; shell=/bin/sh; cwd=/Users/nicolaskheirallah/Downloads/Copilot-rag-benchmark; path=bfcddaf6cdf4/31 entries; EXPECT=matched; output-sha256=1cf7785c9e4e3dc7904c55c1668a91ffe37841e298730109865f7ef56f1b45d7; output-bytes=862

- [x] G22: CLI-only human-review calibration workflow exports a blind judge worksheet with matching answer/evidence provenance, scores filled labels against judge repeat modes using Cohen kappa and quadratic-weighted relevance kappa, reports coverage/confusions, and fails closed on mismatched provenance or invalid labels without persisting calibration results
  CHECK: node scripts/verify-judge-calibration.mjs
  EXPECT: judge calibration workflow verification passed
  EVIDENCE: exit=0; shell=/bin/sh; cwd=/Users/nicolaskheirallah/Downloads/Copilot-rag-benchmark; path=bfcddaf6cdf4/31 entries; EXPECT=matched; output-sha256=92b4488ace128887106081bca4b5f5d7b4c2d75efc32fb3be35f7487e0781acf; output-bytes=885

- [x] G23: SQLite workspace opens fail closed on unknown schema versions/unversioned nonempty databases without silent restamping, fresh/current databases still initialize, and dataset manifests reject unsupported schema versions
  CHECK: node scripts/verify-schema-compatibility.mjs
  EXPECT: schema compatibility verification passed
  EVIDENCE: exit=0; shell=/bin/sh; cwd=/Users/nicolaskheirallah/Downloads/Copilot-rag-benchmark; path=bfcddaf6cdf4/31 entries; EXPECT=matched; output-sha256=0a0de51e30d65d8c032ba3091508cd863fc5506d3a39fcc981903eb555ee6e6b; output-bytes=476

- [x] G24: CLI-only multi-annotator calibration agreement validates two or more filled copies of one stored-evaluation worksheet, reports complete-case pairwise human agreement and defined-only mean chance-corrected kappa, and rejects duplicate ids or too few annotators without persisting labels
  CHECK: node scripts/verify-annotator-agreement.mjs
  EXPECT: annotator agreement verification passed
  EVIDENCE: exit=0; shell=/bin/sh; cwd=/Users/nicolaskheirallah/Downloads/Copilot-rag-benchmark; path=bfcddaf6cdf4/31 entries; EXPECT=matched; output-sha256=00cdfc9ae31fb30c329b4a61e7b9678feba045772a5e078f49024e02a0cd0056; output-bytes=955

- [x] G25: An authenticated loopback server can start on an uninitialized workspace, exposes only workspace status/health until setup, gates other API routes with structured 409, validates an idempotent initialize request with optional deterministic demo seed, and the Fluent UI setup gate blocks app routes, creates demo/empty workspaces and handles retry/error
  CHECK: node scripts/verify-workspace-onboarding.mjs
  EXPECT: workspace onboarding verification passed
  EVIDENCE: exit=0; shell=/bin/sh; cwd=/Users/nicolaskheirallah/Downloads/Copilot-rag-benchmark; path=bfcddaf6cdf4/31 entries; EXPECT=matched; output-sha256=3ec7fa6400aa254f23556bc1d776531aa1211c95317555f483c9bcc3bd94e125; output-bytes=956

- [x] G26: An optional CLI-only OpenAI-compatible answer generator requires explicit consent and endpoint/API-key safety, sends only question and bounded recorded top-K evidence in a fixed JSON boundary, strictly validates answered/abstained JSON and in-context citation ranks, writes an ordinary answer-artifact document plus audit report, and never auto-evaluates or persists results
  CHECK: node scripts/verify-llm-answer-generation.mjs
  EXPECT: llm answer generation verification passed
  EVIDENCE: exit=0; shell=/bin/sh; cwd=/Users/nicolaskheirallah/Downloads/Copilot-rag-benchmark; path=bfcddaf6cdf4/31 entries; EXPECT=matched; output-sha256=1280f1498ccbb8c0fceecaf28d195bd56e1e6960b1cbc3565d27b92b170f95f6; output-bytes=862

- [x] G27: The authenticated loopback API exposes a stateless consent-gated `POST /api/runs/{run_id}/llm-answers` that strictly validates generation config, reads only the fixed server-side generation API key, maps upstream/invalid model output to structured 502 errors, returns an ordinary answer-artifact document accepted by the evaluator, and stores no evaluation or generation record
  CHECK: node scripts/verify-llm-answer-api.mjs
  EXPECT: llm answer generation API verification passed
  EVIDENCE: exit=0; shell=/bin/sh; cwd=/Users/nicolaskheirallah/Downloads/Copilot-rag-benchmark; path=bfcddaf6cdf4/31 entries; EXPECT=matched; output-sha256=4ff3d8ce3a0081de466bce226f006628416681608ce3e7125abf91580c920fce; output-bytes=396

- [x] G28: The Evaluation Lab exposes a consent-gated LLM answer-generation panel that requires an endpoint/model plus explicit content-upload confirmation, posts the selected run/provider settings to the stateless API, loads the returned document into the answer-artifact slot with multi-citation review/download and existing evaluation handoff, clears LLM output and consent on provider change, and shows API failure feedback without filling the slot
  CHECK: node scripts/verify-llm-answer-ui.mjs
  EXPECT: llm answer generation UI verification passed
  EVIDENCE: exit=0; shell=/bin/sh; cwd=/Users/nicolaskheirallah/Downloads/Copilot-rag-benchmark; path=bfcddaf6cdf4/31 entries; EXPECT=matched; output-sha256=27fcfbd968210b75ed2df3512c1c9e221cd38b5bda14b2369d786a6f9d6d1fcb; output-bytes=1857

- [x] G29: The authenticated loopback API exposes a consent-gated `POST /api/runs/{run_id}/judge-evaluations` that strictly validates judge config and answer coverage, reads only the fixed server-side judge key, performs two repeated 27-answer fake-transport judgments (54 calls), persists one evaluation readable via existing list/detail APIs, rejects invalid input before transport and never saves incomplete judgments
  CHECK: node scripts/verify-judge-api.mjs
  EXPECT: llm judge API verification passed
  EVIDENCE: exit=0; shell=/bin/sh; cwd=/Users/nicolaskheirallah/Downloads/Copilot-rag-benchmark; path=bfcddaf6cdf4/31 entries; EXPECT=matched; output-sha256=33df967b0815e176764779734006472991d19e97be9093edc6691deb25ba73a3; output-bytes=413

- [x] G30: The Evaluation Lab exposes a consent-gated LLM-judge creation form for the loaded answer artifact: endpoint/model/repeats inputs plus explicit consent enable the POST, full selected-query coverage is required, successful creation stores the evaluation and selects it in the read-only Stored LLM-judge estimates view, and creation stays disabled without an artifact, consent or with partial coverage allowed
  CHECK: node scripts/verify-judge-ui.mjs
  EXPECT: judge creation UI verification passed
  EVIDENCE: exit=0; shell=/bin/sh; cwd=/Users/nicolaskheirallah/Downloads/Copilot-rag-benchmark; path=bfcddaf6cdf4/31 entries; EXPECT=matched; output-sha256=0fe67f4af553f5e82baebc638baf606fbdc1246bfee47be878b69d0cac372e53; output-bytes=1002

- [x] G31: The Tauri desktop scaffold passes Rust formatting and clippy (warnings denied), compiles, its loopback-only URL validation Rust test passes, and the development launcher tests prove loopback URL validation, env-only token handoff, timeout handling and engine cleanup
  CHECK: node scripts/verify-desktop.mjs
  EXPECT: desktop scaffold and launcher verification passed
  EVIDENCE: exit=0; shell=/bin/sh; cwd=/Users/nicolaskheirallah/Downloads/Copilot-rag-benchmark; path=bfcddaf6cdf4/31 entries; EXPECT=matched; output-sha256=7ee9f36dcb594c3d23fbd7a20bbf5a4c40ae36a0736a842b2a4b76108bf546e2; output-bytes=1227
