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
  EVIDENCE: exit=0; shell=/bin/sh; cwd=/Users/nicolaskheirallah/Downloads/Copilot-rag-benchmark; path=bfcddaf6cdf4/31 entries; EXPECT=matched; output-sha256=acaf98db063dfe1299a0919438feaee3dedf3341a10a0974d411d846b8a3ec77; output-bytes=1333

- [x] G3: A clean-workspace CLI workflow initializes, validates a dataset, runs a real local benchmark, resumes safely, compares providers and exports reports
  CHECK: node scripts/verify-cli-demo.mjs
  EXPECT: CLI workflow verification passed
  EVIDENCE: exit=0; shell=/bin/sh; cwd=/Users/nicolaskheirallah/Downloads/Copilot-rag-benchmark; path=bfcddaf6cdf4/31 entries; EXPECT=matched; output-sha256=7372a2230afe1b794b381338fdb446a7f39a9a96af6dd57e2835a3465566e5e7; output-bytes=508

- [x] G4: The Fluent UI application passes its tests and production build
  CHECK: node scripts/verify-ui.mjs
  EXPECT: UI verification passed
  EVIDENCE: exit=0; shell=/bin/sh; cwd=/Users/nicolaskheirallah/Downloads/Copilot-rag-benchmark; path=bfcddaf6cdf4/31 entries; EXPECT=matched; output-sha256=910928467ad2262558538520a9cefb59fcb1e48e24c97d52b489862501ed6ef2; output-bytes=4915

- [x] G5: A built browser application served by the local engine completes a benchmark, inspects a query, compares providers, and passes accessibility smoke checks
  CHECK: node scripts/verify-e2e.mjs
  EXPECT: E2E verification passed
  EVIDENCE: exit=0; shell=/bin/sh; cwd=/Users/nicolaskheirallah/Downloads/Copilot-rag-benchmark; path=bfcddaf6cdf4/31 entries; EXPECT=matched; output-sha256=5e272d1775044c066a2c818572e04cafe5e2d29c40de13d707401b68ffd2a51b; output-bytes=2553

- [x] G6: Secret-handling, report-safety and adversarial-input checks pass in the security test slice
  CHECK: node scripts/verify-security.mjs
  EXPECT: security verification passed
  EVIDENCE: exit=0; shell=/bin/sh; cwd=/Users/nicolaskheirallah/Downloads/Copilot-rag-benchmark; path=bfcddaf6cdf4/31 entries; EXPECT=matched; output-sha256=75c2808e3455295ffc9a8b172cb49886dce920ff42e48b6c9e5dca20cedebb21; output-bytes=967

- [x] G7: Repository documentation, license, contribution paths, CI workflow and quality scorecard are complete and internally consistent
  CHECK: node scripts/verify-project-docs.mjs
  EXPECT: project documentation verification passed
  EVIDENCE: exit=0; shell=/bin/sh; cwd=/Users/nicolaskheirallah/Downloads/Copilot-rag-benchmark; path=bfcddaf6cdf4/31 entries; EXPECT=matched; output-sha256=83e1797883556d82b3caa0e96f77a47367461ce5a2a068e3f5a4b29b0a43c00d; output-bytes=289

- [x] G8: Critical review dispositions and remaining limitations are recorded against measured evidence rather than aspiration
  CHECK: node scripts/verify-scorecard.mjs
  EXPECT: quality scorecard verification passed
  EVIDENCE: exit=0; shell=/bin/sh; cwd=/Users/nicolaskheirallah/Downloads/Copilot-rag-benchmark; path=bfcddaf6cdf4/31 entries; EXPECT=matched; output-sha256=59e889732f7adaac835b2f516ff445fffbd3bc281b3fb01bb1d9e4417a210a57; output-bytes=336

- [x] G9: Deterministic grounded-answer artifact evaluation reproduces worked examples, rejects incomplete/invalid contracts, summarizes with seeded bootstrap CIs, and works through the CLI on a real run
  CHECK: node scripts/verify-answer-evaluation.mjs
  EXPECT: answer evaluation verification passed
  EVIDENCE: exit=0; shell=/bin/sh; cwd=/Users/nicolaskheirallah/Downloads/Copilot-rag-benchmark; path=bfcddaf6cdf4/31 entries; EXPECT=matched; output-sha256=1e4f6aa7a55276f1692d4379d9f1a82b6e9f75436d73727d581b2579d0ded61e; output-bytes=784

- [x] G10: Persisted answer evaluations, authenticated answer-evaluation API routes and the Evaluation Lab import/result workflow are verified end to end, including a cached-run-detail provider regression
  CHECK: node scripts/verify-answer-lab.mjs
  EXPECT: answer lab verification passed
  EVIDENCE: exit=0; shell=/bin/sh; cwd=/Users/nicolaskheirallah/Downloads/Copilot-rag-benchmark; path=bfcddaf6cdf4/31 entries; EXPECT=matched; output-sha256=6994f53f145153549c82c3f88f24ed349aeb1266ab2e1a30cbe6b3596cc9c6b9; output-bytes=1460

- [x] G11: Experimental LLM-judge foundation enforces endpoint safety and explicit consent before transport, strictly validates judge output, reports repeated-judgment means and raw agreement, records context truncation, isolates repeat errors and works through the answers judge CLI with fake transports only
  CHECK: node scripts/verify-llm-judge.mjs
  EXPECT: llm judge verification passed
  EVIDENCE: exit=0; shell=/bin/sh; cwd=/Users/nicolaskheirallah/Downloads/Copilot-rag-benchmark; path=bfcddaf6cdf4/31 entries; EXPECT=matched; output-sha256=a9c5a8ee34dcb21028e21d6edf2b82e5edb6624189367029eec556475864b267; output-bytes=796

- [x] G12: Python static lint passes with the configured Ruff rules, including the Typer option-default exception
  CHECK: node scripts/verify-lint.mjs
  EXPECT: python lint verification passed
  EVIDENCE: exit=0; shell=/bin/sh; cwd=/Users/nicolaskheirallah/Downloads/Copilot-rag-benchmark; path=bfcddaf6cdf4/31 entries; EXPECT=matched; output-sha256=8ebfb0b8c2bd06996647c525fb2d12cdd0b5603f0aae5ef00360ff4b5db6608a; output-bytes=186

- [x] G13: Regression gate is direction-aware, fails closed when rankings are withheld, shares one engine decision across CLI/API/Compare lab, and requires conclusive evidence on request
  CHECK: node scripts/verify-regression-gate.mjs
  EXPECT: regression gate verification passed
  EVIDENCE: exit=0; shell=/bin/sh; cwd=/Users/nicolaskheirallah/Downloads/Copilot-rag-benchmark; path=bfcddaf6cdf4/31 entries; EXPECT=matched; output-sha256=5f9a2feae53e9772d97580b02efa91869f58eea73c222c8db876219d21a8c503; output-bytes=1376

- [x] G14: Opt-in LLM-judge results persist immutably with metadata/detail/cascade, the authenticated judge-evaluation list/detail review API is covered alongside the CLI storage path, and the Evaluation Lab shows stored uncalibrated estimates with per-query detail (consented judge creation itself is G29)
  CHECK: node scripts/verify-judge-persistence.mjs
  EXPECT: judge persistence verification passed
  EVIDENCE: exit=0; shell=/bin/sh; cwd=/Users/nicolaskheirallah/Downloads/Copilot-rag-benchmark; path=bfcddaf6cdf4/31 entries; EXPECT=matched; output-sha256=6ce0b8cd360f20a9c3b398ec2b38be938b7a620b834b8caf20501434c54d489d; output-bytes=1592

- [x] G15: Production UI stays within the raw/gzip entry-chunk budget with at least ten lazy route chunks after the route-level code-splitting change
  CHECK: node scripts/verify-bundle-budget.mjs
  EXPECT: bundle budget verification passed
  EVIDENCE: exit=0; shell=/bin/sh; cwd=/Users/nicolaskheirallah/Downloads/Copilot-rag-benchmark; path=bfcddaf6cdf4/31 entries; EXPECT=matched; output-sha256=61e585e0fd71f8a7a2b28597419f010e065fbe27dfa48d32d16d22ae2ceb78a5; output-bytes=1825

- [x] G16: A deterministic offline extractive answer baseline turns recorded top-K evidence into schema-valid cited answer artifacts with provenance, explicit coverage and abstention, and integrates with answers evaluate
  CHECK: node scripts/verify-extractive-answers.mjs
  EXPECT: extractive answer baseline verification passed
  EVIDENCE: exit=0; shell=/bin/sh; cwd=/Users/nicolaskheirallah/Downloads/Copilot-rag-benchmark; path=bfcddaf6cdf4/31 entries; EXPECT=matched; output-sha256=eed751f52250765b7ee4aa0d8c79c800975005b95f7b85de08a84cd57dae33d0; output-bytes=860

- [x] G17: The extractive answer baseline is available through an authenticated stateless API and the Evaluation Lab can generate, load and evaluate a document without persistence until evaluation, and clears it on provider change
  CHECK: node scripts/verify-extractive-integration.mjs
  EXPECT: extractive API UI integration verification passed
  EVIDENCE: exit=0; shell=/bin/sh; cwd=/Users/nicolaskheirallah/Downloads/Copilot-rag-benchmark; path=bfcddaf6cdf4/31 entries; EXPECT=matched; output-sha256=ce337f25231147ddaca97e58776d3b251ab098a278d0263d0a4531b1048170d0; output-bytes=1611

- [x] G18: Explicit trusted external provider plugins support public registration, capability/factory/config validation, real CLI env loading, a completed local run and mode-aware API/CLI config builders without claiming live verification
  CHECK: node scripts/verify-provider-plugins.mjs
  EXPECT: provider plugin verification passed
  EVIDENCE: exit=0; shell=/bin/sh; cwd=/Users/nicolaskheirallah/Downloads/Copilot-rag-benchmark; path=bfcddaf6cdf4/31 entries; EXPECT=matched; output-sha256=aaf1a8c173455305adffc22db102a922d15039365ba5c3f38bb5f2c9fe41a8b2; output-bytes=1023

- [x] G19: Malformed JSON, combined JSONL, BEIR, CSV and Parquet imports fail through DatasetValidationError (no raw parser exceptions), missing or non-finite qrel grades are rejected, and valid export/import round-trips remain intact
  CHECK: node scripts/verify-import-robustness.mjs
  EXPECT: import robustness verification passed
  EVIDENCE: exit=0; shell=/bin/sh; cwd=/Users/nicolaskheirallah/Downloads/Copilot-rag-benchmark; path=bfcddaf6cdf4/31 entries; EXPECT=matched; output-sha256=9c9d60237bdb1233ef5776aed49f021718ad384111461e2426d43c497655d8c0; output-bytes=404

- [x] G20: Experimental LLM judge reports Fleiss kappa for claim-verdict repeats only when defined (at least two valid repeats and two claims, category variation), exposes it in the summary/per-query detail and CLI, and the Evaluation Lab labels it as repeat consistency rather than human calibration
  CHECK: node scripts/verify-judge-agreement.mjs
  EXPECT: judge agreement verification passed
  EVIDENCE: exit=0; shell=/bin/sh; cwd=/Users/nicolaskheirallah/Downloads/Copilot-rag-benchmark; path=bfcddaf6cdf4/31 entries; EXPECT=matched; output-sha256=376cbe75d33a1524ee2818d3933cf8125a5c880d1d1ad88aec840473dd04f173; output-bytes=1544

- [x] G21: Malformed non-string provider keys in API preflight and CLI config files are rejected as a structured ConfigError/HTTP 400, not an uncaught unhashable TypeError/500, while the API and CLI suites continue to pass
  CHECK: node scripts/verify-provider-key-validation.mjs
  EXPECT: provider key request validation passed
  EVIDENCE: exit=0; shell=/bin/sh; cwd=/Users/nicolaskheirallah/Downloads/Copilot-rag-benchmark; path=bfcddaf6cdf4/31 entries; EXPECT=matched; output-sha256=0e5d32d030a1d7902726068e68643c630559110881232b020092cb9297ca7d47; output-bytes=862

- [x] G22: CLI-only human-review calibration workflow exports a blind judge worksheet with matching answer/evidence provenance, scores filled labels against judge repeat modes using Cohen kappa and quadratic-weighted relevance kappa, reports coverage/confusions, and fails closed on mismatched provenance or invalid labels without persisting calibration results
  CHECK: node scripts/verify-judge-calibration.mjs
  EXPECT: judge calibration workflow verification passed
  EVIDENCE: exit=0; shell=/bin/sh; cwd=/Users/nicolaskheirallah/Downloads/Copilot-rag-benchmark; path=bfcddaf6cdf4/31 entries; EXPECT=matched; output-sha256=ff7f728ec00b0fba71511cb59e3f4e6a1b3c8c56c1373f01238e530dd1905ffa; output-bytes=885

- [x] G23: SQLite workspace opens fail closed on unknown schema versions/unversioned nonempty databases without silent restamping, fresh/current databases still initialize, and dataset manifests reject unsupported schema versions
  CHECK: node scripts/verify-schema-compatibility.mjs
  EXPECT: schema compatibility verification passed
  EVIDENCE: exit=0; shell=/bin/sh; cwd=/Users/nicolaskheirallah/Downloads/Copilot-rag-benchmark; path=bfcddaf6cdf4/31 entries; EXPECT=matched; output-sha256=0a0de51e30d65d8c032ba3091508cd863fc5506d3a39fcc981903eb555ee6e6b; output-bytes=476

- [x] G24: CLI-only multi-annotator calibration agreement validates two or more filled copies of one stored-evaluation worksheet, reports complete-case pairwise human agreement and defined-only mean chance-corrected kappa, and rejects duplicate ids or too few annotators without persisting labels
  CHECK: node scripts/verify-annotator-agreement.mjs
  EXPECT: annotator agreement verification passed
  EVIDENCE: exit=0; shell=/bin/sh; cwd=/Users/nicolaskheirallah/Downloads/Copilot-rag-benchmark; path=bfcddaf6cdf4/31 entries; EXPECT=matched; output-sha256=2f0036664765bf84db8b34e5f402e4b37dc6f1e252aee5c53514c29919882649; output-bytes=955

- [x] G25: An authenticated loopback server can start on an uninitialized workspace, exposes only workspace status/health until setup, gates other API routes with structured 409, validates an idempotent initialize request with optional deterministic demo seed, and the Fluent UI setup gate blocks app routes, creates demo/empty workspaces and handles retry/error
  CHECK: node scripts/verify-workspace-onboarding.mjs
  EXPECT: workspace onboarding verification passed
  EVIDENCE: exit=0; shell=/bin/sh; cwd=/Users/nicolaskheirallah/Downloads/Copilot-rag-benchmark; path=bfcddaf6cdf4/31 entries; EXPECT=matched; output-sha256=12223e6c670a51d5164747791a31bbcc7f021011ec5b8784f9a764d175685635; output-bytes=953

- [x] G26: An optional CLI-only OpenAI-compatible answer generator requires explicit consent and endpoint/API-key safety, sends only question and bounded recorded top-K evidence in a fixed JSON boundary, strictly validates answered/abstained JSON and in-context citation ranks, writes an ordinary answer-artifact document plus audit report, and never auto-evaluates or persists results
  CHECK: node scripts/verify-llm-answer-generation.mjs
  EXPECT: llm answer generation verification passed
  EVIDENCE: exit=0; shell=/bin/sh; cwd=/Users/nicolaskheirallah/Downloads/Copilot-rag-benchmark; path=bfcddaf6cdf4/31 entries; EXPECT=matched; output-sha256=27f47612ff4f40eeb16edf399d4d84ac487352b661f5581fc78cb63d4faada35; output-bytes=862

- [x] G27: The authenticated loopback API exposes a stateless consent-gated `POST /api/runs/{run_id}/llm-answers` that strictly validates generation config, reads only the fixed server-side generation API key, maps upstream/invalid model output to structured 502 errors, returns an ordinary answer-artifact document accepted by the evaluator, and stores no evaluation or generation record
  CHECK: node scripts/verify-llm-answer-api.mjs
  EXPECT: llm answer generation API verification passed
  EVIDENCE: exit=0; shell=/bin/sh; cwd=/Users/nicolaskheirallah/Downloads/Copilot-rag-benchmark; path=bfcddaf6cdf4/31 entries; EXPECT=matched; output-sha256=4ff3d8ce3a0081de466bce226f006628416681608ce3e7125abf91580c920fce; output-bytes=396

- [x] G28: The Evaluation Lab exposes a consent-gated LLM answer-generation panel that requires an endpoint/model plus explicit content-upload confirmation, posts the selected run/provider settings to the stateless API, loads the returned document into the answer-artifact slot with multi-citation review/download and existing evaluation handoff, clears LLM output and consent on provider change, and shows API failure feedback without filling the slot
  CHECK: node scripts/verify-llm-answer-ui.mjs
  EXPECT: llm answer generation UI verification passed
  EVIDENCE: exit=0; shell=/bin/sh; cwd=/Users/nicolaskheirallah/Downloads/Copilot-rag-benchmark; path=bfcddaf6cdf4/31 entries; EXPECT=matched; output-sha256=08712ec813bf9bd399e81ad9614337dbb5d850b1cb07dce02f51516cb0b20fef; output-bytes=855

- [x] G29: The authenticated loopback API exposes a consent-gated `POST /api/runs/{run_id}/judge-evaluations` that strictly validates judge config and answer coverage, reads only the fixed server-side judge key, performs two repeated 27-answer fake-transport judgments (54 calls), persists one evaluation readable via existing list/detail APIs, rejects invalid input before transport and never saves incomplete judgments
  CHECK: node scripts/verify-judge-api.mjs
  EXPECT: llm judge API verification passed
  EVIDENCE: exit=0; shell=/bin/sh; cwd=/Users/nicolaskheirallah/Downloads/Copilot-rag-benchmark; path=bfcddaf6cdf4/31 entries; EXPECT=matched; output-sha256=33df967b0815e176764779734006472991d19e97be9093edc6691deb25ba73a3; output-bytes=413

- [x] G30: The Evaluation Lab exposes a consent-gated LLM-judge creation form for the loaded answer artifact: endpoint/model/repeats inputs plus explicit consent enable the POST, full selected-query coverage is required, successful creation stores the evaluation and selects it in the read-only Stored LLM-judge estimates view, and creation stays disabled without an artifact, consent or with partial coverage allowed
  CHECK: node scripts/verify-judge-ui.mjs
  EXPECT: judge creation UI verification passed
  EVIDENCE: exit=0; shell=/bin/sh; cwd=/Users/nicolaskheirallah/Downloads/Copilot-rag-benchmark; path=bfcddaf6cdf4/31 entries; EXPECT=matched; output-sha256=3e040416159723c0a9f7d902b3658e31bd584791ed96f8dc7f3d345fb949d6dd; output-bytes=820

- [x] G31: The Tauri desktop scaffold passes Rust formatting and clippy (warnings denied), compiles, its loopback-only URL validation Rust test passes, and the development launcher tests prove loopback URL validation, env-only token handoff, timeout handling and engine cleanup
  CHECK: node scripts/verify-desktop.mjs
  EXPECT: desktop scaffold and launcher verification passed
  EVIDENCE: exit=0; shell=/bin/sh; cwd=/Users/nicolaskheirallah/Downloads/Copilot-rag-benchmark; path=bfcddaf6cdf4/31 entries; EXPECT=matched; output-sha256=7ee146676dc343e13b009e3bb9ca1ef36ff76bcf24ade1f78e2fe200ef986f90; output-bytes=1227
