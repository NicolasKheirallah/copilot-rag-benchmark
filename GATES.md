# Gates: Copilot RAG Benchmark v0.1 implementation

OWNS: **

Scope: Deliver a trustworthy local-first benchmark foundation with sourced Phase 0 research, a tested Python engine and CLI, fixture-backed Microsoft adapters, a Fluent UI application, and evidence for every completion claim.

- [x] G1: The eight Phase 0 research documents exist, cite official sources, and contain no unresolved placeholders
  CHECK: node scripts/verify-docs.mjs
  EXPECT: research document verification passed
  EVIDENCE: exit=0; shell=/bin/sh; cwd=/Users/nicolaskheirallah/Downloads/Copilot-rag-benchmark; path=bfcddaf6cdf4/31 entries; EXPECT=matched; output-sha256=b414c5e77c70a44e8e40d0d4e644561ebde7013c83d2c90755f98c6732404280; output-bytes=612

- [x] G2: Python unit, scientific-validation, integration and CLI tests all pass
  CHECK: node scripts/run-python-tests.mjs
  EXPECT: python verification passed
  EVIDENCE: exit=0; shell=/bin/sh; cwd=/Users/nicolaskheirallah/Downloads/Copilot-rag-benchmark; path=bfcddaf6cdf4/31 entries; EXPECT=matched; output-sha256=c51c4b598b0b2fc1e9f9964b352e20ebe4e35caed16914647ebd9ba1a154d0a2; output-bytes=1413

- [x] G3: A clean-workspace CLI workflow initializes, validates a dataset, runs a real local benchmark, resumes safely, compares providers and exports reports
  CHECK: node scripts/verify-cli-demo.mjs
  EXPECT: CLI workflow verification passed
  EVIDENCE: exit=0; shell=/bin/sh; cwd=/Users/nicolaskheirallah/Downloads/Copilot-rag-benchmark; path=bfcddaf6cdf4/31 entries; EXPECT=matched; output-sha256=06a54bf42ae787312e70bd08b69ed535e6514f9582386e507c84cb90a2fa6226; output-bytes=508

- [x] G4: The Fluent UI application passes its tests and production build
  CHECK: node scripts/verify-ui.mjs
  EXPECT: UI verification passed
  EVIDENCE: exit=0; shell=/bin/sh; cwd=/Users/nicolaskheirallah/Downloads/Copilot-rag-benchmark; path=bfcddaf6cdf4/31 entries; EXPECT=matched; output-sha256=22ad062dc7880e47230b5229b13f1bbee5b7fd1760c931f840075a73c655f004; output-bytes=4985

- [x] G5: A built browser application served by the local engine completes a benchmark, inspects a query, compares providers, and passes accessibility smoke checks
  CHECK: node scripts/verify-e2e.mjs
  EXPECT: E2E verification passed
  EVIDENCE: exit=0; shell=/bin/sh; cwd=/Users/nicolaskheirallah/Downloads/Copilot-rag-benchmark; path=bfcddaf6cdf4/31 entries; EXPECT=matched; output-sha256=ff2d1363305c084b64a3aa480f9e93b7cfc7c758dde8a38e3b767f1dff9f9130; output-bytes=2553

- [x] G6: Secret-handling, report-safety and adversarial-input checks pass in the security test slice
  CHECK: node scripts/verify-security.mjs
  EXPECT: security verification passed
  EVIDENCE: exit=0; shell=/bin/sh; cwd=/Users/nicolaskheirallah/Downloads/Copilot-rag-benchmark; path=bfcddaf6cdf4/31 entries; EXPECT=matched; output-sha256=53cc6e1c9e72d7540dfca1b2aa9e151ae856cd2492ba3eeee86d929450af4110; output-bytes=967

- [x] G7: Repository documentation, license, contribution paths, CI workflow and quality scorecard are complete and internally consistent
  CHECK: node scripts/verify-project-docs.mjs
  EXPECT: project documentation verification passed
  EVIDENCE: exit=0; shell=/bin/sh; cwd=/Users/nicolaskheirallah/Downloads/Copilot-rag-benchmark; path=bfcddaf6cdf4/31 entries; EXPECT=matched; output-sha256=a253fb90874fd60e968c0c42caed75a49e54a4f44611e37010e73e5747bfeb00; output-bytes=289

- [x] G8: Critical review dispositions and remaining limitations are recorded against measured evidence rather than aspiration
  CHECK: node scripts/verify-scorecard.mjs
  EXPECT: quality scorecard verification passed
  EVIDENCE: exit=0; shell=/bin/sh; cwd=/Users/nicolaskheirallah/Downloads/Copilot-rag-benchmark; path=bfcddaf6cdf4/31 entries; EXPECT=matched; output-sha256=59e889732f7adaac835b2f516ff445fffbd3bc281b3fb01bb1d9e4417a210a57; output-bytes=336

- [x] G9: Deterministic grounded-answer artifact evaluation reproduces worked examples, rejects incomplete/invalid contracts, summarizes with seeded bootstrap CIs, and works through the CLI on a real run
  CHECK: node scripts/verify-answer-evaluation.mjs
  EXPECT: answer evaluation verification passed
  EVIDENCE: exit=0; shell=/bin/sh; cwd=/Users/nicolaskheirallah/Downloads/Copilot-rag-benchmark; path=bfcddaf6cdf4/31 entries; EXPECT=matched; output-sha256=0186d72643b71c3d442ba203a25a47f62e966ea6c1c97d878ca85f6131374d74; output-bytes=784

- [x] G10: Persisted answer evaluations, authenticated answer-evaluation API routes and the Evaluation Lab import/result workflow are verified end to end, including a cached-run-detail provider regression
  CHECK: node scripts/verify-answer-lab.mjs
  EXPECT: answer lab verification passed
  EVIDENCE: exit=0; shell=/bin/sh; cwd=/Users/nicolaskheirallah/Downloads/Copilot-rag-benchmark; path=bfcddaf6cdf4/31 entries; EXPECT=matched; output-sha256=3e6868f8275f9f3342361b704d694be4dd41d8db8703b80bf10e84f1d0ae9d6d; output-bytes=1460

- [x] G11: Experimental LLM-judge foundation enforces endpoint safety and explicit consent before transport, strictly validates judge output, reports repeated-judgment means and raw agreement, records context truncation, isolates repeat errors and works through the answers judge CLI with fake transports only
  CHECK: node scripts/verify-llm-judge.mjs
  EXPECT: llm judge verification passed
  EVIDENCE: exit=0; shell=/bin/sh; cwd=/Users/nicolaskheirallah/Downloads/Copilot-rag-benchmark; path=bfcddaf6cdf4/31 entries; EXPECT=matched; output-sha256=79dc0b2300a8dc2415c996ff01eb5cc6df63fd3249f88daaa6992017a0db1623; output-bytes=796

- [x] G12: Python static lint passes with the configured Ruff rules, including the Typer option-default exception
  CHECK: node scripts/verify-lint.mjs
  EXPECT: python lint verification passed
  EVIDENCE: exit=0; shell=/bin/sh; cwd=/Users/nicolaskheirallah/Downloads/Copilot-rag-benchmark; path=bfcddaf6cdf4/31 entries; EXPECT=matched; output-sha256=8ebfb0b8c2bd06996647c525fb2d12cdd0b5603f0aae5ef00360ff4b5db6608a; output-bytes=186

- [x] G13: Regression gate is direction-aware, fails closed when rankings are withheld, shares one engine decision across CLI/API/Compare lab, and requires conclusive evidence on request
  CHECK: node scripts/verify-regression-gate.mjs
  EXPECT: regression gate verification passed
  EVIDENCE: exit=0; shell=/bin/sh; cwd=/Users/nicolaskheirallah/Downloads/Copilot-rag-benchmark; path=bfcddaf6cdf4/31 entries; EXPECT=matched; output-sha256=ff024c4e9f43922ff9efb6b5a6be5797328161ffdafc2041980b39734d635b19; output-bytes=1376

- [x] G14: Opt-in LLM-judge results persist immutably with metadata/detail/cascade, the authenticated judge-evaluation list/detail review API is covered alongside the CLI storage path, and the Evaluation Lab shows stored uncalibrated estimates with per-query detail (consented judge creation itself is G29)
  CHECK: node scripts/verify-judge-persistence.mjs
  EXPECT: judge persistence verification passed
  EVIDENCE: exit=0; shell=/bin/sh; cwd=/Users/nicolaskheirallah/Downloads/Copilot-rag-benchmark; path=bfcddaf6cdf4/31 entries; EXPECT=matched; output-sha256=631117e1d655578d9bfd9384a5c6b107ab3ffce1034fc240c41318e20c61d161; output-bytes=1592

- [x] G15: Production UI stays within the raw/gzip entry-chunk budget with at least ten lazy route chunks after the route-level code-splitting change
  CHECK: node scripts/verify-bundle-budget.mjs
  EXPECT: bundle budget verification passed
  EVIDENCE: exit=0; shell=/bin/sh; cwd=/Users/nicolaskheirallah/Downloads/Copilot-rag-benchmark; path=bfcddaf6cdf4/31 entries; EXPECT=matched; output-sha256=97381466e11e9bca1b701a9af64e50814ac436216a5584a2df68088248f0a4b2; output-bytes=1825

- [x] G16: A deterministic offline extractive answer baseline turns recorded top-K evidence into schema-valid cited answer artifacts with provenance, explicit coverage and abstention, and integrates with answers evaluate
  CHECK: node scripts/verify-extractive-answers.mjs
  EXPECT: extractive answer baseline verification passed
  EVIDENCE: exit=0; shell=/bin/sh; cwd=/Users/nicolaskheirallah/Downloads/Copilot-rag-benchmark; path=bfcddaf6cdf4/31 entries; EXPECT=matched; output-sha256=87eb665a0941dc05cf2d863b2f183ac2ac66365d925780d88dcee5b13db38510; output-bytes=860

- [x] G17: The extractive answer baseline is available through an authenticated stateless API and the Evaluation Lab can generate, load and evaluate a document without persistence until evaluation, and clears it on provider change
  CHECK: node scripts/verify-extractive-integration.mjs
  EXPECT: extractive API UI integration verification passed
  EVIDENCE: exit=0; shell=/bin/sh; cwd=/Users/nicolaskheirallah/Downloads/Copilot-rag-benchmark; path=bfcddaf6cdf4/31 entries; EXPECT=matched; output-sha256=03506502a3b6d5262e0cf768e1b058f405cfca3eb735834a6d023975298c6045; output-bytes=1611

- [x] G18: Explicit trusted external provider plugins support public registration, capability/factory/config validation, real CLI env loading, a completed local run and mode-aware API/CLI config builders without claiming live verification
  CHECK: node scripts/verify-provider-plugins.mjs
  EXPECT: provider plugin verification passed
  EVIDENCE: exit=0; shell=/bin/sh; cwd=/Users/nicolaskheirallah/Downloads/Copilot-rag-benchmark; path=bfcddaf6cdf4/31 entries; EXPECT=matched; output-sha256=56389a50e64465c812aeacb33fcd5d1daf52d081fa12040566a7bed68ee7f09c; output-bytes=1023

- [x] G19: Malformed JSON, combined JSONL, BEIR, CSV and Parquet imports fail through DatasetValidationError (no raw parser exceptions), missing or non-finite qrel grades are rejected, and valid export/import round-trips remain intact
  CHECK: node scripts/verify-import-robustness.mjs
  EXPECT: import robustness verification passed
  EVIDENCE: exit=0; shell=/bin/sh; cwd=/Users/nicolaskheirallah/Downloads/Copilot-rag-benchmark; path=bfcddaf6cdf4/31 entries; EXPECT=matched; output-sha256=f4a033b779f36bc7e1c64edecff2cfd2102004d32db6a06ded725e45845ad553; output-bytes=404

- [x] G20: Experimental LLM judge reports Fleiss kappa for claim-verdict repeats only when defined (at least two valid repeats and two claims, category variation), exposes it in the summary/per-query detail and CLI, and the Evaluation Lab labels it as repeat consistency rather than human calibration
  CHECK: node scripts/verify-judge-agreement.mjs
  EXPECT: judge agreement verification passed
  EVIDENCE: exit=0; shell=/bin/sh; cwd=/Users/nicolaskheirallah/Downloads/Copilot-rag-benchmark; path=bfcddaf6cdf4/31 entries; EXPECT=matched; output-sha256=3cc77502c6dbbd1bfa6915d19225b3b4f1697b2fa9783d3aee6ca1f15f300974; output-bytes=1544

- [x] G21: Malformed non-string provider keys in API preflight and CLI config files are rejected as a structured ConfigError/HTTP 400, not an uncaught unhashable TypeError/500, while the API and CLI suites continue to pass
  CHECK: node scripts/verify-provider-key-validation.mjs
  EXPECT: provider key request validation passed
  EVIDENCE: exit=0; shell=/bin/sh; cwd=/Users/nicolaskheirallah/Downloads/Copilot-rag-benchmark; path=bfcddaf6cdf4/31 entries; EXPECT=matched; output-sha256=3ad9d5dd325d5c819b4e2d4cc7dfeb6d985c5a0be6761d8cfb402d0b4bd92950; output-bytes=862

- [x] G22: CLI-only human-review calibration workflow exports a blind judge worksheet with matching answer/evidence provenance, scores filled labels against judge repeat modes using Cohen kappa and quadratic-weighted relevance kappa, reports coverage/confusions, and fails closed on mismatched provenance or invalid labels without persisting calibration results
  CHECK: node scripts/verify-judge-calibration.mjs
  EXPECT: judge calibration workflow verification passed
  EVIDENCE: exit=0; shell=/bin/sh; cwd=/Users/nicolaskheirallah/Downloads/Copilot-rag-benchmark; path=bfcddaf6cdf4/31 entries; EXPECT=matched; output-sha256=473f451e2303c622ddd6c2c26001f96b073b2e90a0a5031f770e637df9d58d75; output-bytes=885

- [x] G23: SQLite workspace opens fail closed on unknown schema versions/unversioned nonempty databases without silent restamping, fresh/current databases still initialize, and dataset manifests reject unsupported schema versions
  CHECK: node scripts/verify-schema-compatibility.mjs
  EXPECT: schema compatibility verification passed
  EVIDENCE: exit=0; shell=/bin/sh; cwd=/Users/nicolaskheirallah/Downloads/Copilot-rag-benchmark; path=bfcddaf6cdf4/31 entries; EXPECT=matched; output-sha256=0a0de51e30d65d8c032ba3091508cd863fc5506d3a39fcc981903eb555ee6e6b; output-bytes=476

- [x] G24: CLI-only multi-annotator calibration agreement validates two or more filled copies of one stored-evaluation worksheet, reports complete-case pairwise human agreement and defined-only mean chance-corrected kappa, and rejects duplicate ids or too few annotators without persisting labels
  CHECK: node scripts/verify-annotator-agreement.mjs
  EXPECT: annotator agreement verification passed
  EVIDENCE: exit=0; shell=/bin/sh; cwd=/Users/nicolaskheirallah/Downloads/Copilot-rag-benchmark; path=bfcddaf6cdf4/31 entries; EXPECT=matched; output-sha256=9678771b83c79903e03b27ad9621b8364f8f0a261092bb54f27515951e811574; output-bytes=955

- [x] G25: An authenticated loopback server can start on an uninitialized workspace, exposes only workspace status/health until setup, gates other API routes with structured 409, validates an idempotent initialize request with optional deterministic demo seed, and the Fluent UI setup gate blocks app routes, creates demo/empty workspaces and handles retry/error
  CHECK: node scripts/verify-workspace-onboarding.mjs
  EXPECT: workspace onboarding verification passed
  EVIDENCE: exit=0; shell=/bin/sh; cwd=/Users/nicolaskheirallah/Downloads/Copilot-rag-benchmark; path=bfcddaf6cdf4/31 entries; EXPECT=matched; output-sha256=370d92d87abd2dfeb29051bb951ae5ad315b3ad57e1786294fdb083da4590d41; output-bytes=953

- [x] G26: An optional CLI-only OpenAI-compatible answer generator requires explicit consent and endpoint/API-key safety, sends only question and bounded recorded top-K evidence in a fixed JSON boundary, strictly validates answered/abstained JSON and in-context citation ranks, writes an ordinary answer-artifact document plus audit report, and never auto-evaluates or persists results
  CHECK: node scripts/verify-llm-answer-generation.mjs
  EXPECT: llm answer generation verification passed
  EVIDENCE: exit=0; shell=/bin/sh; cwd=/Users/nicolaskheirallah/Downloads/Copilot-rag-benchmark; path=bfcddaf6cdf4/31 entries; EXPECT=matched; output-sha256=a18a5edacc108f4b63a49e09a341f871fe3bb56ab26d4f0842f618015e0f4973; output-bytes=862

- [x] G27: The authenticated loopback API exposes a stateless consent-gated `POST /api/runs/{run_id}/llm-answers` that strictly validates generation config, reads only the fixed server-side generation API key, maps upstream/invalid model output to structured 502 errors, returns an ordinary answer-artifact document accepted by the evaluator, and stores no evaluation or generation record
  CHECK: node scripts/verify-llm-answer-api.mjs
  EXPECT: llm answer generation API verification passed
  EVIDENCE: exit=0; shell=/bin/sh; cwd=/Users/nicolaskheirallah/Downloads/Copilot-rag-benchmark; path=bfcddaf6cdf4/31 entries; EXPECT=matched; output-sha256=4ff3d8ce3a0081de466bce226f006628416681608ce3e7125abf91580c920fce; output-bytes=396

- [x] G28: The Evaluation Lab exposes a consent-gated LLM answer-generation panel that requires an endpoint/model plus explicit content-upload confirmation, posts the selected run/provider settings to the stateless API, loads the returned document into the answer-artifact slot with multi-citation review/download and existing evaluation handoff, clears LLM output and consent on provider change, and shows API failure feedback without filling the slot
  CHECK: node scripts/verify-llm-answer-ui.mjs
  EXPECT: llm answer generation UI verification passed
  EVIDENCE: exit=0; shell=/bin/sh; cwd=/Users/nicolaskheirallah/Downloads/Copilot-rag-benchmark; path=bfcddaf6cdf4/31 entries; EXPECT=matched; output-sha256=412175d281621156dedafc42de745a13ef165237de29e6c4643731a78e273467; output-bytes=855

- [x] G29: The authenticated loopback API exposes a consent-gated `POST /api/runs/{run_id}/judge-evaluations` that strictly validates judge config and answer coverage, reads only the fixed server-side judge key, performs two repeated 27-answer fake-transport judgments (54 calls), persists one evaluation readable via existing list/detail APIs, rejects invalid input before transport and never saves incomplete judgments
  CHECK: node scripts/verify-judge-api.mjs
  EXPECT: llm judge API verification passed
  EVIDENCE: exit=0; shell=/bin/sh; cwd=/Users/nicolaskheirallah/Downloads/Copilot-rag-benchmark; path=bfcddaf6cdf4/31 entries; EXPECT=matched; output-sha256=33df967b0815e176764779734006472991d19e97be9093edc6691deb25ba73a3; output-bytes=413

- [x] G30: The Evaluation Lab exposes a consent-gated LLM-judge creation form for the loaded answer artifact: endpoint/model/repeats inputs plus explicit consent enable the POST, full selected-query coverage is required, successful creation stores the evaluation and selects it in the read-only Stored LLM-judge estimates view, and creation stays disabled without an artifact, consent or with partial coverage allowed
  CHECK: node scripts/verify-judge-ui.mjs
  EXPECT: judge creation UI verification passed
  EVIDENCE: exit=0; shell=/bin/sh; cwd=/Users/nicolaskheirallah/Downloads/Copilot-rag-benchmark; path=bfcddaf6cdf4/31 entries; EXPECT=matched; output-sha256=544ba92ed2d4b01ce763cbb0323b00d3ec999b1e8d00b7fcf73b8ff8b8cf8142; output-bytes=820

- [x] G31: The Tauri desktop scaffold passes Rust formatting and clippy (warnings denied), compiles, its loopback-only URL validation Rust test passes, and the development launcher tests prove loopback URL validation, env-only token handoff, timeout handling and engine cleanup
  CHECK: node scripts/verify-desktop.mjs
  EXPECT: desktop scaffold and launcher verification passed
  EVIDENCE: exit=0; shell=/bin/sh; cwd=/Users/nicolaskheirallah/Downloads/Copilot-rag-benchmark; path=bfcddaf6cdf4/31 entries; EXPECT=matched; output-sha256=0642179967b7c169c2cd197fedb6b5f92528bacaf8f8da6d23dc9bdeb7f137d4; output-bytes=1227
