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
  EVIDENCE: exit=0; shell=/bin/sh; cwd=/Users/nicolaskheirallah/Downloads/Copilot-rag-benchmark; path=bfcddaf6cdf4/31 entries; EXPECT=matched; output-sha256=3145e415f520d4d7d33a5d0db436c166930df339e040c49931b7f2bf92fa4d75; output-bytes=6624

- [x] G3: A clean-workspace CLI workflow initializes, validates a dataset, runs a real local benchmark, resumes safely, compares providers and exports reports
  CHECK: node scripts/verify-cli-demo.mjs
  EXPECT: CLI workflow verification passed
  EVIDENCE: exit=0; shell=/bin/sh; cwd=/Users/nicolaskheirallah/Downloads/Copilot-rag-benchmark; path=bfcddaf6cdf4/31 entries; EXPECT=matched; output-sha256=64fb4ca5a2e70ad9f370f02af63303a15842d1aeaf73ab6eace73677630fec4e; output-bytes=508

- [x] G4: The Fluent UI application passes its tests and production build
  CHECK: node scripts/verify-ui.mjs
  EXPECT: UI verification passed
  EVIDENCE: exit=0; shell=/bin/sh; cwd=/Users/nicolaskheirallah/Downloads/Copilot-rag-benchmark; path=bfcddaf6cdf4/31 entries; EXPECT=matched; output-sha256=d734110d77a7b3d1e018ac0379e2bbf4d9483c06ac8502c031418c76a334ef24; output-bytes=6169

- [x] G5: A built browser application served by the local engine completes a benchmark, inspects a query, compares providers, and passes accessibility smoke checks
  CHECK: node scripts/verify-e2e.mjs
  EXPECT: E2E verification passed
  EVIDENCE: exit=0; shell=/bin/sh; cwd=/Users/nicolaskheirallah/Downloads/Copilot-rag-benchmark; path=bfcddaf6cdf4/31 entries; EXPECT=matched; output-sha256=0fb8eefd5f242266ac1acb17130d7c7a1056564dee6a051b503494106ccab85d; output-bytes=3605

- [x] G6: Secret-handling, report-safety and adversarial-input checks pass in the security test slice
  CHECK: node scripts/verify-security.mjs
  EXPECT: security verification passed
  EVIDENCE: exit=0; shell=/bin/sh; cwd=/Users/nicolaskheirallah/Downloads/Copilot-rag-benchmark; path=bfcddaf6cdf4/31 entries; EXPECT=matched; output-sha256=12a9f1ddb3c7befbfb7c2fd46a69740445354058714a0316d38be9ce69e72c82; output-bytes=967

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
  EVIDENCE: exit=0; shell=/bin/sh; cwd=/Users/nicolaskheirallah/Downloads/Copilot-rag-benchmark; path=bfcddaf6cdf4/31 entries; EXPECT=matched; output-sha256=e366fe481b21d345464d333106e9722064224df259357d22ad7c5e80d47b770c; output-bytes=784

- [x] G10: Persisted answer evaluations, authenticated answer-evaluation API routes and the Evaluation Lab import/result workflow are verified end to end, including a cached-run-detail provider regression
  CHECK: node scripts/verify-answer-lab.mjs
  EXPECT: answer lab verification passed
  EVIDENCE: exit=0; shell=/bin/sh; cwd=/Users/nicolaskheirallah/Downloads/Copilot-rag-benchmark; path=bfcddaf6cdf4/31 entries; EXPECT=matched; output-sha256=3b300c4b1181233bd3a8b8540856c5af4d6088715835a736f63ad5d09d697c43; output-bytes=1460

- [x] G11: Experimental LLM-judge foundation enforces endpoint safety and explicit consent before transport, strictly validates judge output, reports repeated-judgment means and raw agreement, records context truncation, isolates repeat errors and works through the answers judge CLI with fake transports only
  CHECK: node scripts/verify-llm-judge.mjs
  EXPECT: llm judge verification passed
  EVIDENCE: exit=0; shell=/bin/sh; cwd=/Users/nicolaskheirallah/Downloads/Copilot-rag-benchmark; path=bfcddaf6cdf4/31 entries; EXPECT=matched; output-sha256=940350f4ffdbffc0a2acb5741123ca5eeba8f9cba077ac00f5adec2aae9ffe19; output-bytes=796

- [x] G12: Python static lint passes with the configured Ruff rules, including the Typer option-default exception
  CHECK: node scripts/verify-lint.mjs
  EXPECT: python lint verification passed
  EVIDENCE: exit=0; shell=/bin/sh; cwd=/Users/nicolaskheirallah/Downloads/Copilot-rag-benchmark; path=bfcddaf6cdf4/31 entries; EXPECT=matched; output-sha256=8ebfb0b8c2bd06996647c525fb2d12cdd0b5603f0aae5ef00360ff4b5db6608a; output-bytes=186

- [x] G13: Regression gate is direction-aware, fails closed when rankings are withheld, shares one engine decision across CLI/API/Compare lab, and requires conclusive evidence on request
  CHECK: node scripts/verify-regression-gate.mjs
  EXPECT: regression gate verification passed
  EVIDENCE: exit=0; shell=/bin/sh; cwd=/Users/nicolaskheirallah/Downloads/Copilot-rag-benchmark; path=bfcddaf6cdf4/31 entries; EXPECT=matched; output-sha256=0512790de4178e47556b031463387827f5515e24788f2f6b4dc987b01c5cbc30; output-bytes=1375

- [x] G14: Opt-in LLM-judge results persist immutably with metadata/detail/cascade, the authenticated judge-evaluation list/detail review API is covered alongside the CLI storage path, and the Evaluation Lab shows stored uncalibrated estimates with per-query detail (consented judge creation itself is G29)
  CHECK: node scripts/verify-judge-persistence.mjs
  EXPECT: judge persistence verification passed
  EVIDENCE: exit=0; shell=/bin/sh; cwd=/Users/nicolaskheirallah/Downloads/Copilot-rag-benchmark; path=bfcddaf6cdf4/31 entries; EXPECT=matched; output-sha256=5a66da166888dcbe99196df687a539ba8436b7841053a0275dd3b168b0e7f486; output-bytes=1592

- [x] G15: Production UI stays within the raw/gzip entry-chunk budget with at least ten lazy route chunks after the route-level code-splitting change
  CHECK: node scripts/verify-bundle-budget.mjs
  EXPECT: bundle budget verification passed
  EVIDENCE: exit=0; shell=/bin/sh; cwd=/Users/nicolaskheirallah/Downloads/Copilot-rag-benchmark; path=bfcddaf6cdf4/31 entries; EXPECT=matched; output-sha256=cacdb9ae331320e35cbd81e0851aa2e082ab809d1c551b2367509288cbb5d54d; output-bytes=1825

- [x] G16: A deterministic offline extractive answer baseline turns recorded top-K evidence into schema-valid cited answer artifacts with provenance, explicit coverage and abstention, and integrates with answers evaluate
  CHECK: node scripts/verify-extractive-answers.mjs
  EXPECT: extractive answer baseline verification passed
  EVIDENCE: exit=0; shell=/bin/sh; cwd=/Users/nicolaskheirallah/Downloads/Copilot-rag-benchmark; path=bfcddaf6cdf4/31 entries; EXPECT=matched; output-sha256=b7839bfcfa24f1f51cd927fe411f9f08b9e67fbb395ceb3ca3e738d80ab5d216; output-bytes=860

- [x] G17: The extractive answer baseline is available through an authenticated stateless API and the Evaluation Lab can generate, load and evaluate a document without persistence until evaluation, and clears it on provider change
  CHECK: node scripts/verify-extractive-integration.mjs
  EXPECT: extractive API UI integration verification passed
  EVIDENCE: exit=0; shell=/bin/sh; cwd=/Users/nicolaskheirallah/Downloads/Copilot-rag-benchmark; path=bfcddaf6cdf4/31 entries; EXPECT=matched; output-sha256=91370e8eed2c9864dd21f51fa8a3379a8a57e7f1a73576d6c740fb17fda640b4; output-bytes=1611

- [x] G18: Explicit trusted external provider plugins support public registration, capability/factory/config validation, real CLI env loading, a completed local run and mode-aware API/CLI config builders without claiming live verification
  CHECK: node scripts/verify-provider-plugins.mjs
  EXPECT: provider plugin verification passed
  EVIDENCE: exit=0; shell=/bin/sh; cwd=/Users/nicolaskheirallah/Downloads/Copilot-rag-benchmark; path=bfcddaf6cdf4/31 entries; EXPECT=matched; output-sha256=7b49733de9539b02d227b48244404aaf8397b60b6ea3b76d222746548627a542; output-bytes=1023

- [x] G19: Malformed JSON, combined JSONL, BEIR, CSV and Parquet imports fail through DatasetValidationError (no raw parser exceptions), missing or non-finite qrel grades are rejected, and valid export/import round-trips remain intact
  CHECK: node scripts/verify-import-robustness.mjs
  EXPECT: import robustness verification passed
  EVIDENCE: exit=0; shell=/bin/sh; cwd=/Users/nicolaskheirallah/Downloads/Copilot-rag-benchmark; path=bfcddaf6cdf4/31 entries; EXPECT=matched; output-sha256=1319cd1416205f7f85209fd11dd0ed1c04e1d599f7bffd65a30a121c934c72e2; output-bytes=404

- [x] G20: Experimental LLM judge reports Fleiss kappa for claim-verdict repeats only when defined (at least two valid repeats and two claims, category variation), exposes it in the summary/per-query detail and CLI, and the Evaluation Lab labels it as repeat consistency rather than human calibration
  CHECK: node scripts/verify-judge-agreement.mjs
  EXPECT: judge agreement verification passed
  EVIDENCE: exit=0; shell=/bin/sh; cwd=/Users/nicolaskheirallah/Downloads/Copilot-rag-benchmark; path=bfcddaf6cdf4/31 entries; EXPECT=matched; output-sha256=53242378e13d5ec0dfe38e670d17a2dc28799808d998322a0799656a1c3c790d; output-bytes=1544

- [x] G21: Malformed non-string provider keys in API preflight and CLI config files are rejected as a structured ConfigError/HTTP 400, not an uncaught unhashable TypeError/500, while the API and CLI suites continue to pass
  CHECK: node scripts/verify-provider-key-validation.mjs
  EXPECT: provider key request validation passed
  EVIDENCE: exit=0; shell=/bin/sh; cwd=/Users/nicolaskheirallah/Downloads/Copilot-rag-benchmark; path=bfcddaf6cdf4/31 entries; EXPECT=matched; output-sha256=938529df3062bb0522782c5097768003a7ccd0b6b6f66411e10d1f5ffabb3886; output-bytes=862

- [x] G22: CLI-only human-review calibration workflow exports a blind judge worksheet with matching answer/evidence provenance, scores filled labels against judge repeat modes using Cohen kappa and quadratic-weighted relevance kappa, reports coverage/confusions, and fails closed on mismatched provenance or invalid labels without persisting calibration results
  CHECK: node scripts/verify-judge-calibration.mjs
  EXPECT: judge calibration workflow verification passed
  EVIDENCE: exit=0; shell=/bin/sh; cwd=/Users/nicolaskheirallah/Downloads/Copilot-rag-benchmark; path=bfcddaf6cdf4/31 entries; EXPECT=matched; output-sha256=e30e26c5f09682ec24f1e36745a488e25c96fbcce8ed30b505ea5d70b5e82f84; output-bytes=885

- [x] G23: SQLite workspace opens fail closed on unknown schema versions/unversioned nonempty databases without silent restamping, fresh/current databases still initialize, and dataset manifests reject unsupported schema versions
  CHECK: node scripts/verify-schema-compatibility.mjs
  EXPECT: schema compatibility verification passed
  EVIDENCE: exit=0; shell=/bin/sh; cwd=/Users/nicolaskheirallah/Downloads/Copilot-rag-benchmark; path=bfcddaf6cdf4/31 entries; EXPECT=matched; output-sha256=aa0062b757ab2a0f94ddf866d47e914ad60293d6c55520d077c39f3c5e649a41; output-bytes=476

- [x] G24: CLI-only multi-annotator calibration agreement validates two or more filled copies of one stored-evaluation worksheet, reports complete-case pairwise human agreement and defined-only mean chance-corrected kappa, and rejects duplicate ids or too few annotators without persisting labels
  CHECK: node scripts/verify-annotator-agreement.mjs
  EXPECT: annotator agreement verification passed
  EVIDENCE: exit=0; shell=/bin/sh; cwd=/Users/nicolaskheirallah/Downloads/Copilot-rag-benchmark; path=bfcddaf6cdf4/31 entries; EXPECT=matched; output-sha256=f368748987f86765aff0d6fa1f499884226d39ad4c2a1aabad876018e07ecc5e; output-bytes=955

- [x] G25: An authenticated loopback server can start on an uninitialized workspace, exposes only workspace status/health until setup, gates other API routes with structured 409, validates an idempotent initialize request with optional deterministic demo seed, and the Fluent UI setup gate blocks app routes, creates demo/empty workspaces and handles retry/error
  CHECK: node scripts/verify-workspace-onboarding.mjs
  EXPECT: workspace onboarding verification passed
  EVIDENCE: exit=0; shell=/bin/sh; cwd=/Users/nicolaskheirallah/Downloads/Copilot-rag-benchmark; path=bfcddaf6cdf4/31 entries; EXPECT=matched; output-sha256=e7f5099003e3a6e749d8c3349c34184df58447927949e3181fb2a951b0fb5997; output-bytes=953

- [x] G26: An optional CLI-only OpenAI-compatible answer generator requires explicit consent and endpoint/API-key safety, sends only question and bounded recorded top-K evidence in a fixed JSON boundary, strictly validates answered/abstained JSON and in-context citation ranks, writes an ordinary answer-artifact document plus audit report, and never auto-evaluates or persists results
  CHECK: node scripts/verify-llm-answer-generation.mjs
  EXPECT: llm answer generation verification passed
  EVIDENCE: exit=0; shell=/bin/sh; cwd=/Users/nicolaskheirallah/Downloads/Copilot-rag-benchmark; path=bfcddaf6cdf4/31 entries; EXPECT=matched; output-sha256=ed84d113a0be1667db5825c4efd4f7f67ee6e17e45ddc2cf1b57eb82017e7b47; output-bytes=862

- [x] G27: The authenticated loopback API exposes a stateless consent-gated `POST /api/runs/{run_id}/llm-answers` that strictly validates generation config, reads only the fixed server-side generation API key, maps upstream/invalid model output to structured 502 errors, returns an ordinary answer-artifact document accepted by the evaluator, and stores no evaluation or generation record
  CHECK: node scripts/verify-llm-answer-api.mjs
  EXPECT: llm answer generation API verification passed
  EVIDENCE: exit=0; shell=/bin/sh; cwd=/Users/nicolaskheirallah/Downloads/Copilot-rag-benchmark; path=bfcddaf6cdf4/31 entries; EXPECT=matched; output-sha256=4ff3d8ce3a0081de466bce226f006628416681608ce3e7125abf91580c920fce; output-bytes=396

- [x] G28: The Evaluation Lab exposes a consent-gated LLM answer-generation panel that requires an endpoint/model plus explicit content-upload confirmation, posts the selected run/provider settings to the stateless API, loads the returned document into the answer-artifact slot with multi-citation review/download and existing evaluation handoff, clears LLM output and consent on provider change, and shows API failure feedback without filling the slot
  CHECK: node scripts/verify-llm-answer-ui.mjs
  EXPECT: llm answer generation UI verification passed
  EVIDENCE: exit=0; shell=/bin/sh; cwd=/Users/nicolaskheirallah/Downloads/Copilot-rag-benchmark; path=bfcddaf6cdf4/31 entries; EXPECT=matched; output-sha256=9ea1d3be415bbce041e5a8b3afd62c19b3194f303da92149c4ad2cb763d26f36; output-bytes=855

- [x] G29: The authenticated loopback API exposes a consent-gated `POST /api/runs/{run_id}/judge-evaluations` that strictly validates judge config and answer coverage, reads only the fixed server-side judge key, performs two repeated 27-answer fake-transport judgments (54 calls), persists one evaluation readable via existing list/detail APIs, rejects invalid input before transport and never saves incomplete judgments
  CHECK: node scripts/verify-judge-api.mjs
  EXPECT: llm judge API verification passed
  EVIDENCE: exit=0; shell=/bin/sh; cwd=/Users/nicolaskheirallah/Downloads/Copilot-rag-benchmark; path=bfcddaf6cdf4/31 entries; EXPECT=matched; output-sha256=33df967b0815e176764779734006472991d19e97be9093edc6691deb25ba73a3; output-bytes=413

- [x] G30: The Evaluation Lab exposes a consent-gated LLM-judge creation form for the loaded answer artifact: endpoint/model/repeats inputs plus explicit consent enable the POST, full selected-query coverage is required, successful creation stores the evaluation and selects it in the read-only Stored LLM-judge estimates view, and creation stays disabled without an artifact, consent or with partial coverage allowed
  CHECK: node scripts/verify-judge-ui.mjs
  EXPECT: judge creation UI verification passed
  EVIDENCE: exit=0; shell=/bin/sh; cwd=/Users/nicolaskheirallah/Downloads/Copilot-rag-benchmark; path=bfcddaf6cdf4/31 entries; EXPECT=matched; output-sha256=057738dbf4a3a19ff1c5bf7db0e20508d20b5ab081b5bbc282ddf0c7c9993796; output-bytes=820

- [x] G31: The Tauri desktop scaffold passes Rust formatting and clippy (warnings denied), compiles, its loopback-only URL validation Rust test passes, and the development launcher tests prove loopback URL validation, env-only token handoff, timeout handling and engine cleanup
  CHECK: node scripts/verify-desktop.mjs
  EXPECT: desktop scaffold and launcher verification passed
  EVIDENCE: exit=0; shell=/bin/sh; cwd=/Users/nicolaskheirallah/Downloads/Copilot-rag-benchmark; path=bfcddaf6cdf4/31 entries; EXPECT=matched; output-sha256=f3f090da41dc576ae00fead5aa287f838841483a89c56c72e649e9f00e6097d2; output-bytes=1227
