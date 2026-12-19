import fs from "node:fs";
import path from "node:path";
import { assert, finish, repoRoot } from "./lib/verify.mjs";

function read(relative) {
  return fs.readFileSync(path.join(repoRoot, relative), "utf8");
}

try {
  const scorecard = read("docs/QUALITY_SCORECARD.md");
  for (const heading of [
    "## Measured verification evidence",
    "## Capability maturity matrix",
    "## Critical review dispositions",
    "## Remaining limitations and next evidence required",
    "## Gate-oriented definition of done for this snapshot",
    "## Executive statement",
  ]) {
    assert(scorecard.includes(heading), `scorecard is missing required section: ${heading}`);
  }
  assert(!/\b(TODO|TBD|FIXME|PLACEHOLDER)\b/.test(scorecard), "scorecard contains an unresolved placeholder");
  assert(!/\[\s*\]/.test(scorecard), "scorecard contains an unticked checkbox (not a disposition)");
  assert(
    !scorecard.includes("UI first-run workspace/dataset setup currently starts in CLI"),
    "scorecard must not claim browser onboarding is missing after G25",
  );
  assert(
    scorecard.includes("Dataset interchange remains bounded in the browser"),
    "scorecard must state the current bounded dataset interchange limitation",
  );
  const readme = read("README.md");
  assert(
    !readme.includes("No calibrated semantic judge or UI judge scores"),
    "README must not imply uncalibrated judge estimates are absent from the UI",
  );
  assert(
    readme.includes("No calibrated semantic judge; LLM-judge estimates remain experimental and uncalibrated."),
    "README must describe the uncalibrated judge and stored-estimate UI truthfully",
  );

  const dispositions = scorecard
    .split("\n")
    .filter((line) => /^\|\s*CR-\d+\s*\|/.test(line))
    .map((line) => {
      const cells = line
        .split("|")
        .slice(1, -1)
        .map((cell) => cell.trim());
      return { id: cells[0], finding: cells[1] ?? "", disposition: cells[2] ?? "", resolution: cells[3] ?? "" };
    });
  assert(dispositions.length >= 12, `expected at least 12 critical-review dispositions, found ${dispositions.length}`);
  const ids = new Set();
  for (const row of dispositions) {
    assert(/^CR-\d+$/.test(row.id), `malformed disposition id: ${row.id}`);
    assert(!ids.has(row.id), `duplicate disposition id: ${row.id}`);
    ids.add(row.id);
    assert(row.finding.length > 20, `${row.id} lacks a concrete finding`);
    assert(
      /\*\*(Fixed|Accepted|Deferred)/.test(row.disposition) || /^Accepted/.test(row.disposition),
      `${row.id} lacks a disposition status (Fixed/Accepted/Deferred)`,
    );
    assert(!/\*\*Open|\bOpen\*\*/.test(row.disposition), `${row.id} remains Open and cannot be presented as complete`);
    assert(row.resolution.length > 20, `${row.id} lacks resolution/evidence detail`);
  }
  assert(dispositions.some((row) => row.disposition.includes("Accepted")), "scorecard must record accepted boundaries, not only fixes");
  assert(dispositions.some((row) => row.disposition.includes("Fixed")), "scorecard must record fixed review findings");
  assert(dispositions.some((row) => /testing gap|No dedicated|residual/i.test(row.resolution + row.disposition)), "scorecard should state at least one residual/gap honestly");

  assert(scorecard.includes("## Independent multi-agent review — 2026-12-19"), "scorecard is missing the follow-up independent review section");
  const reviewRows = scorecard
    .split("\n")
    .filter((line) => /^\|\s*RR-\d+\s*\|/.test(line))
    .map((line) => line.split("|").slice(1, -1).map((cell) => cell.trim()));
  assert(reviewRows.length >= 25, `expected at least 25 review-round dispositions, found ${reviewRows.length}`);
  const reviewIds = new Set();
  for (const row of reviewRows) {
    assert(row.length === 4, `malformed review-round row: ${row[0]}`);
    assert(/^RR-\d+$/.test(row[0]), `malformed review-round id: ${row[0]}`);
    assert(!reviewIds.has(row[0]), `duplicate review-round id: ${row[0]}`);
    reviewIds.add(row[0]);
    assert(row[1].length > 0 && row[2].length > 20 && row[3].length > 20, `${row[0]} lacks area/finding/resolution detail`);
    assert(
      /\*\*Fixed|Fixed\b|\bnot\s+\*\*changed\*\*|treated as|accepted/i.test(row[3]),
      `${row[0]} does not record a clear disposition`,
    );
  }
  assert(reviewRows.some((row) => /Graph/.test(row[1])), "review-round dispositions must cover the security/Graph regression");
  assert(reviewRows.some((row) => /OAuth/.test(row[1])), "review-round dispositions must cover the PKCE review");
  assert(scorecard.includes("### Residuals from the review round"), "scorecard must record review-round residuals");
  assert(scorecard.includes("## Phase 4.1 progress — deterministic answer-artifact evaluation (unreleased)"), "scorecard is missing the answer-evaluation progress section");
  assert(scorecard.includes("## Phase 4.2 progress — persisted answer evaluation and Evaluation Lab (2026-12-19)"), "scorecard is missing the answer-lab integration progress section");
  assert(scorecard.includes("## Phase 4.3 progress — experimental LLM-judge foundation (CLI only, uncalibrated)"), "scorecard is missing the LLM-judge progress section");
  assert(scorecard.includes("## Phase 4.4 progress — persisted judge estimates, read-only API and Evaluation Lab panel (2026-12-19)"), "scorecard is missing the judge-persistence progress section");
  assert(scorecard.includes("## Phase 4.5 progress — deterministic extractive answer baseline (2026-12-19)"), "scorecard is missing the extractive-answer progress section");
  assert(scorecard.includes("## Phase 4.6 progress — extractive baseline API and Evaluation Lab integration (2026-12-19)"), "scorecard is missing the extractive-integration progress section");
  assert(scorecard.includes("## Phase 4.7 progress — preflight provider reuse (2026-12-19)"), "scorecard is missing the preflight-reuse progress section");
  assert(scorecard.includes("## Phase 4.8 progress — synthetic local scale probe (2026-12-19)"), "scorecard is missing the performance-probe progress section");
  assert(scorecard.includes("## Phase 4.9 progress — trusted external provider plugin contract (2026-12-19)"), "scorecard is missing the provider-plugin progress section");
  assert(scorecard.includes("## Phase 4.10 progress — malformed import fail-closed boundary (2026-12-19)"), "scorecard is missing the malformed-import progress section");
  assert(scorecard.includes("## Phase 4.11 progress — chance-corrected claim-verdict repeat agreement (2026-12-19)"), "scorecard is missing the Fleiss-kappa progress section");
  assert(scorecard.includes("## Phase 4.12 progress — non-string provider keys return a structured 400 (2026-12-19)"), "scorecard is missing the provider-key validation progress section");
  assert(scorecard.includes("## Phase 4.13 progress — invalid provider-plugin environment uses the CLI error envelope (2026-12-19)"), "scorecard is missing the provider-plugin env error progress section");
  assert(scorecard.includes("## Phase 4.14 progress — dependency advisory remediation (2026-12-19)"), "scorecard is missing the dependency remediation progress section");
  assert(scorecard.includes("## Phase 4.15 progress — dependency-advisory automation and CI job (2026-12-19)"), "scorecard is missing the dependency-audit automation progress section");
  assert(scorecard.includes("## Phase 4.16 progress — human-review calibration worksheet and agreement scorer (2026-12-19)"), "scorecard is missing the judge calibration worksheet progress section");
  assert(scorecard.includes("## Phase 4.17 progress — SQLite schema-version guard and dataset manifest version enforcement (2026-12-19)"), "scorecard is missing the schema-compatibility progress section");
  assert(scorecard.includes("## Phase 4.18 progress — multi-annotator calibration agreement (2026-12-19)"), "scorecard is missing the annotator-agreement progress section");
  assert(scorecard.includes("## Phase 4.19 progress — calibration coefficient bootstrap uncertainty (2026-12-19)"), "scorecard is missing the calibration bootstrap uncertainty progress section");
  assert(scorecard.includes("## Phase 4.20 progress — concurrency-aware synthetic scale probe (2026-12-19)"), "scorecard is missing the performance-probe concurrency progress section");
  assert(scorecard.includes("## Phase 4.21 progress — schema-guard-first initialization and single schema-version source (2026-12-19)"), "scorecard is missing the schema-guard-first initialization progress section");
  assert(scorecard.includes("## Phase 4.22 progress — atomic SQLite schema initialization and rollback (2026-12-19)"), "scorecard is missing the atomic schema initialization progress section");
  assert(scorecard.includes("## Phase 4.23 progress — first-run workspace setup from the browser (2026-12-19)"), "scorecard is missing the browser workspace-onboarding progress section");
  assert(scorecard.includes("## Phase 4.24 progress — onboarding browser E2E and axe smoke (2026-12-19)"), "scorecard is missing the onboarding browser E2E progress section");
  assert(scorecard.includes("## Phase 4.25 progress — adversarial judge prompt-boundary evidence (2026-12-19)"), "scorecard is missing the prompt-boundary adversarial evidence section");
  assert(scorecard.includes("## Phase 4.26 progress — empty-workspace demo seeding from the Overview (2026-12-19)"), "scorecard is missing the empty-workspace demo-seeding section");
  assert(scorecard.includes("## Phase 4.27 progress — optional CLI LLM answer generation (2026-12-19)"), "scorecard is missing the optional LLM answer-generation section");
  assert(scorecard.includes("## Phase 4.28 progress — stateless authenticated LLM answer-generation API (2026-12-19)"), "scorecard is missing the stateless LLM answer-generation API section");
  assert(scorecard.includes("## Phase 4.29 progress — consent-gated Evaluation Lab LLM answer-generation panel (2026-12-19)"), "scorecard is missing the Evaluation Lab LLM generation panel section");
  assert(scorecard.includes("## Phase 4.30 progress — Playwright coverage of LLM generation with a fake loopback endpoint (2026-12-19)"), "scorecard is missing the Playwright LLM generation flow section");
  assert(scorecard.includes("## Phase 4.31 progress — lock Evaluation Lab context controls during in-flight requests (2026-12-19)"), "scorecard is missing the Evaluation Lab in-flight lock section");
  assert(scorecard.includes("## Phase 4.32 progress — consent revocation and LLM-input locking on endpoint edits (2026-12-19)"), "scorecard is missing the LLM endpoint consent-revocation section");
  assert(scorecard.includes("## Phase 4.33 progress — consent-gated LLM-judge evaluation creation API (2026-12-19)"), "scorecard is missing the LLM-judge creation API section");
  assert(scorecard.includes("## Phase 4.34 progress — Evaluation Lab LLM-judge creation form (2026-12-19)"), "scorecard is missing the Evaluation Lab LLM-judge creation form section");
  assert(scorecard.includes("## Phase 4.35 progress — Playwright judge-creation flow and saved-record metadata fix (2026-12-19)"), "scorecard is missing the Playwright judge-creation flow section");
  assert(scorecard.includes("## Phase 4.36 progress — independent LLM-path security audit and hardening (2026-12-19)"), "scorecard is missing the audit hardening section");
  assert(scorecard.includes("## Phase 4.37 progress — stored evaluation summaries in technical reports (2026-12-19)"), "scorecard is missing the report evaluation supplement section");
  assert(scorecard.includes("## Phase 4.38 progress — Reports E2E for evaluation supplement and stale-cache fix (2026-12-19)"), "scorecard is missing the Reports supplement E2E section");
  assert(scorecard.includes("## Phase 4.39 progress — Reports refresh affordance and supplement copy (2026-12-19)"), "scorecard is missing the Reports refresh affordance section");
  assert(scorecard.includes("## Phase 4.40 progress — failed report refresh cannot leave stale downloads enabled (2026-12-19)"), "scorecard is missing the failed report refresh section");
  assert(scorecard.includes("## Phase 4.41 progress — report-supplement audit: summary-only projection and metadata hardening (2026-12-19)"), "scorecard is missing the report supplement audit section");
  assert(scorecard.includes("## Phase 4.42 progress — authenticated synthetic dataset generation API and Datasets UI (2026-12-19)"), "scorecard is missing the synthetic dataset generation section");
  assert(scorecard.includes("## Phase 4.43 progress — authenticated dataset JSON download in the explorer (2026-12-19)"), "scorecard is missing the dataset export section");
  assert(scorecard.includes("## Phase 4.44 progress — canonical dataset JSON import API and Datasets upload (2026-12-19)"), "scorecard is missing the dataset import section");
  assert(scorecard.includes("## Phase 4.45 progress — observed call throughput with explicit timing-window semantics (2026-12-19)"), "scorecard is missing the throughput section");
  assert(scorecard.includes("## Phase 4.46 progress — CLI throughput parity and zero-window safety (2026-12-19)"), "scorecard is missing the CLI throughput parity section");
  assert(scorecard.includes("## Phase 4.47 progress — Overview throughput trend by provider and top-K (2026-12-19)"), "scorecard is missing the throughput trend section");
  assert(scorecard.includes("## Phase 4.48 progress — documentation-accuracy pass for stale limitation claims (2026-12-19)"), "scorecard is missing the documentation-accuracy section");
  assert(scorecard.includes("## Phase 4.49 progress — methodology scope and uncertainty documentation accuracy (2026-12-19)"), "scorecard is missing the methodology accuracy section");
  assert(scorecard.includes("## Overall engineering quality target — not met (evidence-based assessment, 2026-12-19)"), "scorecard is missing the overall quality-target assessment");
  assert(scorecard.includes("not met / not independently scored"), "scorecard must not claim the 9.2 target without independent scoring");
  assert(scorecard.includes("## Phase 4.50 progress — explicit overall quality-target assessment (2026-12-19)"), "scorecard is missing the quality-target phase record");
  assert(scorecard.includes("## Phase 4.51 progress — safe failure breakdown in run summaries, dashboard, reports and CLI (2026-12-19)"), "scorecard is missing the failure breakdown section");
  assert(scorecard.includes("## Phase 4.52 progress — development-only desktop engine/shell launcher (2026-12-19)"), "scorecard is missing the desktop launcher section");
  assert(scorecard.includes("## Phase 4.53 progress — desktop launcher failure-path hardening (2026-12-19)"), "scorecard is missing the desktop launcher hardening section");
  assert(scorecard.includes("## Phase 4.54 progress — gate G31 for the desktop scaffold and launcher (2026-12-19)"), "scorecard is missing the G31 desktop gate section");
  assert(scorecard.includes("## Phase 4.55 progress — three-OS CI definition for G31 desktop scaffold/launcher checks (2026-12-19)"), "scorecard is missing the desktop CI definition section");
  assert(scorecard.includes("## Phase 4.56 progress — contextual remediation guidance for provider errors (2026-12-19)"), "scorecard is missing the remediation guidance section");
  assert(scorecard.includes("## Phase 4.57 progress — real-API Playwright coverage for the Datasets generator/import/export flow (2026-12-19)"), "scorecard is missing the Datasets E2E coverage section");
  assert(scorecard.includes("## Phase 4.58 progress — Rust formatting and clippy added to gate G31 and the three-OS desktop CI job (2026-12-19)"), "scorecard is missing the Rust formatting/clippy gate section");
  assert(scorecard.includes("## Phase 4.59 progress — automatic regression baselines must match the frozen dataset snapshot (2026-12-19)"), "scorecard is missing the snapshot-aware baseline fix section");
  assert(scorecard.includes("## Phase 4.60 progress — retry failed queries as a new immutable run across API, CLI and dashboard (2026-12-19)"), "scorecard is missing the retry-failed new-run section");
  assert(scorecard.includes("## Phase 4.61 progress — explicit query-subset disclosure on retried runs (2026-12-19)"), "scorecard is missing the query-subset disclosure section");
  assert(scorecard.includes("## Phase 4.62 progress — retry-failed guard and browser-error test hardening (2026-12-19)"), "scorecard is missing the retry guard test-hardening section");
  assert(scorecard.includes("## Phase 4.63 progress — searchable relevance coverage and missing-positive isolation (2026-12-19)"), "scorecard is missing the relevance filter section");
  assert(scorecard.includes("## Phase 4.64 progress — real-browser coverage of relevance coverage filtering (2026-12-19)"), "scorecard is missing the relevance-filter E2E section");
  assert(scorecard.includes("## Phase 4.65 progress — every judgment, including explicit grade-0 non-relevance, is visible in coverage rows (2026-12-19)"), "scorecard is missing the grade-0 visibility section");
  assert(scorecard.includes("## Phase 4.66 progress — independent review fixes: launcher validation, retry queue cleanup and baseline comparability (2026-12-19)"), "scorecard is missing the reviewer-fix section");
  assert(scorecard.includes("## Phase 4.67 progress — methodology documentation for threshold/fallback fairness and relevance filter conjunction tests (2026-12-19)"), "scorecard is missing the Phase 4.67 documentation section");
  assert(scorecard.includes("## Phase 4.68 progress — POSIX process-group cleanup covers shell descendants (2026-12-19)"), "scorecard is missing the POSIX descendant cleanup section");
  assert(scorecard.includes("## Phase 4.69 progress — benchmark creation rolls back its pending run when job submission is rejected (2026-12-19)"), "scorecard is missing the benchmark creation cleanup section");
  assert(scorecard.includes("## Phase 4.70 progress — run-list summaries expose deduplicated selected_query_count, not full query_ids arrays (2026-12-19)"), "scorecard is missing the selected_query_count summary section");
  assert(scorecard.includes("## Phase 4.71 progress — zero-judgment relevance coverage test (2026-12-19)"), "scorecard is missing the zero-judgment relevance test section");
  assert(scorecard.includes("## Phase 4.72 progress — real-browser theme-switch and persistence axe coverage (2026-12-19)"), "scorecard is missing the theme E2E coverage section");
  assert(scorecard.includes("## Phase 4.73 progress — Overview summary contract assertions for selected_query_count and dataset_query_count (2026-12-19)"), "scorecard is missing the overview summary contract assertions section");
  assert(scorecard.includes("## Phase 4.74 progress — relevance-threshold prefilter avoids unusable automatic baseline comparisons (2026-12-19)"), "scorecard is missing the threshold prefilter section");
  assert(scorecard.includes("## Phase 4.75 progress — over-budget Retry-After is refused instead of retried early (2026-12-19)"), "scorecard is missing the Retry-After budget refusal section");
  assert(scorecard.includes("## Phase 4.76 progress — reference token F1 naming no longer claims SQuAD-style normalization (2026-12-19)"), "scorecard is missing the lexical reference naming correction section");
  assert(scorecard.includes("## Phase 4.77 progress — Work IQ live retrieve schema drift validation and digest (2026-12-19)"), "scorecard is missing the Work IQ schema validation section");
  assert(scorecard.includes("## Phase 4.78 progress — active-run reports clearly labelled interim (2026-12-19)"), "scorecard is missing the interim report labeling section");
  assert(scorecard.includes("## Phase 4.79 progress — Provider Manager and Builder readiness badges use actual readiness fields (2026-12-19)"), "scorecard is missing the Provider Manager readiness section");
  assert(scorecard.includes("## Phase 4.80 progress — CLI config files fail with structured validation errors (2026-12-19)"), "scorecard is missing the CLI config validation section");
  assert(scorecard.includes("## Phase 4.81 progress — v2.0 zero-gain duplicate-slot methodology wording corrected across reports and docs (2026-12-19)"), "scorecard is missing the duplicate-slot wording correction section");
  assert(scorecard.includes("## Phase 4.82 progress — API benchmark payload rejects unknown top-level fields (2026-12-19)"), "scorecard is missing the API payload validation section");
  assert(scorecard.includes("## Phase 4.83 progress — HTTP error-response body reset preserves HTTP status (2026-12-19)"), "scorecard is missing the HTTP error body reset section");
  assert(scorecard.includes("## Phase 4.84 progress — Work IQ live MCP schema path covered end to end with a fake SDK (2026-12-19)"), "scorecard is missing the WorkIQ live MCP path test section");
  assert(scorecard.includes("## Phase 4.85 progress — browser E2E asserts readiness labels from real provider API data (2026-12-19)"), "scorecard is missing the Provider Manager E2E readiness section");
  assert(scorecard.includes("## Phase 4.86 progress — optional Idempotency-Key protects both run-creating POST routes (2026-12-19)"), "scorecard is missing the optional Idempotency-Key section");
  assert(scorecard.includes("## Phase 4.87 progress — SQLite schema v3 makes optional Idempotency-Key replay durable (2026-12-19)"), "scorecard is missing the durable idempotency/schema v3 section");
  assert(scorecard.includes("## Phase 4.88 progress — atomic cross-process idempotency claim and in-progress semantics (2026-12-19)"), "scorecard is missing the atomic idempotency claim section");
  assert(scorecard.includes("## Phase 4.89 progress — bounded paired power/MDE planning guidance (2026-12-19)"), "scorecard is missing the power/MDE guidance section");
  assert(scorecard.includes("## Phase 4.90 progress — compare metric payloads expose additive power_guidance planning metadata (2026-12-19)"), "scorecard is missing the compare power_guidance section");
  assert(scorecard.includes("## Phase 4.91 progress — Compare page renders the power/MDE planning disclosure accessibly (2026-12-19)"), "scorecard is missing the Compare power/MDE UI section");
  assert(scorecard.includes("## Phase 4.92 progress — real browser Compare flow opens the power/MDE planning disclosure (2026-12-19)"), "scorecard is missing the real-browser Compare power guidance section");
  assert(scorecard.includes("## Phase 4.93 progress — ownership-token TTL recovery closes the stale idempotency claim gap (2026-12-19)"), "scorecard is missing the idempotency TTL/token recovery section");
  assert(scorecard.includes("## Phase 4.94 progress — first-party API client automatically uses Idempotency-Key on retryable submissions (2026-12-19)"), "scorecard is missing the first-party client idempotency section");
  assert(scorecard.includes("## Phase 4.95 progress — explicit maximum-K and large result-cap boundary coverage (2026-12-19)"), "scorecard is missing the maximum-K boundary section");
  assert(scorecard.includes("## Phase 4.96 progress — latency charts no longer draw missing p50/p95 latency as zero-ms bars (2026-12-19)"), "scorecard is missing the latency null-chart fix section");
  assert(scorecard.includes("## Phase 4.97 progress — auxiliary relevance-threshold sensitivity evaluator (2026-12-19)"), "scorecard is missing the threshold sensitivity helper section");
  assert(scorecard.includes("## Phase 4.98 progress — threshold-sensitivity helper rejects non-integer thresholds before sorting (2026-12-19)"), "scorecard is missing the threshold validation hardening section");
  assert(scorecard.includes("## Phase 4.99 progress — undefined-versus-zero fallback audit closes with safe-context evidence (2026-12-19)"), "scorecard is missing the undefined-vs-zero fallback audit section");
  assert(scorecard.includes("## Phase 4.100 progress — Overview retains loaded dashboard on background refetch failure (2026-12-19)"), "scorecard is missing the Overview retained-data refetch section");
  assert(scorecard.includes("## Phase 4.101 progress — Runs retains loaded run list during background refetch errors (2026-12-19)"), "scorecard is missing the Runs retained-data refetch section");
  assert(scorecard.includes("## Phase 4.102 progress — Reports keeps its report-ready runs list through background refresh failure (2026-12-19)"), "scorecard is missing the Reports retained runs-list section");
  assert(scorecard.includes("## Phase 4.103 progress — Reports keeps the cached report preview after a failed manual refresh (2026-12-19)"), "scorecard is missing the Reports report-preview retention section");
  assert(scorecard.includes("## Phase 4.104 progress — Query Inspector retains same-query evidence when a progress-token refresh fails (2026-12-19)"), "scorecard is missing the QueryInspector retained-evidence section");
  assert(scorecard.includes("## Phase 4.105 progress — Evaluation Lab retains its loaded runs list after a failed background refresh (2026-12-19)"), "scorecard is missing the Evaluation Lab retained runs-list section");
  assert(scorecard.includes("## Phase 4.106 progress — Evaluation Lab retains the stored-evaluations list after a failed background refresh (2026-12-19)"), "scorecard is missing the Evaluation Lab retained stored-evaluations section");
  assert(scorecard.includes("## Phase 4.107 progress — Evaluation Lab retains the stored answer-evaluation detail after a failed refresh (2026-12-19)"), "scorecard is missing the Evaluation Lab retained evaluation-detail section");
  assert(scorecard.includes("## Phase 4.108 progress — Evaluation Lab retains stored judge list and judge detail through failed background refreshes (2026-12-19)"), "scorecard is missing the StoredJudgeEstimates retained list/detail section");
  assert(scorecard.includes("## Phase 4.109 progress — Evaluation Lab retains loaded run providers on failed run-detail refresh (2026-12-19)"), "scorecard is missing the Evaluation Lab retained run-provider section");
  assert(scorecard.includes("## Phase 4.110 progress — Compare retains its loaded eligible-run choices through a failed runs refresh (2026-12-19)"), "scorecard is missing the Compare retained runs-query section");
  assert(scorecard.includes("## Phase 4.111 progress — ResultsRedirect retains its loaded results lookup through a failed runs refresh (2026-12-19)"), "scorecard is missing the ResultsRedirect retained runs-query section");
  assert(scorecard.includes("## Phase 4.112 progress — RAG-UX-021 verified: evidence-bearing views retain loaded data; WorkspaceGate deliberately fails closed (2026-12-19)"), "scorecard is missing the RAG-UX-021 closure section");
  assert(scorecard.includes("## Phase 4.113 progress — replace=True archives immutable content-addressed dataset revisions (2026-12-19)"), "scorecard is missing the dataset history archive section");
  assert(scorecard.includes("## Phase 4.114 progress — Dataset history is exposed through an authenticated read-only API route (2026-12-19)"), "scorecard is missing the dataset history API section");
  assert(scorecard.includes("## Phase 4.115 progress — Dataset revision history is inspectable from the CLI (2026-12-19)"), "scorecard is missing the dataset history CLI section");
  assert(scorecard.includes("## Phase 4.116 correction — RAG-UX-021 verification withdrawn; broader isError sweep found uncovered pages (2026-12-19)"), "scorecard is missing the RAG-UX-021 verification correction");
  assert(scorecard.includes("## Phase 4.117 progress — remaining retention gaps fixed and RAG-UX-021 re-verified after a full isError sweep (2026-12-19)"), "scorecard is missing the RAG-UX-021 re-verification section");
  assert(scorecard.includes("## Phase 4.118 progress — Dataset Explorer exposes archived revision history as a read-only disclosure (2026-12-19)"), "scorecard is missing the dataset history UI section");
  assert(scorecard.includes("## Phase 4.119 progress — Dataset detail API loads an archived revision by SHA (2026-12-19)"), "scorecard is missing the archived revision detail API section");
  assert(scorecard.includes("## Phase 4.120 progress — archived revisions downloadable from Dataset Explorer; RAG-DATASET-014 verified (2026-12-19)"), "scorecard is missing the archived revision download section");
  assert(scorecard.includes("## Phase 4.121 progress — authenticated threshold-sensitivity endpoint for runs (2026-12-19)"), "scorecard is missing the threshold-sensitivity endpoint section");
  assert(scorecard.includes("## Phase 4.122 progress — JSON reports opt in to auxiliary threshold sensitivity (2026-12-19)"), "scorecard is missing the threshold-sensitivity JSON report section");
  assert(scorecard.includes("## Phase 4.123 progress — Markdown reports show auxiliary threshold sensitivity; Python count corrected to604 (2026-12-19)"), "scorecard is missing the threshold-sensitivity Markdown report section");
  assert(scorecard.includes("## Phase 4.124 progress — HTML reports include accessible auxiliary threshold sensitivity (2026-12-19)"), "scorecard is missing the threshold-sensitivity HTML report section");
  assert(scorecard.includes("## Phase 4.125 progress — Run Dashboard threshold-sensitivity auxiliary panel (2026-12-19)"), "scorecard is missing the threshold-sensitivity RunDashboard panel section");
  assert(scorecard.includes("## Phase 4.126 progress — RAG-METRIC-014 verified: threshold sensitivity documented and surfaced across API/reports/UI (2026-12-19)"), "scorecard is missing the RAG-METRIC-014 closure section");
  assert(scorecard.includes("## Phase 4.127 progress — Run Dashboard threshold-sensitivity query loads only when the disclosure is opened (2026-12-19)"), "scorecard is missing the lazy threshold-sensitivity panel section");
  assert(scorecard.includes("## Phase 4.128 progress — deterministic simulation-based paired power planning helper (2026-12-19)"), "scorecard is missing the paired power simulation helper section");
  assert(scorecard.includes("## Phase 4.129 progress — opt-in Compare API power simulation summary (2026-12-19)"), "scorecard is missing the opt-in Compare API power simulation section");
  assert(scorecard.includes("## Phase 4.130 progress — compare CLI exposes --power-simulation opt-in (2026-12-19)"), "scorecard is missing the compare CLI power-simulation section");
  assert(scorecard.includes("## Phase 4.131 progress — Compare page opt-in simulation-based power check (2026-12-19)"), "scorecard is missing the Compare page power simulation section");
  assert(scorecard.includes("## Phase 4.132 progress — RAG-STATS-013 verified: paired power guidance and deterministic simulation on dedicated Compare surfaces (2026-12-19)"), "scorecard is missing the RAG-STATS-013 closure section");
  assert(scorecard.includes("## Phase 4.133 progress — RAG-METRIC-012 verified: explicit undefined-vs-zero representation audited (2026-12-19)"), "scorecard is missing the RAG-METRIC-012 closure section");
  assert(scorecard.includes("## Phase 4.134 progress — RAG-METRIC-009 verified: micro document coverage and failure-penalized union (2026-12-19)"), "scorecard is missing the RAG-METRIC-009 closure section");
  assert(scorecard.includes("## Phase 4.135 progress — RAG-METRIC-010 verified: cross-query set-union micro coverage labelling and swapped-retrieval regression (2026-12-19)"), "scorecard is missing the RAG-METRIC-010 closure section");
  assert(scorecard.includes("## Phase 4.136 progress — observed provider capability-contract check in run comparability (2026-12-19)"), "scorecard is missing the observed provider capability contract section");
  assert(scorecard.includes("## Phase 4.137 progress — versioned capability-contract metadata in provider definitions (2026-12-19)"), "scorecard is missing the capability-contract metadata section");
  assert(scorecard.includes("## Phase 4.138 progress — RAG-PROVIDER-002 verified: capability declarations, versioned contract metadata and observed response checks (2026-12-19)"), "scorecard is missing the RAG-PROVIDER-002 closure section");
  assert(scorecard.includes("## Phase 4.139 progress — LLM-judge untrusted fields fail closed on known model control-token delimiters (2026-12-19)"), "scorecard is missing the control-token delimiter guard section");
  assert(scorecard.includes("## Phase 4.140 progress — RAG-ARCH-008 verified: dead RunConfig.metrics field removed with legacy-read migration (2026-12-19)"), "scorecard is missing the dead RunConfig.metrics removal section");
  assert(scorecard.includes("## Phase 4.141 progress — bounded HTTP report downloads with structured 413 guard (2026-12-19)"), "scorecard is missing the bounded report download section");
  assert(scorecard.includes("## Phase 4.142 progress — fresh local dependency advisory audit passed (2026-12-19)"), "scorecard is missing the dependency advisory audit section");
  assert(scorecard.includes("## Phase 4.143 progress — CI workflow statically validated with actionlint (2026-12-19)"), "scorecard is missing the CI workflow static validation section");
  assert(scorecard.includes("## Phase 4.144 progress — reproducible Python CycloneDX SBOM checked in (2026-12-19)"), "scorecard is missing the Python CycloneDX SBOM section");
  assert(scorecard.includes("## Phase 4.145 progress — normalized Node third-party licence inventory added (2026-12-19)"), "scorecard is missing the Node licence inventory section");
  assert(scorecard.includes("## Phase 4.146 progress — normalized Python runtime licence inventory added (2026-12-19)"), "scorecard is missing the Python licence inventory section");
  assert(scorecard.includes("## Phase 4.147 progress — optional strict dataset datasheet contract under metadata.datasheet (2026-12-19)"), "scorecard is missing the dataset datasheet contract section");
  assert(scorecard.includes("## Phase 4.148 progress — synthetic datasets auto-populate the structured datasheet (2026-12-19)"), "scorecard is missing the synthetic datasheet metadata section");
  assert(scorecard.includes("## Phase 4.149 progress — dataset stats and Dataset Explorer expose structured datasheet presence (2026-12-19)"), "scorecard is missing the dataset datasheet presence UI section");
  assert(scorecard.includes("## Phase 4.150 progress — RAG-DATASET-019 verified: structured datasheet contract, synthetic auto-population and visible presence status (2026-12-19)"), "scorecard is missing the RAG-DATASET-019 closure section");
  assert(scorecard.includes("## Phase 4.151 progress — local large-report export stress probe (2026-12-19)"), "scorecard is missing the report export stress probe section");
  assert(scorecard.includes("## Phase 4.152 progress — RAG-SEC-015 verified: dependency advisory scanning defined in CI and locally validated (2026-12-19)"), "scorecard is missing the RAG-SEC-015 closure section");
  assert(scorecard.includes("## Phase 4.153 progress — RAG-CLI-008 verified: CI workflow definition validated; hosted execution remains tracked under RAG-CLI-009 (2026-12-19)"), "scorecard is missing the RAG-CLI-008 closure section");
  assert(scorecard.includes("## Phase 4.154 progress — RAG-STORE-012 verified: external-provider reproducibility limitation labelled in readiness UI (2026-12-19)"), "scorecard is missing the RAG-STORE-012 closure section");
  assert(scorecard.includes("## Phase 4.155 progress — LLM answer generator shares strengthened prompt boundary and control-token guard (2026-12-19)"), "scorecard is missing the answer-generator control-token guard section");
  assert(scorecard.includes("## Phase 4.156 progress — RAG-CLI-009 verified via narrowed platform claims (2026-12-19)"), "scorecard is missing the RAG-CLI-009 platform evidence scope section");
  assert(scorecard.includes("## Phase 4.157 progress — RAG-STATS-016 verified: Compare explains effect size, multiplicity-adjusted p-values and uncertainty (2026-12-19)"), "scorecard is missing the Compare effect-size guidance closure section");
  assert(scorecard.includes("## Phase 4.158 progress — standalone paired TOST equivalence helper (2026-12-19)"), "scorecard is missing the paired TOST helper section");
  assert(scorecard.includes("## Phase 4.159 progress — opt-in Compare API equivalence_margin adds paired TOST results (2026-12-19)"), "scorecard is missing the Compare API TOST section");
  assert(scorecard.includes("## Phase 4.160 progress — Compare CLI exposes --equivalence-margin and validates positive finite margin (2026-12-19)"), "scorecard is missing the Compare CLI TOST section");
  assert(scorecard.includes("## Phase 4.161 progress — RAG-STATS-015 verified: Compare page adds pre-registered equivalence margin and TOST results (2026-12-19)"), "scorecard is missing the Compare UI TOST closure section");
  assert(scorecard.includes("## Phase 4.162 progress — HTTP reports stream UTF-8 response chunks without a full report-bytes copy (2026-12-19)"), "scorecard is missing the chunked report transfer section");
  assert(scorecard.includes("## Phase 4.163 progress — RAG-METRIC-015 verified: capped R-Precision@K integrated and rank-gated (2026-12-19)"), "scorecard is missing the R-Precision integration section");
  assert(scorecard.includes("## Phase 4.164 progress — RAG-ARCH-014 verified: read-only workspace integrity command and stopped-workspace backup/restore runbook (2026-12-19)"), "scorecard is missing the workspace integrity/runbook closure section");
  assert(scorecard.includes("## Phase 4.165 progress — R-Precision is selectable in the Run Dashboard quality chart (2026-12-19)"), "scorecard is missing the R-Precision chart section");
  assert(scorecard.includes("## Phase 4.166 progress — standalone cluster-aware paired bootstrap helper with diagnostics (2026-12-19)"), "scorecard is missing the clustered bootstrap helper section");
  assert(scorecard.includes("## Phase 4.167 progress — Compare API exposes category-clustered paired bootstrap opt-in (2026-12-19)"), "scorecard is missing the Compare API cluster_by section");
  assert(scorecard.includes("## Phase 4.168 progress — Compare CLI exposes --cluster-by category with validation (2026-12-19)"), "scorecard is missing the Compare CLI cluster_by section");
  assert(scorecard.includes("## Phase 4.169 progress — RAG-STATS-014 verified: Compare UI adds category-clustered bootstrap switch and diagnostics (2026-12-19)"), "scorecard is missing the Compare UI cluster bootstrap closure section");
  assert(scorecard.includes("## Phase 4.170 progress — RAG-METRIC-016 verified: capped recall@K normalized to its attainable ceiling (2026-12-19)"), "scorecard is missing the capped recall closure section");
  assert(scorecard.includes("## Phase 4.171 progress — utility branch tests raise Python coverage to 87% (2026-12-19)"), "scorecard is missing the utility coverage progress section");
  assert(scorecard.includes("## Phase 4.172 progress — no-live auth contract tests further harden coverage (2026-12-19)"), "scorecard is missing the auth contract coverage section");
  assert(scorecard.includes("## Phase 4.173 progress — HTTP transport boundary contracts tested without network (2026-12-19)"), "scorecard is missing the HTTP contract coverage section");
  assert(scorecard.includes("## Phase 4.174 progress — local unsigned build provenance snapshot added; RAG-ARCH-015 partially closed (2026-12-19)"), "scorecard is missing the build provenance snapshot section");
  assert(scorecard.includes("## Phase 4.175 progress — RAG-SEC-018 verified: prompt boundary and recursive control-token guard, including tuples (2026-12-19)"), "scorecard is missing the RAG-SEC-018 closure section");
  assert(scorecard.includes("## Phase 4.176 progress — RAG-ARCH-003 verified: OpenAPI 3.1 publication covers all local API routes (2026-12-19)"), "scorecard is missing the OpenAPI publication section");
  assert(scorecard.includes("## Phase 4.177 progress — consolidated third-party licence inventory published; SEC-016/ARCH-015 remain partial (2026-12-19)"), "scorecard is missing the consolidated third-party notice inventory section");
  assert(scorecard.includes("## Phase 4.178 progress — dataset validation adds normalized duplicate-text and query-title ambiguity warnings (2026-12-19)"), "scorecard is missing the dataset ambiguity warning section");
  assert(scorecard.includes("## Phase 4.179 progress — bounded deterministic output-parser fuzz campaign added; RAG-ARCH-013 partial (2026-12-19)"), "scorecard is missing the parser fuzz campaign section");
  assert(scorecard.includes("## Phase 4.180 progress — RAG-EVAL-011 corrected from missing to partial based on existing semantic faithfulness metric (2026-12-19)"), "scorecard is missing the RAG-EVAL-011 status correction section");
  assert(scorecard.includes("## Phase 4.181 progress — RAG-EVAL-012 corrected from missing to partial for lexical reference-overlap metrics (2026-12-19)"), "scorecard is missing the RAG-EVAL-012 status correction section");
  assert(scorecard.includes("## Phase 4.182 progress — RAG-EVAL-015 corrected to partial for existing repeat agreement diagnostics (2026-12-19)"), "scorecard is missing the RAG-EVAL-015 status correction section");
  assert(scorecard.includes("## Phase 4.183 progress — RAG-STORE-009 corrected from missing to partial after integrity audit and runbook (2026-12-19)"), "scorecard is missing the RAG-STORE-009 status correction section");
  assert(scorecard.includes("## Phase 4.184 progress — RAG-CLI-010 verified: JUnit XML and SARIF 2.1 regression-gate outputs (2026-12-19)"), "scorecard is missing the JUnit/SARIF gate output closure section");
  assert(scorecard.includes("## Phase 4.185 progress — RAG-SEC-019 corrected from missing to verified for known chat-template token rejection (2026-12-19)"), "scorecard is missing the RAG-SEC-019 chat-template token correction section");
  assert(scorecard.includes("## Phase 4.186 progress — portable unsigned experiment lineage manifest and CLI export added; RAG-STORE-013 partial (2026-12-19)"), "scorecard is missing the experiment lineage manifest section");
  assert(scorecard.includes("## Phase 4.187 progress — experiment-manifest privacy hardening: provider notes, host machine and timezone excluded (2026-12-19)"), "scorecard is missing the experiment-manifest privacy hardening section");
  assert(scorecard.includes("## Phase 4.188 progress — reusable GitHub regression-gate action and scheduled workflow template added; RAG-CLI-012 partial (2026-12-19)"), "scorecard is missing the GitHub action/scheduled workflow section");
  assert(scorecard.includes("## Phase 4.189 progress — built-in workspace backup/restore snapshot commands; RAG-STORE-009 verified (2026-12-19)"), "scorecard is missing the built-in backup/restore verification section");
  assert(scorecard.includes("## Phase 4.190 progress — backup/restore refuse database-only snapshots missing config.toml (2026-12-19)"), "scorecard is missing the backup completeness guard section");
  assert(scorecard.includes("## Phase 4.191 progress — bounded SQLite contention probe confirms concurrent writers/readers, large payload and many-provider items; RAG-STORE-010 partial (2026-12-19)"), "scorecard is missing the SQLite contention probe section");
  assert(scorecard.includes("## Phase 4.192 progress — tablet/mobile Playwright projects, responsive axe/color-contrast and keyboard/reading-order checks; RAG-UX-022 partial (2026-12-19)"), "scorecard is missing the responsive accessibility section");
  assert(scorecard.includes("## Phase 4.193 progress — stale desktop-only accessibility and 4-flow claims corrected in quality scorecards (2026-12-19)"), "scorecard is missing the accessibility claim correction section");
  assert(scorecard.includes("## Phase 4.194 progress — independent review fixes: manifest fixture-path/privacy deterministic export, symlink-safe backups, probe startup race and docs claims (2026-12-19)"), "scorecard is missing the independent review fixes section");
  assert(scorecard.includes("## Phase 4.195 progress — multi-judge disagreement summary and read-only judge-ensemble CLI added; RAG-EVAL-013 partial (2026-12-19)"), "scorecard is missing the judge ensemble summary section");
  assert(scorecard.includes("## Phase 4.196 progress — judge ensemble refusal/human-output coverage and mixed-claim branch hardening (2026-12-19)"), "scorecard is missing the judge ensemble coverage hardening section");
  assert(scorecard.includes("## Phase 4.197 progress — elapsed-time long-running LLM notice and hook tests; RAG-UX-013 partial (2026-12-19)"), "scorecard is missing the elapsed-time LLM notice section");
  assert(scorecard.includes("## Phase 4.198 progress — client-side cancel-waiting for pending LLM generation/judge requests (2026-12-19)"), "scorecard is missing the client-side cancel-waiting section");
  assert(scorecard.includes("## Phase 4.199 progress — judge-creation cancel-waiting UI test and both AbortSignal paths covered (2026-12-19)"), "scorecard is missing the judge cancel-waiting test section");
  assert(scorecard.includes("## Phase 4.200 progress — evidence-order reversal perturbation for judge evaluations; RAG-EVAL-014 partial (2026-12-19)"), "scorecard is missing the evidence-order sensitivity perturbation section");
  assert(scorecard.includes("## Phase 4.201 progress — DeepSeek full-width token delimiter guard extension and tokenizer-hardening docs; RAG-EVAL-020 partial (2026-12-19)"), "scorecard is missing the tokenizer hardening extension section");
  assert(scorecard.includes("## Phase 4.202 progress — official-docs competitive spot-check for five sources; RAG-ARCH-017 partial (2026-12-19)"), "scorecard is missing the competitive spot-check section");
  assert(scorecard.includes("## Phase 4.203 progress — beforeunload warning for pending long LLM requests (2026-12-19)"), "scorecard is missing the beforeunload warning section");
  assert(scorecard.includes("## Phase 4.204 progress — stale UX-13/UX-14 documentation corrected after progress/cancel and responsive work (2026-12-19)"), "scorecard is missing the UX documentation correction section");
  assert(scorecard.includes("## Phase 4.205 progress — judge ensemble identities expose recorded evidence_order for perturbation comparisons (2026-12-19)"), "scorecard is missing the ensemble evidence_order identity section");
  assert(scorecard.includes("## Phase 4.206 progress — second review fixes: budget-neutral evidence reversal, provenance/count consistency, live-region/abort semantics and stale-state resets (2026-12-19)"), "scorecard is missing the second review fixes section");
  assert(scorecard.includes("## Phase 4.220 progress — exclude request-lock wait from plugin wall-clock timeout (2026-12-19)"), "scorecard is missing the lock-wait timeout regression section");
  assert(scorecard.includes("## Phase 4.219 progress — close worker pipe handles after timeout/early-exit cleanup (2026-12-19)"), "scorecard is missing the timeout pipe cleanup section");
  assert(scorecard.includes("## Phase 4.218 progress — Tauri offline release-profile build succeeds (2026-12-19)"), "scorecard is missing the Tauri release build evidence section");
  assert(scorecard.includes("## Phase 4.217 progress — Tauri offline debug binary build confirmed (2026-12-19)"), "scorecard is missing the Tauri debug build evidence section");
  assert(scorecard.includes("## Phase 4.216 progress — Tauri scaffold offline build evidence refreshed (2026-12-19)"), "scorecard is missing the Tauri offline-build refresh section");
  assert(scorecard.includes("## Phase 4.215 progress — close analysis capability-probe providers (2026-12-19)"), "scorecard is missing the capability probe cleanup section");
  assert(scorecard.includes("## Phase 4.214 progress — provider lifecycle cleanup on partial construction and preflight ownership (2026-12-19)"), "scorecard is missing the provider lifecycle cleanup section");
  assert(scorecard.includes("## Phase 4.213 progress — single-pass bounded report export instead of double rendering (2026-12-19)"), "scorecard is missing the single-pass report export section");
  assert(scorecard.includes("## Phase 4.211 progress — plugin-isolation review fixes: parent-import boundary, timeout worker kill, UTF-8 and lifecycle (2026-12-19)"), "scorecard is missing the plugin-isolation review fixes section");
  assert(scorecard.includes("## Phase 4.209 progress — cross-run snapshot gate, review idempotency, plugin source pinning, evaluation workflow and honest Node SBOM scope (2026-12-19)"), "scorecard is missing the Phase 4.209 integrated verification section");
  assert(scorecard.includes("## Phase 4.210 progress — cooperative cancellation now interrupts blocked TCP connect; DNS remains platform-limited (2026-12-19)"), "scorecard is missing the TCP-connect cancellation section");
  assert(scorecard.includes("## Phase 4.207 progress — verified post-integration state: 695 Python tests, 85% over 9,112 statements (2026-12-19)"), "scorecard is missing the post-integration count correction section");
  assert(scorecard.includes("## Phase 4.208 progress — advanced synthetic challenges and declared index-snapshot provenance; duplicate comparability check removed and final counts verified (2026-12-19)"), "scorecard is missing the advanced synthetic and snapshot provenance section");
  assert(scorecard.includes("the dev launcher starts/stops a source-checkout engine"), "scorecard must distinguish the development launcher from packaged desktop distribution");
  assert(!scorecard.includes("no Python sidecar/runtime, signing, installer, updater, or clean-VM run"), "scorecard must not retain the stale Tauri runtime limitation");
  assert(scorecard.includes("## Limited live tenant smoke — 2026-12-19"), "scorecard is missing the limited live-tenant smoke section");
  assert(scorecard.includes("User does not have valid license") && scorecard.includes("LIVE_VALIDATION.md"), "scorecard must record the licence-blocked Copilot Retrieval boundary and link the live-validation record");
  assert(scorecard.includes("## Static analysis cleanup and gate G12 — 2026-12-19"), "scorecard is missing the static-analysis cleanup section");
  assert(scorecard.includes("All checks passed") && scorecard.includes("verify-lint.mjs"), "scorecard must record the clean lint gate result");
  assert(scorecard.includes("## Regression gate UX, API and shared rule — 2026-12-19"), "scorecard is missing the regression-gate progress section");
  assert(scorecard.includes("## Frontend bundle splitting and G15 — 2026-12-19"), "scorecard is missing the bundle-splitting section");
  assert(scorecard.includes("tests/test_answer_evaluation.py"), "scorecard must cite the answer-evaluation regression suite");
  assert(scorecard.includes("tests/test_llm_judge.py"), "scorecard must cite the LLM-judge regression suite");
  assert(scorecard.includes("EvaluationLab.test.tsx") || scorecard.includes("`EvaluationLab` tests"), "scorecard must cite the Evaluation Lab component regression suite");
  assert(scorecard.includes("not claim entailment"), "scorecard must keep the deterministic answer-evaluation boundary explicit");

  const limitations = scorecard
    .split("\n")
    .filter((line) => /^\| No live Microsoft|^\| No grounded-answer|^\| Tauri desktop|^\| Accessibility|^\| No live Windows|^\| No external human security|^\| No production performance/.test(line));
  assert(limitations.length >= 6, `expected at least 6 explicit remaining limitations, found ${limitations.length}`);
  assert(/live Microsoft tenant validation/i.test(scorecard), "scorecard must state the live-tenant limitation");
  assert(/not implemented/i.test(scorecard) && /grounded-answer/i.test(scorecard), "scorecard must state grounded-answer work is not implemented");
  assert(/Tauri 2 shell scaffold compiles|Scaffold compiles/i.test(scorecard), "scorecard must record the scaffold-only desktop boundary");
  assert(/not.*(packaged|signed)/i.test(scorecard), "scorecard must not present the desktop scaffold as packaged");

  const evidence = scorecard.split("## Measured verification evidence")[1]?.split("### What the 289 Python tests include")[0] ?? "";
  assert((evidence.match(/^\|.*\|$/gm) ?? []).length >= 8, "measured-evidence table is missing rows");
  assert(/675 passed/.test(evidence), "scorecard must record the observed Python test count");
  assert(/116 tests passed|116 passed/.test(evidence), "scorecard must record the observed Vitest count");
  assert(/4 passed/.test(evidence), "scorecard must record the observed Playwright pass count");
  assert(/86%/.test(evidence), "scorecard must record the measured Python coverage");
  assert(/not.*observed/i.test(evidence), "scorecard must state CI was not observed");
  assert(/cargo check/.test(scorecard) && /cargo test/.test(scorecard), "scorecard must record desktop compile/test commands");

  for (const script of [
    "verify-docs.mjs",
    "run-python-tests.mjs",
    "verify-cli-demo.mjs",
    "verify-ui.mjs",
    "verify-e2e.mjs",
    "verify-security.mjs",
    "verify-project-docs.mjs",
    "verify-scorecard.mjs",
    "verify-answer-evaluation.mjs",
    "verify-answer-lab.mjs",
    "verify-llm-judge.mjs",
    "verify-llm-answer-generation.mjs",
    "verify-llm-answer-api.mjs",
    "verify-llm-answer-ui.mjs",
    "verify-judge-api.mjs",
    "verify-judge-ui.mjs",
    "verify-lint.mjs",
    "verify-regression-gate.mjs",
    "verify-judge-persistence.mjs",
    "verify-bundle-budget.mjs",
    "verify-extractive-answers.mjs",
    "verify-extractive-integration.mjs",
    "verify-provider-plugins.mjs",
    "verify-import-robustness.mjs",
    "verify-judge-agreement.mjs",
    "verify-provider-key-validation.mjs",
    "verify-judge-calibration.mjs",
    "verify-schema-compatibility.mjs",
    "verify-annotator-agreement.mjs",
    "verify-workspace-onboarding.mjs",
  ]) {
    assert(fs.existsSync(path.join(repoRoot, "scripts", script)), `scorecard references a missing gate command: scripts/${script}`);
  }
  const gates = read("GATES.md");
  for (let index = 1; index <= 30; index += 1) {
    assert(gates.includes(`G${index}:`), `GATES.md is missing G${index}`);
  }
  const scriptsReadme = read("scripts/README.md");
  assert(scriptsReadme.includes("unlazy") && scriptsReadme.includes("verify-scorecard.mjs"), "scripts/README must explain ledger use and scorecard command");

  console.log(`  ✓ ${dispositions.length} foundation dispositions + ${reviewRows.length} independent-review dispositions recorded with statuses and evidence/residual notes`);
  console.log(`  ✓ ${limitations.length} explicit remaining limitations and measured-evidence claims checked`);
  console.log("  ✓ required gate scripts, GATES G1–G30 entries, and desktop/scaffold boundary text are present");
  finish("quality scorecard verification passed");
} catch (error) {
  console.error(`\n${error.message}`);
  process.exitCode = 1;
}
