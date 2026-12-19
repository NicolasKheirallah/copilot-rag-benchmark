#!/usr/bin/env python3
"""Generate the traceable audit, MoSCoW and planning document set.

The registry below is the single source for counts, weighted priorities,
dependencies and cross-references. Generated documents are deterministic.
"""

from __future__ import annotations

import json
from collections import Counter
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / "docs"
GENERATED = "2026-12-19"
BASELINE_COMMIT = "73fe86361aeeeab3392c1f496c7a99ad45295047"

WEIGHTS = {
    "scientific": 0.25,
    "user": 0.20,
    "reliability": 0.15,
    "feasibility": 0.15,
    "strategic": 0.10,
    "productivity": 0.10,
    "efficiency": 0.05,
}
EFFORT_DAYS = {"S": "0.5–2 days", "M": "3–7 days", "L": "8–20 days", "XL": "20–60 days"}
STATUS_BASELINE = {
    "verified": "Verified",
    "needs": "Needs improvement",
    "partial": "Partial",
    "broken": "Broken",
    "missing": "Missing",
    "planned": "Planned",
    "removed": "Deprecated / remove",
    "live_blocked": "Implemented; live verification blocked",
}
STATUS_CURRENT = {
    "verified": "Verified",
    "needs": "Needs improvement",
    "partial": "Partial",
    "broken": "Unresolved defect",
    "missing": "Missing",
    "planned": "Planned",
    "removed": "Deferred / remove",
    "live_blocked": "Live verification blocked",
    "remediated": "Remediated and verified in this program",
    "hardened": "Hardened and verified in this program",
    "deferred": "Won't have for now",
}

DOMAIN_TEXT: dict[str, dict[str, str]] = {
    "metrics": {
        "label": "Retrieval metrics",
        "problem": "Evaluators need per-query retrieval scores whose denominators, cutoffs, duplicates and undefined states are unambiguous.",
        "approach": "Pure functions over frozen qrels and returned rank slots; compare every rule with hand-computed and randomized independent reference calculations.",
        "math": "Thresholded binary relevance for set metrics; exponential-gain graded nDCG from all positive grades; undefined values stay null. Duplicate/unmapped slots carry zero gain.",
        "data": "Query-document relevance judgments, top-K response identities and provider-declared ranking policy.",
        "ui": "Show metric definition, valid n, missing count, CI and explicit unavailable states on run/compare surfaces.",
    },
    "stats": {
        "label": "Statistical analysis",
        "problem": "Users need to distinguish observed differences from sampling noise without overstating small paired samples.",
        "approach": "Seeded paired resampling over queries with explicit estimands, uncertainty intervals, effect size, randomization p-values and multiplicity control.",
        "math": "Paired right-minus-left differences over the same query set; percentile bootstrap CI, two-sided sign-flip test, Cohen's d_z and Holm adjustment.",
        "data": "Paired per-query metric series for the same dataset snapshot, selected attempt set, cutoff and metric version.",
        "ui": "Show n, CI, adjusted p-value, effect size and small-sample warnings; never render uncertainty as a guarantee.",
    },
    "eval": {
        "label": "Generation, grounding and judging",
        "problem": "Retrieval quality must not be conflated with generated-answer correctness, grounding, citation support or judge reliability.",
        "approach": "Separate answer-artifact contracts, deterministic citation/lexical checks, explicit-consent model calls and labelled uncalibrated judge records.",
        "math": "Deterministic evidence/citation accounting is distinct from model-generated ordinal verdicts; repeated-judge agreement is repeatability, not human calibration.",
        "data": "Recorded top-K evidence, answer artifacts with claims/citations, human reference answers, calibration ratings and judge metadata.",
        "ui": "Label deterministic checks, LLM estimates and uncalibrated status separately; require explicit disclosure before outbound model calls.",
    },
    "providers": {
        "label": "Provider adapters",
        "problem": "Heterogeneous retrieval services differ in result units, ranking guarantees, filters, permissions and response metadata.",
        "approach": "Typed provider contract, declared capabilities, fail-closed normalization, fixture compatibility tests and honest live-verification labels.",
        "math": "Only rank-bearing policies permit MRR/MAP/nDCG; provider score magnitudes are never compared numerically across providers.",
        "data": "Sanitized provider fixtures/live responses, document resolver context, delegated identity metadata and API contract snapshots.",
        "ui": "Expose execution mode, ranking policy, credential readiness, limits and comparability warnings beside provider selection.",
    },
    "dataset": {
        "label": "Datasets and provenance",
        "problem": "Benchmark conclusions are only reproducible when the exact corpus, queries, qrels, ACLs and provenance survive storage and interchange.",
        "approach": "Versioned manifests, typed validation, atomic locked storage, immutable run provenance digests and lossless export sidecars.",
        "math": "Content digest covers records; manifest digest covers synthetic/source/licence identity; both are rechecked before analysis or resume.",
        "data": "Documents, queries, judgments, ACL/access context, filters, reference answers, manifest metadata and content checksums.",
        "ui": "Use neutral provenance labels, never call user-supplied data 'real', and disclose synthetic/partial/ACL conditions prominently.",
    },
    "runner": {
        "label": "Benchmark execution",
        "problem": "Long-running provider calls fail, throttle, pause and race with controls; losing completed evidence or duplicating paid calls is unacceptable.",
        "approach": "Durable per-item checkpoints, bounded retries/concurrency, cross-process leases, atomic finalization and failure-penalized reporting.",
        "math": "Intent-to-treat failure penalty is the worst bounded value (0 higher-is-better, 1 lower-is-better) only when the metric is structurally eligible.",
        "data": "Run configuration, run items, attempt counters, provider errors, progress events and lease ownership.",
        "ui": "Show live progress/failures/cancel controls, preserve partial evidence as diagnostic, and withhold rankings until terminal completion.",
    },
    "store": {
        "label": "Persistence and reproducibility",
        "problem": "Stored evidence must survive crashes, schema evolution and concurrent writers without rewriting historical provenance or result meaning.",
        "approach": "SQLite WAL with versioned schema, explicit migrations, atomic writes/file locks and frozen environment/dataset/metric manifests.",
        "math": "Reproducibility is scoped by deterministic local execution, configuration reproducibility or best-effort external state; external indexes cannot be frozen.",
        "data": "SQLite checkpoint DB, dataset versions, run manifest, environment snapshot, raw/parsed responses and report exports.",
        "ui": "Show snapshot identity, metric version, failures, exclusions and reproducibility limits in the run/report UI.",
    },
    "security": {
        "label": "Security and privacy",
        "problem": "Enterprise queries, passages and credentials must not leak through logs, reports, browser links or unintended outbound model calls.",
        "approach": "Local-first loopback architecture, constant-time bearer auth, least-privilege credentials, redaction, explicit consent and fail-closed content policy.",
        "math": "Not applicable beyond deterministic classification of policy outcomes; no secret or protected content is used as a score input.",
        "data": "Session tokens, Entra delegated tokens or API keys held outside reports, provider settings, retrieved content, raw responses and error messages.",
        "ui": "State actual privacy behavior, require clear consent, never promise 'nothing leaves' when an opt-in remote path exists, and withhold unsafe links.",
    },
    "cli": {
        "label": "CLI, API and automation",
        "problem": "Headless users and CI need the same engine semantics, machine-readable errors and fail-closed gates as the desktop workflow.",
        "approach": "Thin Typer and loopback API adapters over shared engine functions, structured outputs and explicit exit codes.",
        "math": "CI gates reuse the same paired regression decision; no separate metric implementation exists in CLI, API or browser.",
        "data": "Command/config input, JSON responses, report artifacts, exit status and gate decisions.",
        "ui": "Keep CLI help, API errors and browser gate labels consistent with the engine decisions.",
    },
    "ux": {
        "label": "Product experience",
        "problem": "Users must be able to plan, run, inspect and compare benchmarks without misleading labels, inaccessible controls or lost context.",
        "approach": "Fluent UI React v9 shell and panels, evidence-first hierarchy, progressive disclosure, accessible names/focus and honest uncertainty displays.",
        "math": "Charts carry sample size and labels; no truncated axis or composite headline hides exclusions or uncertainty.",
        "data": "Run detail, query/provider evidence, metrics definitions, comparability checks, trends and report previews.",
        "ui": "Every screen must expose what is measured, what is missing and what cannot be concluded.",
    },
    "architecture": {
        "label": "Architecture, performance and engineering",
        "problem": "The platform needs maintainable boundaries, measurable performance and current documentation without unnecessary infrastructure.",
        "approach": "Incremental module boundaries, shared engine, deterministic probes, explicit debt tracking and evidence-backed release gates.",
        "math": "Performance changes are reported only through repeated measured runs; complexity claims are labelled asymptotic or measured.",
        "data": "Source modules, tests, locks, CI workflows, probe results and documentation evidence.",
        "ui": "Documentation and diagnostics should reflect actual shipped behavior and limitations.",
    },
}

ITEMS: list[dict[str, Any]] = []
_COUNTERS: Counter[str] = Counter()


def A(
    domain: str,
    name: str,
    baseline: str,
    current: str,
    moscow: str,
    phase: int,
    change: str,
    evidence: str,
    effort: str,
    scores: tuple[int, int, int, int, int, int, int],
    *,
    deps: tuple[str, ...] = (),
    confidence: int | None = None,
    acceptance: str = "",
) -> None:
    prefix = {
        "metrics": "RAG-METRIC",
        "stats": "RAG-STATS",
        "eval": "RAG-EVAL",
        "providers": "RAG-PROVIDER",
        "dataset": "RAG-DATASET",
        "runner": "RAG-RUNNER",
        "store": "RAG-STORE",
        "security": "RAG-SEC",
        "cli": "RAG-CLI",
        "ux": "RAG-UX",
        "architecture": "RAG-ARCH",
    }[domain]
    _COUNTERS[prefix] += 1
    ident = f"{prefix}-{_COUNTERS[prefix]:03d}"
    values = dict(zip(WEIGHTS, scores, strict=True))
    weighted = round(sum(values[key] * weight for key, weight in WEIGHTS.items()) * 10, 1)
    if current in {"remediated", "hardened", "verified"}:
        default_confidence = 9
    elif current in {"needs", "partial"}:
        default_confidence = 7
    elif current in {"missing", "planned"}:
        default_confidence = 5
    elif current == "live_blocked":
        default_confidence = 6
    else:
        default_confidence = 2
    ITEMS.append(
        {
            "id": ident,
            "name": name,
            "domain": domain,
            "baseline": baseline,
            "current": current,
            "baseline_label": STATUS_BASELINE[baseline],
            "current_label": STATUS_CURRENT[current],
            "moscow": moscow,
            "phase": phase,
            "change": change,
            "evidence": evidence,
            "effort": effort,
            "effort_days": EFFORT_DAYS[effort],
            "scores": values,
            "weighted": weighted,
            "deps": list(deps),
            "confidence": confidence if confidence is not None else default_confidence,
            "acceptance": acceptance
            or (
                f"The shipped behavior for {name} is exercised by its named tests and a full regression run; "
                "the documented undefined/failure/caveat states remain observable in API and report outputs."
                if current in {"verified", "remediated", "hardened"}
                else f"{name} meets the stated improvement with automated tests for the success path, boundary inputs and regressions, and its limitation is disclosed in the relevant guide."
            ),
        }
    )


# --- Retrieval metrics: 22 candidates --------------------------------------
A("metrics", "Precision@K denominator and truncation", "verified", "verified", "Must", 1,
  "Relevant unique retrieved documents within top K divided by K; hits past K cannot change it.",
  "src/copilot_rag_benchmark/metrics.py; tests/test_metrics.py", "S", (10, 9, 10, 10, 8, 7, 9), deps=())
A("metrics", "Recall@K and no-relevant undefined state", "verified", "verified", "Must", 1,
  "Relevant retrieved documents divided by all judged relevant documents; null when no positive judgment exists.",
  "src/copilot_rag_benchmark/metrics.py; tests/test_metrics.py", "S", (10, 9, 10, 10, 8, 7, 9), deps=())
A("metrics", "Hit Rate@K", "verified", "verified", "Should", 3,
  "Binary indicator that at least one judged relevant document appears within top K; undefined with no positive qrels.",
  "src/copilot_rag_benchmark/metrics.py; tests/test_metrics.py", "S", (9, 9, 9, 10, 7, 7, 9), deps=("RAG-METRIC-001",))
A("metrics", "MRR with ranking-policy gating", "broken", "remediated", "Must", 1,
  "Reciprocal rank of first relevant document; now withheld for unranked responses and duplicates keep zero-gain slots.",
  "src/copilot_rag_benchmark/metrics.py; tests/test_metrics.py; RAG-DEF-003/004", "M", (10, 9, 9, 10, 8, 7, 9), deps=("RAG-METRIC-013",))
A("metrics", "MAP@K with min(R,K) denominator", "broken", "remediated", "Must", 1,
  "Average precision at relevant ranks divided by min(R,K); duplicates and unmapped hits occupy rank slots.",
  "src/copilot_rag_benchmark/metrics.py; tests/test_metrics.py; RAG-DEF-003/004", "M", (10, 9, 9, 10, 8, 7, 9), deps=("RAG-METRIC-013",))
A("metrics", "Exponential-gain nDCG@K", "broken", "remediated", "Must", 1,
  "DCG with gain 2^grade-1 and log2(rank+1) discount, ideal ranking from all positive grades, and unranked withholding.",
  "src/copilot_rag_benchmark/metrics.py; tests/test_metrics.py; RAG-DEF-003/004", "M", (10, 9, 9, 10, 8, 7, 9), deps=("RAG-METRIC-013",))
A("metrics", "Duplicate mapped-hit slot semantics", "broken", "remediated", "Must", 1,
  "A repeated mapped document now consumes an explicit zero-gain slot instead of promoting later results; metric version 2.0.",
  "src/copilot_rag_benchmark/metrics.py:ranking_slot_ids; tests/test_metrics.py; RAG-DEF-004", "M", (10, 7, 9, 10, 8, 7, 9), deps=())
A("metrics", "Unjudged documents treated as non-relevant", "verified", "verified", "Must", 1,
  "Documents absent from qrels contribute zero gain; positive unjudged relevance is rejected rather than assumed.",
  "src/copilot_rag_benchmark/metrics.py; src/copilot_rag_benchmark/models.py; EVALUATION_METHODOLOGY.md", "S", (10, 8, 9, 10, 8, 6, 8), deps=())
A("metrics", "Micro document coverage", "needs", "verified", "Should", 3,
  "Cross-query union coverage is retained as a labelled micro metric; failure-penalized coverage includes failed-query relevant documents.",
  "src/copilot_rag_benchmark/metrics.py:micro_coverage; src/copilot_rag_benchmark/statistics.py", "M", (7, 7, 8, 9, 6, 7, 8), deps=("RAG-METRIC-011",), acceptance="Tests cover cross-query union over completed queries, duplicate/None retrieval handling, None when no relevant union exists, and failure-penalized coverage using the all-query relevant union including failed-query relevant documents; summary labels coverage as micro with null CI and docs/UI disclose set-union micro coverage with no bootstrap interval.")
A("metrics", "Query-conditioned vs micro coverage labelling", "needs", "verified", "Should", 3,
  "Recall remains explicitly per-query conditioned; coverage is explicitly labelled cross-query set-union micro coverage, not a per-query recall mean, and can stay high when relevant documents are swapped between queries. The Run Dashboard now states this, plus that coverage appears in JSON/HTML reports without a bootstrap interval; EVALUATION_METHODOLOGY.md documents the swapped-example limitation. New tests cover swapped documents yielding perfect micro coverage with zero per-query recall and the UI label text.",
  "src/copilot_rag_benchmark/metrics.py; EVALUATION_METHODOLOGY.md", "S", (7, 7, 7, 10, 5, 6, 9), deps=("RAG-METRIC-009",), acceptance="A swapped-retrieval regression shows micro coverage 1.0 while recall@1 is 0 for both queries; Run Dashboard labels coverage as cross-query set-union micro, not a per-query mean, and methodology documents the distinction/no bootstrap interval.")
A("metrics", "Intent-to-treat failure-penalized metric series", "broken", "remediated", "Must", 1,
  "Failed eligible calls score 0.0 for higher-is-better metrics and 1.0 for lower-is-better rates; structurally undefined completed metrics stay missing.",
  "src/copilot_rag_benchmark/statistics.py; tests/test_statistical_validity.py; RAG-DEF-002/006", "M", (10, 8, 10, 9, 8, 7, 9), deps=("RAG-METRIC-001",)),
A("metrics", "Explicit undefined-versus-zero representation", "needs", "verified", "Must", 3,
  "Null metrics, zero values, missing counts and valid n are preserved through API, UI and reports. Fixed ProviderLatencyChart, which coerced missing p50/p95 latencies to 0 when another provider had latency, drawing missing data as a zero-ms bar; buildLatencyChartData now retains null and a regression asserts null stays null while defined zero stays zero. A follow-up 2026-12-19 audit of remaining numeric ??0/or0 fallbacks in charts, Compare, Overview, Runs, Datasets and EvaluationLab found only safe contexts (post-null guards, count defaults, scale/domain calculations); no further defect was found.",
  "src/copilot_rag_benchmark/metrics.py; apps/app/src/pages/RunDashboard.tsx; tests/test_metrics.py", "M", (9, 9, 9, 9, 7, 7, 8), deps=("RAG-METRIC-011",), acceptance="Tests and the 2026-12-19 audit cover null/zero preservation in metrics/API/UI/reports and latency-chart missing percentiles remain null while defined zero stays zero; remaining numeric fallback sites were reviewed with no unresolved defect.")
A("metrics", "Rank-sensitive metrics withheld for unranked responses", "broken", "remediated", "Must", 1,
  "MRR, MAP and nDCG become null when the response ranking_policy is unranked; set metrics stay defined.",
  "src/copilot_rag_benchmark/metrics.py; tests/test_metrics.py; RAG-DEF-003", "S", (10, 9, 10, 10, 8, 7, 9), deps=())
A("metrics", "Relevance-threshold consistency across metrics", "needs", "verified", "Should", 3,
  "Binary set metrics use grade>=threshold while nDCG uses all positive grades. metrics.threshold_sensitivity_evaluations validates sorted integer thresholds >=1 and the authenticated GET /api/runs/<id>/threshold-sensitivity?thresholds=1,2 returns completed-only auxiliary per-provider recomputation with CIs, the primary-threshold flag, explicit ITT caveat and invalid-value 400s. Report paths opt in: JSON includes the field, Markdown renders a caveated table, HTML includes an accessible 'Threshold sensitivity (auxiliary)' section, and the Run Dashboard panel calls the endpoint with caveat/method/primary threshold/table. Primary run-detail polling remains unchanged; CSV stays per-query-only by design. Failed calls are excluded and primary rankings remain configured-threshold only.",
  "src/copilot_rag_benchmark/metrics.py; analysis.py; api.py; reporting.py; tests/test_metrics.py; tests/test_api.py; tests/test_reports.py; apps/app/src/pages/RunDashboard.tsx; EVALUATION_METHODOLOGY.md", "M", (8, 7, 8, 9, 7, 6, 8), deps=(), acceptance="Tests cover threshold validation and stable nDCG, API auth/primary flag/invalid inputs, JSON/Markdown/HTML reports and Run Dashboard panel. Primary metrics remain configured-threshold; sensitivity is explicitly completed-only and not a ranking.")
A("metrics", "R-Precision", "missing", "verified", "Could", 8,
  "Implemented capped R-Precision@K: precision among the top min(R,K) ranked slots, where R is the count of judged relevant documents. It is undefined for R=0 or unranked responses, is included as r_precision@k in QueryEvaluation, and flows through metric definitions, summary ordering, failure-penalized eligibility and report ordering. Focused tests cover capped cutoffs, R=0, unranked and invalid K; the full suite passes with it integrated. RunDashboard now also exposes an R-Precision chart tab/description and a UI test loads an r_precision@5 summary, selects it and asserts the chart title and capped definition.",
  "src/copilot_rag_benchmark/metrics.py:r_precision_at_k; statistics.py; reporting.py; tests/test_metrics.py", "S", (7, 6, 7, 10, 4, 6, 9), deps=("RAG-METRIC-013",), acceptance="Tests assert capped R-Precision@K (top min(R,K) ranked slots), undefined for R=0 and unranked responses, and invalid K; it is in METRIC_DEFINITIONS/summary/report metric ordering and failure eligibility."),
A("metrics", "Capped recall / recall ceiling diagnostics", "missing", "verified", "Could", 8,
  "Implemented capped_recall@k = relevant documents in top K divided by min(R,K): recall normalized to the maximum attainable at this K; undefined for R=0. Added helper, METRIC_DEFINITIONS/RETRIEVAL_METRIC_NAMES, evaluate integration, summary ordering/failure eligibility and report ordering; tests cover ceiling normalization, R=0 and invalid K. RunDashboard exposes a Capped recall chart tab/definition and a UI test selects it.",
  "src/copilot_rag_benchmark/metrics.py; src/copilot_rag_benchmark/statistics.py; src/copilot_rag_benchmark/reporting.py; tests/test_metrics.py; apps/app/src/pages/RunDashboard.tsx; apps/app/src/pages/RunDashboard.test.tsx", "S", (6, 5, 6, 10, 4, 5, 9), deps=("RAG-METRIC-002",), acceptance="Tests assert capped_recall@K equals top-K relevant/min(R,K), is undefined for R=0, rejects K<1, and RunDashboard offers a Capped recall chart tab/definition. It is distinct from Recall@K and only normalizes to the attainable K ceiling.")
A("metrics", "Retrieval failure rate and failure breakdown", "verified", "verified", "Must", 2,
  "Provider call failures remain in counts/error rate and are grouped by retryability/code class; failed calls are not scored as ordinary metric values.",
  "src/copilot_rag_benchmark/runner.py; src/copilot_rag_benchmark/analysis.py; tests/test_runner.py", "S", (9, 9, 10, 10, 8, 7, 9), deps=())
A("metrics", "Duplicate-rate diagnostic", "verified", "verified", "Should", 1,
  "Share of returned mapped hits repeating a document already seen in top K; lower is better and null when no hits returned.",
  "src/copilot_rag_benchmark/metrics.py; tests/test_metrics.py", "S", (9, 8, 9, 10, 7, 7, 9), deps=())
A("metrics", "Missing-source-rate diagnostic", "verified", "verified", "Should", 1,
  "Share of returned hits with neither a resolved corpus document nor a source URL; lower is better, lower-is-better penalty 1.0 in ITT.",
  "src/copilot_rag_benchmark/metrics.py; tests/test_metrics.py", "S", (9, 8, 9, 10, 7, 7, 9), deps=())
A("metrics", "Stable tie handling for derived Copilot ranking", "broken", "remediated", "Must", 1,
  "Equal relevance scores use a canonical hit key rather than unstable API response order; all-scored responses sort deterministically.",
  "src/copilot_rag_benchmark/providers/copilot_retrieval.py; tests/test_microsoft_adapters.py", "M", (9, 7, 9, 10, 7, 6, 9), deps=("RAG-PROVIDER-006",))
A("metrics", "Independent metric oracle and metamorphic suite", "needs", "hardened", "Should", 1,
  "Added 250 deterministic randomized cases comparing every retrieval metric against an independently written slot-model oracle across K, thresholds, graded judgments, duplicate/unmapped hits, source diagnostics and ranking policies. External trec_eval/ir_measures differential comparison remains optional future validation.",
  "tests/test_metric_randomized.py; tests/test_metrics.py; tests/test_statistical_validity.py", "M", (9, 6, 9, 10, 7, 8, 8), deps=("RAG-METRIC-001",))
A("metrics", "Large-result-set bounds and K-domain tests", "needs", "verified", "Should", 6,
  "Added explicit boundary regression at the allowed K maximum: K=1000 with two returned hits checks precision/recall/hit/MRR/MAP/nDCG denominators and diagnostics, and a provider response with 1,001 hits truncates before metrics/diagnostics so a relevant document beyond the cap cannot improve the score. Existing small-K truncation and invalid-K tests remain.",
  "tests/test_metrics.py; src/copilot_rag_benchmark/metrics.py", "S", (7, 6, 8, 10, 5, 7, 8), deps=("RAG-METRIC-001",))

# --- Statistics: 16 candidates ---------------------------------------------
A("stats", "Mean, median and interpolated percentiles", "verified", "verified", "Should", 3,
  "Deterministic descriptive summaries with linear interpolation and finite-value validation.",
  "src/copilot_rag_benchmark/statistics.py; tests/test_metrics.py", "S", (8, 8, 9, 10, 6, 7, 9), deps=())
A("stats", "Seeded percentile bootstrap confidence intervals", "verified", "verified", "Must", 3,
  "Query-level resampling with stored seed/confidence; intervals quantify query sampling variation only.",
  "src/copilot_rag_benchmark/statistics.py; tests/test_metrics.py", "M", (9, 8, 9, 10, 7, 7, 8), deps=())
A("stats", "Paired right-minus-left bootstrap comparison", "verified", "verified", "Should", 3,
  "Aligns the same query IDs across providers and resamples paired differences, preserving direction and n.",
  "src/copilot_rag_benchmark/statistics.py; src/copilot_rag_benchmark/analysis.py", "M", (9, 9, 9, 10, 8, 7, 8), deps=("RAG-STATS-002",))
A("stats", "Two-sided paired sign-flip randomization test", "missing", "remediated", "Should", 3,
  "Exact enumeration for up to 14 non-zero paired differences, seeded Monte Carlo with plus-one correction above that, reported alongside CI.",
  "src/copilot_rag_benchmark/statistics.py:paired_sign_flip_test; tests/test_statistical_validity.py", "M", (9, 7, 8, 10, 7, 8, 8), deps=("RAG-STATS-003",))
A("stats", "Cohen's d_z paired effect size", "missing", "remediated", "Should", 3,
  "Signed mean difference divided by sample standard deviation of paired differences; null for zero variance or n<2.",
  "src/copilot_rag_benchmark/statistics.py; tests/test_statistical_validity.py", "S", (8, 7, 8, 10, 6, 7, 9), deps=("RAG-STATS-003",)),
A("stats", "Holm-Bonferroni multiplicity correction", "missing", "remediated", "Should", 3,
  "Holm-adjusted p-values across all paired metric keys in a comparison; exploratory family is disclosed.",
  "src/copilot_rag_benchmark/statistics.py:holm_adjust_p_values; tests/test_statistical_validity.py", "S", (9, 7, 8, 10, 7, 7, 9), deps=("RAG-STATS-004",))
A("stats", "Small-sample warning and minimum-n disclosure", "missing", "remediated", "Should", 3,
  "Warnings below n=30 explain low resolution and forbid treating non-significance as equivalence; guard remains descriptive rather than a hard cutoff.",
  "src/copilot_rag_benchmark/statistics.py; apps/app/src/pages/Compare.tsx", "S", (8, 8, 8, 10, 6, 7, 9), deps=("RAG-STATS-003",))
A("stats", "Probability-improved terminology and documentation", "needs", "remediated", "Should", 3,
  "The legacy field remains for compatibility but includes a definition stating it is the bootstrap positive fraction, not a posterior probability.",
  "src/copilot_rag_benchmark/statistics.py; EVALUATION_METHODOLOGY.md", "S", (8, 7, 8, 10, 5, 7, 9), deps=("RAG-STATS-003",))
A("stats", "Explicit paired estimand and failure-penalty documentation", "broken", "remediated", "Must", 3,
  "Comparison/gate docs now describe intent-to-treat penalties, structurally undefined exclusions, attempted-set equality and non-inferiority.",
  "EVALUATION_METHODOLOGY.md; docs/benchmark/STATISTICAL_METHODS.md; RAG-DEF-002", "S", (9, 8, 9, 10, 6, 7, 9), deps=("RAG-METRIC-011",))
A("stats", "Three-outcome regression gate", "broken", "remediated", "Must", 1,
  "regression_detected, no_regression_detected (only within non-inferiority tolerance), or inconclusive; strict CLI/API flags fail closed on anything else.",
  "src/copilot_rag_benchmark/analysis.py:regression_gate; tests/test_regression_gate.py; RAG-DEF-001", "M", (10, 8, 10, 9, 8, 8, 9), deps=("RAG-STATS-003",))
A("stats", "Paired failure parity diagnostic", "missing", "remediated", "Should", 3,
  "Compares failed-call counts across sides and exposes imbalance; failures remain penalized rather than dropped.",
  "src/copilot_rag_benchmark/analysis.py:paired_failure_parity; tests/test_statistical_validity.py", "S", (9, 8, 9, 10, 6, 7, 9), deps=("RAG-METRIC-011",))
A("stats", "Order-invariant comparison seed and draw selection", "needs", "remediated", "Should", 3,
  "Comparison seed uses the symmetric minimum of both run seeds and samples use the smaller declared budget unless explicitly passed; both sides are recorded.",
  "src/copilot_rag_benchmark/analysis.py:compare_runs; tests/test_runner.py", "S", (7, 6, 9, 10, 5, 6, 9), deps=("RAG-STATS-003",))
A("stats", "Statistical power and minimum detectable effect guidance", "missing", "verified", "Should", 6,
  "Added paired_power_guidance: normal-approximation two-sided planning over observed per-query differences (MDE at observed n, required pairs for the observed effect, implied power, explicit assumptions/degenerate cases) and documented its limits. Compare payloads expose it additively as each paired metric's power_guidance field and the Compare page renders a collapsed Power & MDE planning disclosure (observed-n MDE, required pairs, implied power or why unavailable); gate decisions are unchanged. Added paired_power_simulation(differences, n_pairs=None, effects=None, alpha=0.05, simulations=1000, seed=0, tolerance=0.05): deterministic seeded Monte Carlo power over a hypothesised effect grid conditioned on observed paired SD, with Wilson CI, analytic-power comparison, tolerance flag, explicit normal-model assumptions and invalid/degenerate guards. The Compare API now exposes it only with opt-in power_simulation=1 (or true/yes) as a per-metric power_simulation summary with deterministic seed; default compare payloads and difference values are unchanged. The compare CLI offers --power-simulation, and the Compare page adds an opt-in 'Include simulation-based power check' Switch inside the Power & MDE disclosure: enabling it re-requests compare with power_simulation=1 and renders seeded effect rows with Monte Carlo power CI, analytic power and tolerance. Paired power guidance is presented on dedicated Compare API/CLI/UI surfaces; single-run reports do not export paired comparisons, which is a separate reporting feature rather than an unresolved planning-guidance gap.",
  "src/copilot_rag_benchmark/statistics.py; tests/test_statistical_validity.py; tests/test_api.py; tests/test_cli.py; docs/benchmark/STATISTICAL_METHODS.md; apps/app/src/pages/Compare.tsx; apps/app/src/pages/Compare.test.tsx", "M", (8, 8, 7, 9, 7, 7, 8), deps=("RAG-STATS-003", "RAG-STATS-011"), acceptance="Tests cover normal-approximation guidance, invalid/degenerate cases, deterministic seeded simulation, opt-in Compare API payload and CLI/UI flag paths without changing default outputs or differences. Docs state assumptions/limits; gate decisions and primary metrics are unchanged."),
A("stats", "Dependence-aware / clustered bootstrap", "missing", "verified", "Could", 6,
  "Added standalone clustered_paired_bootstrap_difference(left,right,clusters,samples,seed,confidence): validates missing labels, resamples caller-supplied clusters with replacement retaining all within-cluster pairs, reports CI/probability/cluster count/max size/singleton count/assumptions and low-cluster warnings. Tests cover singleton-cluster equivalence to ordinary paired bootstrap, reproducibility, missing-label rejection and degenerate one-cluster. The Compare API now exposes opt-in cluster_by=category, deriving clusters from the frozen dataset query category: each paired metric gets a cluster_bootstrap summary (cluster count/CI) while default payloads/differences stay unchanged; an unsupported label returns400 INVALID_PARAMETER. The compare CLI now adds --cluster-by category: validates category-only labels, forwards to compare_runs and includes per-metric cluster_bootstrap summaries in JSON; the existing CLI test asserts opt-in results and rejects document labels with a CLI error. Compare now has a Category-clustered bootstrap disclosure with an opt-in Switch: enabling re-requests with clusterBy category and renders per-metric cluster count, CI, n, max cluster size and singleton count; a UI test verifies the opt-in request and display. This inference-diagnostics item is Verified.",
  "src/copilot_rag_benchmark/statistics.py; src/copilot_rag_benchmark/analysis.py; src/copilot_rag_benchmark/api.py; src/copilot_rag_benchmark/cli.py; apps/app/src/pages/Compare.tsx; tests/test_statistical_validity.py; tests/test_api.py; tests/test_cli.py; apps/app/src/pages/Compare.test.tsx", "L", (8, 6, 7, 8, 6, 5, 7), deps=("RAG-STATS-002",), acceptance="Tests cover cluster bootstrap cluster resampling/singleton equivalence/diagnostics, Compare API opt-in validation, CLI option, and Compare UI opt-in Switch request/render. Defaults/differences remain unchanged; cluster labels come only from frozen query categories and equivalence/cluster results are descriptive, not significance or external-validity claims.")
A("stats", "Equivalence / TOST reporting", "missing", "verified", "Could", 6,
  "Non-inferiority margin is bounded in the gate. Added standalone paired_tost_equivalence(differences, margin, alpha=0.05): caller-declared positive margin, two one-sided normal-approximation p-values, 1-2alpha CI, equivalent verdict and explicit assumptions/degenerate guards. Tests cover equivalent, non-equivalent, invalid alpha/margin and short/zero-variance input. The Compare API now exposes it only with equivalence_margin=<positive finite number> as a per-metric equivalence TOST object (margin/CI/two one-sided p-values/equivalent), leaving default payloads and differences unchanged; invalid/zero/nan margins return400 INVALID_PARAMETER. The compare CLI now adds --equivalence-margin: positive finite validation, forwards to compare_runs and includes per-metric equivalence in JSON; the existing CLI compare test asserts margin1.0 results, unchanged difference and zero-margin failure. The Compare page now has an Equivalence testing (TOST) disclosure with a pre-registered margin input: invalid/non-positive margins show an error without request, Apply re-requests compare with equivalenceMargin, displays per-metric equivalent/not-equivalent TOST p/CI/n and can Clear; a new UI test covers validation, request and rendering. Gate decisions and reports remain unchanged. This scoped inference-reporting item is Verified.",
  "src/copilot_rag_benchmark/statistics.py; src/copilot_rag_benchmark/analysis.py; src/copilot_rag_benchmark/api.py; apps/app/src/pages/Compare.tsx; tests/test_statistical_validity.py; tests/test_api.py; tests/test_cli.py; apps/app/src/pages/Compare.test.tsx", "M", (7, 6, 7, 9, 5, 5, 8), deps=("RAG-STATS-010",), acceptance="Tests cover paired TOST equivalence/non-equivalence/assumption guards, opt-in Compare API and CLI margins with invalid-value 400/CLI errors, and Compare UI positive-margin request/display plus invalid-input rejection. Default payloads/differences/gate decisions are unchanged; equivalence is scoped to pre-registered margins and sample mean.")
A("stats", "Effect-size interpretation and confidence education", "needs", "verified", "Could", 7,
  "Report d_z and p-values and already show a paired difference/uncertainty plot. Compare now adds a 'Reading effect sizes and uncertainty' disclosure explaining d_z as a unitless descriptive paired shift with no universal small/medium/large thresholds, Holm-adjusted sign-flip p-values as exchangeability evidence rather than null-truth/replication probability, and the 95% CI/difference plot as sample uncertainty only. The UI test asserts the disclosure and key warnings. Verified.",
  "apps/app/src/pages/Compare.tsx; apps/app/src/pages/Compare.test.tsx; docs/benchmark/STATISTICAL_METHODS.md", "S", (6, 7, 6, 10, 4, 6, 9), deps=("RAG-STATS-005",), acceptance="Compare UI asserts a disclosure that labels d_z descriptive/unitless with no universal thresholds, interprets Holm-adjusted p-value cautiously, and ties uncertainty to CI/difference plot without claiming external validity.")

# --- Generation, grounding and LLM judges: 22 candidates --------------------
A("eval", "Answer artifact contract", "verified", "verified", "Must", 4,
  "Versioned answer document with claims, citations, quotes, generator identity and explicit coverage.",
  "src/copilot_rag_benchmark/models.py; src/copilot_rag_benchmark/answer_evaluation.py", "M", (9, 8, 9, 10, 8, 7, 8), deps=())
A("eval", "Deterministic citation evaluation", "verified", "verified", "Should", 4,
  "In-context citation rate, relevant-support rate and citation coverage against recorded top-K and qrels.",
  "src/copilot_rag_benchmark/answer_evaluation.py; tests/test_answer_evaluation.py", "M", (9, 8, 9, 10, 7, 7, 8), deps=("RAG-EVAL-001",))
A("eval", "Lexical reference F1 and exact match naming", "verified", "verified", "Should", 4,
  "Multiset token F1 and normalized exact match are named without claiming SQuAD-style normalization; tokenization is NFKC + case-fold + alphanumeric runs and exact match compares those token sequences.",
  "src/copilot_rag_benchmark/answer_evaluation.py; tests/test_answer_evaluation.py", "S", (8, 7, 8, 10, 6, 6, 9), deps=("RAG-EVAL-001",))
A("eval", "Claim coverage, relevance and quote verification", "verified", "verified", "Should", 4,
  "Deterministic token-overlap checks for cited claim coverage, claim relevance and verbatim quote support, labelled as lexical.",
  "src/copilot_rag_benchmark/answer_evaluation.py; tests/test_answer_evaluation.py", "M", (8, 8, 8, 10, 6, 7, 8), deps=("RAG-EVAL-001",))
A("eval", "Partial answer coverage refusal and explicit override", "verified", "verified", "Must", 4,
  "Missing answers/queries are not silently averaged; an explicit allow_partial path records coverage and remains separately labelled.",
  "src/copilot_rag_benchmark/answer_evaluation.py; tests/test_answer_evaluation.py", "M", (9, 8, 9, 10, 7, 7, 8), deps=("RAG-EVAL-001",))
A("eval", "Deterministic extractive answer baseline", "verified", "verified", "Could", 4,
  "Offline lexical extractive baseline emits the answer-artifact contract without model calls; useful as a reproducible floor, not a semantic ceiling.",
  "src/copilot_rag_benchmark/extractive_answers.py; tests/test_extractive_answers.py", "M", (7, 7, 8, 10, 6, 7, 8), deps=("RAG-EVAL-001",))
A("eval", "Consent-gated LLM answer generation", "verified", "verified", "Should", 4,
  "OpenAI-compatible generation from recorded evidence with strict JSON validation, endpoint validation and no-key loopback support; fake-transport tested.",
  "src/copilot_rag_benchmark/llm_answer_generation.py; tests/test_llm_answer_generation.py", "L", (8, 8, 8, 9, 8, 8, 7), deps=("RAG-EVAL-001", "RAG-SEC-009"))
A("eval", "Strict LLM-judge output contract", "verified", "verified", "Should", 4,
  "Fixed prompt, single JSON payload boundary, strict per-claim verdicts, citation checks and strict response parsing.",
  "src/copilot_rag_benchmark/llm_judge.py; tests/test_llm_judge.py", "L", (8, 8, 8, 9, 8, 8, 7), deps=("RAG-EVAL-001",))
A("eval", "Repeated-judge averaging and raw agreement", "verified", "verified", "Should", 4,
  "Repeats produce mean valid verdicts and modal/Fleiss agreement diagnostics, explicitly described as repeat reliability rather than human calibration.",
  "src/copilot_rag_benchmark/llm_judge.py; tests/test_llm_judge.py", "M", (8, 7, 8, 10, 6, 7, 8), deps=("RAG-EVAL-008",))
A("eval", "Human calibration packet workflow", "needs", "needs", "Must", 7,
  "Calibration packet/scoring computes agreement, Spearman/Kendall and kappa when ratings exist, but no representative human calibration study has been executed.",
  "src/copilot_rag_benchmark/judge_calibration.py; tests/test_judge_calibration.py; docs/benchmark/JUDGE_CALIBRATION.md", "L", (9, 8, 8, 9, 9, 7, 7), deps=("RAG-EVAL-009",))
A("eval", "Semantic groundedness / faithfulness metric", "missing", "partial", "Should", 5,
  "Existing opt-in LLM judge computes a separately labelled semantic faithfulness metric: per-answer fraction of supplied claims judged supported by recorded evidence, averaged over valid repeats; JSON judge/evidence claims and strict schema provide the basis. Outputs carry judge evaluator id/version, prompt version, config model/temperature/seed/repeats provenance, per-repeat results and repeat agreement diagnostics. Definitions explicitly call it a model estimate, not ground truth/correctness, and non-live tests/fixtures only. No human-calibrated semantic groundedness benchmark or validated independent entailment metric exists; calibration remains RAG-EVAL-010, so partial.",
  "src/copilot_rag_benchmark/llm_judge.py:JUDGE_METRIC_DEFINITIONS; tests/test_llm_judge.py; docs/benchmark/EVALUATION_METHODOLOGY.md", "L", (9, 9, 8, 7, 8, 7, 6), deps=("RAG-EVAL-010",)),
A("eval", "Answer completeness metric", "missing", "remediated", "Should", 5,
  "Answer evaluation retains reference_token_f1/reference_exact_match and adds optional Query.required_facts (human/rubric-supplied facts, trimmed/deduplicated, readable <=500 chars, max 100 with validation) plus deterministic `required_fact_coverage`: share of required facts whose NFKC/case-folded alphanumeric token sequence appears contiguously in answer text; undefined without required facts, abstained answers score 0 when facts exist. Diagnostics report total/matched counts and workflow/API/CLI propagate metric automatically. Tests cover worked partial coverage, abstention, undefined/no-facts, lexical negation limitation and invalid/duplicate facts. This is explicitly lexical phrase presence, not semantic completeness/entailment: negation is ignored and paraphrases may score poorly; no human calibration or semantic completeness headroom is claimed. The metric closes the locally implementable required-fact inventory scope without inflating semantic validity.",
  "src/copilot_rag_benchmark/models.py:Query.required_facts; src/copilot_rag_benchmark/answer_evaluation.py:ANSWER_METRIC_DEFINITIONS; tests/test_answer_evaluation.py; docs/benchmark/EVALUATION_METHODOLOGY.md", "L", (8, 9, 8, 9, 8, 7, 8), deps=("RAG-EVAL-011",)),
A("eval", "Multi-judge ensemble and disagreement inspection", "missing", "remediated", "Could", 7,
  "Conservative judge_ensemble.py summary over at least two persisted judge evaluations sharing run/provider/answers_sha256 reports per-query per-evaluation faithfulness/answer_relevance, defined n/spread/boolean disagreement, per-judge modal claim disagreement counts, repeat statuses, no-valid-judgment queries, distinct models/prompts and evidence_order identities. Exposed via read-only CLI `judge-ensemble EVAL_ID... --json` and authenticated `GET /api/runs/{run_id}/judge-ensemble?evaluation_ids=id1,id2`: API validates at least two unique ids, normalizes stored identity fields, enforces run ownership/404 and rejects malformed contexts. Tests cover spread, disagreements, invalid/refused contexts, CLI and API including missing/duplicate ids and wrong run. Deliberately produces no majority/consensus truth, live judge call, independent-judge guarantee or in-app UI; same-model repeats are not independent and estimates remain uncalibrated.",
  "src/copilot_rag_benchmark/judge_ensemble.py; src/copilot_rag_benchmark/cli.py:judge-ensemble; src/copilot_rag_benchmark/api.py; tests/test_judge_ensemble.py; tests/test_api.py; docs/benchmark/JUDGE_ENSEMBLE.md; src/copilot_rag_benchmark/llm_judge.py", "L", (8, 8, 8, 9, 8, 7, 8), deps=("RAG-EVAL-008", "RAG-EVAL-010"))
A("eval", "Position, order and prompt-sensitivity experiments", "missing", "remediated", "Could", 7,
  "Added three controlled perturbation knobs with recorded provenance and default behavior unchanged: (1) evidence order ranked/reversed sends the identical bounded excerpt set reversed with evidence ids reassigned; (2) prompt variant standard/strict selects distinct system instructions with the same output schema and payload, records prompt_variant and exact system prompt_sha256 in evaluator provenance; (3) answer_order original/reversed sends supplied claims in reverse array order preserving ids/text/answer. CLI flags --reverse-evidence-order, --prompt-variant and --reverse-answer-order; authenticated judge API accepts/validates prompt_variant, answer_order and evidence_order and passes them into stored evaluations. Judge ensemble identities include evidence_order, prompt_variant and prompt_sha256; adds distinct_prompt_variants. Tests verify reversed evidence request sequence, reversed claim payload, strict prompt differing only in system identity, config validation, ensemble identification, existing defaults and API/CLI behavior. These are controlled perturbation probes only, not proof of unbiased judging or a calibrated/live multi-query sensitivity study; human calibration remains RAG-EVAL-010.",
  "src/copilot_rag_benchmark/llm_judge.py:JUDGE_STRICT_SYSTEM_PROMPT; src/copilot_rag_benchmark/llm_judge.py:judge_answers_for_run; src/copilot_rag_benchmark/judge_ensemble.py; src/copilot_rag_benchmark/cli.py:answers_judge_command; src/copilot_rag_benchmark/api.py; tests/test_judge_prompt_variants.py; tests/test_llm_judge.py; tests/test_judge_ensemble.py; docs/benchmark/JUDGE_SENSITIVITY.md", "L", (8, 8, 8, 9, 8, 7, 8), deps=("RAG-EVAL-008", "RAG-EVAL-010"))
A("eval", "Judge confidence and uncertainty", "missing", "remediated", "Could", 7,
  "LLM judge records repeat outcomes, valid/failed counts, raw modal claim-verdict/answer-relevance agreement and Fleiss kappa when defined. summarize_judge_evaluations now adds seeded nonparametric 95% bootstrap intervals over evaluated-answer means for metric values and for agreement statistics (actual agreement means, relevance agreement and kappa; resampling answers, not correlated repeats), deterministic by seed; single/empty answers leave CIs null rather than fabricated. Adds explicit uncalibrated uncertainty metadata: method, samples, 95% level, calibrated_confidence_or_probability=false, human_calibration_performed=false, small_sample_warning and note intervals measure sampling variability not probability of truth/predictive confidence/inter-human agreement. Tests cover deterministic intervals, n=1 undefined and small-sample labels. This is empirical uncalibrated uncertainty only; human-calibrated confidence/probability remains RAG-EVAL-010 external and is not claimed.",
  "src/copilot_rag_benchmark/llm_judge.py:summarize_judge_evaluations; tests/test_judge_uncertainty.py; tests/test_llm_judge.py; docs/benchmark/EVALUATION_METHODOLOGY.md", "M", (9, 7, 8, 8, 6, 7, 8), deps=("RAG-EVAL-010", "RAG-EVAL-013"))
A("eval", "Live judge and generator provider validation", "missing", "live_blocked", "Should", 5,
  "Fake-transport paths are tested; no live model, Ollama/Ollama-compatible or Azure-hosted judge/generator verification is recorded. Follow-up environment check found no configured live model endpoint/API-key variable and no Azure OpenAI resource; a plain-text non-JSON hosted response was rejected as evidence. No live generator/judge claim exists.",
  "tests/test_llm_judge.py; tests/test_llm_answer_generation.py; docs/LIVE_VALIDATION.md", "L", (8, 8, 8, 8, 8, 7, 7), deps=("RAG-SEC-009",))
A("eval", "Human adjudication and annotation interface", "missing", "remediated", "Could", 7,
  "Added in-app human adjudication panel inside Evaluation Lab stored judge estimates: explicit load report, per-query original/effective faithfulness+relevance table, decision/reviewer/status, append-only history list and limitations; form selects query, local reviewer id, confirm or override with optional human faithfulness/answer relevance (0-1, override only) and required rationale. Client adds GET/POST /judge-evaluations/{id}/overrides methods; mutation appends through existing authenticated API/idempotent ledger path, refreshes report and clearly says original estimates remain unchanged; reviewer identity is locally asserted and effective annotations are not consensus truth. TypeScript types/client and UI test cover loading history, override payload, confirmation message and immutable-original disclosure; 118 Vitest tests across 18 files, typecheck and production build pass. Calibration packet/human labelled study itself remains RAG-EVAL-010 external; this closes the local annotation/adjudication UI and audit surface without claiming calibration.",
  "apps/app/src/pages/EvaluationLab.tsx; apps/app/src/api/client.ts; apps/app/src/api/types.ts; apps/app/src/pages/EvaluationLab.test.tsx; src/copilot_rag_benchmark/judge_overrides.py; tests/test_judge_overrides.py; docs/benchmark/JUDGE_CALIBRATION.md", "L", (8, 9, 8, 9, 7, 7, 8), deps=("RAG-EVAL-010",))
A("eval", "Fail-closed contentProtection gate before model export", "broken", "remediated", "Must", 4,
  "Only explicit allowed contentProtection reaches hits; missing/blocked/failed/unrecognized values are withheld and legacy outbound calls refuse indexed evidence.",
  "src/copilot_rag_benchmark/content_policy.py; src/copilot_rag_benchmark/providers/workiq.py; tests/test_content_policy.py", "M", (9, 8, 10, 10, 8, 6, 9), deps=())
A("eval", "Judge/generator prompt, rubric and model provenance", "verified", "verified", "Should", 4,
  "Records model, endpoint, prompt hash, sampling parameters, repeats, raw response where safe and consent; no access tokens are included.",
  "src/copilot_rag_benchmark/llm_judge.py; src/copilot_rag_benchmark/llm_answer_generation.py", "M", (8, 7, 8, 10, 7, 8, 9), deps=("RAG-EVAL-008",))
A("eval", "Tokenizer-level chat-control injection hardening", "missing", "remediated", "Could", 9,
  "Extended shared recursive pre-send token guard across judge and generator payloads: known delimiters include <|...|>, DeepSeek full-width <｜...｜>, Llama/Mistral instruction/system/tool delimiters ([INST], [/INST], <<SYS>>, <</SYS>>, [AVAILABLE_TOOLS], [/AVAILABLE_TOOLS], [TOOL_CALLS], [ARGS], [RESULTS], [SYSTEM_PROMPT], [/SYSTEM_PROMPT]), Gemma turns, sentencepiece/control tokens (<EOT>, <BOS>, <EOS>, <PAD>, <UNK>, <MASK>, <FILL>, <FILL_ME>, <s>, </s>) and reserved/unused token patterns. Detection normalizes NFKC and strips Unicode format controls (zero-width/BOM) before matching; matched payloads fail closed with ValueError/ConfigError before transport (reject, not strip). Tests cover nested dict/list/tuple fields, full-width/zero-width/compatibility-obfuscated forms, broader families and benign ASCII angle text; judge/generator transport-call-free paths pass. Docs clearly state residual risk from unseen tokenizer vocabularies/server normalization and make no universal tokenizer proof; RAG-EVAL-020 covers bounded known-family hardening.",
  "src/copilot_rag_benchmark/llm_judge.py:MODEL_CONTROL_TOKEN_PATTERN; src/copilot_rag_benchmark/llm_judge.py:_control_scan_text; tests/test_llm_judge.py; tests/test_judge_prompt_variants.py; tests/test_llm_answer_generation.py; docs/benchmark/TOKENIZER_HARDENING.md", "M", (8, 6, 8, 9, 6, 6, 9), deps=("RAG-EVAL-008",))
A("eval", "Human override with audit history", "missing", "remediated", "Could", 7,
  "Added JudgeOverride model plus append-only SQLite schema v5 `judge_overrides` table and additive v1–v4 migrations. CLI `judge-override`/`judge-overrides` and authenticated `/api/judge-evaluations/{id}/overrides` GET/POST (idempotent POST) append human confirm/override records without ever updating stored judge evaluations. Each record captures evaluation/run/query identity, reviewer, rationale, optional human faithfulness/answer_relevance (0–1 finite), original metric snapshot and timestamp; confirm forbids replacement scores, override requires at least one, rationale required. Annotated report preserves original immutable metrics, applies only the latest record for effective query estimates, keeps full history and explicitly labels human annotations as not consensus truth/uncalibrated and reviewer identity as locally asserted. Tests cover append history, latest-wins scope, original immutability, validation, schema migrations, CLI and API idempotency/404. No in-app annotation UI or independent human study; UI remains RAG-EVAL-017.",
  "src/copilot_rag_benchmark/models.py:JudgeOverride; src/copilot_rag_benchmark/judge_overrides.py; src/copilot_rag_benchmark/store.py; src/copilot_rag_benchmark/cli.py; src/copilot_rag_benchmark/api.py; tests/test_judge_overrides.py; tests/test_sqlite_schema_version.py; tests/test_api.py; docs/SCHEMA_COMPATIBILITY.md", "M", (7, 8, 9, 9, 7, 7, 8), deps=("RAG-EVAL-017",))
A("eval", "End-to-end generation/grounding evaluation workflow", "missing", "remediated", "Should", 5,
  "Added read-only `evaluation-workflow RUN_ID --provider ID [--answers-sha256] [--json]` CLI and authenticated `GET /api/runs/{run_id}/evaluation-workflow?provider_id=...` joining stored retrieval, generated answer artifact, deterministic answer/citation evaluation and uncalibrated judge estimates in one structured report. Selects one answers_sha256 by default, refuses ambiguity unless explicitly selected, lists available hashes, and fails on nonterminal runs/unknown provider/hash. Stages remain separate (retrieval metrics/latency/throughput/cost/failures; answer producer/coverage/lexical citation metrics; judge model/prompt/coverage/usage tokens and append-only human annotation counts), with no composite score and explicit limitations: unrecorded generation latency/cost and judge monetary cost remain unknown. Tests cover multi-artifact selection errors, stage joining, human override counts, partial token usage/unknown cost, missing stages, CLI and API; no live generation/judge call or UI workflow is added.",
  "src/copilot_rag_benchmark/evaluation_workflow.py; src/copilot_rag_benchmark/cli.py; src/copilot_rag_benchmark/api.py; docs/benchmark/EVALUATION_WORKFLOW.md; tests/test_evaluation_workflow.py; tests/test_api.py", "L", (8, 9, 9, 9, 8, 8, 8), deps=("RAG-EVAL-007", "RAG-EVAL-010"))

# --- Providers: 28 candidates ----------------------------------------------
A("providers", "Typed provider contract and factory", "verified", "verified", "Must", 2,
  "Provider ABC validates request/filters and canonical identity; factory builds configured provider with declared capabilities.",
  "src/copilot_rag_benchmark/providers/base.py; src/copilot_rag_benchmark/providers/registry.py", "M", (9, 8, 9, 10, 8, 8, 9), deps=())
A("providers", "Capability declarations and honest discovery", "needs", "verified", "Must", 4,
  "Capabilities are explicit, but static policy/limit fields can diverge from per-response behavior; observed-policy checks were added for runs. Added public provider_capabilities(config) and an observed_capability_contract run-comparability check: for completed persisted responses it validates source_unit against result_unit, declared ranking_policy (ranked may degrade to unranked; unranked cannot emit rank policy), relevance_scores=false produces no numeric hit scores, and hit count stays within max_top_k. Violations produce a blocking warning with concrete details; direct tests cover pass and deliberate violations. Capability declarations remain explicit metadata rather than being inferred, but the declaration now carries a versioned contract schema and a shared runtime-validated field list; wider live or tokenizer-specific behavior remains outside this scoped contract. provider_definitions() now includes a versioned capability_contract block (schema provider-capability-contract-v1, runtime_validation observed_capability_contract, runtime_validated_fields listing result_unit/ranking_policy/relevance_scores/max_top_k), generated from the shared RUNTIME_VALIDATED_CAPABILITY_FIELDS constant and asserted in registry tests.",
  "src/copilot_rag_benchmark/providers/registry.py; src/copilot_rag_benchmark/analysis.py:_observed_capability_contract_check; tests/test_comparability.py", "M", (9, 8, 9, 9, 7, 7, 8), deps=("RAG-PROVIDER-001",), acceptance="Tests cover a passing and deliberately violating observed capability check; registry tests assert the versioned capability_contract metadata and runtime-validated field list for all built-in definitions; the full suite reports no bundled-provider violation. Capability fields outside those four remain explicit documented declarations rather than universal live verification.")
A("providers", "Microsoft live-verification evidence boundary", "needs", "live_blocked", "Must", 4,
  "Limited live smoke establishes delegated PKCE sign-in, Graph Search unfiltered hits plus one canonical title-filtered query, and Work IQ delegated WorkIQAgent.Ask consent/MCP retrieve reachability (billing-policy error). Copilot Retrieval still returns HTTP 403 licence denial. No model-provider live endpoint was configured, so no live generator/judge claim exists; no broad live validation is allowed.",
  "docs/LIVE_VALIDATION.md; README.md; docs/research/API_CAPABILITIES.md", "L", (9, 8, 9, 7, 9, 7, 7), deps=())
A("providers", "Copilot Retrieval adapter fixture contract", "verified", "verified", "Must", 2,
  "Documented request shape, 25-result/1500-character limits, allowlisted filters, extract normalization and raw response preservation are fixture-tested.",
  "src/copilot_rag_benchmark/providers/copilot_retrieval.py; tests/test_microsoft_adapters.py", "L", (9, 8, 9, 9, 8, 8, 8), deps=("RAG-PROVIDER-001",))
A("providers", "Copilot missing-score and derived-ranking normalization", "broken", "remediated", "Must", 2,
  "Any returned hit without a score makes the response unranked; score_kind is none where absent and all-scored responses derive only stable-score order.",
  "src/copilot_rag_benchmark/providers/copilot_retrieval.py; tests/test_microsoft_adapters.py", "M", (10, 8, 9, 10, 8, 7, 9), deps=("RAG-PROVIDER-004",))
A("providers", "Copilot equal-score deterministic tie break", "broken", "remediated", "Should", 2,
  "Canonical hit metadata key breaks ties instead of relying on unordered API response order.",
  "src/copilot_rag_benchmark/providers/copilot_retrieval.py; tests/test_microsoft_adapters.py", "S", (8, 6, 8, 10, 6, 6, 9), deps=("RAG-PROVIDER-005",))
A("providers", "Copilot connector filter refusal", "broken", "remediated", "Must", 2,
  "externalItem queries without filters run; canonical filters are refused because connector queryable fields are deployment-specific and invalid KQL may run unfiltered.",
  "src/copilot_rag_benchmark/providers/filters.py; tests/test_filters.py", "S", (9, 7, 9, 10, 7, 6, 9), deps=("RAG-PROVIDER-004",))
A("providers", "Copilot live entitlement smoke", "live_blocked", "live_blocked", "Must", 4,
  "Adapter reached service; repeated live probe again returned HTTP 403 with provider message 'Authorization Failed - User does not have valid license'. Visible Copilot benefit-programme SKU is suspended; eligible licence activation and a recorded successful probe remain required.",
  "docs/LIVE_VALIDATION.md", "M", (8, 8, 8, 6, 8, 6, 7), deps=("RAG-PROVIDER-003",))
A("providers", "Graph Search adapter fixture contract", "verified", "verified", "Must", 2,
  "POST search/query with driveItem/listItem entities, provider-order ranking, optional score, total/moreResultsAvailable and native rank mapping.",
  "src/copilot_rag_benchmark/providers/graph_search.py; tests/test_microsoft_adapters.py", "L", (9, 8, 9, 9, 8, 8, 8), deps=("RAG-PROVIDER-001",))
A("providers", "Graph pagination capability honesty", "needs", "remediated", "Should", 4,
  "Graph capability now declares pagination=false because the adapter intentionally sends only the first page (from=0) and records moreResultsAvailable. Cursor/page traversal remains unimplemented and is not overclaimed.",
  "src/copilot_rag_benchmark/providers/graph_search.py capabilities/notes; tests/test_hardening_regressions.py", "S", (8, 6, 8, 10, 6, 6, 9), deps=("RAG-PROVIDER-009",))
A("providers", "Graph live smoke and throttling/ACL validation", "live_blocked", "live_blocked", "Must", 4,
  "Limited live probes returned hits in five bounded Graph Search cases: driveItem-only and combined driveItem/listItem unfiltered queries, individual title and file_extension canonical filters (both 2 hits) and their intersection (0 hits), each one API call with provider_order and moreResultsAvailable recorded. Work IQ delegated consent/MCP tools-list/schema validation reached retrieve, which returned tenant billing-policy error. Throttling/backoff, ACL trimming with multiple principals, cursor paging and live relevance quality remain unverified.",
  "docs/LIVE_VALIDATION.md", "L", (8, 8, 8, 7, 8, 6, 7), deps=("RAG-PROVIDER-009",))
A("providers", "Work IQ retrieve adapter fixture contract", "verified", "verified", "Must", 2,
  "Validates MCP tools/list schema, authoritative structuredContent payload, source identity, optional scores and fixture/live boundaries.",
  "src/copilot_rag_benchmark/providers/workiq.py; tests/test_microsoft_adapters.py", "L", (8, 8, 8, 8, 8, 7, 7), deps=("RAG-PROVIDER-001",))
A("providers", "Work IQ unranked ordering declaration", "broken", "remediated", "Must", 2,
  "Result array order is not documented as relevance order; both capability and response now declare unranked so rank metrics are withheld.",
  "src/copilot_rag_benchmark/providers/workiq.py; tests/test_microsoft_adapters.py", "S", (9, 7, 9, 10, 7, 6, 9), deps=("RAG-PROVIDER-012",))
A("providers", "Work IQ content-protection filtering", "broken", "remediated", "Must", 2,
  "Only explicit allowed contentProtection becomes a hit; withheld results do not consume the allowed K budget or reach a model.",
  "src/copilot_rag_benchmark/providers/workiq.py; tests/test_microsoft_adapters.py", "M", (9, 8, 10, 10, 8, 6, 9), deps=("RAG-PROVIDER-012", "RAG-EVAL-018"))
A("providers", "Work IQ live tool-schema drift and preview validation", "missing", "verified", "Should", 4,
  "The live retrieve inputSchema is validated for required/property/type constraints; malformed or drifting schemas fail closed before call_tool and response diagnostics carry a canonical schema SHA-256.",
  "src/copilot_rag_benchmark/providers/workiq.py; tests/test_microsoft_adapters.py", "M", (8, 6, 9, 9, 7, 6, 8), deps=("RAG-PROVIDER-012",))
A("providers", "Local BM25 baseline", "verified", "verified", "Must", 2,
  "Deterministic local BM25 retriever with ACL/filter-aware visibility and local execution mode.",
  "src/copilot_rag_benchmark/providers/local_rag.py; tests/test_providers.py", "M", (8, 8, 9, 10, 7, 8, 9), deps=())
A("providers", "Local hashed-vector baseline", "verified", "verified", "Should", 2,
  "Deterministic hashing embedder/vector retriever for offline comparison without model downloads.",
  "src/copilot_rag_benchmark/providers/local_rag.py; tests/test_providers.py", "M", (8, 7, 9, 10, 6, 7, 9), deps=("RAG-PROVIDER-001",))
A("providers", "Local hybrid RRF baseline", "verified", "verified", "Should", 2,
  "Reciprocal-rank fusion baseline deterministic over local lexical/vector candidates.",
  "src/copilot_rag_benchmark/providers/local_rag.py; tests/test_providers.py", "M", (8, 8, 9, 10, 7, 7, 9), deps=("RAG-PROVIDER-017", "RAG-PROVIDER-016"))
A("providers", "Local hybrid lexical rerank baseline", "verified", "verified", "Should", 2,
  "Deterministic rerank reference configured by weight and covered by provider tests.",
  "src/copilot_rag_benchmark/providers/local_rag.py; tests/test_providers.py", "M", (8, 7, 9, 10, 6, 7, 9), deps=("RAG-PROVIDER-018",))
A("providers", "Optional sentence-transformers embedding backend", "partial", "partial", "Could", 6,
  "Added optional offline weight pinning to SentenceTransformerEmbedder: embedding_model_path points to a local directory and embedding_model_sha256 pins a deterministic tree digest (relative-path+content SHA-256, excluding model_digest.sha256, rejecting symlinks); mismatched digest fails closed EMBEDDING_DIGEST_MISMATCH, sha without path rejected, local path passed with local_files_only=true so no network model download. Retriever forwards settings. Fake sentence_transformers unit test verifies hashing, offline kwarg, encode, tamper detection and config errors. Real weights, actual sentence-transformers runtime/cold-start cost and embedding quality remain unverified locally because the optional model/dependency is not installed; partial.",
  "src/copilot_rag_benchmark/providers/local_rag.py; tests/test_local_embeddings.py; pyproject.toml embeddings extra; docs/PROVIDER_PLUGINS.md", "M", (8, 7, 8, 8, 7, 7, 8), deps=("RAG-PROVIDER-017",))
A("providers", "Trusted external provider plugin contract", "verified", "verified", "Should", 2,
  "Explicit module-path plugin registration with validated factory and capability hooks plus a runnable example.",
  "src/copilot_rag_benchmark/providers/registry.py; examples/provider_plugins; tests/test_provider_plugins.py", "M", (7, 8, 8, 9, 7, 8, 8), deps=("RAG-PROVIDER-001",))
A("providers", "Provider plugin isolation/sandbox", "missing", "remediated", "Could", 9,
  "Added opt-in child-process plugin isolation (COPILOT_RAG_PLUGIN_ISOLATION=1) with line-delimited JSON worker/proxy, typed errors/timeouts, wall-clock guard and cleanup, plus optional macOS OS sandbox (COPILOT_RAG_PLUGIN_OS_SANDBOX=1) launching the worker under sandbox-exec deny-default profile allowing process execution/read, sysctl/mach lookups and /dev/null writes while denying filesystem writes and network. Tests run a real plugin in the child, verify child runtime failures/protocol errors, and under macOS prove a plugin write/socket network attempt is denied by the OS. Boundary: plugin top-level import/registration still runs trusted in the parent; child isolation covers factory construction and query execution. Worker timeouts terminate the worker (no stale replies), requests are serialized, the per-query wall-clock allowance starts after acquiring the request lock (queue wait is not counted), and pipes use UTF-8. execute_run calls Provider.close() for every constructed provider in a finally block. Locked-down scope is macOS-only (sandbox-exec absent/Linux/Windows not confined); static import policy and SHA-256 pinning remain defense-in-depth, not OS confinement; no per-plugin read-path allowlist. Sandbox-exec is deprecated platform tooling and not a cross-platform guarantee.",
  "docs/PROVIDER_PLUGINS.md; src/copilot_rag_benchmark/providers/registry.py; src/copilot_rag_benchmark/providers/plugin_policy.py; src/copilot_rag_benchmark/providers/plugin_subprocess.py; src/copilot_rag_benchmark/providers/plugin_worker.py; tests/test_provider_plugins.py", "XL", (8, 7, 9, 8, 7, 7, 8), deps=("RAG-PROVIDER-021",)),
A("providers", "Cross-engine filter semantic equivalence gate", "broken", "remediated", "Must", 4,
  "Same syntax acceptance was treated as equivalent semantics; mixed filter engines on filtered queries now withhold rankings with an explicit limitation.",
  "src/copilot_rag_benchmark/comparability.py:filter_semantic_equivalence; tests/test_comparability.py", "M", (10, 8, 9, 10, 8, 7, 9), deps=("RAG-PROVIDER-001",))
A("providers", "Workspace-contained fixture paths", "broken", "remediated", "Must", 2,
  "Absolute and traversal fixture paths were accepted; fixture_path now resolves within the workspace and fails closed.",
  "src/copilot_rag_benchmark/providers/registry.py:_load_fixture_responses", "S", (8, 6, 9, 10, 6, 6, 9), deps=())
A("providers", "Bounded HTTP responses and total-deadline cancellation", "needs", "remediated", "Must", 5,
  "16 MiB body cap, inter-chunk deadline, remaining-budget socket timeout, a per-request absolute watchdog that closes the socket for slow/dripping headers or bodies, and context-propagated cooperative cancellation that shuts down in-flight response sockets and closes candidate sockets during a blocked TCP connect are implemented with local-server timeout/cancellation tests including a blocked-connect regression. OS DNS resolution itself follows the platform resolver and is not interrupted in-process; cancellation during name resolution is observed when resolution returns.",
  "src/copilot_rag_benchmark/providers/http.py; src/copilot_rag_benchmark/cancellation.py; tests/test_transport_cancellation.py", "L", (9, 8, 10, 9, 8, 7, 8), deps=("RAG-PROVIDER-001",))
A("providers", "HTTP-date and long Retry-After handling", "needs", "hardened", "Should", 5,
  "parse_retry_after now handles numeric seconds and IMF-fixdate/HTTP-date values (past dates clamp to zero; invalid values return null), with regression tests. The runner now refuses to retry when a server-requested Retry-After exceeds the 300s budget instead of silently shortening the wait; a regression covers single-attempt budget refusal.",
  "src/copilot_rag_benchmark/providers/http.py:parse_retry_after; tests/test_hardening_regressions.py", "M", (7, 6, 9, 10, 6, 6, 9), deps=("RAG-RUNNER-002",))
A("providers", "Provider-bound credential environment and keyring account", "needs", "remediated", "Must", 4,
  "resolve_token now takes an explicit provider binding. The optional OS-keyring fallback is used only for that provider's canonical environment variable; a custom token_env absent from the environment returns null instead of borrowing another provider's keyring token.",
  "src/copilot_rag_benchmark/providers/microsoft_common.py:resolve_token; providers/*.py; tests/test_hardening_regressions.py", "M", (9, 6, 9, 10, 8, 6, 9), deps=("RAG-PROVIDER-003",))
A("providers", "Generic custom REST/OpenAI-compatible retriever adapter", "partial", "remediated", "Could", 8,
  "Added built-in `custom-rest` declarative HTTP adapter (no Python plugin needed): generic POST or GET and `openai-compatible` POST preset (`model`, `input`, `top_k`), explicit safe query/top/model and dot-separated response mapping (`items_path`, id/title/text/url/score fields), optional credential from named env var/header/scheme and fixture responses. Live endpoints require plain HTTPS; credentials/fragments and localhost/internal hostnames plus literal private/loopback/link-local/reserved addresses are rejected before requests, and DNS answers are checked for public IPs (egress controls still advised against DNS rebinding). Shared transport supplies timeout/body/cancellation and HTTP/Retry-After mapping; keys never appear in settings/output; filters/pagination fail closed; malformed payloads/ids fail typed; returned order and optional finite scores are preserved as provider-defined diagnostics with unknown cost. Tests cover request presets/GET encoding, nested mapping/auth, missing-credential no-call, SSRF matrix, settings validation, fixture/malformed shapes and 429 Retry-After; no live external service verified.",
  "src/copilot_rag_benchmark/providers/custom_rest.py; src/copilot_rag_benchmark/providers/registry.py; tests/test_custom_rest.py; docs/PROVIDER_PLUGINS.md", "L", (8, 8, 9, 9, 8, 7, 8), deps=("RAG-PROVIDER-021",))
A("providers", "Azure AI Search adapter", "missing", "remediated", "Could", 8,
  "Added built-in `azure-ai-search` REST adapter with configurable index name, API version, query type (simple/full/semantic), id/title/content/url field mapping and explicitly named API-key env var. Live requests are POSTed over HTTPS only to an explicit `<service>.search.windows.net` origin (credentials/path/query/fragment rejected), key values never enter errors/output/config, HTTP errors use shared status/Retry-After mapping, and filtered queries fail closed because metadata filters are not mapped. Normalizes Azure `value` items preserving returned order and optional finite scores; malformed payloads fail typed. Fixture responses validate shape only; no live Azure tenant/index was contacted or verified, semantic top is capped at 50 and simple/full at 1000, and Azure pricing is not estimated. Tests cover URL/body/header, missing-key no-call, SSRF endpoint rejections, filters/top caps, malformed payloads, fixture mapping, capabilities and 429 Retry-After.",
  "src/copilot_rag_benchmark/providers/azure_search.py; src/copilot_rag_benchmark/providers/registry.py; tests/test_azure_search.py; docs/PROVIDER_PLUGINS.md", "L", (8, 8, 9, 9, 8, 7, 8), deps=("RAG-PROVIDER-028",))
A("providers", "External vector-store adapters (Qdrant, Weaviate, OpenSearch, Elasticsearch, Chroma, pgvector)", "missing", "remediated", "Could", 8,
  "Added fixture-tested external adapters for all named store families: opensearch-rest (OpenSearch/Elasticsearch _search multi_match), qdrant-rest (points/query + local hashing vector), weaviate-rest (GraphQL nearVector), chroma-rest (v2 collection lookup then query), and pgvector (optional psycopg cosine query + local hashing vector). All require explicit env credentials/DSNs, safe endpoint/identifier validation, provider-order mapping and fail-closed malformed/config contracts; Chroma/Qdrant/Weaviate live transport/injection tests verify request shapes/secret non-disclosure; pgvector fake-driver tests verify SQL bindings/no DSN leakage. No filters/pagination and no live external store/service verified; adapters are integration scaffolds with fixture evidence only, and custom-rest/plugin remains general extension route.",
  "src/copilot_rag_benchmark/providers/opensearch.py; src/copilot_rag_benchmark/providers/qdrant.py; src/copilot_rag_benchmark/providers/weaviate.py; src/copilot_rag_benchmark/providers/chroma.py; src/copilot_rag_benchmark/providers/pgvector.py; src/copilot_rag_benchmark/providers/registry.py; tests/test_opensearch_adapter.py; tests/test_qdrant_adapter.py; tests/test_weaviate_adapter.py; tests/test_chroma_adapter.py; tests/test_pgvector_adapter.py; tests/test_providers.py; tests/test_api.py; tests/test_cli.py; docs/research/RETRIEVAL_PROVIDERS.md", "XL", (8, 9, 8, 8, 7, 7, 7), deps=("RAG-PROVIDER-028",)),
A("dataset", "Canonical dataset storage and manifest schema guard", "verified", "verified", "Must", 5,
  "Versioned manifest plus canonical documents/queries/qrels files; unsupported manifest schema versions are rejected rather than guessed.",
  "src/copilot_rag_benchmark/datasets.py; src/copilot_rag_benchmark/models.py; tests/test_dataset_schema_version.py", "M", (9, 8, 9, 10, 8, 7, 8), deps=())
A("dataset", "Combined JSON and JSONL import/export", "verified", "verified", "Must", 5,
  "Portable single-file dataset contracts preserve complete records and manifest provenance on round trip.",
  "src/copilot_rag_benchmark/datasets.py; tests/test_datasets.py", "M", (9, 8, 9, 10, 7, 7, 8), deps=("RAG-DATASET-001",))
A("dataset", "BEIR import with lossless extension sidecar", "needs", "remediated", "Should", 5,
  "BEIR core files are parsed with validation; exported bundles include an extension sidecar retaining ACLs, filters, access contexts and reference answers.",
  "src/copilot_rag_benchmark/datasets.py:_load_beir/write_export; tests/test_hardening_regressions.py", "M", (8, 8, 9, 10, 7, 7, 8), deps=("RAG-DATASET-001",))
A("dataset", "CSV directory import/export", "verified", "verified", "Must", 5,
  "Structured CSV columns preserve ACLs, filters, access context and supporting evidence; export writes provenance sidecar.",
  "src/copilot_rag_benchmark/datasets.py; tests/test_datasets.py; tests/test_hardening_regressions.py", "M", (8, 8, 9, 10, 7, 7, 8), deps=("RAG-DATASET-001",))
A("dataset", "Parquet directory import/export", "verified", "verified", "Must", 5,
  "Columnar interchange preserves structured fields and manifest sidecar; additive schema is validated on import.",
  "src/copilot_rag_benchmark/datasets.py; tests/test_datasets.py; tests/test_hardening_regressions.py", "M", (8, 8, 9, 10, 7, 7, 8), deps=("RAG-DATASET-001",))
A("dataset", "Portable export provenance sidecars", "broken", "remediated", "Must", 5,
  "CSV/Parquet/BEIR exports now retain synthetic flag, source/licence metadata and structured fields that BEIR otherwise drops.",
  "src/copilot_rag_benchmark/datasets.py:write_export; tests/test_hardening_regressions.py", "M", (9, 8, 9, 10, 8, 7, 8), deps=("RAG-DATASET-001",))
A("dataset", "Deterministic synthetic enterprise dataset generator", "verified", "verified", "Should", 5,
  "52 documents, 27 queries, 99 judgments with seed, ACL/filter/language scenarios and explicit synthetic disclosure.",
  "src/copilot_rag_benchmark/synthetic.py; tests/test_datasets.py", "M", (8, 9, 9, 10, 7, 8, 8), deps=("RAG-DATASET-001",))
A("dataset", "Dataset validation and quality warnings", "needs", "remediated", "Must", 5,
  "Validation now reports structural errors and deterministic quality diagnostics: duplicate IDs/text/titles, duplicate queries, query-title leakage risk, unknown/conflicting qrels, empty collections, ACL/access inconsistencies, expected answers without positive qrels, unknown or inaccessible supporting-evidence documents, duplicate evidence references, undeclared languages and informational unjudged-document/binary-only-grade coverage. Diagnostics flag review candidates and make no semantic-entailment claim; human review remains required before representative-data claims.",
  "src/copilot_rag_benchmark/datasets.py:validate_bundle; tests/test_datasets.py; docs/benchmark/DATASET_QUALITY.md", "L", (8, 8, 9, 9, 7, 7, 8), deps=("RAG-DATASET-001",))
A("dataset", "ACL/access-context consistency at validation and gate time", "needs", "remediated", "Must", 5,
  "Datasets with ACLs but no query access_context block new-run comparability; dataset validation still emits warnings for historical imports rather than silently accepting risk.",
  "src/copilot_rag_benchmark/comparability.py; src/copilot_rag_benchmark/datasets.py; tests/test_comparability.py", "M", (9, 8, 9, 10, 8, 7, 8), deps=("RAG-DATASET-001",))
A("dataset", "Parquet deny-all empty ACL preservation", "broken", "remediated", "Must", 5,
  "Native empty allowed_principals lists previously widened to unrestricted; empty list now remains deny-all.",
  "src/copilot_rag_benchmark/datasets.py:_parse_parquet_allowed_principals; tests/test_hardening_regressions.py", "S", (9, 7, 10, 10, 7, 5, 9), deps=("RAG-DATASET-005",))
A("dataset", "Typed validation for malformed import evidence", "broken", "remediated", "Must", 5,
  "Non-array supporting_evidence JSON in CSV/Parquet previously raised raw TypeError; import now raises DatasetValidationError with field context.",
  "src/copilot_rag_benchmark/datasets.py; tests/test_hardening_regressions.py", "S", (7, 6, 9, 10, 5, 5, 9), deps=("RAG-DATASET-003", "RAG-DATASET-004"))
A("dataset", "Thread/process-safe atomic dataset replacement", "broken", "remediated", "Must", 5,
  "Dataset save replaces directories under an advisory file lock with consistent reader visibility and unique backup names.",
  "src/copilot_rag_benchmark/datasets.py:_dataset_lock; tests/test_hardening_regressions.py", "M", (8, 6, 10, 10, 7, 6, 8), deps=("RAG-DATASET-001",))
A("dataset", "Freeze manifest provenance for existing runs", "broken", "remediated", "Must", 5,
  "Run config records a manifest digest covering synthetic/source/licence metadata; resume, analysis and retry reject rewritten provenance.",
  "src/copilot_rag_benchmark/datasets.py:dataset_manifest_sha256; runner.py; tests/test_hardening_regressions.py", "M", (9, 7, 10, 10, 8, 6, 9), deps=("RAG-DATASET-001",))
A("dataset", "Immutable dataset-version history and retention", "partial", "verified", "Should", 5,
  "replace=True archives the prior canonical version under .history keyed by content SHA before swapping. DatasetStore.list_history/load_history, authenticated history list, detail-by-revision and export-by-revision APIs, the `datasets history` CLI, and Dataset Explorer's disclosure with per-revision JSON download expose archived manifests. Tests cover multiple revisions, identical-content dedupe, checksum tamper, missing/invalid digest, path safety, API/CLI/UI flows. Current versions remain directories. Retention is unbounded (no prune policy) and previously overwritten versions cannot be migrated.",
  "src/copilot_rag_benchmark/datasets.py; api.py; cli.py; tests/test_datasets.py; tests/test_api.py; tests/test_cli.py; apps/app/src/pages/Datasets.tsx; apps/app/src/pages/Datasets.test.tsx", "M", (8, 7, 8, 9, 7, 6, 8), deps=("RAG-DATASET-013",), acceptance="Python and UI suites cover archive/replace lifecycle, API history/detail/export, CLI history, and Dataset Explorer disclosure/download, including no-data/not-found/tamper cases. Limitation disclosed: retention is unbounded and pre-existing overwritten versions cannot be recovered.")
A("dataset", "Annotation history and judgment lineage", "missing", "remediated", "Could", 5,
  "Added AnnotationReview and SQLite schema v4 annotation_reviews (v1–v3 additive migration): every decision appends id, dataset id/version/content sha, target query/judgment identity and canonical target hash, action accept/edit/reject, reviewer, rationale, timestamp, before payload and validated optional edited payload. Human overrides never mutate prior rows or the immutable dataset; changing dataset content or the target invalidates prior decisions in the queue. CLI review-history/review-record and authenticated API expose the ledger; tests cover append-only history and invalidation.",
  "src/copilot_rag_benchmark/models.py:AnnotationReview; src/copilot_rag_benchmark/reviews.py; src/copilot_rag_benchmark/store.py; tests/test_reviews.py", "M", (8, 8, 8, 9, 7, 7, 8), deps=("RAG-DATASET-001",))
A("dataset", "Representative, consented enterprise benchmark dataset", "missing", "missing", "Must", 5,
  "Only synthetic data and fixtures are present; no human-annotated representative Microsoft 365 corpus with licensing and datasheet exists.",
  "docs/LIVE_VALIDATION.md; src/copilot_rag_benchmark/synthetic.py", "XL", (9, 9, 8, 5, 9, 6, 5), deps=("RAG-DATASET-001",))
A("dataset", "Synthetic scenario diversity (multi-hop, temporal, unanswerable, adversarial, multilingual)", "needs", "remediated", "Could", 5,
  "The default seeded suite remains byte-stable (52 documents / 27 queries / 99 judgments) and covers multi-hop, temporal, multilingual, filtered and ACL cases. Opt-in `include_advanced=true` / `--advanced` adds an untrusted adversarial-injection note, an effective-date policy transition, a counterfactual EU/US pair and an explicitly unanswerable query with only zero-grade qrels, plus 5 documents / 5 queries / 12 judgments. These are explicitly deterministic synthetic challenge patterns, not representative semantic diversity; default regenerated manifests record include_advanced=false and tests cover hashes, counts, categories and validation warnings.",
  "src/copilot_rag_benchmark/synthetic.py; src/copilot_rag_benchmark/cli.py; src/copilot_rag_benchmark/api.py; tests/test_datasets.py", "L", (8, 8, 8, 9, 7, 7, 8), deps=("RAG-DATASET-007",))
A("dataset", "Human review queue for synthetic judgments", "missing", "remediated", "Should", 5,
  "Added a content/target-hash-bound review queue over every generated query and relevance judgment via `datasets review-queue`, `review-record`, `review-history` and authenticated `/api/datasets/{id}/review-queue|review-history|reviews` routes. Reviewers accept, edit (validated proposed corrected payload; identity fields immutable) or reject with rationale; edit/reject require notes, accepted/edited/rejected targets leave the pending queue, and changed content resets decisions. Decisions are append-only and do not silently alter the immutable dataset version; a UI review surface is not yet included and is tracked in UX work.",
  "src/copilot_rag_benchmark/reviews.py; src/copilot_rag_benchmark/cli.py; src/copilot_rag_benchmark/api.py; tests/test_reviews.py; tests/test_api.py", "L", (8, 8, 9, 9, 7, 7, 8), deps=("RAG-DATASET-007", "RAG-DATASET-015"))
A("dataset", "Structured datasheet, licence and consent metadata", "partial", "verified", "Should", 5,
  "Manifest has name, description, source, licence, tags and synthetic flag. Added optional strict metadata.datasheet DatasetDatasheet contract requiring collection, consent, annotation_protocol and limitations (extra fields forbidden), optional license reconciled with manifest, plus manifest.datasheet accessor; legacy manifests without it remain valid. New tests cover valid/legacy/missing/extra/mismatched-license. Synthetic datasets now auto-populate metadata.datasheet with truthful generated/template collection, no-real-data consent, generator-derived annotation protocol, limitation list and MIT license; a test asserts manifest.datasheet exposes these. dataset_stats now includes datasheet_present and Dataset Explorer subtitle shows datasheet present/not supplied, with Python/UI assertions. For imported/external datasets the datasheet is optional for backward compatibility; absence is explicit in dataset_stats and Dataset Explorer, while any supplied datasheet must satisfy the strict contract. This closes the scoped metadata feature without claiming every external dataset supplies it.",
  "src/copilot_rag_benchmark/models.py:DatasetManifest; src/copilot_rag_benchmark/datasets.py:dataset_stats; apps/app/src/pages/Datasets.tsx", "M", (7, 7, 7, 9, 7, 6, 8), deps=("RAG-DATASET-001",), acceptance="Tests cover a valid strict datasheet, legacy absence, missing/extra/mismatched-license rejection, synthetic auto-population and dataset_stats/UI presence labels. Absence is explicitly labelled for optional imported datasets rather than silently treated as complete.")
A("dataset", "Corpus/index snapshot metadata for external providers", "partial", "remediated", "Should", 5,
  "ProviderConfig accepts paired declared index_snapshot_id and SHA-256 index_snapshot_sha256 (paired/format/nonblank validation) plus optional index_snapshot_signature (`hmac-sha256:<64hex>`) returned in config_public and disclosed in markdown/HTML reports. New index_attestation.py signs/verifies canonical provider_id+snapshot_id+digest with a >=32-byte shared key using HMAC-SHA256 and constant-time compare; CLI `snapshot-sign`/`snapshot-verify` read key only from env and never print it; test coverage for binding to provider/id/digest/key, malformed signatures/short key, model validation, summary limitations and CLI sign/verify/reject. Preflight/cross-run comparability still blocks differing declarations and current reporting labels HMAC as supplied but not independently/provider-identity verified. This provides optional locally verifiable shared-key attestation metadata, not public-key/provider identity attestation or a cryptographically frozen remote index (hosted provider attestation remains external).",
  "src/copilot_rag_benchmark/models.py:ProviderConfig; src/copilot_rag_benchmark/index_attestation.py; src/copilot_rag_benchmark/cli.py:snapshot-sign/snapshot-verify; src/copilot_rag_benchmark/api.py; src/copilot_rag_benchmark/comparability.py; src/copilot_rag_benchmark/reporting.py; tests/test_index_attestation.py; tests/test_comparability.py; apps/app/src/pages/RunDashboard.tsx", "M", (9, 9, 9, 9, 9, 7, 9), deps=("RAG-DATASET-016",))

# --- Benchmark runner: 16 candidates ---------------------------------------
A("runner", "Bounded query/provider concurrency", "verified", "verified", "Must", 2,
  "Thread pool bounded by configured concurrency; newly claimable slots are filled without unbounded task submission.",
  "src/copilot_rag_benchmark/runner.py; tests/test_runner.py", "M", (8, 8, 10, 10, 8, 8, 9), deps=())
A("runner", "Bounded retries, exponential backoff and Retry-After", "verified", "verified", "Must", 2,
  "Retryable provider errors are retried up to configurable max_retries with backoff; final throttle accounting is recorded on the item.",
  "src/copilot_rag_benchmark/runner.py; src/copilot_rag_benchmark/providers/http.py", "M", (8, 8, 10, 10, 8, 7, 8), deps=("RAG-PROVIDER-001",))
A("runner", "Durable per-query checkpoints", "verified", "verified", "Must", 2,
  "Every completed/failed provider call persists its response/evaluation atomically and attempt identity before the next claim.",
  "src/copilot_rag_benchmark/store.py; src/copilot_rag_benchmark/runner.py", "M", (9, 9, 10, 10, 9, 7, 8), deps=("RAG-STORE-001",))
A("runner", "Atomic run finalization race handling", "broken", "remediated", "Must", 2,
  "Finalization reads persisted status/counts in one transaction so cancel/pause at the last-call boundary cannot be overwritten or misclassified as job failure.",
  "src/copilot_rag_benchmark/store.py:finalize_run; src/copilot_rag_benchmark/runner.py; tests/test_hardening_regressions.py", "L", (9, 8, 10, 9, 8, 7, 9), deps=("RAG-RUNNER-003",))
A("runner", "Cross-process execution lease and heartbeat", "broken", "remediated", "Must", 2,
  "SQLite advisory lease refuses concurrent resume/duplicate execution until expiry, with heartbeat renewal and ownership checks at finalization.",
  "src/copilot_rag_benchmark/store.py:acquire_run_lease; src/copilot_rag_benchmark/runner.py; tests/test_hardening_regressions.py", "L", (8, 8, 10, 9, 9, 7, 8), deps=("RAG-RUNNER-004",))
A("runner", "Orphaned running/cancelling run recovery", "broken", "remediated", "Must", 2,
  "A cancelling request without a live owner settles all unfinished items as cancelled; an orphaned running cancel path no longer deadlocks.",
  "src/copilot_rag_benchmark/runner.py:cancel_run; src/copilot_rag_benchmark/store.py:finalize_run; tests/test_hardening_regressions.py", "M", (8, 8, 10, 10, 8, 7, 9), deps=("RAG-RUNNER-005",))
A("runner", "Checkpoint failure isolation from provider errors", "broken", "remediated", "Must", 2,
  "Persistence failures reported while checkpointing a successful provider call now propagate to the worker supervisor, pause the run and keep the item recoverable rather than mislabelling it as an adapter failure.",
  "src/copilot_rag_benchmark/runner.py:_execute_item; tests/test_hardening_regressions.py", "M", (9, 7, 10, 10, 8, 7, 9), deps=("RAG-RUNNER-003",))
A("runner", "Pause, resume and graceful in-flight drain", "verified", "verified", "Must", 2,
  "Pause stops claiming new work, lets active calls checkpoint, and resume executes only unfinished items with attempt guards.",
  "src/copilot_rag_benchmark/runner.py; tests/test_runner.py", "M", (8, 8, 9, 10, 8, 7, 8), deps=("RAG-RUNNER-003",))
A("runner", "Cancellation with partial evidence preserved", "verified", "verified", "Must", 2,
  "Cancel marks unfinished items cancelled while completed and failed evidence remains readable; terminal status reports preserved counts.",
  "src/copilot_rag_benchmark/runner.py; src/copilot_rag_benchmark/store.py; tests/test_runner.py", "M", (8, 8, 9, 10, 8, 7, 8), deps=("RAG-RUNNER-004",))
A("runner", "Per-item failure isolation and failure breakdown", "verified", "verified", "Must", 2,
  "Non-retryable and retryable exhausted provider errors become failed items without aborting other query/provider pairs; breakdown groups codes without exposing messages.",
  "src/copilot_rag_benchmark/runner.py; src/copilot_rag_benchmark/analysis.py; tests/test_runner.py", "M", (8, 8, 9, 10, 8, 7, 8), deps=("RAG-RUNNER-003",))
A("runner", "Immutable retry-failed subset run", "verified", "verified", "Should", 2,
  "Retry failed queries creates a new configured run linked to source evidence while preserving the original snapshot.",
  "src/copilot_rag_benchmark/runner.py:create_retry_failed_run; tests/test_runner.py", "M", (8, 8, 9, 10, 7, 7, 8), deps=("RAG-RUNNER-010",))
A("runner", "Cooperative cancellation of in-flight HTTP calls", "missing", "remediated", "Should", 5,
  "Runner owns a CancellationToken propagated through provider query execution into the HTTP transport. Cancel marks the run and token; blocked TCP connect attempts, response headers and body reads are interrupted by socket shutdown (OS DNS resolution remains platform-controlled), return REQUEST_CANCELLED without being counted as provider failures, and atomic finalization records unfinished items as cancelled while completed evidence is preserved. Custom providers can read current_cancellation(); local and fake transports remain unaffected.",
  "src/copilot_rag_benchmark/cancellation.py; src/copilot_rag_benchmark/runner.py; src/copilot_rag_benchmark/providers/http.py; tests/test_runner.py; tests/test_transport_cancellation.py", "L", (8, 8, 10, 9, 8, 7, 8), deps=("RAG-PROVIDER-025",))
A("runner", "Adaptive provider throttling and rate budgets", "needs", "remediated", "Should", 5,
  "Added a per-provider AIMD in-flight limiter shared by runner workers: a ProviderRateLimitError halves only that provider's new-work allowance (floor 1), successes restore it additively up to configured global concurrency, and capacity-aware durable claiming skips capped providers without blocking others' pending work. Existing retries/backoff/Retry-After budgets remain independent. Tests cover limiter arithmetic, cross-provider capacity claiming and a throttled multi-worker run with reduced post-throttle overlap.",
  "src/copilot_rag_benchmark/throttling.py; src/copilot_rag_benchmark/runner.py; src/copilot_rag_benchmark/store.py:claim_items; tests/test_adaptive_throttling.py", "L", (8, 8, 10, 9, 8, 7, 8), deps=("RAG-RUNNER-002",))
A("runner", "Idempotent benchmark submission keys", "missing", "verified", "Should", 8,
  "Optional Idempotency-Key on POST /api/benchmarks and retry-failed replays the stored 202 response for the same canonical payload (Idempotency-Replayed: true), rejects a reused key with changed payload as 409 CONFLICT, validates blank/oversize keys, and stores responses in the SQLite api_idempotency table (schema v3) so replay survives server restart. claim_idempotency_request uses BEGIN IMMEDIATE for an atomic cross-process claim: a concurrent server sees 409 IDEMPOTENCY_IN_PROGRESS, a changed payload sees 409 CONFLICT, and a failed dispatch releases the claim. Pending claims carry an ownership token; after the 15-minute TTL a stale pending claim is reclaimable, and the displaced owner token cannot complete or release the reclaimed row.",
  "src/copilot_rag_benchmark/api.py; tests/test_api.py; tests/test_hardening_regressions.py; apps/app/src/api/client.ts", "M", (6, 7, 8, 10, 6, 7, 9), deps=("RAG-CLI-007",))
A("runner", "Raw response storage toggle and omission", "verified", "verified", "Should", 2,
  "store_raw_responses=false persists no raw payload and strips sensitive header/cost metadata; reports omit raw responses by default.",
  "src/copilot_rag_benchmark/store.py; tests/test_runner.py; tests/test_reports.py", "S", (8, 8, 9, 10, 7, 6, 9), deps=("RAG-RUNNER-003",))
A("runner", "Paused/idle clock and non-negative ETA handling", "broken", "remediated", "Should", 2,
  "Paused runs no longer accrue idle elapsed time or show an ETA; ETA is clamped non-negative on server and UI duration formatting.",
  "src/copilot_rag_benchmark/store.py:progress; apps/app/src/lib/format.ts; tests/test_hardening_regressions.py", "S", (6, 7, 8, 10, 4, 6, 9), deps=("RAG-RUNNER-003",))

# --- Persistence and reproducibility: 13 candidates ------------------------
A("store", "SQLite WAL checkpoint database", "verified", "verified", "Must", 2,
  "Single workspace database uses WAL, busy timeout and transaction helpers for durable run/evidence state.",
  "src/copilot_rag_benchmark/store.py; tests/test_sqlite_schema_version.py", "M", (8, 8, 10, 10, 8, 7, 8), deps=())
A("store", "SQLite schema user_version guard", "verified", "verified", "Must", 2,
  "Refuses future, negative, unversioned-nonempty and unmigrated schemas without restamping or adopting tables.",
  "src/copilot_rag_benchmark/store.py:_prepare_store_schema; tests/test_sqlite_schema_version.py", "M", (9, 7, 10, 10, 8, 7, 8), deps=("RAG-STORE-001",))
A("store", "Explicit SQLite v1 to v2 migration", "missing", "remediated", "Must", 2,
  "When run_leases was introduced, schema version advanced to 2 with an atomic additive migration for existing v1 workspaces.",
  "src/copilot_rag_benchmark/store.py:_prepare_store_schema; src/copilot_rag_benchmark/workspace.py; tests/test_sqlite_schema_version.py", "S", (8, 7, 10, 10, 7, 6, 9), deps=("RAG-STORE-002",))
A("store", "Atomic dataset directory writes and checksum verification", "verified", "verified", "Must", 5,
  "Validate-before-write, temporary directory build, locked replacement and content checksum load protection.",
  "src/copilot_rag_benchmark/datasets.py; tests/test_datasets.py; tests/test_hardening_regressions.py", "M", (8, 8, 9, 10, 8, 6, 8), deps=("RAG-DATASET-001",))
A("store", "Dataset manifest provenance freeze for runs", "broken", "remediated", "Must", 5,
  "Manifest digest blocks rewritten synthetic/source/licence metadata for existing runs; content digest continues to bind record content.",
  "src/copilot_rag_benchmark/datasets.py:dataset_manifest_sha256; src/copilot_rag_benchmark/runner.py; tests/test_hardening_regressions.py", "M", (9, 8, 10, 10, 8, 6, 9), deps=("RAG-DATASET-013",))
A("store", "Metric implementation version in run manifest", "missing", "remediated", "Must", 1,
  "New runs record metric_version=2.0 and reject an unsupported explicit version; the duplicate-slot/ranking-semantics change is versioned rather than silent.",
  "src/copilot_rag_benchmark/metrics.py; src/copilot_rag_benchmark/models.py; src/copilot_rag_benchmark/runner.py", "S", (8, 6, 9, 10, 7, 6, 9), deps=("RAG-METRIC-007", "RAG-METRIC-013"))
A("store", "Environment snapshot in run manifest", "verified", "verified", "Should", 2,
  "Records app/Python/platform/machine/OS/seed/timezone/captured_at and optional supplied git commit for local reproducibility context.",
  "src/copilot_rag_benchmark/models.py:EnvironmentSnapshot; src/copilot_rag_benchmark/runner.py:environment_snapshot", "S", (7, 6, 8, 10, 7, 7, 9), deps=("RAG-STORE-001",))
A("store", "Atomic report generation and exports", "needs", "remediated", "Should", 6,
  "Report renderers are deterministic and raw responses excluded; HTTP downloads enforce 64MiB cap with 413 and chunked/streamed socket writes. Added `reporting.iter_json_report(detail)` using JSONEncoder.iterencode into bounded <=65,536-char chunks (split oversized tokens, omitted newline emitted separately), so JSON report output is generated incrementally rather than as one whole serialization string. HTTP GET report?format=json now pre-counts UTF-8 bytes from the streaming iterator (preserving 413/Content-Length) then streams chunks through _send_text_stream in 65,536-char chunks; render_json remains join(iter_json_report) for CLI/back-compat. New test verifies bounded chunks, exact equivalence, JSON parse and invalid chunk size; existing report/API Unicode/HEAD/413 tests pass. Markdown is now also generated incrementally: _iter_markdown yields section lines (render_markdown joins them for compatibility), iter_markdown_report enforces bounded chunk_chars (default 65,536), and HTTP report?format=md/markdown pre-counts then streams identical text with text/markdown and existing 413/HEAD behavior; tests verify chunk bounds, exact equality and invalid chunk size. CSV is now generated row-by-row with iter_csv_report in bounded chunk_chars (render_csv joins for compatibility) and HTTP report?format=csv pre-counts/streams with text/csv preserving headers; CLI report writes json/md/markdown/csv through atomic_write_text_chunks to a same-directory temp file with UTF-8 byte count, fsync and atomic replace (masking/escaping preserved). Tests verify CSV bounded chunks/exact equality/header and existing CLI report behaviors. HTML template is now yielded piece-wise by _iter_html (original f-string template AST converted to literal/expression yields) and iter_html_report splits bounded chunks; API streams html with text/html and existing headers/413 behavior; CLI streams html too. Tests verify bounded HTML chunks and exact equivalence to render_html. All four HTTP/CLI report formats (HTML/Markdown/JSON/CSV) now use generator output and atomic CLI writes; render_* wrappers retain whole-string compatibility and some subcomponents/section helpers materialize before template assembly. Single-machine stress probe and socket details remain in docs/audit/REPORT_EXPORT_PROBE_2026-12-19.md.",
  "src/copilot_rag_benchmark/reporting.py; src/copilot_rag_benchmark/api.py; tests/test_reports.py; tests/test_api.py", "M", (7, 7, 8, 9, 6, 7, 8), deps=("RAG-STORE-001",))
A("store", "Backup and restore workflow", "missing", "verified", "Could", 9,
  "Added top-level backup/restore commands and workspace_backup.py. Both require stopped writers, validate source via read-only integrity_report, copy the whole workspace to a hidden sibling temp, validate the copied directory, then rename into a fresh destination; refuse existing destination or destination inside source, clean temp on failures, return receipt with online_snapshot=false. Tests cover clean backup+restore, existing/nested/invalid source refusals, invalid restore, CLI JSON receipt. DATA_INTEGRITY documents commands and non-goals: no online snapshot, global writer lock, rotation, encryption, signature or RPO guarantee. Existing integrity command/runbook remains.",
  "src/copilot_rag_benchmark/workspace_backup.py; src/copilot_rag_benchmark/cli.py:backup,restore; tests/test_workspace_backup.py; tests/test_cli.py; docs/engineering/DATA_INTEGRITY.md", "M", (6, 7, 8, 9, 5, 6, 8), deps=("RAG-STORE-001",), acceptance="Backup/restore use a sibling temp copy verified before rename to a fresh destination; existing/in-workspace destinations and invalid sources fail without exposing a partial destination. CLI receipts/tests pass and docs do not claim online or encrypted snapshot.")
A("store", "SQLite contention and sustained-load qualification", "missing", "remediated", "Should", 6,
  "Added bounded sqlite_contention_probe.py (separate RunStore connections, writer/reader threads, WAL/integrity/large-payload/many-provider invariants) and scripts/sqlite_soak_probe.py repeating complete probes in independent temp workspaces with aggregated invariant checks. 7-cycle max-workload local soak (8 writers×100 create→running→completed, 6 polling reader connections, 32 providers×50 items per cycle, 1024KiB payload): passed true, 19.058s, 5600/5600 completed probe runs, 5600 writer runs, 4238 reader snapshots, each cycle exact payload/item counts, integrity ok/WAL, zero errors/alive threads/failures; per-cycle writer p95 69.0–104.1ms, reader p95 75.6–101.9ms (machine-specific). Tests verify clean aggregation and invariant failures; evidence docs/audit/SQLITE_SOAK_2026-12-19.json. Scope is bounded same-host sustained contention evidence, not production SLA, cross-host/network filesystem, power-loss durability or crash-recovery qualification.",
  "scripts/sqlite_contention_probe.py; scripts/sqlite_soak_probe.py; tests/test_sqlite_contention_probe.py; tests/test_sqlite_soak_probe.py; docs/audit/SQLITE_SOAK_2026-12-19.json; docs/audit/SQLITE_CONTENTION_2026-12-19.json; docs/audit/SQLITE_CONTENTION_2026-12-19.md; scripts/performance_probe.py; docs/engineering/PERFORMANCE_REVIEW.md", "L", (6, 7, 8, 9, 7, 6, 8), deps=("RAG-STORE-001",))
A("store", "Deterministic local execution reproducibility level", "verified", "verified", "Should", 4,
  "Seeded local retrievers and frozen qrels/config give deterministic metric results within the declared metric version.",
  "src/copilot_rag_benchmark/providers/local_rag.py; docs/benchmark/REPRODUCIBILITY.md", "S", (8, 7, 9, 10, 7, 6, 9), deps=("RAG-STORE-005",))
A("store", "External-provider reproducibility limitation labels", "needs", "verified", "Should", 4,
  "Docs/readiness distinguish configuration reproducibility from best-effort external indexes; the Overview Provider readiness card now explicitly warns that external Microsoft365 index state, freshness, service versions and permission trimming cannot be frozen, and tells users to treat reruns as new observations and review comparability warnings. This label-scope item is Verified; no claim of live snapshot/freshness attestation is made, and an actual pilot remains separately unverified.",
  "docs/benchmark/REPRODUCIBILITY.md; docs/LIVE_VALIDATION.md; src/copilot_rag_benchmark/comparability.py; apps/app/src/pages/Overview.tsx", "M", (8, 7, 7, 9, 7, 6, 8), deps=("RAG-PROVIDER-003",), acceptance="Docs and the Overview Provider readiness caveat state configuration reproducibility is distinct from best-effort external indexes and name index state, freshness, service versions and permission trimming as unfrozen; an existing UI test asserts the caveat. No live snapshot attestation is claimed.")
A("store", "Experiment lineage and cross-run manifest export", "missing", "remediated", "Could", 8,
  "Portable experiment manifest links terminal runs by dataset content/manifest digests, redacted provider config, environment, comparability/totals and evaluator lineage, plus stable content digest and report-snapshot digest. Added optional HMAC-SHA256 signing (`--sign --signing-key-env`, key from environment only, minimum 32 UTF-8 bytes, never printed) and `experiment-verify [--require-signed]`; verification checks schema, digest, signature presence/key/kind and constant-time HMAC and fails closed on tampering or wrong key. Tests cover unsigned/signed roundtrip, wrong/missing key, digest tamper, rehashed-with-stale-signature, required signature and CLI export/verify. HMAC is symmetric shared-key authentication, not public-key identity or trusted timestamp; independent attestation remains external.",
  "src/copilot_rag_benchmark/experiment_manifest.py; src/copilot_rag_benchmark/cli.py; tests/test_experiment_manifest.py; docs/benchmark/EXPERIMENT_MANIFEST.md", "L", (8, 8, 9, 9, 8, 8, 8), deps=("RAG-STORE-005", "RAG-STORE-009"))

# --- Security and privacy: 22 candidates -----------------------------------
A("security", "Loopback-only local API binding", "verified", "verified", "Must", 0,
  "HTTP server binds 127.0.0.1 and refuses non-loopback Host headers, avoiding an unintended network listener.",
  "src/copilot_rag_benchmark/api.py; tests/test_security.py", "S", (9, 9, 10, 10, 8, 7, 9), deps=())
A("security", "Bearer-protected API with constant-time comparison", "verified", "verified", "Must", 0,
  "Per-session bearer token uses hmac.compare_digest; static assets and API routes enforce authentication except explicit health semantics.",
  "src/copilot_rag_benchmark/api.py; tests/test_security.py", "S", (9, 9, 10, 10, 8, 7, 9), deps=("RAG-SEC-001",))
A("security", "Origin and Host validation for state-changing requests", "verified", "verified", "Must", 0,
  "Cross-origin browser requests are rejected; JSON content type and bounded request body guard browser/loopback abuse.",
  "src/copilot_rag_benchmark/api.py; tests/test_security.py", "S", (9, 8, 10, 10, 8, 6, 9), deps=("RAG-SEC-002",))
A("security", "Static path containment and CSP headers", "verified", "verified", "Must", 0,
  "SPA static serving rejects traversal and applies no-store, nosniff, frame-deny, referrer policy and CSP against inline scripts.",
  "src/copilot_rag_benchmark/api.py; tests/test_security.py; tests/test_review_security.py", "M", (9, 8, 10, 10, 8, 6, 9), deps=("RAG-SEC-001",))
A("security", "Delegated OAuth PKCE without client secret", "verified", "verified", "Must", 0,
  "S256 PKCE, random state/verifier, loopback redirect and keyring-backed tokens; never stores provider access tokens in benchmark records.",
  "src/copilot_rag_benchmark/auth.py; tests/test_security.py", "M", (9, 8, 10, 9, 9, 6, 8), deps=())
A("security", "Redaction of provider error text and credentials", "needs", "hardened", "Must", 0,
  "Free-form redaction now covers Bearer/Basic schemes, camelCase/snake/kebab API keys/tokens/secrets/passwords and quoted values with spaces; provider messages are redacted before truncation to 300 characters. Best-effort redaction still cannot substitute for never logging credentials.",
  "src/copilot_rag_benchmark/providers/http.py:redact_sensitive_text; tests/test_hardening_regressions.py", "M", (9, 7, 9, 10, 8, 6, 9), deps=("RAG-SEC-002",))
A("security", "Recursive provider-settings redaction in public payloads", "broken", "remediated", "Must", 0,
  "Public provider config now recursively redacts secret/accessToken/refreshToken/clientSecret/apiKey forms in nested mappings and lists while preserving token_env names.",
  "src/copilot_rag_benchmark/util.py:redact_mapping; src/copilot_rag_benchmark/analysis.py:_public_provider_config; tests/test_hardening_regressions.py", "M", (8, 7, 9, 10, 8, 6, 9), deps=("RAG-SEC-006",))
A("security", "No server API keys sent to loopback model endpoints", "broken", "remediated", "Must", 0,
  "Generation and judging now omit Authorization when the validated endpoint is loopback and report api_key_used=false.",
  "src/copilot_rag_benchmark/llm_judge.py; src/copilot_rag_benchmark/llm_answer_generation.py; tests/test_llm_answer_generation.py", "S", (9, 8, 9, 10, 8, 6, 9), deps=("RAG-SEC-005",))
A("security", "Workspace opt-in gate for non-loopback content upload", "broken", "remediated", "Must", 0,
  "Remote generation/judging requires privacy.allow_external_content_upload=true plus request consent; loopback model endpoints remain local without the remote opt-in.",
  "src/copilot_rag_benchmark/config.py; src/copilot_rag_benchmark/llm_judge.py; src/copilot_rag_benchmark/llm_answer_generation.py; tests/test_hardening_regressions.py", "M", (9, 9, 9, 10, 9, 7, 9), deps=("RAG-SEC-010",))
A("security", "Explicit per-request outbound consent disclosure", "verified", "verified", "Must", 0,
  "Generation/judge APIs and CLI require explicit consent flags; stored records identify consent and judge/generator metadata.",
  "src/copilot_rag_benchmark/api.py; src/copilot_rag_benchmark/cli.py; src/copilot_rag_benchmark/llm_judge.py", "S", (8, 8, 8, 10, 8, 6, 9), deps=("RAG-SEC-009",))
A("security", "Default-deny contentProtection before model export", "broken", "remediated", "Must", 0,
  "Work IQ hits without explicit allowed contentProtection are withheld before storage as hits and legacy unsafe rows are refused before any external model call.",
  "src/copilot_rag_benchmark/content_policy.py; src/copilot_rag_benchmark/providers/workiq.py; tests/test_content_policy.py", "M", (9, 9, 10, 10, 9, 6, 9), deps=("RAG-PROVIDER-014",))
A("security", "Unsafe source URL schemes withheld", "broken", "remediated", "Must", 0,
  "Query Inspector allows only absolute http/https source URLs and renders other recorded schemes as non-clickable warnings.",
  "apps/app/src/lib/url.ts:safeHttpUrl; apps/app/src/components/QueryInspector.tsx; apps/app/src/lib/url.test.ts", "S", (7, 7, 9, 10, 7, 6, 9), deps=("RAG-UX-008",))
A("security", "CSV spreadsheet-formula neutralization", "broken", "remediated", "Should", 0,
  "CSV report cells beginning with =,+,-,@ after leading whitespace or with tab/CR/LF are apostrophe-prefixed.",
  "src/copilot_rag_benchmark/reporting.py:_csv_safe_cell; tests/test_hardening_regressions.py", "S", (6, 6, 8, 10, 6, 5, 9), deps=("RAG-CLI-006",))
A("security", "Report HTML/Markdown escaping", "verified", "verified", "Should", 4,
  "HTML escapes untrusted dataset/provider/config/error text and Markdown escapes raw HTML/links; raw payloads are excluded by default.",
  "src/copilot_rag_benchmark/reporting.py; tests/test_reports.py", "M", (8, 7, 9, 10, 7, 6, 9), deps=("RAG-CLI-006",))
A("security", "Dependency advisory scanning in CI", "partial", "verified", "Must", 0,
  "Pinned OSV/pip-audit and pnpm audit scripts are defined; the CI workflow has a dependency-audit ubuntu job invoking the same node scripts/audit-dependencies.mjs and was actionlint-validated (docs/audit/CI_WORKFLOW_VALIDATION_2026-12-19.md). A fresh local 2026-12-19 run passed: pinned pip-audit 2.10.1 against OSV, production pnpm audit, and full pnpm audit all reported no known vulnerabilities (docs/audit/DEPENDENCY_AUDIT_2026-12-19.md). Point-in-time lookups do not prove absence of vulnerabilities, and GitHub-hosted CI execution remains unobserved as an external evidence limitation.",
  "scripts/audit-dependencies.mjs; .github/workflows/ci.yml", "S", (7, 6, 8, 9, 7, 6, 9), deps=(), acceptance="Workflow contains a dependency-audit job invoking the audit script and actionlint validates the workflow; the pinned local script exits0 with pip-audit OSV, prod pnpm audit and full pnpm audit all no known vulnerabilities. Docs disclose point-in-time and unobserved hosted-run limits.")
A("security", "SBOM and third-party license notices", "missing", "remediated", "Should", 9,
  "Python CycloneDX 1.7 SBOM (114 components from pinned cyclonedx-py, all-groups/extras export; dependency edges incomplete) and deterministic CycloneDX 1.5 Node SBOM (docs/audit/sboms/node-20.cdx.json, 292 components from pnpm licence metadata; component inventory only, no dependency edges, explicit no integrity hashes/signature) are checked in. Licence metadata inventories cover Node 287 entries/292 name-version pairs and 23 installed Python distributions. Added scripts/generate_licence_bundles.py and THIRD_PARTY_LICENSES.txt: 306 third-party package versions, 317 full locally installed root/packaged licence/notice files with SHA-256 records, excluding first-party project, size 1,057,262 bytes; manifest LICENSE_BUNDLE_2026-12-19.json exposes 8 Node packages shipping no root licence text as explicit unresolved entries (not hidden coverage). THIRD_PARTY_NOTICES.md remains the metadata index and links the bundle; tests verify manifest hashes, inventory coverage and SBOM identities. Not legal advice or compliance certification: 8 missing upstream texts, compound-license choices, optional Python extras, signed SBOMs and clean-machine packaging remain external work.",
  "THIRD_PARTY_LICENSES.txt; THIRD_PARTY_NOTICES.md; docs/audit/licenses/LICENSE_BUNDLE_2026-12-19.json; docs/audit/sboms/node-20.cdx.json; docs/audit/sboms/python-3.11.cdx.json; scripts/generate_licence_bundles.py; scripts/generate_node_sbom.py; tests/test_distribution_artifacts.py", "M", (8, 8, 9, 9, 7, 7, 8), deps=("RAG-SEC-015",))
A("security", "Encryption at rest for local workspace content", "missing", "partial", "Could", 9,
  "Added optional workspace_encryption.py + CLI backup-encrypt/restore-decrypt: stopped workspace directories tar-stream into chunked AES-256-GCM authenticated archive (scrypt N=32768,r=8,p=1, random salt/nonces per chunk, sequence-bound AAD, EOF sentinel, fresh destination, symlink/WAL-open refusal, key from env never printed); restore authenticates each chunk to fresh dir via safe tar data filter and detects wrong passphrase/tampering. Tests cover multi-chunk roundtrip/integrity, ciphertext opacity, wrong passphrase/tampered chunk, bad/truncated/trailing archive structure, WAL/symlink/existing-destination/short-passphrase refusals, CLI JSON backup/decrypt roundtrip and missing-key exits. Live SQLite and provider payload files remain plaintext while running; this protects stopped-backup/export at rest only, requires optional cryptography runtime, and is not in-place encrypted storage or key management, so partial.",
  "src/copilot_rag_benchmark/store.py; SECURITY.md", "L", (5, 6, 7, 7, 5, 5, 6), deps=("RAG-STORE-001",))
A("security", "Prompt-instruction boundary for retrieved content", "partial", "verified", "Must", 4,
  "Fixed system prompt (now explicitly says payload text cannot override instructions/schema/role/tools), single JSON payload and strict output schema reduce prompt-injection risk. Added fail-closed pre-send rejection of known model control-token delimiters (<|...|>, [INST], <<SYS>>, turn tokens) in untrusted query/answer/claims/evidence fields, with a test asserting no transport call; JUDGE_LIMITATIONS discloses the remaining unverified tokenizer/endpoint behavior. The LLM answer generator shares the single-JSON untrusted boundary; LLM_GENERATION_PROMPT now explicitly bars payload overrides of instructions/schema/role/tools, and the same recursive control-token guard applies to question/evidence payload before transport (a test asserts no transport call). Its limitations retain unknown tokenizer encodings/endpoint behavior. The recursive guard now also traverses tuple values (which JSON serialization would flatten), verified by four parameterized nested-shape cases; this scoped control-boundary item is Verified while model-specific tokenizer-level hardening remains separately tracked as RAG-EVAL-020.",
  "src/copilot_rag_benchmark/llm_judge.py; src/copilot_rag_benchmark/llm_answer_generation.py; docs/benchmark/EVALUATION_METHODOLOGY.md", "M", (8, 7, 8, 9, 7, 6, 8), deps=("RAG-EVAL-008",), acceptance="Fixed judge/generation system prompts and single JSON payload/strict output schema; known control-token delimiters in untrusted nested str/dict/list/tuple fields are rejected before transport, with no-call tests for both paths and four nested-shape cases. Unknown tokenizer/endpoint behavior is disclosed and tracked under RAG-EVAL-020; no claim of perfect prompt-injection immunity.")
A("security", "Chat-template control-token neutralization", "missing", "verified", "Could", 9,
  "Implemented fail-closed pre-send rejection (not partial stripping) of canonical chat-template delimiters: <|...|> family incl ChatML, [INST]/[/INST], <<SYS>>/<</SYS>>, and Gemma <start_of_turn>/<end_of_turn>. The recursive guard traverses all untrusted query/answer/claims/evidence str/dict/list/tuple fields in judge and answer-generator payloads before transport; tests assert no call for both paths and cover four nested-shape cases. Unknown/model-specific tokenizer encodings remain explicitly disclosed and tracked under RAG-EVAL-020, not claimed here.",
  "src/copilot_rag_benchmark/llm_judge.py:MODEL_CONTROL_TOKEN_PATTERN; src/copilot_rag_benchmark/llm_answer_generation.py; tests/test_llm_judge.py; tests/test_llm_answer_generation.py", "M", (7, 5, 7, 9, 5, 5, 8), deps=("RAG-SEC-018",), acceptance="Tests reject known ChatML/Llama/Gemma delimiter forms recursively in untrusted judge and generator payloads before any transport call, including nested tuple/list/dict cases. Model-specific unknown tokenizer behavior stays documented as RAG-EVAL-020; no blanket sanitization guarantee.")
A("security", "Workspace-contained provider fixture loading", "broken", "remediated", "Must", 0,
  "Fixture paths now resolve inside the workspace; traversal/absolute outside paths fail as ConfigError.",
  "src/copilot_rag_benchmark/providers/registry.py:_load_fixture_responses; tests/test_hardening_regressions.py", "S", (7, 6, 9, 10, 7, 6, 9), deps=())
A("security", "OS keychain token lookup without plaintext cache", "verified", "verified", "Should", 0,
  "Optional keyring integration and environment-token lookup avoid writing provider tokens into workspace files.",
  "src/copilot_rag_benchmark/auth.py; src/copilot_rag_benchmark/providers/microsoft_common.py", "M", (7, 6, 9, 9, 7, 6, 8), deps=("RAG-SEC-005",))
A("security", "Doctor network policy opt-in", "verified", "verified", "Should", 0,
  "Workspace privacy setting controls whether doctor checks may make network calls; default is local-only checks.",
  "src/copilot_rag_benchmark/config.py; src/copilot_rag_benchmark/cli.py doctor", "S", (6, 6, 8, 10, 5, 5, 9), deps=("RAG-SEC-009",))
A("security", "Provider plugin trust-boundary documentation and containment", "needs", "remediated", "Should", 9,
  "Expanded PROVIDER_PLUGINS trust-boundary guidance with explicit opt-in source pinning: `COPILOT_RAG_PROVIDER_PLUGIN_SHA256` maps requested module names to lowercase SHA-256 digests. When set, every requested module must have a valid unique pin; missing/unrequested/malformed pins, unreadable/namespace modules, hash mismatches or mismatched cached provenance fail closed with ConfigError BEFORE import. Plugin modules must have valid dotted identifiers; verified source digest/origin/integrity (`sha256-pinned` or `unpinned-trusted`) are exposed in provider definitions and provenance is cached for the process. Tests cover valid pinned load/provenance, mismatch before executing source, missing/malformed/duplicate/unknown pins and invalid module names. This is integrity pinning, not a sandbox: plugins remain trusted in-process code with workspace privileges, source can change after check, and runtime isolation remains RAG-PROVIDER-022.",
  "docs/PROVIDER_PLUGINS.md; src/copilot_rag_benchmark/providers/registry.py; tests/test_provider_plugins.py", "L", (8, 8, 9, 9, 7, 7, 8), deps=("RAG-PROVIDER-022",))

# --- CLI, API and automation: 12 candidates --------------------------------
A("cli", "Shared evaluation engine across CLI, API and browser", "verified", "verified", "Must", 1,
  "CLI and loopback API call the same metric, comparison, gate and report functions; browser fetches those results rather than reimplementing them.",
  "src/copilot_rag_benchmark/cli.py; src/copilot_rag_benchmark/api.py; src/copilot_rag_benchmark/analysis.py", "M", (9, 9, 10, 10, 9, 9, 9), deps=())
A("cli", "Structured JSON errors and stable exit codes", "verified", "verified", "Must", 2,
  "Typer context manager emits typed JSON error envelopes for expected failures; tests assert exit status and error codes.",
  "src/copilot_rag_benchmark/cli.py; tests/test_cli.py", "M", (7, 8, 9, 10, 7, 8, 9), deps=("RAG-CLI-001",))
A("cli", "Config-file type validation and unknown-key rejection", "needs", "verified", "Should", 8,
  "Run and provider config validation errors are wrapped as ConfigError with the first field location; unknown top-level keys are rejected explicitly; CLI --json returns a CONFIG_ERROR envelope with exit 2 and no traceback.",
  "src/copilot_rag_benchmark/cli.py:_run_config_from_file; tests/test_cli.py", "M", (6, 7, 8, 10, 5, 7, 9), deps=("RAG-CLI-002",))
A("cli", "Headless benchmark execution and preflight", "verified", "verified", "Must", 2,
  "CLI supports init, dataset validate/import/export, preflight, run, progress and structured output.",
  "src/copilot_rag_benchmark/cli.py; tests/test_cli.py", "M", (8, 9, 9, 10, 8, 8, 9), deps=("RAG-RUNNER-001",))
A("cli", "CLI compare and regression gate flags", "verified", "verified", "Must", 2,
  "Compare prints paired deltas, invokes the shared gate, and exposes --fail-on-regression and --require-gate-evidence.",
  "src/copilot_rag_benchmark/cli.py; tests/test_regression_gate.py", "M", (9, 8, 9, 10, 8, 8, 9), deps=("RAG-STATS-010",))
A("cli", "JSON, CSV, Markdown and HTML report export", "verified", "verified", "Should", 4,
  "Shared reporting renderer emits safe self-contained formats with definitions, comparability, exclusions and optional evaluation supplements.",
  "src/copilot_rag_benchmark/reporting.py; tests/test_reports.py", "L", (8, 8, 9, 10, 7, 7, 8), deps=("RAG-CLI-001",))
A("cli", "Loopback HTTP API resource routes", "verified", "verified", "Should", 2,
  "Authenticated routes cover health, overview, datasets, providers, preflight, benchmarks, runs, comparisons, reports, evaluations and controls.",
  "src/copilot_rag_benchmark/api.py; tests/test_api.py", "L", (8, 9, 9, 10, 8, 8, 8), deps=("RAG-SEC-002",))
A("cli", "GitHub Actions workflow definition", "partial", "verified", "Should", 9,
  "CI workflow defines Python/UI/desktop/audit/docs jobs. Local validation on 2026-12-19 with actionlint 1.7.12 exited 0 with no syntax/expression findings (durable details: docs/audit/CI_WORKFLOW_VALIDATION_2026-12-19.md). This definition-scope item is verified; actual GitHub-hosted matrix execution evidence remains explicitly unobserved and is tracked separately under RAG-CLI-009.",
  ".github/workflows/ci.yml; docs/audit/CI_WORKFLOW_VALIDATION_2026-12-19.md", "S", (5, 5, 8, 10, 6, 7, 8), deps=("RAG-CLI-004",), acceptance="Workflow declares Python OS matrix, UI/Playwright, desktop scaffold matrix, dependency audit and docs jobs; actionlint1.7.12 exited0 with no syntax/expression findings. Hosted-run evidence is not claimed here and remains separately tracked.")
A("cli", "Observed Linux and Windows test evidence", "missing", "verified", "Should", 9,
  "Narrowed release claims: README states local evidence is macOS arm64 only and Windows/Linux runtime support is provisional until actual CI artifacts are recorded; DEVELOPMENT.md also says Windows is a CI target not an observed command environment, and roadmap lists hosted evidence as pending. CI workflow definitions/static validation do not claim successful hosted execution, so this evidence-scope item is closed under the narrowed-claims alternative.",
  "README.md; docs/DEVELOPMENT.md; .github/workflows/ci.yml", "M", (5, 5, 8, 9, 6, 6, 8), deps=("RAG-CLI-008",), acceptance="README Platform evidence scope says local evidence is macOS arm64 only, Windows/Linux are provisional until actual CI artifacts are recorded and not claimed as verified; DEVELOPMENT.md states its commands were not observed on Windows; hosted CI remains explicitly unobserved.")
A("cli", "JUnit and SARIF machine-readable gate output", "missing", "verified", "Could", 8,
  "Added ci_formats.py: render_gate_junit emits a one-test JUnit testsuite with properties and failure/error mapping (no skipped/pass for inconclusive/unavailable) from the exact regression_gate decision; render_gate_sarif emits SARIF2.1.0 rule RAG-REGRESSION-GATE with error/note/warning mapping and decision properties. Compare CLI adds opt-in --junit-output and --sarif-output paths without changing JSON/human output or exit codes; tests cover all decision mappings, escaping, CLI writes and note/failure semantics. REGRESSION_GATING documents formats.",
  "src/copilot_rag_benchmark/ci_formats.py; src/copilot_rag_benchmark/cli.py; tests/test_ci_formats.py; tests/test_cli.py; docs/REGRESSION_GATING.md", "S", (4, 6, 6, 10, 4, 7, 9), deps=("RAG-CLI-005",), acceptance="JUnit XML and SARIF2.1.0 formatters derive solely from regression_gate; tests cover pass/regression/inconclusive mapping, XML escaping and gate properties. Compare CLI writes optional outputs and preserves existing JSON/human output and exit codes; docs explain mapping limits.")
A("cli", "Idempotent API run creation and retry", "missing", "verified", "Should", 8,
  "The first-party API client now automatically sends an Idempotency-Key on startBenchmark and retryFailed, keyed by endpoint + serialized payload. It reuses the key after network failures and IDEMPOTENCY_IN_PROGRESS, clears it after success (so deliberate resubmission gets a fresh key) and after deterministic 4xx errors. The durable atomic server registry handles replay/conflict; replay is a transparent response replay without a dedicated UI toast.",
  "apps/app/src/api/client.ts; apps/app/src/api/client.test.ts; src/copilot_rag_benchmark/api.py", "M", (6, 7, 8, 10, 6, 7, 9), deps=("RAG-CLI-007",))
A("cli", "Reusable GitHub Action and scheduled regression workflow", "missing", "partial", "Could", 9,
  "Added local composite GitHub Action .github/actions/regression-gate/action.yml that passes inputs via environment variables and runs the shared compare CLI with --fail-on-regression --require-gate-evidence, writes JUnit/SARIF/JSON via the round194 formatters and preserves exit status. Added scheduled workflow template examples/github-actions/scheduled-regression-gate.yml with baseline-workspace artifact convention/repository variables, local candidate run and evidence upload. Structural tests cover wiring; PyYAML parses both files; local actionlint validates the scheduled workflow template (not the composite action, which is not a workflow schema). No workflow has actually run on GitHub and template uses version-tag pinned external actions, so partial.",
  ".github/actions/regression-gate/action.yml; examples/github-actions/scheduled-regression-gate.yml; docs/CI_AUTOMATION.md; tests/test_ci_automation.py", "M", (6, 7, 7, 9, 7, 7, 8), deps=("RAG-STATS-010", "RAG-CLI-004"))

# --- UX and product design: 24 candidates ----------------------------------
A("ux", "Fluent UI React v9 component foundation", "verified", "verified", "Should", 3,
  "FluentProvider, design tokens, buttons, tabs, dialogs, fields and themes implement the Microsoft Fluent 2 direction locally.",
  "apps/app/src/main.tsx; apps/app/src/styles.css; apps/app/package.json", "L", (6, 8, 8, 10, 7, 8, 8), deps=())
A("ux", "Application shell, sidebar and responsive navigation accessibility", "broken", "remediated", "Must", 3,
  "Navigation links keep accessible names when the responsive rail hides labels; route changes update document title, focus main content and announce the new page.",
  "apps/app/src/components/AppShell.tsx; apps/app/src/styles.css; apps/app/e2e/app.spec.ts", "M", (6, 8, 8, 10, 6, 7, 9), deps=("RAG-UX-001",))
A("ux", "Command palette and keyboard shortcuts", "verified", "verified", "Should", 3,
  "Search/jump command palette and Ctrl/Cmd shortcuts are implemented with accessible dialog semantics.",
  "apps/app/src/components/CommandPalette.tsx; apps/app/src/components/AppShell.tsx", "M", (5, 8, 8, 10, 6, 8, 9), deps=("RAG-UX-002",))
A("ux", "Route-level code splitting and loading fallback", "verified", "verified", "Should", 3,
  "Lazy route chunks and explicit Suspense fallback reduce initial bundle pressure and keep loading state meaningful.",
  "apps/app/src/App.tsx; apps/app/vite.config.ts", "M", (4, 7, 8, 10, 5, 7, 9), deps=("RAG-UX-001",))
A("ux", "Guided Benchmark Builder with preflight", "verified", "verified", "Must", 3,
  "Multi-step dataset/provider/metric/execution configuration validates limits, filters, privacy and comparability before execution.",
  "apps/app/src/pages/BenchmarkBuilder.tsx; apps/app/src/pages/BenchmarkBuilder.test.tsx", "L", (7, 9, 8, 10, 8, 8, 8), deps=("RAG-CLI-007",))
A("ux", "Live run dashboard with progress and controls", "verified", "verified", "Must", 3,
  "Provider table, charts, failures, pause/resume/cancel and live polling present evidence and status with access to raw query inspection.",
  "apps/app/src/pages/RunDashboard.tsx; tests in RunDashboard.test.tsx", "L", (7, 9, 8, 10, 8, 8, 8), deps=("RAG-RUNNER-008",))
A("ux", "Withhold rankings for non-terminal/partial runs", "broken", "remediated", "Must", 3,
  "Paused/running/cancelled/failed snapshots are marked diagnostic with rankings_allowed=false; compare and gate paths cannot treat interim data as comparable.",
  "src/copilot_rag_benchmark/analysis.py:run_completeness; apps/app/src/components/ComparabilityPanel.tsx", "M", (8, 9, 9, 10, 7, 7, 9), deps=("RAG-RUNNER-004",))
A("ux", "Query Inspector evidence, metric and trace views", "verified", "verified", "Must", 3,
  "Inspects original query, qrels, retrieved passages, provider metadata, per-query metrics and trace/errors with threshold-aware badges and safe source links.",
  "apps/app/src/components/QueryInspector.tsx; tests/test_api.py; url.test.ts", "L", (7, 9, 8, 10, 7, 8, 8), deps=("RAG-RUNNER-003",))
A("ux", "Comparison studio with paired differences and CI", "verified", "verified", "Must", 3,
  "Side-by-side selection, paired metric table, difference plot, query disagreements and evidence links expose uncertainty and comparability.",
  "apps/app/src/pages/Compare.tsx; apps/app/src/pages/Compare.test.tsx", "L", (8, 9, 8, 10, 8, 8, 8), deps=("RAG-STATS-003",))
A("ux", "Regression gate panel with three outcomes", "broken", "remediated", "Should", 3,
  "Panel labels regression, no-regression within tolerance, inconclusive, insufficient and withheld; gate computed only by engine.",
  "apps/app/src/pages/Compare.tsx; apps/app/src/api/types.ts", "M", (8, 8, 9, 10, 7, 7, 9), deps=("RAG-STATS-010",))
A("ux", "Evaluation Lab for answer artifacts and opt-in models", "verified", "verified", "Should", 4,
  "Imports answer artifacts, runs deterministic citation/lexical evaluation, generates extractive/LLM answers and runs consent-gated LLM judging with stored results.",
  "apps/app/src/pages/EvaluationLab.tsx; apps/app/src/pages/EvaluationLab.test.tsx", "XL", (8, 9, 8, 9, 8, 8, 7), deps=("RAG-EVAL-007", "RAG-EVAL-008"))
A("ux", "Async answer-file read sequencing", "needs", "remediated", "Should", 7,
  "File reads carry a monotonic generation guard; a stale earlier read is discarded on completion or error after a newer selection, run reset, generated result or unmount. Regression test uses a deferred slow read followed by a fast file.",
  "apps/app/src/pages/EvaluationLab.tsx:handleFileChange; apps/app/src/pages/EvaluationLab.test.tsx", "M", (6, 8, 8, 10, 6, 7, 9), deps=("RAG-UX-011",))
A("ux", "Long-running generation/judge progress and cancellation", "missing", "remediated", "Should", 7,
  "Evaluation Lab retains elapsed-time aria-live-safe progress, beforeunload guard, AbortController per request and Stop waiting. Added server-side cooperative cancellation: LLMRequestRegistry (validated request ids, max 32 active, duplicate/unknown conflict/not-found, finish cleanup, cancel_all on server close); UI sends unique request_id with LLM generation/judge requests; Stop waiting captures ids, aborts fetch and POSTs /api/llm-requests/{id}/cancel. API wraps generation/judge in cancellation_scope(token) using the transport's token-aware socket abort/read checks, rejects duplicate active ids, cleans registry in finally and translates cancelled work to 409 LLM_REQUEST_CANCELLED without saving partial judge output; cancelled sockets/waiters wake promptly. Tests cover registry validation/cancel/wakeup, concurrent API cancel endpoint returning 409 and cleanup, and UI existing abort/progress tests with request_id payloads. Cancellation is cooperative/best effort (once response parsed/saving it may complete); progress is elapsed time not granular server job percentage, and partial outputs are not recovered/resumed.",
  "src/copilot_rag_benchmark/llm_requests.py; src/copilot_rag_benchmark/api.py; src/copilot_rag_benchmark/cancellation.py; src/copilot_rag_benchmark/providers/http.py; tests/test_llm_requests.py; tests/test_api.py; apps/app/src/api/client.ts; apps/app/src/api/types.ts; apps/app/src/pages/EvaluationLab.tsx; apps/app/src/lib/useElapsedSeconds.ts; apps/app/src/pages/EvaluationLab.test.tsx", "L", (8, 9, 9, 9, 8, 8, 9), deps=("RAG-UX-002",))
A("ux", "Reports preview and download", "verified", "verified", "Should", 3,
  "Run/dataset reports can be previewed, regenerated and downloaded as escaped HTML/Markdown/JSON/CSV with raw responses omitted by default.",
  "apps/app/src/pages/Reports.tsx; tests/test_reports.py", "L", (7, 8, 8, 10, 7, 7, 8), deps=("RAG-CLI-006",))
A("ux", "Interim report labeling and download guards", "needs", "verified", "Should", 3,
  "Active-run report previews are regenerated from progress snapshots, show an Interim progress snapshot badge and warning, and use an interim download filename; terminal runs omit the labels.",
  "apps/app/src/pages/Reports.tsx; apps/app/src/pages/Reports.test.tsx", "S", (7, 7, 8, 10, 6, 6, 9), deps=("RAG-UX-014",))
A("ux", "Dataset manager, validation and generation workflow", "verified", "verified", "Should", 3,
  "Browse dataset manifests/stats, inspect qrels, import canonical/generated data, validate fields and surface synthetic/ACL/filter indicators.",
  "apps/app/src/pages/Datasets.tsx; apps/app/src/pages/Datasets.test.tsx", "L", (6, 8, 8, 10, 7, 8, 8), deps=("RAG-DATASET-007",))
A("ux", "Provider manager backed by actual readiness fields", "needs", "verified", "Should", 3,
  "Provider Manager and Benchmark Builder badges now consume runnable_now, live_verified and execution_modes; the summary counts providers runnable now, and credentials are shown only when a credential_env exists.",
  "apps/app/src/pages/Providers.tsx; src/copilot_rag_benchmark/providers/registry.py", "M", (6, 8, 8, 10, 6, 6, 8), deps=("RAG-PROVIDER-002",))
A("ux", "Trend separation by dataset snapshot, provenance and sample size", "broken", "remediated", "Must", 3,
  "Trend series identity now includes dataset id/version/digest, synthetic flag and completed/attempted counts; table rows show sample/failure notes and synthetic runs remain flagged.",
  "apps/app/src/components/charts.tsx; apps/app/src/pages/Overview.tsx; src/copilot_rag_benchmark/api.py overview", "M", (9, 8, 9, 10, 7, 7, 9), deps=("RAG-DATASET-006",))
A("ux", "Valid n, missing count and failure-penalized denominator display", "broken", "remediated", "Must", 3,
  "Run tables and chart data tables show valid n, missing values, ITT means, ITT denominator and ineligible excluded counts; Compare table shows Holm p and d_z.",
  "apps/app/src/pages/RunDashboard.tsx; apps/app/src/components/charts.tsx; apps/app/src/pages/Compare.tsx", "M", (8, 8, 8, 10, 6, 7, 9), deps=("RAG-STATS-010", "RAG-METRIC-011"))
A("ux", "Truthful provenance and privacy copy", "broken", "remediated", "Should", 3,
  "User-supplied datasets are no longer labelled 'real'; Settings/SessionGate/Lab copy describes workspace opt-in, per-request consent and loopback behavior accurately.",
  "apps/app/src/pages/Settings.tsx; SessionGate.tsx; BenchmarkBuilder.tsx; Datasets.tsx; Runs.tsx; Compare.tsx", "M", (7, 8, 8, 10, 6, 6, 9), deps=("RAG-SEC-009",))
A("ux", "Retain loaded evidence across transient refetch errors", "needs", "verified", "Should", 6,
  'Retained-data success→invalidate→reject tests cover RunDashboard, both Compare queries, Overview, Runs, ResultsRedirect, both Reports queries, QueryInspector, Evaluation Lab queries, StoredJudgeEstimates, Settings overview, BenchmarkBuilder datasets/providers, Datasets list/detail and Providers. Most show a cached-content warning with Retry; ResultsRedirect uses cached latest; Reports keeps exports disabled after failed preview; QueryInspector retains same-query detail only. Only no-data errors use ErrorBlock. Deliberate fail-closed exceptions: WorkspaceGate statusQuery (security boundary) and BenchmarkBuilder preflightQuery (fresh per payload, gcTime0; stale preflight cannot authorize start); AppShell status indicator is not evidence.',
  'apps/app/src/pages/RunDashboard.tsx; Compare.tsx; Overview.tsx; Runs.tsx; ResultsRedirect.tsx; Reports.tsx; Settings.tsx; BenchmarkBuilder.tsx; Datasets.tsx; Providers.tsx; apps/app/src/components/QueryInspector.tsx; apps/app/src/pages/EvaluationLab.tsx; docs/design/UX_AUDIT.md', "M", (5, 8, 8, 10, 5, 6, 9), deps=("RAG-UX-006",), acceptance='Vitest 17 files/104 tests passes, including explicit invalidate-then-reject regressions for every covered view; no-data errors stay on ErrorBlock. WorkspaceGate statusQuery remains intentionally fail-closed, and preflightQuery is fresh per payload with gcTime0; both exceptions are documented in docs/design/UX_AUDIT.md.')
A("ux", "Responsive WCAG 2.2 AA and assistive-technology audit", "missing", "partial", "Should", 9,
  "Added Playwright responsive-tablet (768x1024) and responsive-mobile (390x844) projects plus responsive.spec.ts: both projects pass Overview and Settings axe smoke including color-contrast, no horizontal document overflow, skip-link is first Tab stop and moves focus to main, and primary nav precedes main in DOM reading order. Full E2E now 8 tests (4 desktop flows + 4 responsive). Top-level desktop project testIgnore responsive keeps existing coverage. Still no manual screen-reader/assistive-technology review, full keyboard-only workflow traversal or exhaustive responsive pages, so partial.",
  "apps/app/playwright.config.ts; apps/app/e2e/responsive.spec.ts; apps/app/e2e/app.spec.ts; apps/app/src/components/AppShell.tsx", "L", (5, 9, 7, 9, 6, 6, 8), deps=("RAG-UX-002",))
A("ux", "Virtualized large tables and incremental rendering", "missing", "remediated", "Could", 6,
  "Added bounded incremental rendering rather than full-row table mounts: DatasetDetailPage corpus renders at most 100 matching document rows, shows shown/total counts, offers Show 100 more documents (initially 100→200→250 in test), resets window on corpus search and removes the control when exhausted. RunDashboard query explorer renders at most 100 filtered rows, shows rendered/query counts, offers Show 100 more queries and resets window on search/category/failures filter changes. UI test covers initial 100 of 250, incremental loading to 200/250, control removal and reset on search; full 117-test UI suite, typecheck and production Vite build pass. No claim of measured large-run profiling, row-height virtualization or performance SLA: this bounds rendered DOM incrementally using fixed windows, not a virtual scroller.",
  "apps/app/src/pages/Datasets.tsx; apps/app/src/pages/RunDashboard.tsx; apps/app/src/pages/Datasets.test.tsx", "L", (7, 7, 8, 9, 7, 7, 8), deps=("RAG-ARCH-007",))
A("ux", "Non-negative duration formatting", "broken", "remediated", "Should", 3,
  "formatDuration clamps negative elapsed/ETA values to zero and server ETA is clamped non-negative, preventing impossible negative remaining time.",
  "apps/app/src/lib/format.ts; src/copilot_rag_benchmark/store.py:progress; tests/test_hardening_regressions.py", "S", (5, 7, 8, 10, 3, 5, 9), deps=("RAG-RUNNER-016",))

# --- Architecture, performance and engineering: 18 candidates --------------
A("architecture", "Layered Python engine: metrics, statistics, comparability, runner, store, reporting", "verified", "verified", "Must", 0,
  "Core functions are separated and shared by CLI/API/UI; providers sit behind a narrow contract.",
  "src/copilot_rag_benchmark/; docs/ARCHITECTURE.md", "M", (8, 7, 9, 10, 8, 8, 8), deps=())
A("architecture", "Typed Pydantic data contracts with explicit schema versions", "verified", "verified", "Should", 1,
  "Run, dataset, provider, answer and judge contracts forbid extra fields where appropriate and reject unknown schema versions.",
  "src/copilot_rag_benchmark/models.py; docs/SCHEMA_COMPATIBILITY.md", "M", (7, 6, 9, 10, 7, 7, 8), deps=("RAG-ARCH-001",))
A("architecture", "OpenAPI schema for the local HTTP API", "missing", "verified", "Could", 8,
  "Added docs/api/openapi.json: OpenAPI3.1 snapshot generated by scripts/generate_openapi.py covering all31 path templates/33 operations (health, workspace, providers, datasets, runs, compare, evaluations, jobs), global bearerAuth, path/query params including report format, threshold sensitivity, compare gate/power/equivalence/cluster options, and Idempotency-Key only on benchmark start/retry-failed. Contract tests assert path set, unique operationIds, placeholder/path parameters, tags, success/default error responses and headers. Success bodies use generic JsonObject with typed ErrorEnvelope; exact endpoint fields remain in tests/prose, so this is a hand-maintained surface contract not a full per-field response schema.",
  "docs/api/openapi.json; docs/api/README.md; scripts/generate_openapi.py; tests/test_openapi_contract.py; src/copilot_rag_benchmark/api.py", "M", (4, 7, 6, 10, 5, 8, 8), deps=("RAG-CLI-007",), acceptance="OpenAPI3.1 snapshot exported by script documents all31 current path templates/33 operations with global bearerAuth; contract test verifies exact path set,33 unique operationIds, path-placeholder parameters, allowed tags, 2XX/default responses, compare parameters, report formats and idempotency headers only for supported routes. Generic success schema scope is explicit."),
A("architecture", "Tauri 2 desktop scaffold and launcher", "partial", "remediated", "Could", 8,
  "Verified on 2026-12-19 with available offline Cargo cache: `cargo check --offline`, `cargo test --offline` (loopback HTTP-only URL validation test passed) and `cargo build --offline` in apps/desktop/src-tauri all exited 0; `node scripts/verify-desktop.mjs` passed, including desktop launcher loopback validation, env-only token handoff and cleanup tests. The scaffold/development launcher is local source-run only with no bundled Python runtime, installer, signing/notarization, updater or clean-VM evidence; release packaging remains separately open in RAG-ARCH-005.",
  "apps/desktop/; scripts/desktop_launcher.py; tests/test_desktop_launcher.py; scripts/verify-desktop.mjs", "L", (7, 7, 8, 9, 7, 7, 8), deps=("RAG-ARCH-002",))
A("architecture", "Signed installers, bundled sidecar and clean-machine verification", "missing", "missing", "Could", 9,
  "No signed macOS/Windows/Linux packages, updater or clean-VM installation evidence exists; development launcher is not a distribution.",
  "apps/desktop/README.md; docs/QUALITY_SCORECARD.md", "XL", (3, 7, 7, 6, 7, 7, 5), deps=("RAG-ARCH-004",))
A("architecture", "Reproducible local performance probe", "verified", "verified", "Should", 6,
  "Seeded synthetic scale probe reports run_benchmark wall time, pair throughput, memory and optional concurrency with JSON output.",
  "scripts/performance_probe.py; tests/test_performance_probe.py", "M", (5, 6, 8, 10, 5, 8, 8), deps=("RAG-ARCH-001",))
A("architecture", "Measured before/after performance comparison", "verified", "verified", "Should", 6,
  "Baseline 54-pair local median 0.0615 s and post-fix 0.0600 s (single-machine probe; difference within noise, no speedup claim).",
  "docs/engineering/PERFORMANCE_REVIEW.md; /tmp/copilot-rag-audit-baseline-20261219/perf-52.json", "S", (5, 5, 8, 10, 4, 6, 9), deps=("RAG-ARCH-006",))
A("architecture", "Remove dead RunConfig.metrics knob", "needs", "verified", "Should", 8,
  "Removed the dead RunConfig.metrics field from the current schema and JSON Schema. Legacy stored configs or JSON payloads containing metrics are accepted by a model before-validator that strips the field before validation; current model dumps omit it and no stored rows are rewritten. Metric computation is unchanged (all evaluated metrics always computed), with migration notes in SCHEMA_COMPATIBILITY and regression tests for removed schema/legacy reads.",
  "src/copilot_rag_benchmark/models.py:RunConfig; tests/test_runner.py; docs/SCHEMA_COMPATIBILITY.md", "S", (5, 5, 7, 10, 4, 6, 9), deps=("RAG-ARCH-002",), acceptance="RunConfig.model_dump and model_json_schema omit metrics; a legacy payload with metrics validates to the same config without the field and the full suite passes.")
A("architecture", "Remove or integrate reset_failed_items helper", "needs", "remediated", "Should", 8,
  "Removed the unused reset_failed_items helper that could reset failed items without repairing terminal run state or attempt semantics. Retrying failed queries remains the immutable new-run workflow.",
  "src/copilot_rag_benchmark/store.py; tests/test_hardening_regressions.py", "S", (6, 4, 8, 10, 4, 5, 9), deps=("RAG-ARCH-002",))
A("architecture", "Current-truth documentation and generated audit traceability", "needs", "hardened", "Must", 0,
  "Required audit documents, MoSCoW registry, architecture/security/performance reviews and remediation tracker are generated from one traceable source, replacing contradictory counts/capability copy.",
  "docs/product/; docs/benchmark/; docs/engineering/; docs/design/; docs/planning/; scripts/generate_audit_docs.py", "M", (6, 6, 8, 10, 6, 8, 9), deps=("RAG-ARCH-001",))
A("architecture", "150+ item traceable opportunity/defect/technical-debt registry", "missing", "hardened", "Must", 0,
  "A single registry now records scope, status, evidence, dependencies, acceptance, tests, effort and weighted scores for every candidate.",
  "scripts/generate_audit_docs.py; docs/product/FEATURE_INVENTORY.md; docs/audit/program_registry.json", "M", (7, 8, 8, 10, 8, 9, 9), deps=("RAG-ARCH-010",))
A("architecture", "Raise and sustain automated test coverage", "needs", "remediated", "Should", 6,
  "Coverage raised from 83% baseline to 88% statement/branch with regression suites for statistical/metric correctness, cancellation/deadlines, adaptive throttling, dataset diagnostics/review lineage, synthetic challenge scenarios, snapshot/SBOM/licence artifacts, HMAC signing and provider adapters. Enforcement added to both `scripts/run-python-tests.mjs` and the CI Python test step: pytest runs with `--cov=copilot_rag_benchmark --cov-report=term --cov-fail-under=87.5`, so coverage below 87.5% fails local verification/CI (measured about 87.6% displays as 88%; hosted CI execution not independently observed here). 728 Python + 116 UI tests pass; mutation/coverage-guided fuzzing and manual accessibility evidence remain separate open items.",
  "scripts/run-python-tests.mjs; .github/workflows/ci.yml; tests/; docs/planning/QUALITY_SCORECARD.md", "L", (8, 8, 9, 9, 8, 8, 8), deps=("RAG-ARCH-002",))
A("architecture", "Mutation testing and coverage-guided fuzzing", "missing", "remediated", "Should", 9,
  "Added deterministic parser fuzz campaign scripts/fuzz_output_parsers.py (2000 malformed/near-valid inputs: judge 3 accepted/1997 typed rejections, generator 18 accepted/1982 typed rejections, 0 unexpected exceptions; 200-case subprocess regression). Added scripts/mutation_probe.py: rule-stratified AST operator mutants over metrics.py (48 candidates, 16 tested in compiled temp copies); initial survivor in failed_query_evaluation was fixed by a code-only-error regression and rerun killed 16/16 (score 1.0, zero timeouts; docs/audit/MUTATION_PROBE_2026-12-19.json). Added scripts/coverage_guided_fuzz.py with real Python line tracing over llm_judge/llm_answer_generation parsers plus accepted/rejected outcome signatures: 400 iterations added 2 previously uncovered parser lines (61→63), kept an expanding seed corpus (9), accepted 1 judge/8 generator cases, 399/392 typed rejections, 0 unexpected exceptions (docs/audit/GUIDED_FUZZ_CAMPAIGN_2026-12-19.json); deterministic regression test verifies same report without timing. Scope is bounded parser line feedback and focused metric mutants, not whole-project branch coverage/mutation or sanitizer fuzzing; no live endpoint calls.",
  "scripts/fuzz_output_parsers.py; scripts/mutation_probe.py; scripts/coverage_guided_fuzz.py; docs/audit/FUZZ_CAMPAIGN_2026-12-19.json; docs/audit/MUTATION_PROBE_2026-12-19.json; docs/audit/GUIDED_FUZZ_CAMPAIGN_2026-12-19.json; tests/test_fuzz_contracts.py; tests/test_mutation_probe.py; tests/test_coverage_guided_fuzz.py; tests/test_metrics.py", "L", (8, 7, 8, 9, 7, 7, 8), deps=("RAG-ARCH-012",)),
A("architecture", "Workspace backup/restore runbook and integrity audit command", "missing", "verified", "Could", 9,
  "Added top-level integrity command backed by read-only Workspace.integrity_report(): schema version/support, PRAGMA integrity_check, foreign_key_check, table count and journal mode; JSON and exit3 on failure; never migrates/repairs. Tests cover clean demo workspace, restored directory copy with dataset listing, and corrupted database. DATA_INTEGRITY now has a stopped-workspace backup/restore runbook (stop writers, copy entire workspace, verify source+backup, move damaged workspace aside, restore/verify/list) and corrected schema version3 guidance.",
  "src/copilot_rag_benchmark/workspace.py; src/copilot_rag_benchmark/cli.py; tests/test_cli.py; docs/engineering/DATA_INTEGRITY.md", "M", (5, 6, 8, 9, 4, 6, 8), deps=("RAG-STORE-009",), acceptance="integrity CLI/read-only report checks schema support, integrity_check, foreign keys and table count; tests cover clean workspace, restored copy with demo dataset and corrupted DB exit3. Runbook covers stopped-workspace full-directory backup, source+backup verification, safe restore and encrypted-storage/retention limits; no hot-backup/RPO guarantee claimed."),
A("architecture", "Third-party notices and build provenance", "missing", "remediated", "Should", 9,
  "Root MIT licence, local unsigned build provenance snapshot (BUILD_PROVENANCE_2026-12-19.json/.md; SHA-256/bytes of inputs, outputs, toolchain and commands), Python and Node CycloneDX SBOMs, metadata notices (THIRD_PARTY_NOTICES.md) and companion collected licence text bundle (THIRD_PARTY_LICENSES.txt, 306 package versions / 317 files, 8 unresolved Node packages explicit) are checked in with consistency tests. Local hashes are not authenticated signatures; signed release provenance, legal review of compound/missing texts and clean-machine verification remain open.",
  "docs/audit/BUILD_PROVENANCE_2026-12-19.json; scripts/generate_build_provenance.py; scripts/generate_third_party_notices.py; scripts/generate_licence_bundles.py; scripts/generate_node_sbom.py; THIRD_PARTY_NOTICES.md; THIRD_PARTY_LICENSES.txt; docs/audit/sboms; docs/audit/licenses; tests/test_build_provenance.py; tests/test_distribution_artifacts.py", "M", (7, 7, 8, 9, 7, 7, 8), deps=("RAG-SEC-016",)),
A("architecture", "In-process Python engine boundary", "verified", "verified", "Should", 0,
  "Evaluation runs in the Python engine without per-query subprocess spawning; provider plugins share that process, reducing serialization overhead while keeping the plugin trust caveat explicit.",
  "src/copilot_rag_benchmark/runner.py; docs/ARCHITECTURE.md", "S", (5, 5, 8, 10, 6, 6, 8), deps=("RAG-PROVIDER-022",))
A("architecture", "Competitive research refresh and integration map", "needs", "remediated", "Could", 8,
  "Added dated 2026-12-19 official-docs spot-check (five fetched official sources: Ragas, DeepEval, Arize Phoenix README, LangSmith evaluation concepts, Microsoft Foundry observability) with visible facts, integration implications and fetch/truncation/licence limits, plus a complete local implementation integration map covering all cited competitor/adjacent categories (Ragas/DeepEval/TruLens, Phoenix/LangSmith observability, BEIR/trec_eval, provider signals, Qdrant/FAISS/Chroma, SentenceTransformers, OTel/OpenInference, security/release) to current artifacts and explicit non-claims. Map adds no new external fetch, competitor execution, parity or live-benchmark claim; remaining Phase0 docs are design history and not freshly re-reviewed, and actual competitor integration/external validation remains out of scope.",
  "docs/research/COMPETITIVE_ANALYSIS.md; docs/product/COMPETITIVE_ANALYSIS.md", "M", (5, 6, 5, 9, 6, 6, 8), deps=("RAG-ARCH-010",))

# Deliberate non-goals: retained in the inventory so scope decisions are visible.
A("metrics", "Composite composite leaderboard across layers", "missing", "deferred", "Won't", 9,
  "Deliberately rejected: retrieval, grounding, correctness, latency and cost answer different questions and must never collapse into one unexplained score.",
  "docs/product/PRODUCT_VISION.md; EVALUATION_METHODOLOGY.md", "S", (8, 3, 7, 9, 2, 3, 9))
A("metrics", "Fabricate relevance scores for unscored provider hits", "missing", "deferred", "Won't", 9,
  "Deliberately rejected: missing score metadata is recorded as absent; only an explicitly declared benchmark-derived ordering can be used and never presented as native provider rank.",
  "src/copilot_rag_benchmark/providers/copilot_retrieval.py; WORKIQ research", "S", (9, 3, 9, 10, 2, 3, 9))
A("providers", "Reverse-engineer hidden Copilot reasoning", "missing", "deferred", "Won't", 9,
  "Out of scope and unsupported; evaluate observable inputs, retrieved evidence, documented metadata and outcomes rather than speculative internal reasoning.",
  "docs/research/API_LIMITATIONS.md; docs/product/PRODUCT_VISION.md", "S", (6, 3, 7, 5, 2, 2, 5))
A("providers", "Unsupported application-only Work IQ access", "missing", "deferred", "Won't", 9,
  "Deliberately not assumed: Work IQ retrieve requires delegated user context and tenant enablement; an application-only substitute would change the security model.",
  "docs/research/API_CAPABILITIES.md; docs/research/RETRIEVAL_PROVIDERS.md", "S", (7, 3, 8, 5, 3, 3, 6))
A("architecture", "Multi-tenant cloud SaaS backend and account system", "missing", "deferred", "Won't", 9,
  "Deliberately outside the local-first release: cloud sync, hosted tenancy and a user-account backend add cost and enterprise-data obligations without improving retrieval measurement.",
  "README.md; SECURITY.md; docs/ARCHITECTURE.md", "XL", (4, 4, 7, 5, 3, 4, 5))
A("architecture", "General-purpose agent orchestration platform", "missing", "deferred", "Won't", 9,
  "Deliberately out of scope: the product evaluates RAG/retrieval systems rather than becoming a generic workflow or autonomous agent platform.",
  "docs/product/PRODUCT_VISION.md; docs/ROADMAP.md", "XL", (3, 3, 6, 6, 3, 4, 5))

# ---------------------------------------------------------------------------
# Registry validation and derived views
# ---------------------------------------------------------------------------
IDS = {item["id"] for item in ITEMS}
assert len(IDS) == len(ITEMS), "duplicate registry identifier"
DEP_ERRORS = [
    (_item["id"], dep)
    for _item in ITEMS
    for dep in _item["deps"]
    if dep not in IDS or dep == _item["id"]
]
assert not DEP_ERRORS, DEP_ERRORS
for _item in ITEMS:
    assert _item["moscow"] in {"Must", "Should", "Could", "Won't"}, _item["id"]
    assert 0 <= _item["phase"] <= 9

BY_MOSCOW = {
    name: [item for item in ITEMS if item["moscow"] == name]
    for name in ("Must", "Should", "Could", "Won't")
}
BY_STATUS = Counter(item["current"] for item in ITEMS)
BY_BASELINE = Counter(item["baseline"] for item in ITEMS)
BY_DOMAIN = Counter(item["domain"] for item in ITEMS)
DOMAINS = list(DOMAIN_TEXT)


def ranked(items: list[dict[str, Any]]) -> list[dict[str, Any]]:
    return sorted(items, key=lambda item: (-item["weighted"], item["id"]))


EXISTING = ranked([item for item in ITEMS if item["baseline"] != "missing"])
MISSING = ranked([item for item in ITEMS if item["baseline"] in {"missing", "planned"}])
ENGINE = ranked(
    [
        item
        for item in ITEMS
        if item["domain"] in {"metrics", "stats", "runner", "store", "dataset"}
    ]
)
QUICK_WINS = ranked(
    [
        item
        for item in ITEMS
        if item["effort"] in {"S", "M"}
        and item["moscow"] in {"Must", "Should"}
        and item["current"] in {"missing", "needs", "partial"}
    ]
)
STRATEGIC_BETS = ranked(
    [
        item
        for item in ITEMS
        if item["moscow"] == "Could" and item["scores"]["strategic"] >= 7
    ]
)


def cell(value: Any) -> str:
    return str(value).replace("|", "\\|").replace("\n", " ")


def table(headers: list[str], rows: list[list[Any]]) -> str:
    lines = [
        "| " + " | ".join(headers) + " |",
        "|" + "|".join("---" for _ in headers) + "|",
    ]
    lines.extend("| " + " | ".join(cell(value) for value in row) + " |" for row in rows)
    return "\n".join(lines)


def write(relative: str, body: str) -> None:
    target = DOCS / relative
    target.parent.mkdir(parents=True, exist_ok=True)
    if relative.startswith("planning/"):
        body = body.replace("(../planning/QUALITY_SCORECARD.md)", "(QUALITY_SCORECARD.md)")
    target.write_text(body.rstrip() + "\n", encoding="utf-8")


def header(title: str, purpose: str) -> str:
    return (
        f"# {title}\n\n"
        f"> Generated audit-program document · {GENERATED} · baseline commit `{BASELINE_COMMIT}` · "
        "working tree post-remediation.\n\n"
        f"{purpose}\n\n"
        "Registry authority: [program_registry.json](../audit/program_registry.json) generated by "
        "[generate_audit_docs.py](../../scripts/generate_audit_docs.py). Counts and scores below are "
        "derived from that registry; measured test/runtime evidence is reported separately in "
        "[QUALITY_SCORECARD.md](../planning/QUALITY_SCORECARD.md).\n"
    )


def item_short(item: dict[str, Any]) -> list[Any]:
    return [
        item["id"],
        item["name"],
        item["current_label"],
        item["moscow"],
        str(item["phase"]),
        item["effort"],
        f"{item['weighted']:.1f}",
        ", ".join(item["deps"]) or "—",
    ]


def full_item(item: dict[str, Any]) -> str:
    domain = DOMAIN_TEXT[item["domain"]]
    scores = ", ".join(f"{key}={value}" for key, value in item["scores"].items())
    return "\n".join(
        [
            f"### {item['id']} — {item['name']}",
            "",
            f"- **Product domain:** {domain['label']} (`{item['domain']}`)",
            f"- **Baseline → current status:** {item['baseline_label']} → {item['current_label']}",
            f"- **MoSCoW / phase:** {item['moscow']} · Phase {item['phase']}",
            f"- **Description:** {item['name']}. {item['change']}",
            f"- **User problem:** {domain['problem']}",
            f"- **Current implementation status:** {item['current_label']}. {item['change']}",
            f"- **Repository evidence:** `{item['evidence']}`",
            f"- **Proposed improvement / technical approach:** {item['change']} {domain['approach']}",
            f"- **Mathematical / scientific considerations:** {domain['math']}",
            f"- **Provider dependencies:** {domain['approach'].split(';')[0]}; provider-specific constraints are tracked in the linked provider capabilities review.",
            f"- **Data requirements:** {domain['data']}",
            "- **Security implications:** Local-first by default; no secret values enter reports. "
            "Outbound model calls require workspace opt-in for non-loopback endpoints, per-request consent and content-protection screening. "
            "Imported content and provider responses are untrusted.",
            f"- **UI/UX requirements:** {domain['ui']}",
            f"- **Dependencies:** {', '.join(item['deps']) if item['deps'] else 'None'}",
            f"- **Acceptance criteria:** {item['acceptance']}",
            f"- **Test strategy:** Automated domain tests plus full Python/UI regression and a report/API assertion where the behavior is user-visible; evidence path: `{item['evidence']}`.",
            f"- **Complexity:** {item['effort']} ({item['effort_days']} planning range).",
            f"- **Value / feasibility / confidence:** {scores}; implementation confidence {item['confidence']}/10.",
            f"- **Priority rationale:** Weighted priority {item['weighted']:.1f}/100 under the declared 25/20/15/15/10/10/5 model. "
            + (
                "Mandatory correctness, privacy or release-integrity gate overrides numerical ordering."
                if item["moscow"] == "Must"
                else "Ordered by scientific/user value after mandatory gates."
            ),
            "- **Supporting references:** "
            + f"Repository evidence `{item['evidence']}`; "
            + "[architecture review](../engineering/ARCHITECTURE_REVIEW.md); "
            + "[security review](../engineering/SECURITY_REVIEW.md); "
            + "[methodology register](../benchmark/EVALUATION_METHODOLOGY.md).",
            "",
        ]
    )


def top_table(items: list[dict[str, Any]]) -> str:
    return table(
        ["#", "ID", "Capability / improvement", "Current status", "MoSCoW", "Effort", "Weighted score", "Why it matters"],
        [
            [
                index,
                item["id"],
                item["name"],
                item["current_label"],
                item["moscow"],
                item["effort"],
                f"{item['weighted']:.1f}",
                item["change"],
            ]
            for index, item in enumerate(items, start=1)
        ],
    )


def domain_table(domain: str, items: list[dict[str, Any]] | None = None) -> str:
    selected = ranked(items if items is not None else [i for i in ITEMS if i["domain"] == domain])
    return table(
        ["ID", "Feature / improvement", "Baseline", "Current", "MoSCoW", "Phase", "Effort", "Score"],
        [
            [
                i["id"],
                i["name"],
                i["baseline_label"],
                i["current_label"],
                i["moscow"],
                i["phase"],
                i["effort"],
                f"{i['weighted']:.1f}",
            ]
            for i in selected
        ],
    )


REGISTRY_EXPORT = {
    "generated": GENERATED,
    "baseline_commit": BASELINE_COMMIT,
    "weights": WEIGHTS,
    "effort_days": EFFORT_DAYS,
    "counts": {
        "total": len(ITEMS),
        "by_domain": dict(BY_DOMAIN),
        "by_baseline_status": dict(BY_BASELINE),
        "by_current_status": dict(BY_STATUS),
        "by_moscow": {key: len(value) for key, value in BY_MOSCOW.items()},
    },
    "items": ITEMS,
}

# ---------------------------------------------------------------------------
# Product documents
# ---------------------------------------------------------------------------
write(
    "product/PRODUCT_VISION.md",
    header(
        "Product Vision — Copilot RAG Benchmark",
        "A local-first, scientifically honest evaluation workbench for Microsoft 365 retrieval, custom RAG systems and the generation layers built on them.",
    )
    + f"""
## Mission

Copilot RAG Benchmark exists to answer a narrow but consequential question: **given a frozen dataset, fixed top-K and recorded permissions, which retrieval configuration returns better evidence, and can the observed difference be trusted?** Retrieval quality, generated-answer quality and end-to-end RAG quality are reported as separate layers. No composite score hides a failure.

The 2026-12-19 program starts from baseline commit `{BASELINE_COMMIT}`. The repository was already a working local benchmark foundation with a tested Python engine, loopback API, Fluent 2 browser UI, fixture-backed Microsoft adapters and extensive candid research. Its primary weaknesses were scientific edge semantics, inconclusive regression gates, failure-conditioned comparisons, cross-process run races, provenance loss during replacement/export and several misleading UI/documentation claims. This program fixes the verified defects before expanding the feature surface.

## Evaluation layers

| Layer | Question | Current implemented evidence | Explicit boundary |
|---|---|---|---|
| Retrieval | Are judged-relevant documents found and ranked well? | Per-query Precision/Recall/Hit Rate/MRR/MAP/nDCG with qrels; micro coverage; ITT failure penalties; paired bootstrap, sign-flip, d_z and Holm | Synthetic/local baseline is not live Microsoft 365 quality evidence |
| Answer / citation (deterministic) | Are generated claims cited to in-context evidence and how do they compare lexically with references? | Answer-artifact validation, citation accounting, claim/quote lexical checks, reference token F1/exact match | Lexical overlap is not semantic entailment; reference token F1 and exact match are normalized-token overlap measures only |
| Generation / grounding (model-based) | Did a model answer faithfully and completely? | Consent-gated generation and strict LLM-judge workflow storing model/prompt metadata and raw-safe outputs | Experimental, uncalibrated estimates; not ground truth; no live provider validation yet |
| End-to-end | Did the complete pipeline succeed within latency/cost budgets? | Retrieval runner, provider failures, latency and cost observations are recorded separately | No unified composite or representative enterprise pilot yet |

## Users and jobs

- **AI evaluation engineer:** compare a baseline with a candidate on the same frozen queries and detect regressions before release.
- **Microsoft 365 architect:** test Copilot Retrieval, Graph Search, Work IQ and custom retrieval under explicit capability and permission constraints without overclaiming ranking semantics.
- **Information-retrieval researcher:** inspect mathematical definitions, audit undefined states, duplicate handling, uncertainty and dataset limitations.
- **Developer / CI owner:** run the same engine headlessly, enforce a pre-declared regression gate and retain evidence artifacts.

## Product principles

1. **Correct before attractive.** Broken metric semantics, unfair comparisons and unsafe data flow are fixed before interface expansion.
2. **Missing is not zero.** Every metric distinguishes defined zero, undefined-by-structure and failed-call penalty; held-out denominators stay visible.
3. **Comparability is a gate, not a badge.** Same dataset snapshot, selected query set, K, filters, result unit, permission status, ranking semantics and freshness are checked; blocking failures withhold ranking interpretation.
4. **Provider semantics stay explicit.** Copilot's unordered extracts receive a declared derived order only when all returned hits are scored; Graph provider order is native; Work IQ is unranked; score magnitudes are never compared numerically across providers.
5. **Local-first and consent-bound.** The workspace, SQLite checkpoints, API and default benchmark path stay local. Non-loopback model calls require workspace opt-in and per-request consent; unrecognized/missing Work IQ `contentProtection` is withheld.
6. **Evidence is reproducible and versioned.** Dataset content and manifest provenance are frozen for each run; metric version 2.0 and environment fields are recorded; external services remain best-effort reproducibility.
7. **No fake precision.** Small-sample warnings, inconclusive gate outcomes, uncalibrated judge labels and live-verification boundaries are visible, not hidden in footnotes.

## Non-goals for the current release

- A composite "best RAG" leaderboard blending retrieval, answer scores, cost and latency.
- Reverse-engineering hidden Copilot reasoning or inventing relevance scores.
- Claiming native ranking for unordered provider results.
- Multi-tenant cloud SaaS, autonomous enterprise-content mutation or mandatory cloud infrastructure.
- Treating uncalibrated LLM judges or synthetic data as ground-truth enterprise evidence.

## Success measures

| Outcome | Measure | Current state |
|---|---|---|
| Mathematical trust | Independent reference examples, edge tests, versioned metric semantics | Core P0 fixes verified; randomized oracle expansion remains |
| Reproducibility | Run manifest binds dataset content + manifest provenance + metric version; migration and locking tests pass | Implemented and regression-tested; external snapshot limits documented |
| Reliability | No duplicate execution; finalization/checkpoint/orphan races covered | Fixed and tested in this program |
| Comparability honesty | Ranking withheld on unranked/mixed semantics, partial/nonterminal runs, ACL gaps and mixed filter engines | Implemented; UI copy hardened |
| Evaluation breadth | Human-calibrated grounding/completeness and live Microsoft pilot | Not achieved; tracked as Must/Should roadmap work |
| Quality target | Weighted scorecard ≥ 9.4 | Not yet achieved; see [QUALITY_SCORECARD.md](../planning/QUALITY_SCORECARD.md) |
""",
)

write(
    "product/FEATURE_INVENTORY.md",
    header(
        "Feature, Improvement and Debt Inventory",
        f"The complete registry of {len(ITEMS)} distinct candidates, improvements, defects and technical-debt items across eleven product domains.",
    )
    + f"""
## Coverage summary

{table(["Dimension", "Distribution"], [
    ["Total registry items", len(ITEMS)],
    ["By MoSCoW", ", ".join(f"{key}: {len(value)}" for key, value in BY_MOSCOW.items())],
    ["By baseline status", ", ".join(f"{STATUS_BASELINE[key]}: {value}" for key, value in sorted(BY_BASELINE.items()))],
    ["By current status", ", ".join(f"{STATUS_CURRENT[key]}: {value}" for key, value in sorted(BY_STATUS.items()))],
    ["By domain", ", ".join(f"{DOMAIN_TEXT[key]['label']}: {value}" for key, value in BY_DOMAIN.items())],
])}

The seed audit brief requires at least 150 non-fabricated items. This registry contains **{len(ITEMS)}** distinct, evidence-linked entries, plus the separate defect ledger in [REMEDIATION_TRACKER.md](../planning/REMEDIATION_TRACKER.md). Entries are generated from one source to keep status, dependencies, acceptance and scores consistent.

## Status legend

- **Verified** — implemented before this program and supported by tests/code inspected in the baseline.
- **Remediated / hardened** — baseline behavior was defective or incomplete; changed and regression-tested during this program as recorded in the evidence and tracker.
- **Needs improvement / partial** — real capability exists, with a stated bounded gap.
- **Missing / planned** — not present, or only documented as an intended capability.
- **Live verification blocked** — code/fixture path exists, but real tenant/licence conditions prevent a live claim.
- **Deferred / won't have** — incompatible with scientific honesty, current scope or unsupported access assumptions.

## Domain inventory

{chr(10).join(f"### {DOMAIN_TEXT[d]['label']} ({BY_DOMAIN[d]})" + chr(10) + chr(10) + domain_table(d) + chr(10) for d in DOMAINS)}

## Complete registry records

Each record includes every evaluation field requested by the program: stable ID, name, domain, description, user problem, baseline/current status, repository evidence, improvement, technical approach, scientific considerations, provider/data/security/UI implications, dependencies, acceptance criteria, test strategy, complexity, effort, the seven weighted value dimensions, confidence, MoSCoW, phase, rationale and references.

{chr(10).join(full_item(item) for item in ITEMS)}
""",
)

write(
    "product/FEATURE_GAP_ANALYSIS.md",
    header(
        "Feature Gap Analysis",
        "What exists, what is incomplete and which gaps block the ≥9.4 target.",
    )
    + f"""
## Executive gap map

{table(["Gap class", "Count", "Representative IDs", "Consequence"], [
    ["Missing capabilities", sum(1 for i in ITEMS if i["baseline"] == "missing"), ", ".join(i["id"] for i in ITEMS if i["baseline"] == "missing" and i["moscow"] == "Must"), "Prevents representative, calibrated enterprise evaluation and production distribution."],
    ["Needs improvement", sum(1 for i in ITEMS if i["baseline"] == "needs"), ", ".join(i["id"] for i in ITEMS if i["baseline"] == "needs" and i["moscow"] == "Must"), "Existing functionality needs stronger boundaries, honesty or coverage."],
    ["Partial", sum(1 for i in ITEMS if i["baseline"] == "partial"), ", ".join(i["id"] for i in ITEMS if i["baseline"] == "partial"), "Workflow exists but important validation, performance or interoperability remains."],
    ["Live blocked", sum(1 for i in ITEMS if i["baseline"] == "live_blocked"), ", ".join(i["id"] for i in ITEMS if i["baseline"] == "live_blocked"), "Microsoft tenant licence/enablement limits real-world claims."],
    ["Repaired from broken baseline", sum(1 for i in ITEMS if i["baseline"] == "broken"), ", ".join(i["id"] for i in ITEMS if i["baseline"] == "broken"), "These were correctness, integrity or trust defects at baseline."],
])}

## Highest-impact open gaps

{table(["ID", "Gap", "MoSCoW", "Why it blocks the score target"], [
    [i["id"], i["name"], i["moscow"], i["change"]]
    for i in ranked([
        i for i in ITEMS
        if i["current"] in {"missing", "needs", "partial", "live_blocked"} and i["moscow"] in {"Must", "Should"}
    ])[:24]
])}

## Capability maturity reasoning

- **Retrieval metrics:** arithmetic and edge contracts are strong after the P0 fixes, but an independent randomized oracle/established IR library comparison is still needed for a near-perfect score.
- **Statistics:** paired CI, sign-flip, effect size and Holm are present; power/minimum-detectable-effect guidance and dependence-aware resampling remain.
- **RAG/grounding/judge:** deterministic artifact checks are substantial, while semantic groundedness, completeness, human calibration and live model validation are absent; the current judge must stay labelled uncalibrated.
- **Providers:** adapters are fixture-tested and normalized conservatively, but Microsoft live evidence is limited to a Graph smoke in one tenant; Copilot licence and Work IQ enablement remain external blockers.
- **Datasets:** provenance and interchange are hardened, but representative consented enterprise data, human review and annotation lineage are missing.
- **Runner/persistence:** crash/race/checkpoint defects, cooperative in-flight HTTP cancellation and per-provider adaptive concurrency are fixed and tested; extended load/soak qualification and backup/restore evidence remain.
- **Security:** loopback, token, upload-policy, content-protection and free-form redaction invariants are materially stronger; offline SBOM/licence material exists and optional plugin child-process/macOS sandbox isolation is implemented, while top-level plugin import remains trusted/unconfined and fresh online advisory scanning remains outstanding.
- **UX:** evidence labels and responsive navigation flaws were corrected; async Lab read races are fixed with partial client-side cancel-waiting; server-side job cancellation, SPA navigation blocking and broader manual accessibility testing remain.
""",
)

write(
    "product/MOSCOW_PRIORITIZATION.md",
    header(
        "MoSCoW Prioritization and Quantitative Program Plan",
        "The primary product and engineering prioritization report for Copilot RAG Benchmark.",
    )
    + f"""
## Executive summary

**Current maturity:** a scientifically serious local benchmark foundation with a corrected core engine, not a finished commercial or live-validated RAG evaluation platform.

**Major strengths:** clean separation of retrieval/answer/judge layers; explicit undefined/metric conventions; deterministic local baselines; safe loopback/Fluent 2 application; broad test suite (see measured evidence in the quality scorecard); and candid documentation of live limitations.

**Major weaknesses found and addressed:** the baseline treated inconclusive regression evidence as a pass, dropped one-sided failures from paired comparisons, computed rank metrics for unordered responses, promoted hits after duplicate mapped results, lacked cross-process run ownership, misclassified checkpoint errors, lost export provenance, omitted manifest-frozen provenance and allowed several misleading UI statements. These were remediated and regression-tested before feature expansion.

**Scientific validity assessment:** retrieval math and comparison integrity are substantially improved; generation/judge validity remains experimental because no human calibration or live model validation has been performed. External-provider quantitation remains blocked by Microsoft tenant prerequisites rather than code alone.

**Most important missing capabilities:** representative human-judged dataset, human calibration, semantic groundedness/completeness, licensed live Microsoft pilot evidence, Work IQ live schema validation/cursor pagination, power/MDE guidance and production packaging/SBOM.

**Recommended strategic direction:** keep the local-first Microsoft 365 retrieval benchmark as the wedge; win on auditability and honest evidence. Integrate rather than reinvent general-purpose tracing/LLM observability stacks, and treat generation/grounding expansion as separately validated layers.

## Prioritization model

Weighted score = 10 × (0.25·scientific correctness + 0.20·user value + 0.15·reliability/reproducibility + 0.15·technical feasibility + 0.10·strategic importance + 0.10·developer productivity + 0.05·implementation efficiency), each dimension scored 0–10. **Mandatory correctness, security and reproducibility requirements override numerical ranking.**

Registry: **{len(ITEMS)} items** · Must: **{len(BY_MOSCOW['Must'])}** · Should: **{len(BY_MOSCOW['Should'])}** · Could: **{len(BY_MOSCOW['Could'])}** · Won't for now: **{len(BY_MOSCOW["Won't"])}**.

## Must have

{table(["ID", "Capability", "Current status", "Phase", "Effort", "Dependencies", "Rationale"], [[i["id"], i["name"], i["current_label"], i["phase"], i["effort"], ", ".join(i["deps"]) or "—", i["change"]] for i in ranked(BY_MOSCOW["Must"])])}

## Should have

{table(["ID", "Capability", "Current status", "Phase", "Effort", "Dependencies", "Rationale"], [[i["id"], i["name"], i["current_label"], i["phase"], i["effort"], ", ".join(i["deps"]) or "—", i["change"]] for i in ranked(BY_MOSCOW["Should"])])}

## Could have

{table(["ID", "Capability", "Current status", "Phase", "Effort", "Weighted score", "Rationale"], [[i["id"], i["name"], i["current_label"], i["phase"], i["effort"], f"{i['weighted']:.1f}", i["change"]] for i in ranked(BY_MOSCOW["Could"])])}

## Won't have for now

{table(["ID", "Capability", "Current status", "Phase", "Rationale"], [[i["id"], i["name"], i["current_label"], i["phase"], i["change"]] for i in ranked(BY_MOSCOW["Won't"])])}

Deferred items remain in the registry only where deliberately rejected or outside the current scientific scope. They have no implicit implementation promise.

## Top 20 existing implementation improvements

{top_table(EXISTING[:20])}

## Top 20 missing features

{top_table(MISSING[:20])}

## Top 15 benchmark-engine improvements

{top_table(ENGINE[:15])}

## Top 10 statistical improvements

{top_table(ranked([i for i in ITEMS if i["domain"] == "stats"])[:10])}

## Top 10 provider improvements

{top_table(ranked([i for i in ITEMS if i["domain"] == "providers"])[:10])}

## Top 10 UX improvements

{top_table(ranked([i for i in ITEMS if i["domain"] == "ux"])[:10])}

## Top 10 architecture improvements

{top_table(ranked([i for i in ITEMS if i["domain"] == "architecture"])[:10])}

## Quick wins

Small/medium effort, Must/Should items still open after the completed remediation batch, ordered by score:

{top_table(QUICK_WINS[:15])}

## Strategic bets

Ambitious differentiators with high strategic value, contingent on the correctness and calibration gates:

{top_table(STRATEGIC_BETS[:12])}

## Dependencies and critical path

The dependency-aware graph is rendered in [DEPENDENCY_GRAPH.md](../engineering/DEPENDENCY_GRAPH.md). The critical path is:

`Correct metric/ranking/failure semantics` → `frozen dataset + manifest provenance + reproducible run` → `licensed representative live pilot + human calibration dataset` → `calibrated semantic groundedness/completeness + statistical power` → `production packaging/SBOM + release evidence`.

## Recommended roadmap

| Phase | Focus | Exit criterion |
|---|---|---|
| 0 | Audit/baseline | Reproducible commit, environment, test/perf baseline, defect ledger — **complete** |
| 1 | Correctness fixes | No known P0 metric/comparison/integrity defect — **achieved for reproduced defects** |
| 2 | Runner reliability | Finalization/lease/checkpoint/orphan races fixed — **achieved for tested paths** |
| 3 | Methodology | Honest uncertainty, failure penalties, definitions and gate outcomes — **largely achieved; human/power work remains** |
| 4 | Provider architecture | Capability/ranking/filter honesty and content policy — **fixture paths hardened; live prerequisites remain** |
| 5 | Dataset/experiments | Provenance freeze, safe interchange, representative dataset — **provenance fixed; representative data remains** |
| 6 | Performance | Measured local probe — **baseline recorded; load/soak remains** |
| 7 | Fluent 2 UX | Evidence-first flows, accessibility, state retention — **key honesty fixes done; race/WCAG work remains** |
| 8 | Automation/extensibility | CLI/API shared engine, CI gate, idempotency — **shared engine done; idempotency/action packaging remain** |
| 9 | Production hardening | Live pilot evidence, SBOM, packaging, cross-platform evidence — **open; release gate not yet met** |

## Risks and unknowns

- Microsoft Copilot Retrieval returned HTTP 403 `User does not have valid license` in the limited tenant smoke; Work IQ was not enabled. No tenant-wide live quality claim is justified.
- Work IQ retrieve is public preview and its result array order is not documented as relevance order; the adapter now declares `unranked`.
- LLM judges remain uncalibrated single-judge estimates; position/prompt sensitivity and human agreement are unmeasured.
- External indexes, hosted model versions and permission state cannot be frozen; reproducibility is configuration-level and best-effort for live providers.
- Packaging/installers, Linux/Windows execution evidence and live performance remain unverified.

See [RISK_REGISTER.md](../planning/RISK_REGISTER.md) for ownership, triggers and mitigations.
""",
)

write(
    "product/COMPETITIVE_ANALYSIS.md",
    header(
        "Competitive Analysis",
        "Where Copilot RAG Benchmark fits among RAG evaluation, information-retrieval benchmarking and LLM observability tools.",
    )
    + """
## Method and evidence date

This comparison was reviewed on **2026-12-19** against public documentation and project READMEs. It deliberately avoids claiming features a vendor page did not confirm. Product capabilities change; procurement or adoption decisions should repeat a dated review.

| Framework / standard | Publicly documented strength | What to match | Where Copilot RAG Benchmark should integrate or differentiate |
|---|---|---|---|
| [Ragas](https://docs.ragas.io/en/stable/concepts/metrics/available_metrics/) | Broad RAG metric catalog, synthetic testset generation, experiments and integrations | Metric breadth, experiment tracking, evaluator experimentation | Do not claim universal metric superiority. Differentiate on Microsoft 365 adapter semantics, inability to fabricate ranks, comparability gates, local-first provenance and deterministic IR fixtures. Integrate Ragas-style judge metrics as separately labelled evaluators rather than copying every metric into the core. |
| [DeepEval](https://deepeval.com/docs/metrics-introduction) | Unit-test style LLM evaluation with many model-judged metrics and CI integration | Developer ergonomics, test-case abstractions, CI-friendly reports | Keep deterministic retrieval mathematics native; offer interoperability for LLM-judged metrics and avoid making every metric model-dependent. |
| [Arize Phoenix](https://github.com/Arize-ai/phoenix) | Open-source tracing, evaluation and experimentation for LLM applications | Trace inspection, datasets/experiments and observability UX | Trace internals are complementary. Local benchmark should export OpenTelemetry/OpenInference-compatible evidence rather than build a general observability backend. |
| [LangSmith evaluation](https://docs.langchain.com/langsmith/evaluation-concepts) | Dataset/evaluator/experiment workflow and hosted observability | Experiment comparison, evaluator management and reporting | Offline/managed observability is outside local-first scope. Offer export/import points and focus on reproducible Microsoft retrieval semantics. |
| [TruLens](https://www.trulens.org/) | Feedback functions and RAG triad instrumentation | Clear feedback-function composition and instrumentation | Do not duplicate tracing dashboards. Keep judge estimates separate from retrieval qrels and document calibration limits. |
| [BEIR](https://github.com/beir-cellar/beir) | Widely used heterogeneous IR benchmark format and baselines | Portable dataset interchange and reproducible baseline conventions | BEIR import/export already exists, with a project sidecar required to retain ACL/filter/reference metadata that standard BEIR omits. Align metric definitions through an independent oracle rather than claiming equivalence. |
| [TREC `trec_eval`](https://trec.nist.gov/trec_eval/) | Established IR evaluation conventions and tooling | Independent arithmetic cross-checks and explicit measure variants | Add `trec_eval`/`ir_measures` differential tests for compatible binary/graded definitions; document exponential-gain nDCG and AP denominator differences instead of calling them universal. |
| [Microsoft Foundry built-in evaluators](https://learn.microsoft.com/en-us/azure/foundry/concepts/built-in-evaluators) | Groundedness, relevance, retrieval and completeness evaluators in the Microsoft AI ecosystem | Grounding/completeness concepts and Azure integration | Position Copilot RAG Benchmark as the audit/traceability and Microsoft 365 retrieval comparison layer that can consume Foundry-style outputs without treating them as ground truth. |
| [Microsoft 365 Copilot Retrieval API](https://learn.microsoft.com/en-us/microsoft-365/copilot/extensibility/api/ai-services/retrieval/overview) | Enterprise-grounded retrieval over Microsoft 365 knowledge with documented limits and permission trimming | Respect for unordered extracts, optional scores, limits, KQL and delegated identity | This is the core differentiated connector. Never convert unordered output into a native rank; derive only when declared and versioned. |
| [Microsoft Graph Search API](https://learn.microsoft.com/en-us/graph/api/resources/search-api-overview?view=graph-rest-1.0) | Native provider-ordered enterprise search across supported entity types | Provider-order preservation and capability honesty | Do not apply ranked metrics to unranked output or compare raw score magnitudes across services. |
| [Work IQ `retrieve`](https://learn.microsoft.com/en-us/microsoft-365/copilot/extensibility/work-iq/mcp/retrieve) | Preview delegated MCP retrieval returning grounding passages | Strict preview boundary and default-deny content protection | Grounding-passage semantics differ from document retrieval; the adapter declares unranked and withholds non-allow protection outcomes. |

## Build, integrate or defer

- **Build:** deterministic Microsoft-specific normalization, rank/capability gates, qrels/ACL/filter comparability, provenance immutability, ITT/regression gates and an evidence-first UI tied to the local workspace.
- **Integrate:** general LLM tracing/observability (Phoenix/LangSmith), broad model-judge metric libraries (Ragas/DeepEval adapters), established IR metric oracles (`trec_eval`/`ir_measures`), Microsoft Foundry evaluator outputs and CI artifact systems.
- **Defer:** general agent orchestration, hosted multi-tenant SaaS, installer sprawl and provider-count competitions.

## Product conclusion

The defensible position is **the transparent Microsoft 365 retrieval evaluation workbench**: local, reproducible, fair and explicit about what cannot be ranked or concluded. Being smaller than a general LLM observability suite is acceptable if its Microsoft retrieval evidence is demonstrably trustworthy.
""",
)

write(
    "product/DIFFERENTIATION_STRATEGY.md",
    header(
        "Differentiation Strategy",
        "How the product converts scientific honesty and Microsoft 365 expertise into durable user value.",
    )
    + """
## Strategic wedge

General RAG evaluation suites are broad; Microsoft's own evaluation surfaces are ecosystem-coupled. Copilot RAG Benchmark can own the narrow seam where enterprise truth matters most: **will this retrieval configuration return the right evidence under the right permissions, with an auditable comparison?**

## Five differentiated pillars

1. **Comparability-gated evidence.** Same snapshot, query set, K, filters, result unit, ranking semantics and ACL assumptions are machine-checked; failed checks change the permitted conclusion, not just a footnote.
2. **Microsoft semantics without fiction.** Copilot derived ordering only when every returned hit has a score; Graph provider order; Work IQ unranked; connector KQL refusal rather than silently unscoped execution; explicit delegated-identity limits.
3. **Failure-aware and statistically honest decisions.** The primary paired comparison is intent-to-treat over a matched attempt set; failed calls are penalized, not silently dropped. The regression gate has a true inconclusive state and strict CI fails closed.
4. **Provenance that cannot be quietly rewritten.** Dataset record content and manifest provenance are separately frozen for a run; export sidecars preserve synthetic/source/licence and ACL metadata across CSV, Parquet and BEIR interchange.
5. **Evidence-first local UX.** Run pages expose valid n, missing counts, failure penalties, ranking policy and comparability blockers; Query Inspector and Compare expose query-level evidence; outbound model use is never implicit.

## What must not be copied from competitors

- A single blended "RAG quality" leaderboard score.
- LLM-as-judge scores labelled as objective ground truth.
- Provider score-magnitude comparisons across different scoring semantics.
- Trace dashboards or agent orchestration that would dilute the retrieval-evaluation wedge.

## Proof assets needed to sustain differentiation

- Published independent metric-oracle differential tests and a versioned metric contract.
- A licensed representative tenant pilot with sanitized evidence packets and explicit licence/permission notes.
- Human inter-annotator agreement and judge calibration reports.
- A reproducible experiment bundle format and GitHub Action regression gate.

## Positioning statement

For AI evaluation engineers and Microsoft 365 architects who need to decide whether a retrieval change actually improves enterprise evidence quality, **Copilot RAG Benchmark** is a local-first, open-source evaluation workbench that separates retrieval, answer and grounding evidence, enforces comparability and reports uncertainty honestly. Unlike broad LLM observability suites, it is built around Microsoft retrieval semantics, frozen provenance and fail-closed paired decisions.
""",
)

# ---------------------------------------------------------------------------
# Benchmark / methodology documents
# ---------------------------------------------------------------------------
write(
    "benchmark/METRIC_DEFINITIONS.md",
    header(
        "Metric Definitions (Metric Implementation Version 2.0)",
        "Normative implementation semantics for retrieval, answer-artifact and statistical measures.",
    )
    + """
## Relevance and rank units

- `Rel_q` is the set of documents with a qrel `grade >= relevance_threshold` (default 1). Grade 0 is explicitly non-relevant. An unjudged document is non-relevant for set metrics and has zero gain for nDCG; positive unjudged relevance is rejected.
- `K` is the run's fixed top-K. Metrics inspect only the first K returned slots.
- A **ranking slot** is one provider-returned hit position. A mapped document seen earlier and any unmapped hit becomes a zero-gain slot (`None` internally). Later documents are **not promoted**.
- `ranking_policy` is provider-declared per response: `provider_order`, `score_desc_derived` or `unranked`. MRR/MAP/nDCG are undefined when it is `unranked`.

## Retrieval metric table

| Key | Formula / convention | Defined when | Note |
|---|---|---|---|
| `precision@K` | number of distinct judged-relevant mapped documents in the top-K slots divided by K | Always for a completed call | Denominator is K, not returned-hit count |
| `recall@K` | distinct judged-relevant retrieved in top K divided by `|Rel_q|` | `|Rel_q| > 0` | `Recited` ids are deduplicated, but rank metrics retain slots |
| `hit_rate@K` | 1 if at least one judged-relevant document is retrieved, else 0 | `|Rel_q| > 0` | Macro mean is success rate |
| `mrr@K` | reciprocal 1-based rank of first judged-relevant document, else 0 | `|Rel_q| > 0` and not unranked | Duplicate/unmapped slots count as ranks |
| `map@K` | `sum(P@i for relevant rank i<=K) / min(|Rel_q|, K)` | `|Rel_q| > 0` and not unranked | Relevant document at a later rank contributes; duplicate slot is non-relevant |
| `ndcg@K` | `DCG@K / IDCG@K`; `DCG=sum((2^grade-1)/log2(rank+1))`; zero gain for unjudged/duplicate/unmapped slots; `IDCG` from all grade>0 documents sorted descending, truncated to K | At least one grade>0 judgment and not unranked | Exponential gain, not linear `grade/log2`; threshold does not remove grade>0 ideals |
| `coverage@K` (micro) | `|union(completed retrieved ids) ∩ union(completed relevant docs)| / |union(completed relevant docs)|` | At least one relevant judgment across completed calls | Set-union across queries; swapped relevant docs can still yield high micro coverage. Shown as summary metric; not paired per query |
| `duplicate_rate@K` | duplicate mapped hits among returned slots / all returned hits | At least one hit | Lower is better; diagnostic only |
| `missing_source_rate@K` | hits with no resolved corpus document and no source URL / all returned hits | At least one hit | Lower is better; diagnostic only |

MRR, MAP and nDCG are withheld (`null`) for `unranked` responses. Metadata rates and set metrics remain available as diagnostics where defined.

## Undefined, failed and failure-penalized values

- A completed query with no positive qrel has `None` for recall/hit/MRR/MAP/nDCG; these are excluded from that metric's ordinary complete-case denominator and counted as `missing` with valid `n`.
- A failed provider call has no ordinary metric value. Its query remains in error rate/attempt counts.
- The **intent-to-treat (ITT) paired series** includes a failed call as the worst bounded value only when that metric would be structurally eligible for that query: `0.0` for higher-is-better metrics, `1.0` for lower-is-better rates (`duplicate_rate`, `missing_source_rate`). Failed calls on queries with no eligible positive qrels remain `None`, matching completed-but-undefined exclusions.
- Provider summaries include both the ordinary completed-query mean and a separately labelled `failure_penalized_mean`, with `failure_penalized_n`, number of failed queries penalized and number ineligible/excluded.
- A report must display valid `n`, missingness and failure penalties whenever it displays a mean; never replace undefined by zero silently.

## Answer-artifact and judge measures

The deterministic answer evaluator checks citation rank/range, mapping to in-context evidence, qrel relevance of cited documents, quoted span support and claim token coverage. Reference token F1/exact match use NFKC and case-fold token normalization; they are lexical overlap measures, **not SQuAD-normalized or semantic entailment**. LLM-judge outputs (`supported`, `unsupported`, `not_addressed`, etc.) are stored as uncalibrated estimates with prompt/model provenance and repeat agreement; they are never merged into retrieval means.

## Versioning and migration

Metric implementation version **2.0** introduced zero-gain duplicate slots and ranking-policy withholding. New runs stamp `metric_version` in the run config; attempting to create a run with an unsupported explicit version fails. Runs without a recorded metric version are legacy snapshots and must not be silently normalized into v2 comparisons. See [DECISION_LOG.md](../planning/DECISION_LOG.md) ADR-001/ADR-003.
""",
)

write(
    "benchmark/MATHEMATICAL_VALIDATION.md",
    header(
        "Mathematical Validation",
        "Baseline defects, independent hand calculations, metamorphic invariants and residual validation gaps.",
    )
    + """
## Validation strategy

Validation is layered: (1) hand-computed worked examples with exact arithmetic; (2) metamorphic/property checks that should hold independent of implementation; (3) regression tests for every defect found in audit; and (4) statistical simulations for paired resampling/test behavior. The implementation is independent of the test reference expressions where practical; no metric is trusted solely because it matches a copied formula from the module docstring.

## Worked example

For judgments `a:3, b:0, c:1, d:2`, response order `a,b,c,d`, K=4:

- `Precision@4 = 3/4`; `Recall@4 = 3/3 = 1`; `Hit = 1`; `MRR = 1`.
- Relevant ranks for binary threshold=1 are 1, 3, 4; `AP@4 = (1/1 + 2/3 + 3/4)/min(3,4) = 0.8056`.
- `DCG = 7 + 0/log2(3) + 1/log2(4) + 3/log2(5)`; `IDCG = 7 + 3/log2(3) + 1/log2(4)`; `nDCG = DCG/IDCG`.

For duplicate response `[a, a, b]` with relevant `{a,b}`, K=3:

- Slots are `a, None, b`; `Precision=2/3`, `Recall=1`, `MRR=1`.
- `MAP=(1 + (2/3))/min(2,3) = 5/6` (not 1.0).
- `nDCG=(1 + 0 + 0.5)/(1 + 1/log2(3))` (not 1.0).
- Clean `[a,b,x]` yields different rank metrics, correctly reflecting the extra non-relevant slot.

For `unranked`, `Precision/Recall/Hit` still compute on the set; `MRR/MAP/nDCG` are `null`.

## Metamorphic and edge properties

| Property | Expected invariant | Covered by |
|---|---|---|
| Irrelevant result appended after K | Changing hits beyond K cannot change any @K metric | Truncation tests and duplicate-after-cutoff test |
| Duplicate slot preservation | Inserting a repeated mapped hit after a relevant rank does not promote later documents | Duplicate/slot tests |
| K denominator | Precision always divides by K, not number of returned hits | K-truncation test |
| No relevant qrels | Recall/Hit/MRR/MAP/nDCG are undefined, not zero | Undefined-state tests |
| Empty retrieval with positive qrels | Recall/Hit/MRR/MAP/nDCG/Precision are zero; rates null | Metrics tests |
| Unranked policy | MRR/MAP/nDCG null regardless of list order | Unranked test |
| Exact repeated evaluation | Same inputs/seed produce identical values and CIs | Determinism tests |
| Paired direction | Swapping left/right flips difference sign and preserves absolute magnitude | Paired CI tests |
| Small n | No CI when n<2; no claims of equivalence from non-significance | Statistical tests |
| Failed-call eligibility | No-positive-qrel failed call is excluded from ITT; eligible failed call scores 0/1 | Statistical validity tests |

## Statistical validation

- `paired_sign_flip_test` enumerates all `2^n` sign patterns for n≤14; e.g. three strictly positive differences give two-sided exact `p=0.25`, and one non-zero difference gives `p=1.0`.
- `paired_effect_size_cohens_dz([1,2,3]) = 2.0`; zero variance returns `None` rather than infinity.
- Holm adjustment is monotone and controls family-wise error under independence/PRDS; tests verify monotonicity and undefined-preservation.
- Regression gate uses three outcomes: detected, no-regression within declared non-inferiority tolerance, or inconclusive. A wide CI with an observed drop is always inconclusive, not a pass.

## Residual validation gaps

- No checked-in differential run against `trec_eval`/`ir_measures`; exponential-gain nDCG and AP denominator conventions must be mapped explicitly before such comparison.
- Randomized reference-oracle and property-based tests are recommended (registry `RAG-METRIC-021`) to supplement hand examples.
- Answer evaluation has no semantic entailment reference; lexical checks are validated only as lexical functions.
""",
)

write(
    "benchmark/EVALUATION_METHODOLOGY.md",
    header(
        "Evaluation Methodology",
        "Separate retrieval, generation/grounding and end-to-end evaluation layers; evidence requirements and non-claims.",
    )
    + """
## Why three layers

Retrieval asks whether the right enterprise evidence was found and ordered. Generation/grounding asks whether a model answer is supported by that evidence, relevant, correct and complete. End-to-end asks whether the complete workflow delivered acceptable quality within latency/cost budgets. A single score can improve because a model wrote more confidently while retrieval got worse. This project therefore **never collapses** the layers into one unexplained number.

## Evidence requirements by layer

| Layer / task | Minimum evidence | Output | Current status and boundary |
|---|---|---|---|
| Retrieval relevance | Frozen queries + corpus + qrels (`query_id`, `document_id`, `grade`) + top-K result identities | Precision/Recall/Hit/MRR/MAP/nDCG; duplicate/missing-source rates; coverage | Implemented and tested. Synthetic/local evidence is not live Microsoft 365 quality. Provider ranking policy gates rank metrics. |
| Retrieval comparison | Same dataset content + manifest digest, selected/attempted query set, K, relevance threshold, filters/ACL assumptions, result unit, ranking semantics, freshness declaration | Comparability status; paired ITT differences; bootstrap CI/sign-flip/d_z/Holm; gate | Implemented; blocking checks set `rankings_allowed=false`. External index contents cannot be frozen. |
| Deterministic answer/citation checks | Answer artifact with claims/citations + recorded top-K evidence + qrels/judgments + optional expected answer/supporting evidence | Citation coverage, in-context/relevant rates, claim support/coverage, lexical reference overlap | Implemented; lexical checks only. No claim of semantic entailment. |
| Grounding / faithfulness | Answer + evidence + a defined evaluator (human rubric or calibrated model judge) with prompts/version/repeats | Claim-level support/contradiction estimates, agreement/uncertainty, optional calibration | Experimental single-judge workflow only; uncalibrated. Semantic groundedness is missing. |
| Answer correctness / completeness | Reference answer or required-fact rubric, ideally human-adjudicated | Correctness/completeness estimates with provenance | Token overlap exists; semantic completeness missing. |
| End-to-end | Retrieval + generation + citation/grounding records + latency + usage/cost + failure states | Layer-specific scorecard, cost/latency and reliability without composite | Components exist; no unified validated enterprise workflow or live pilot. |

## Retrieval evaluation protocol

1. Freeze dataset version and content digest; record provenance manifest digest. Any mutation invalidates reuse.
2. Select the query set and record it. A run is a full selected-query × selected-provider matrix; partial runs remain diagnostic until complete.
3. Record provider capabilities, execution mode, index freshness/corpus binding, delegated identity assumptions, result limit and ranking policy.
4. Execute with bounded concurrency/retries and checkpointed per-query evidence. Respect provider constraints: never invent scores, ranks, filters or permission trimming.
5. Compute per-query metrics only against qrels. Distinguish defined zero, structural undefined and failed call.
6. Apply comparability checks before comparing providers. Report status, blockers/warnings and permitted interpretations with the numbers.
7. Compare on the same attempted query ids. Use failure-penalized ITT series with explicit eligibility; never silently condition on joint success.
8. Report mean/median, n, CIs, effect sizes, adjusted p-values and failure/coverage penalties; do not call practical significance from a small sample.

## Ambiguity and fairness

- **Relevant** means `grade >= relevance_threshold`; grade 0 is explicitly non-relevant; unjudged is non-relevant for set metrics and zero gain. nDCG ideal uses all `grade>0` gains, so nondefault thresholds need sensitivity analysis.
  `metrics.threshold_sensitivity_evaluations(...)` is an auxiliary helper across multiple integer thresholds (>=1): it returns QueryEvaluation per sorted threshold from the primary evaluator, so binary set metrics move while nDCG stays grade-based/all-positive. The authenticated `GET /api/runs/<id>/threshold-sensitivity?thresholds=1,2` recomputes completed persisted responses per provider with bootstrap CIs, a primary-threshold flag and an explicit ITT caveat (failed calls excluded; invalid/zero values 400). JSON reports include the field, Markdown/HTML reports render caveated tables, and Run Dashboard exposes a collapsed Threshold sensitivity (auxiliary) panel. It never changes a run's configured threshold or its primary metrics; CSV stays per-query-only by design.
- **Filters** must be expressible by every selected provider; mixed local/remote filter engines block filtered rankings because syntax acceptance does not prove case-folding/type/missing-field equivalence.
- **ACL/permissions:** local corpus ACLs without query `access_context` block comparability; service-side trimming with a signed-in identity cannot be assumed equal to dataset context. Provider-truthful scope is mandatory.
- **Result units:** document vs passage must match; passage-level evaluation needs passage judgments, not document qrels alone.
- **Ordering:** provider array order is not assumed relevance order unless declared; Work IQ is unranked; Copilot score-derived only when all returned hits have scores and ties are broken deterministically.
- **R-Precision@K:** precision among the top `min(R, K)` ranked slots, where `R` is the count of judged relevant documents. It is rank-gated and undefined for `R=0` or unranked responses; it is not Recall@K and adds no credit beyond that capped cutoff.
- **Capped recall@K:** relevant documents retrieved in the top K divided by `min(R, K)`, where `R` is the judged relevant count. This normalizes Recall@K to its attainable ceiling `min(R, K)/R`; undefined for `R=0`. It is a ceiling-aware diagnostic, not Recall@K itself.

## LLM-as-judge protocol

Use a fixed system prompt and rubric, a single untrusted-data JSON payload (not concatenated instructions), strict output parsing and explicit model/version/temperature/repeat metadata. Record raw judge output where safe. Repeats measure consistency, not truth. Human calibration is required before a judge estimate informs a quality claim. No confidence number may be invented without empirical calibration.

## Reporting and limitations

Reports include metric definitions, comparability, exclusions/failure counts, uncertainty and limitations. Raw provider responses are excluded by default. Synthetic data must stay visibly labelled. Historical research documents dated 2026-12-18 are treated as design research, not proof the current code implements every intended metric. Where a research proposal conflicts with current code, this document and the generated registry describe the shipped implementation and the gap is tracked.
""",
)

write(
    "benchmark/STATISTICAL_METHODS.md",
    header(
        "Statistical Methods",
        "Estimands, paired resampling, tests, multiplicity, non-inferiority gates and interpretation limits.",
    )
    + """
## Primary comparison estimand

For two configurations evaluated on the **same attempted query set** for a metric family, the paired difference is `D_q = metric_right(q) - metric_left(q)`. The reported difference is the arithmetic mean of `D_q` over the target family. Higher-is-better metrics use the usual direction; duplicate/missing-source rates are lower-is-better.

The gate/comparison primary series is **intent-to-treat (ITT) failure-penalized**:

- Completed query with a defined metric contributes its numeric value.
- Completed query with a structurally undefined metric (e.g. no positive qrel) contributes a missing value and is excluded for that metric, counted in `missing`.
- Failed call contributes the worst bounded value (`0.0` higher-is-better, `1.0` lower-is-better rate) **only if the metric is structurally eligible** for that query. Eligibility uses positive qrels for recall/hit/MRR/MAP/coverage and positive-grade count for nDCG; undefined-by-design failures stay missing.
- Ordinary provider summaries use complete-case means over completed defined values and separately expose `failure_penalized_mean` and both denominators.

If attempted query sets differ, paired rankings are blocked; the paired series uses only shared attempted ids for diagnostics and the gate is `not_evaluated`.

## Uncertainty, tests and effect size

| Quantity | Method | Interpretation |
|---|---|---|
| Mean / median / quantiles | Deterministic descriptive statistics; linear interpolation for percentiles | Observed sample summaries only |
| 95% CI | Seeded percentile bootstrap over paired query-level differences (default 1000 draws) | Query-sampling variability over the benchmark queries, not annotation error, external index drift or model uncertainty |
| Two-sided p-value | Paired sign-flip randomization test: exact enumeration `2^n` for ≤14 non-zero differences; otherwise seeded Monte Carlo with plus-one correction | Tests symmetric zero-mean shift under exchangeability assumptions; not a posterior probability |
| Effect size | Signed Cohen's `d_z = mean(D) / sd(D)`; `null` for n<2 or zero variance | Standardized paired shift on this sample; descriptive |
| Multiplicity | Holm-Bonferroni adjustment across paired metric keys returned for the comparison | Family-wise error control under valid assumptions; exploratory comparisons still need pre-registration |
| Legacy `probability_improved` | Fraction of bootstrap resamples with mean difference >0 | Compatibility field only; descriptive fraction, **not** probability of improvement |

`small_sample_warning` is emitted for n<30. n<2 has no CI/test. The warning informs interpretation; it does not forbid analysis, and a non-significant result is never proof of equivalence.

## Regression gate

The gate is a pre-declared, single-metric decision using the 95% paired percentile CI and declared tolerance `max_drop` (0–1).

| Decision | Higher-is-better | Lower-is-better |
|---|---|---|
| `regression_detected` | `difference <= -max_drop` **and** `ci_high < 0` | `difference >= max_drop` **and** `ci_low > 0` |
| `no_regression_detected` | worse-side bound `ci_low >= -max_drop` (non-inferiority within tolerance) | worse-side bound `ci_high <= max_drop` |
| `inconclusive` | Neither rule above holds | Neither rule above holds |
| `not_evaluated` | rankings withheld, metric missing, or comparison not comparable | same |
| `insufficient_evidence` | n<2 or CI/difference unavailable | same |

`--fail-on-regression` exits non-zero on detected regression; `--require-gate-evidence` exits non-zero unless decision is **exactly** `no_regression_detected`. Inconclusive and not-evaluated are never passes.

## Ordering, seeds and multiplicity scope

Comparison bootstrap draw count uses an explicit override or the minimum of both runs' declared sample budgets; the seed is the symmetric minimum of both run seeds unless extended later. `seed_used`, both sides' seeds and both sample counts are included in the comparison payload, making output independent of argument order. A single gate does not adjust across metrics or repeated looks; the Holm-adjusted p-values are computed across paired metric keys in one comparison.

## Planning requirements

Current reliability is bounded by benchmark sample size and construction. Before a high-stakes live evaluation, pre-register the primary metric, K, tolerance, sample size/MDE and stopping plan.

`statistics.paired_power_guidance(differences, alpha=0.05, target_power=0.80)` provides a bounded **normal-approximation** planning aid over observed per-query metric differences. It reports the MDE at the observed n, the approximate number of pairs required to detect the observed mean with the requested power, and the implied power at n. It is explicitly not a significance test: it treats observed differences as the effect/variance model, ignores multiplicity, clustering and non-normality, and requires at least two non-constant differences. Compare payloads expose this under each paired metric's additive `power_guidance` field, and the Compare page renders it in a collapsed **Power & MDE planning** disclosure; it is planning metadata only and does not alter differences, p-values, confidence intervals or regression-gate decisions. `statistics.paired_power_simulation(...)` adds a deterministic seeded Monte Carlo power check over a hypothesised effect grid using the observed paired SD (normal sample-mean model, two-sided alpha), Wilson interval and analytic-power comparison; it is a planning aid, not a test or guarantee. The Compare API accepts opt-in `power_simulation=1` to add a per-metric deterministic Monte Carlo `power_simulation` summary; default payloads and differences are unchanged, while Compare-page/report presentation and dependence-aware/cluster bootstrap and equivalence tests remain roadmap items (`RAG-STATS-013` to `015`). The compare CLI exposes the opt-in flag via --power-simulation and its JSON output includes the summary. The Compare page adds an opt-in switch that re-requests the API and shows seeded effect rows with power CI, analytic comparison and tolerance.
""",
)

write(
    "benchmark/COMPARABILITY_FRAMEWORK.md",
    header(
        "Comparability Framework",
        "Four practical comparison classes, blocking checks and Microsoft-specific ranking/permission constraints.",
    )
    + f"""
## Comparison classes

The engine uses three machine statuses plus semantic withholding; the four practical classes below map to them.

| Class | Machine state / conditions | Permitted conclusion |
|---|---|---|
| **Directly comparable** | `status=comparable`, `rankings_allowed=true`; all integrity checks pass, same dataset content/manifest/query set/K/threshold/result unit/ranking policy/filter engine/access rules, no fixture-vs-live ambiguity, run terminal | Directional provider differences and CI/gate interpretation within declared tolerance and disclosed synthetic/label limitations |
| **Comparable with limitations** | `status=limited`; non-blocking warnings exist **and** no failed `blocks_ranking` check (e.g. disclosed single-provider context or benign metadata caveat) | Side-by-side diagnostics with visible warning; only metrics the checks permit; gate only if `rankings_allowed=true` |
| **Exploratory comparison** | `status=not_comparable` or `rankings_allowed=false` due to a blocking mismatch (ranking/filter/ACL/unit/limit/snapshot/partial-run/observed-policy issue) | Inspect individual queries/errors and design a valid run; no league table or regression gate |
| **Not comparable** | Different dataset snapshot/content/manifest, provider query set, K, result unit or permission basis that cannot be reconciled | No paired quality conclusion; re-run on matched frozen evidence |

`rankings_allowed` is derived from failed checks with `impact == "blocks_ranking"` rather than from a decorative status badge. Any withheld run with a terminal-completeness failure is diagnostic only.

## Check matrix

{table(["Area", "Check IDs", "Failure consequence"], [
    ["Frozen evidence", "shared_dataset_snapshot, same_dataset_digest, run_completeness", "Different content/manifest or nonterminal run blocks rankings"],
    ["Query/limit alignment", "same_query_set (attempted ids), same_top_k, same_relevance_threshold", "Attempted-set mismatch, K mismatch or relevance-threshold mismatch blocks ranking comparisons"],
    ["Failure handling", "paired_failure_parity", "Imbalance is disclosed; failures remain ITT-penalized rather than dropped"],
    ["Result semantics", "result_unit, ranking_semantics, observed_ranking_semantics, score_semantics", "Unit/policy mismatch or unranked/mixed observed policy blocks rankings; raw score magnitudes never compared"],
    ["Filters", "filter_support, filter_semantic_equivalence", "Unsupported filters block; mixed filter engines on filtered queries block while syntax-only equivalence would overclaim"],
    ["Align cv", "access_context", "Remote identity mismatch, ACL corpus without query context, or unverified trimming blocks rankings"],
    ["Provider execution", "result_limit, corpus_binding, index_freshness, execution_mode", "Provider limit below K, missing tenant/freshness declaration or fixture-vs-live artifacts block ranking claims"],
    ["Disclosure", "score_semantics (informational), synthetic_data", "Synthetic/limitation text accompanies every report; never hides behind one composite score"],
])}

## Microsoft-specific rules

- **Copilot Retrieval API:** documented unordered results/extracts. If every returned hit after normalization has a numeric relevance score, the adapter declares `score_desc_derived` with stable canonical tie-break; otherwise `unranked`. Missing scores are recorded (`missing_score_hits`), never zero-filled. `externalItem` is accepted without filters only; canonical filters are refused because connector schema fields are deployment-specific and invalid KQL can run unfiltered. One dataSource per request; limits 25 results / 1500 query characters by contract; live licence still unverified.
- **Graph Search:** native `provider_order` for supported entity searches; no numeric score is invented. Pagination capability must match implementation (currently first request only; tracked honesty gap). Filtered query text and unsupported scopes fail closed. Live smoke is limited to a few unfiltered queries; ACL equivalence and throttling remain unverified.
- **Work IQ retrieve:** preview MCP grounding passages; result array order is **not documented as relevance order**, so both capability and responses declare `unranked`. Only explicit `contentProtection.status == "allowed"` hits enter context; missing/blocked/failed/unrecognized results are withheld before top-K budget and any model call. Application-only access is not assumed.
- **Custom RAG:** local hashed/bag-of-words baselines declare `provider_order`; optional plugins must declare their own policy truthfully. Provider count is not a quality objective.

## Fairness protocol

Use identical queries and judgments, K, result unit, filters, corpus binding, permission context, query transformations, evaluation metrics and attempt set. For generation, also match model, prompt, context budget/token budget, timeout and retry policy where the question is retrieval rather than end-to-end. Different provider capabilities may make full matching impossible; classify as exploratory instead of forcing a ranking.
""",
)

write(
    "benchmark/REPRODUCIBILITY.md",
    header(
        "Reproducibility Guide",
        "What is frozen, what is deterministic, what is only configuration-reproducible and what cannot be guaranteed.",
    )
    + """
## Three reproducibility levels

| Level | Meaning | Where supported |
|---|---|---|
| **Deterministic local execution** | Same dataset content, run config, code/metric version and environment produce the same metrics and seeded uncertainty outputs | Local reference retrievers, metrics, statistics, report renderers |
| **Configuration reproducibility** | Same declared configuration and versions are recorded so a re-run is comparable if the external system has not changed | Remote provider adapters; exact external state is not frozen |
| **Best-effort external replay** | Provider index contents, permission state, model weights/service version, throttling and Tenancy configuration may change between calls | Live Microsoft 365, hosted judges and hosted generators |

No report may upgrade an external provider experiment to deterministic reproducibility. A fixture run validates adapter behavior, not live service quality.

## Frozen inputs and run manifest

1. **Dataset record content digest** (`content_sha256`) covers documents, queries, qrels and access/context/filter/evidence fields. It excludes derived `languages` and cached content hash fields. Dataset load verifies stored checksum; runs record `dataset_sha256`.
2. **Dataset manifest provenance digest** (`dataset_manifest_sha256`) covers identity/version/name, description, `synthetic`, `source`, `license`, `created_at`, tags and metadata but excludes derived fields. `RunConfig.dataset_manifest_sha256` is frozen at run creation and rechecked before resume/analysis; rewriting synthetic→enterprise or source/licence is detected.
3. **Metric implementation version** is recorded (`metric_version="2.0"` for new runs). Explicit unsupported versions fail; changing denominator/rank rules requires a version bump.
4. **Run configuration** includes provider configs (with public secrets redacted when exposed), K, query subset, concurrency, retry/backoff/timeouts, seed, bootstrap samples, raw-storage and environment.
5. **Environment snapshot** records application/Python versions, platform/machine, OS, timezone, UTC capture time and optional caller-supplied code commit.
6. **Prompt/rubric provenance** for generation and judges records model, endpoint class, prompt/template hashes or text, sampling parameters, repeat count and consent; raw responses are omitted from default exports.

## Seed and sampling discipline

Uncertainty/randomization seeds are explicit. Comparisons derive a symmetric seed from both runs (minimum) so swapping operands does not change the bootstrap draws, sample budget or p-value adjustment. Both sides' seeds and sample counts are returned. Local retrieval and synthetic dataset generation are seeded.

## Execution durability and environment changes

Per-item checkpoints persist provider result/evaluation and attempt identity. SQLite WAL, schema `user_version`, v1→v2 migration and atomic finalization protect existing workspaces. Cross-process leases prevent a second executor; expired orphan state is recovered. Pausing/cancelling at terminal boundary cannot overwrite cancellation. Dataset saves use file locks and atomic replacement; replacement remains visible to new readers while active runs rely on frozen checksums.

These guarantee process reliability, not external provenance. The original dataset version is not archived automatically when `replace=true`; a team needing retention must export or snapshot versions.

## Re-execution checklist

- Use the same code commit and metric version (or report migration explicitly).
- Confirm `dataset_sha256` and `dataset_manifest_sha256` match the original run; do not regenerate/replace the dataset casually.
- Supply the same seed, bootstrap sample budget, K, threshold, query set, filters, timeout/retry policy and raw-storage option.
- Record external provider corpus binding/index freshness and note that live index, licence and model changes cannot be frozen.
- Compare against the original terminal snapshot, not an interim/paused view.
- Export a report together with its manifest and another independent export to verify byte-stable/reserialize equivalence.

## What cannot be reproduced exactly

- Microsoft 365 tenant search index state, trimming decisions, service deployment versions and preview MCP schemas.
- External model completions when provider-side sampling changes despite matching parameters, or when service models are silently updated.
- Timing/latency under varying network, throttling and tenant load.
- Human judgments without a controlled annotation protocol and preserved artifact version.
- A nondeterministic custom plugin. Plugin authors must document their own guarantees.
""",
)

write(
    "benchmark/JUDGE_CALIBRATION.md",
    header(
        "LLM Judge Calibration",
        "What the current judge computes, why it is uncalibrated, and the evidence required before a calibrated grounding claim.",
    )
    + """
## Current capability and status

The repository provides a consent-gated OpenAI-compatible LLM judge workflow for imported answer artifacts, a calibration-packet/scoring utility for human ratings, and raw-safe persistence of judge estimates. It is **experimental and uncalibrated**: no representative human-labeled validation study has been executed, so model verdicts must be labelled estimates and never objective ground truth.

## What is computed today

- **Per-claim structured verdicts:** the judge must return strict JSON with claim-level categories (e.g. supported/unsupported/not addressed, contradiction/irrelevance fields according to contract) and no free-form score expectation.
- **Repeated judging:** configurable repeated calls are averaged for a mean verdict and raw agreement/consistency is reported. Availability of valid repeats affects the denominator; missing/invalid calls are not silently treated as positive.
- **Human packet and statistics:** calibration utilities accept human ratings and judge ratings and compute agreement, rank correlation and categorical agreement statistics (Spearman/Kendall, Cohen-style kappa where defined), with explicit missing-pair handling.
- **Provenance:** stored estimates include model/endpoint class, prompt/rubric reference, parameters, consent, timestamp and response metadata; API tokens are not stored.

## Why this is not calibration

Self-consistency measures whether repeated stochastic calls agree, not whether they agree with human/ground-truth annotation. A judge may be highly repeatable and systematically biased. No calibration intercept/slope, threshold selection, subgroup fairness analysis, confidence interval or human adjudication study is currently validated on representative data.

## Calibration protocol required

1. **Define construct and rubric.** Select the target (claim factual support, partial support, contradiction, answer completeness, contextual relevance). Pre-register categories, token-level span requirements, abstention rules and acceptable evidence.
2. **Build a stratified gold set.** Sample representative enterprise questions/answers across provider, document type, language, answer length, citation density, sensitive/temporal cases and easy/hard strata. At least two independent trained annotators per item.
3. **Adjudicate disagreements.** Preserve original ratings, adjudicated label, annotator identity (pseudonymous operationally), rationale and confidence. Report inter-annotator agreement separately from judge-human agreement.
4. **Evaluate with uncertainty.** Report per-class precision/recall/F1, macro agreement, quadratic-weighted kappa or Krippendorff alpha, rank correlation for ordinal grades, calibration curves and confidence intervals by stratum. Report missing/abstained items in denominators.
5. **Tune only on a development split.** Avoid thresholding on the test split. Keep frozen held-out gold data. Version prompts, rubrics and judge model snapshots.
6. **Test robustness.** Position/order of evidence, reversed answers, distracting passages, prompt variants, multilingual cases and repeated calls. Publish sensitivity, not just headline agreement.
7. **Calibrate confidence.** Report empirical accuracy by score/repeat-consistency band. Only then may a probability-calibrated confidence or selective-answer threshold be offered and versioned.

## Current gaps

- No calibrated semantic groundedness/faithfulness or completeness and no validated multi-judge aggregate; a descriptive disagreement summary exists only.
- No live judge/generator provider validation (only fake/local transports tested).
- No in-app human annotation/adjudication or immutable override history.
- Known ChatML/Llama/Gemma/DeepSeek full-width delimiters are rejected before send, but arbitrary tokenizer-specific encodings and endpoint behavior remain unknown.

Until the protocol is completed, UI and reports must say **“Uncalibrated LLM-judge estimate”**, avoid ranking providers on judge scores, and keep deterministic citation/lexical measures separate from judge output.
""",
)

write(
    "benchmark/DATASET_QUALITY.md",
    header(
        "Dataset Quality and Provenance",
        "Construction standards, validation, known synthetic-data limitations and the representative-dataset gap.",
    )
    + """
## What makes a benchmark dataset usable

A dataset needs frozen identity and provenance (source, licence, synthetic status, collection method, annotation protocol), complete record-level structure (documents, queries, qrels, optional expected answers/supporting evidence), consistent referential integrity (unique ids, known documents, ACL/document consistency, filter fields, query access contexts) and coverage representative of the deployment scenario.

## Implemented validation and integrity

- **Manifest and content:** versioned manifest; canonical documents/queries/qrels; checksum on save/load; manifest provenance digest separate from content digest.
- **Structural validation:** unique ids, valid references from qrels/evidence to documents/queries, duplicate qrel detection/conflict rejection, nonempty required text, grade/rationale typing, structured `supporting_evidence` must decode to a list.
- **ACL and access context:** documents may carry `allowed_principals`; empty list is deny-all and preserved through Parquet native lists; query `access_context` enables local authorization trimming. A dataset declaring ACLs without query access context is flagged; comparability blocks rankings on that gap.
- **Filters:** query filters must be present in provider capability declarations; mixed filter engines on filtered queries block ranking equivalence.
- **Provenance:** synthetic flag/source/licence/name stored in manifest and included in run-frozen manifest digest. Portable export sidecars retain them and structured extension fields for CSV/Parquet/BEIR; imports validate and preserve.
- **Version history:** dataset versions are separate directories. Replacement is atomic and locked, but old versions are not automatically archived.

## Synthetic enterprise generator

The deterministic generator provides 52 documents and 27 queries with 99 judgments (seed 20260717 default) covering enterprise document collections, ACLs, filters, access contexts and reference answers. It is valuable for machinery/regression tests and demonstrations. It is **not** representative enterprise quality evidence: language/template diversity, annotation independence, multi-hop reasoning, adversarial and unanswerable cases, temporal drift and human relevance review remain limited.

## Dataset quality report to accompany every benchmark

Report: dataset id/version, content digest, manifest digest, synthetic flag, source/licence, document/query/judgment counts, relevant grade distribution, queries without positive judgments, documents with ACLs, queries with access context, filter use, language coverage, generation/annotation method, known exclusions and any warnings. Never summarize only by one aggregate “quality score”.

## Missing evidence and roadmap

1. **Representative consented enterprise dataset** with documented collection, redaction, consent, licensing and annotation. This is the highest scientific gap.
2. **Human review queue** for synthetic queries/qrels before benchmarking.
3. **Structured datasheet and annotation lineage:** collection protocol, annotator agreement, per-judgment history/adjudication.
4. **Scenario diversity:** multi-hop, temporal, unanswerable/negative, adversarial, multilingual and access-control edge cases with bias controls.
5. **Retention/version archive** for historical dataset snapshots and explicit index snapshot metadata for remote providers.

Do not treat synthetic dataset results as proof of Microsoft 365 or production RAG quality. They validate the evaluation machinery and support regression detection under a controlled corpus.
""",
)

# ---------------------------------------------------------------------------
# Engineering documents
# ---------------------------------------------------------------------------
write(
    "engineering/ARCHITECTURE_REVIEW.md",
    header(
        "Architecture Review",
        "Current boundaries, baseline findings, remediations, remaining risks and recommended architecture.",
    )
    + """
## Architecture at a glance

```
Browser (React + Fluent UI React v9, Vite)
        │ authenticated loopback HTTP + bearer session
        ▼
Python API / CLI (Typer, stdlib HTTP server)
        │
        ├─ comparability / preflight ──► datasets + manifest provenance
        ├─ runner (concurrency, retries, leases, checkpoints)
        │        ├─ provider adapters (local, Graph, Copilot Retrieval, Work IQ, plugins)
        │        └─ RunStore (SQLite WAL, run_items, evaluations, leases)
        ├─ metrics (pure functions, metric v2.0)
        ├─ statistics (paired bootstrap, sign-flip, d_z, Holm)
        ├─ analysis (comparability, provider aggregates, paired comparison, gate)
        ├─ reporting (JSON/CSV/Markdown/HTML)
        └─ answer evaluation / extraction / consent-gated LLM generation + judgment
```

The Python package is the single behavioral authority. CLI and API delegate to the same functions; the browser renders engine results rather than reimplementing metric arithmetic. The desktop Tauri scaffold launches the local stack but has no packaging/installer evidence.

## Review findings and disposition

| ID | Finding | Severity | Resolution in this program |
|---|---|---|---|
| AR-01 | Rank metrics computed for unranked provider responses; Work IQ order misrepresented | Critical | `ranking_policy` gating in metrics; Work IQ declares unranked; Copilot score-derived only when all hits scored |
| AR-02 | Duplicate mapped hits did not consume ranks; inconsistent MRR/MAP/nDCG | Critical | Slot model with zero-gain duplicates; metric version 2.0; worked/regression tests |
| AR-03 | Failures dropped from paired comparison; non-significant/inconclusive gate passed | Critical | ITT failure penalties with structural eligibility; three-outcome gate; strict CLI flags |
| AR-04 | No cross-process ownership; pause/cancel/finalize races could lose/overwrite state | Critical | Database lease + heartbeat, atomic finalization, orphan cancel recovery; race tests |
| AR-05 | Checkpoint persistence error could be misclassified as provider failure and hidden | High | Narrow provider try/except; worker supervisor pauses for persistence errors; resume test |
| AR-06 | Dataset provenance not frozen; replacement/export sidecars lost synthetic/source/ACL fields; save race | High | Manifest digest freeze; sidecars + validators; file locks; concurrent test |
| AR-07 | Outbound content protections and workspace upload policy bypassable | Critical | Fail-closed contentProtection before storage/export; workspace opt-in for remote endpoints; consent tests |
| AR-08 | Provider config/error redaction incomplete; unsafe source URLs/CSV formulas | High | Recursive redaction; URL allowlist; CSV neutralization; regression tests |
| AR-09 | UI/trends mixed snapshots and synthetic runs; interim rankings looked comparable | High | Dataset identity/sample fields; run completeness blocker; trend labels; copy/tests |
| AR-10 | Dead configuration/helper and unbounded request semantics | Medium | `reset_failed_items` removed; `RunConfig.metrics` remains persisted legacy debt and API idempotency is still open, both tracked in the registry |

## Strengths worth preserving

- Pure metric/statistical functions with models separated from persistence.
- Provider adapter interface normalized around observable responses, not vendor internal reasoning.
- Local-first loopback API with static containment, CSP and bearer token.
- Explicit lifecycle state machine with per-item durable records rather than one monolithic result blob.
- Extensive fixture, negative-path and robustness tests; deterministic seeded probes.

## Remaining architectural risks

1. **External state cannot be frozen.** Microsoft 365 index/permission state, hosted model snapshots and throttling vary. Manifest captures declared binding/freshness but cannot attest remote content.
2. **HTTP transport cancellation is incomplete at DNS resolution.** Response bodies are capped, deadlines are checked between chunks, and blocked TCP connect/socket I/O is cooperatively cancelled via socket hooks; platform DNS name resolution remains uninterruptible.
3. **Plugin trust equals workspace trust at import time.** Top-level plugin import/registration executes in the parent; optional subprocess isolation and macOS sandbox confine only factory construction/query execution. Disclose this remaining boundary.
4. **API idempotency is opt-in and route-scoped.** Supported run-creating POST routes honor durable Idempotency-Key claims, and the first-party client reuses keys on retryable submissions; callers that omit a key or use unsupported routes can still duplicate work after ambiguous network failures.
5. **Tauri package distribution not evidenced.** Offline Cargo format, clippy, check, test and build now succeed with the available cache (verified 2026-12-19); clean-machine signed installer and bundled-sidecar flow remain unverified.
6. **Representative data/calibration gap dominates scientific validity.** No architecture refactor substitutes for a consented enterprise dataset and human calibration.

## Recommended next architecture work

- Validate cancellation/deadline behavior under DNS and connect failures and keep socket-level regression tests.
- Add idempotency-key persistence around run-creation/retry routes; make retry semantics explicit in API schema.
- Resolve the persisted `RunConfig.metrics` compatibility question (validate/implement or versioned removal); add OpenAPI generation only after route contracts stabilize.
- Extend backup/restore verification and sustained load tests before packaging claims.
- Keep deterministic answer checks separate from judge estimate schema; version judge/rubric contracts and calibration datasets.
""",
)

write(
    "engineering/PROVIDER_CAPABILITIES.md",
    header(
        "Provider Capabilities and Evidence",
        "Truthful per-provider contract, ranking/filter semantics and verification status.",
    )
    + """
## Capability matrix

| Provider | Execution / auth | Ordering policy | Filters | Content protection | Verification status | Key constraints |
|---|---|---|---|---|---|---|
| **local-hash / BM25, vector, hybrid, rerank** (reference family) | In-process local; no network | `provider_order` per deterministic scorer | Local metadata filters/ACL trimming with access context | No outbound call | Deterministic local tests verified | Hashed/lexical baselines, not semantic quality; optional sentence-transformers model not locally verified |
| **copilot-retrieval** | Live Microsoft 365 delegated (Graph token) or fixture | `score_desc_derived` only when every returned hit has a numeric relevance score and canonical tie-break; else `unranked` | Canonical filters refused for `externalItem`; no silent KQL; one dataSource | N/A answer generation; hits retained locally | Adapter fixture tests verified; live smoke reached service but HTTP 403 missing valid Copilot licence | Limits 25 results / 1500-char query; unordered result array; missing scores not invented |
| **graph-search** | Live Microsoft Graph delegated or fixture | `provider_order` (native search order); no score magnitude comparison | Dataset filters must be supported by adapter; unsupported fail closed | N/A | Fixture tests verified; limited live smoke returned hits for unfiltered queries | Pagination capability currently over-declared vs first-page implementation; ACL/throttling/live freshness unverified |
| **workiq-retrieve** | Preview MCP delegated endpoint or fixture | `unranked` (array order not documented as relevance) | Adapter schema; unsupported arguments fail | Only explicit `contentProtection.status=="allowed"` passes; missing/blocked/failed/unrecognized withheld before top-K and extraction | Fixture tests including withheld-hit budget verified; live not enabled in tested tenant | Preview schema/tools may drift; store schema evidence; no application-only substitute assumed |
| **Third-party plugin** | Trusted Python module path; optional child-process worker with optional macOS OS sandbox | Provider-declared, observed policy checked | Provider schema/contract | Provider responsibility | Example plugin, SHA-256 pinning and optional isolation tests verified | Top-level import/registration stays trusted and unconfined in the parent; optional child factory/query isolation and macOS sandbox only; no cross-platform OS sandbox |
| **Generic REST, Azure AI Search and vector stores** | Live/fixture adapters for Azure AI Search REST, custom HTTPS JSON REST, OpenSearch-compatible, Qdrant, Weaviate GraphQL, Chroma v2 REST and optional pgvector/psycopg | Provider-defined score/order semantics; no cross-provider comparability claim | Unsupported filter/pagination requests fail closed via capability declarations | Provider responsibility | Fixture contract tests verified; live services not verified | Field mapping varies by adapter; vector-store adapters use deterministic local hashing query embeddings, not semantic models; pgvector is optional; no live compatibility claim |

## Required declaration fields

Every provider config/capability record should state: execution mode (`fixture`, `local`, `live`), auth/token source, supported operations, maximum K/query/result constraints, ordering/ranking semantics (live and observed), filter support and semantics, ACL/permission behavior, index/corpus binding and freshness declaration, pagination, streaming/retries, content-protection behavior where relevant, and declared vs observed limitations.

## Cross-provider comparison prerequisites

- Same frozen dataset **content digest and provenance digest** and same terminal run.
- Same selected/attempted query set and K; same relevance threshold.
- Same result unit (document vs passage) and limits sufficient to retrieve K.
- No fixture-vs-live or synthetic/live claim confusion.
- Ordering semantics compatible or metrics withheld; score magnitudes never compared.
- Filter capability and semantics compatible; mixed local/remote filter engines on filtered queries block rankings.
- Permission/access context assumptions compatible; local ACL corpus requires query `access_context`; remote trimming cannot be assumed equal.
- Same corpus binding/freshness and execution mode declarations.
- Paired ITT failure handling with parity diagnostic.

## Capability honesty obligations

Capability text is not marketing copy. Where implementation lacks pagination or cancellation, the declaration must say so or be corrected before claiming the capability. Graph Search now declares `pagination=false`: it requests only the first page and records `moreResultsAvailable`; cursor traversal is unimplemented. Work IQ and Copilot adapter normalization must be rechecked when vendor schemas change; the Work IQ schema digest/type validation gap is tracked in the registry.

## Live verification evidence boundary

The only recorded live smoke is documented in `docs/LIVE_VALIDATION.md`: limited Microsoft Graph search returned hits, while Copilot Retrieval returned HTTP 403 `User does not have valid license` and Work IQ was not enabled. This is **not broad live validation** of Microsoft 365 retrieval quality, permissions, throttling, pagination or preview stability. No live judge/generator provider validation is recorded.
""",
)

write(
    "engineering/PERFORMANCE_REVIEW.md",
    header(
        "Performance Review",
        "Measured baseline and post-remediation probe results, workload shape, bottlenecks and missing load evidence.",
    )
    + """
## Measurement method

`scripts/performance_probe.py` builds a seeded synthetic benchmark, runs `run_benchmark` plus timing trials in a local workspace, and reports median wall seconds, pairs per second, process peak RSS and trial statuses. Baseline measured with `--copies 1 --trials 3 --json` on the same machine/environment recorded in the baseline artifact directory (`/tmp/copilot-rag-audit-baseline-20261219/`). Post-remediation used the same command.

## Measured comparison

| Metric | Baseline commit `73fe863` | Post-remediation working tree | Interpretation |
|---|---|---|---|
| Workload | 54 query/provider pairs, 52 documents, 27 queries, 99 judgments | Same synthetic workload | Synthetic local baseline only; not Microsoft 365 or large-corpus SLA |
| Median `run_benchmark` seconds | 0.0615 s | 0.0600 s | Difference ≈0.0018 s (≈2.9%); within run-to-run noise at this scale — **no speedup claim** |
| Approximate pairs/second | ~878 | ~904 | Derived from medians; informational only |
| Peak RSS | See probe payload (`process_peak_rss_mib`) | Measured in post-fix JSON | Includes probe process, not server/dashboard/desktop memory |

## Throughput and scaling considerations

- Local retrieval is in-process Python with small corpora; sub-millisecond per pair is expected. It says nothing about remote latency, network retries, rate limits or large tenant indexes.
- Concurrency is bounded and retries/backoff are persisted per item; SQLite WAL allows readers during execution, but sustained multi-writer contention has not been load-tested.
- Provider metric summaries and query matrices recompute per run detail request; large runs/report downloads may hit CPU/memory/size limits not exercised by 54 pairs.
- HTTP response bodies are bounded to 16 MiB and read in chunks with deadline checks; no total end-to-end socket cancellation yet and no benchmark under slow/stalled network servers.
- Frontend bundle splitting and deterministic charts exist; large-table rendering is unvirtualized and not profiled at production scale.

## Baseline defects affecting reliability more than speed

Duplicate execution, finalization races, lost provenance and failure-conditioned comparisons were correctness/reliability issues, not latency. The fixes add lease/heartbeat, manifest checks and extra comparability checks; local probe shows no material regression at this scale.

## Recommended performance qualification

1. Keep the reproducible probe in release gates and serialize results with environment metadata.
2. Add 1k/10k synthetic document and 100–10k query runs, multiple K and concurrency 1/4/16, reporting p50/p95 per query, RSS and DB size.
3. Add HTTP stall/cancel and 16 MiB-boundary tests with a controlled local server.
4. Add concurrent executor/reader soak and SQLite lock contention measurements.
5. Profile API run-detail aggregation and report generation for large runs before adding virtualization.
6. Measure Tauri/standalone memory and startup only when packaged builds exist.
""",
)

write(
    "engineering/SECURITY_REVIEW.md",
    header(
        "Security and Privacy Review",
        "Implemented local-first controls, remediated flaws and residual risk.",
    )
    + """
## Security model

- **Trust boundary:** the local OS user and workspace are trusted; provider responses, imported datasets/fixtures, Markdown/HTML and optional LLM outputs are untrusted data. Python plugins are trusted code with workspace privileges.
- **Network surface:** loopback HTTP API only, authenticated bearer session, restrictive Host/Origin, static path containment, security headers/CSP, bounded JSON body, no-store caching.
- **Secrets:** delegated OAuth tokens via PKCE/keyring or environment; no provider client secret; secrets never in reports; recursive redaction of public provider config; no workspace plaintext token store.
- **Outbound content:** non-loopback answer generation/judging requires workspace `privacy.allow_external_content_upload=true` and explicit per-request consent; loopback endpoints stay local without the opt-in and receive no server API key. Work IQ hits with unrecognized/missing/non-allowed content protection never enter stored hits or model context.
- **Output safety:** HTML/Markdown escaping, URL scheme allowlist, CSV formula neutralization, default omission of raw responses from exports, role-based disclosure of untrusted answer content.

## Findings and resolutions

| Area | Risk at baseline | Remediation in working tree | Residual / test evidence |
|---|---|---|---|
| Loopback API | Binding/CSRF/traversal/auth design already strong | Verified mounted auth, constant-time bearer compare, Origin/Host checks, path containment, CSP/no sniff/no-store | Load/DoS and dependency advisories not freshly scanned |
| Provider settings and errors | Nested/camelCase secrets could leak; Basic/camelCase/quoted free-form secrets and truncate-before-redact ordering were weak | Recursive mapping redaction; free-form redaction covers Bearer/Basic, token/API/password/secret forms and quoted values, then truncates provider messages | Best-effort text redaction is not a substitute for never logging credentials; tests cover representative forms |
| Loopback model keys | Server API key could be sent to localhost model endpoint | Omit Authorization for loopback in generation/judge, report `api_key_used=false` | Tested in LLM answer generation; ensure both paths remain aligned |
| Workspace upload policy | Setting existed but remote calls not gated in code | Shared `require_external_content_upload` before remote transport; loopback allowed; consent retained | Unit/API tests; live remote provider validation absent |
| Work IQ content | Non-allow `contentProtection` normalized/hit exposed | Withhold before hit storage and top-K budget; legacy unsafe rows refused before outbound calls | Defense-in-depth tests both provider and model boundary |
| Fixtures | Path traversal/absolute outside workspace possible | Resolve and require within workspace root | Regression test |
| Unsafe links | `javascript:`/`data:`/malformed URL could render clickable | `safeHttpUrl` only http/https; visible withheld notice | Unit test and inspector use |
| CSV injection | Whitespace-prefixed formula cells could execute in spreadsheets | Trim-leading detection of `= + - @` and tab/CR/LF; apostrophe escape | Regression test; ordinary text unchanged |
| Dataset import | Malformed evidence caused raw exceptions; native empty ACL widened to unrestricted | Typed DatasetValidationError; empty list stays deny-all | Hardening tests |
| Fixture vs live | Fixture-run results could be mislabeled as live providers | Comparability fixture check warns; live validation limits documented | No fixture-vs-live ranking claim allowed |

## Privacy copy correction

Session gate, Settings, Builder and product docs now disclose the consent-gated non-loopback model path instead of claiming external LLM/judge capability is absent. Loopback-only engine operation is stated precisely: the default retrieval path remains local; outbound generation/judging is explicit and workspace-gated.

## Residual risks and operational boundaries

- **In-place encryption at rest is not provided**; optional `backup-encrypt`/`restore-decrypt` protects stopped-workspace backups with chunked AES-256-GCM, but live SQLite/raw responses remain plaintext beyond OS/disk controls.
- **Plugins remain trusted code**: top-level import/registration runs in the engine process; optional subprocess isolation confines only factory/query execution, and optional macOS OS sandbox adds writes/network confinement for the child. No cross-platform OS sandbox or import-time confinement.
- **Tokenizer-specific prompt control sequences** are not fully neutralized; structural JSON boundary and strict parsing reduce but do not eliminate injection.
- **Redaction is best-effort**, not a formal taint-tracking data-loss prevention system. Never include credentials in error messages; prefer error codes/categories over free text from providers.
- **No freshly completed online dependency advisory audit or independent trusted signature verification**; offline component-inventory SBOM/licence material and HMAC manifest signing evidence exist, but CI definitions are not observed evidence.
- **In-place encryption**, secure deletion/retention and managed key lifecycle policies are not implemented product features; optional encrypted stopped-workspace backups are described above.
- **External endpoints:** validate HTTPS (except explicit loopback), do not log URLs containing credentials, and treat redirects carefully.

## Security release checklist

1. Run dependency/advisory scan for Python, Node and Rust lockfiles against the release commit; record results and exceptions.
2. Generate CycloneDX/SPDX SBOM and third-party notices; verify licences.
3. Test secret redaction with representative error payloads and ensure request Authorization never appears; verify logs/crash output.
4. Exercise consent denial, workspace flag denial, loopback-no-key, unsafe fixture path, URL allowlist, CSV/HTML escaping and contentProtection denial in CI.
5. Add OpenAPI/API error schema tests for malformed bodies and size limits.
6. Threat-model Tauri packaging/updater/signing before distributing binaries.
""",
)

write(
    "engineering/DATA_INTEGRITY.md",
    header(
        "Data Integrity",
        "Dataset, run, checkpoint, export and migration invariants, with verified failure modes.",
    )
    + """
## Invariants

| Object | Invariant | Enforcement |
|---|---|---|
| Dataset content | Canonical records survive JSON/JSONL/CSV/Parquet/BEIR roundtrip; content checksum stable | Canonical serialization/validation, `content_sha256`, sidecars for format-omitted fields |
| Dataset manifest provenance | `synthetic`, `source`, `licence`, name/version identity are frozen into a run and cannot change silently | `dataset_manifest_sha256` in run config; rechecked before resume/resume/detail |
| ACLs | Explicit deny-all (`[]`) is not widened to unrestricted (`null`/absent) | Native Parquet empty-list parser; roundtrip tests; ACL corpus without query context blocks comparability |
| Malformed evidence | Invalid `supporting_evidence` JSON returns typed DatasetValidationError | CSV/Parquet validation tests |
| Dataset replacement | Readers see old or new complete version, never a removed/partial directory; checkpoints backup names unique | Advisory file lock + per-key lock + atomic directory replacement; concurrent test |
| Run evidence | Each completed/failed provider call is durable before run advances; evaluation errors are worker errors, not provider failures | Runner per-item transaction; checkpoint fault injection test resumes to completed |
| Run ownership | At most one executor owns a run lease; duplicate executor refused; expired lease recoverable | SQLite `run_leases` + heartbeat + TTL; tests |
| Finalization | Persisted status/counts determine terminal state; cancel/pause cannot be overwritten by stale finalization | Atomic `finalize_run` transaction; race and orphan tests |
| Export | Standard reports omit raw responses by default; CSV/HTML/Markdown/JSON escape untrusted content | Renderer helpers and report tests |

## Schema compatibility and migration

SQLite schema uses `PRAGMA user_version`. Current version is **3**, adding `api_idempotency` on top of v2 `run_leases`. Initialization refuses nonzero mismatches/unversioned nonempty databases unless an explicit migration applies; v1/v2→3 migrations are additive and preserve runs. `tests/test_sqlite_schema_version.py` covers fresh DB, v1/v2 migrations, rollback and refusal states. Pydantic manifests/artifacts reject unsupported schema versions; run config records metric implementation version.

## Failure scenarios tested

- Duplicate concurrent executor blocked by lease.
- Cancel requested while last provider call is in flight yields final cancelled state with preserved completed evidence.
- Orphaned `running` run without lease can be cancelled/settled.
- Simulated `sqlite3.OperationalError` during checkpoint pauses run, preserves zero misclassified provider failures, then resumes when lock clears.
- Concurrent dataset saves with `replace=True` and simultaneous readers see complete dataset with no missing snapshot.
- Manifest provenance rewrite (synthetic→non-synthetic/source change) makes existing run detail/resume fail closed.
- Malformed Parquet native ACL/evidence errors are typed; empty ACL stays deny-all.

## Known gaps and operational guidance

- Replacement with old-version archival is not automatic. Export or retain version directories before replace.
- Run `copilot-rag-benchmark -w <workspace> integrity --json` for a read-only SQLite audit (integrity_check, foreign_key_check, schema version/table count). It never migrates or repairs and does not coordinate with active writers; use it during maintenance. Tests cover a clean workspace, restored directory copy with a demo dataset and a corrupted database returning exit3.

### Built-in stopped-workspace snapshot and restore

Use the top-level commands during maintenance while every writer is stopped:

```sh
copilot-rag-benchmark -w <workspace> backup <fresh-backup-path> --json
copilot-rag-benchmark restore <backup-directory> <fresh-restored-path> --json
```

Both commands require `config.toml` to be a valid regular file and `benchmark.sqlite3` to be a regular (non-symlink) file, validate the source with the read-only integrity report, copy the entire workspace into a hidden sibling temp directory with symlinks preserved, validate the copied temp directory, and only then rename it to the requested fresh destination. Other workspace symlinks are preserved as links and their targets are not dereferenced by the copy. The commands refuse an existing destination and a destination inside the source; on copy/validation failure the temp directory is removed and the destination is not created. The receipt records schema/integrity details, `online_snapshot:false`, and the stopped-writers requirement. These are local full-directory snapshots: no online SQLite snapshot, global writer lock, rotation, encryption, signature or RPO/RTO guarantee. Stop `serve`, runs, auth/API and CLI writers first. The manual runbook below remains the fallback for moving a damaged workspace aside and for longer-term retention.

### Stopped-workspace backup/restore runbook

1. Stop every writer and its process: `serve`, in-flight `run`/resume, auth/API callers and any CLI command using this workspace. Do not copy a live database or its `-wal`/`-shm` sidecars as a backup.
2. With writers stopped, copy the **entire workspace directory** to a sibling path (for example `cp -a <workspace> <workspace-backup-YYYYMMDD>`; on Windows use Explorer or `robocopy /E`). This retains `config.toml`, `benchmark.sqlite3`, datasets, run evidence, indexes, logs and exports. A database file alone is not a complete workspace backup because referenced documents live on disk.
3. Run `copilot-rag-benchmark -w <workspace> integrity --json` on the source and the backup. Require `ok:true`, `integrity_check:["ok"]`, zero foreign-key violations and supported schema; any false/error means stop and preserve both copies for diagnosis, never auto-repair.
4. Restore by choosing a fresh destination while no writer uses it: move the damaged workspace aside (never delete it), copy the backup directory to the intended path and run `integrity --json` plus a `datasets list` check. Repoint CLI `-w` (or the API server) at the restored path only after both pass.
5. Record backup time/path, source workspace label, schema version, integrity output and restore operator outside the repository; backups contain enterprise content and raw responses unless excluded. Use the optional encrypted stopped-workspace backup workflow (`backup-encrypt`/`restore-decrypt`) where appropriate; otherwise store plaintext backups under OS-controlled encrypted storage with appropriate retention. Live SQLite and raw responses remain plaintext.
6. A copied directory is a point-in-time snapshot; changes after the copy are not included. Re-run any interrupted benchmark after restore rather than assuming a partial run is valid. This runbook is a local single-host procedure, not an RPO/RTO or hot-backup guarantee.
- External provider index contents, permission trimming and hosted model versions cannot be frozen; only declared binding/freshness and configuration are recorded.
- SQLite handles local single-host concurrency; do not place the database on a network filesystem and assume POSIX/Windows advisory lock semantics across hosts.
- Keep raw response storage off unless needed for debugging; raw payloads contain enterprise content, live workspace storage remains plaintext beyond OS controls, and optional `backup-encrypt` protects only stopped-workspace backups.
""",
)

debt = [i for i in ITEMS if i["current"] in {"needs", "partial", "missing", "planned", "live_blocked", "deferred"}]
write(
    "engineering/TECHNICAL_DEBT.md",
    header(
        "Technical Debt Register",
        f"{len(debt)} open/deferred registry records with evidence, impact and proposed paydown.",
    )
    + f"""
## Debt summary

The registry carries **{len(ITEMS)}** candidates; **{len(debt)}** are not fully verified in the current working tree (including missing features and deliberately deferred non-goals). Remediated correctness defects are no longer open debt but remain listed in [REMEDIATION_TRACKER.md](../planning/REMEDIATION_TRACKER.md).

{table(["ID", "Domain", "Debt / gap", "Status", "Effort", "Paydown"], [[i["id"], DOMAIN_TEXT[i["domain"]]["label"], i["name"], i["current_label"], i["effort"], i["change"]] for i in ranked(debt)])}

## Highest-leverage paydown order

1. **Legacy configuration debt:** resolve or version the persisted `RunConfig.metrics` compatibility question before it misleads future contributors.
2. **Transport correctness:** total connect/header deadline and cooperative in-flight cancellation, Work IQ preview schema drift, Graph cursor pagination implementation.
3. **Data/evaluation validity:** representative consented dataset, human calibration workflow, power/MDE, dependence-aware resampling.
4. **Reliability evidence:** API idempotency, load/contention tests, backup/restore.
5. **Release hardening:** SBOM/notices, dependency audit evidence, Tauri build/packaging and Linux/Windows CI observation.
""",
)

dependency_lines = [
    "graph LR",
]
for item in ITEMS:
    if item["deps"]:
        for dep in item["deps"]:
            dependency_lines.append(
                f'    n_{item["id"].replace("-", "_")}["{item["id"]}"] --> '
                f'n_{dep.replace("-", "_")}["{dep}"]'
            )
critical_path = [
    "RAG-METRIC-013",
    "RAG-RUNNER-004",
    "RAG-DATASET-013",
    "RAG-PROVIDER-003",
    "RAG-EVAL-010",
    "RAG-STATS-013",
    "RAG-ARCH-005",
]
write(
    "engineering/DEPENDENCY_GRAPH.md",
    header(
        "Dependency Graph",
        "Registry dependencies, domain map and critical path.",
    )
    + f"""
## Domain counts

{table(["Domain", "Items", "Must", "Should", "Could", "Won't"], [[DOMAIN_TEXT[d]["label"], BY_DOMAIN[d], sum(1 for i in ITEMS if i["domain"] == d and i["moscow"] == "Must"), sum(1 for i in ITEMS if i["domain"] == d and i["moscow"] == "Should"), sum(1 for i in ITEMS if i["domain"] == d and i["moscow"] == "Could"), sum(1 for i in ITEMS if i["domain"] == d and i["moscow"] == "Won't")] for d in DOMAINS])}

## Critical path

`{" → ".join(critical_path)}`

## Explicit dependency edges ({sum(len(i["deps"]) for i in ITEMS)})

Only declared prerequisites are shown. Domain co-membership is not a dependency.

```mermaid
{chr(10).join(dependency_lines)}
```

For machine-readable edges use `dependencies` on each item in [program_registry.json](../audit/program_registry.json).
""",
)

# ---------------------------------------------------------------------------
# Design documents
# ---------------------------------------------------------------------------
write(
    "design/UX_AUDIT.md",
    header(
        "UX Audit",
        "Baseline usability, trust, accessibility and state-retention issues with remediation status.",
    )
    + """
## Audit scope and method

Code-level review of the React/Fluent UI application, API contracts, tests and Playwright E2E flows at baseline commit `73fe863`; remediation verified by component tests, typecheck, production build and browser smoke. Axe smoke at baseline was limited to a 1440×1000 desktop viewport.

## Issues found and status

| ID | Issue | User impact | Status in working tree |
|---|---|---|---|
| UX-01 | Active/paused/partial runs could show badge-comparable rankings | Users compare interim snapshots or expose gate verdicts prematurely | **Fixed:** run completeness check withholds rankings; panel shows diagnostic state |
| UX-02 | Trend charts could mix dataset snapshots, providers and synthetic runs without clear identity/sample size | False performance trend conclusions | **Fixed:** dataset id/version/digest, synthetic flag, completed/attempted/failed counts and provider key in trend payloads/UI/tables |
| UX-03 | “Real / imported” labels for non-synthetic user data | Overstates provenance/quality | **Fixed:** neutral “User-supplied · provenance not independently verified” / “not synthetic” labels |
| UX-04 | Privacy copy said no external path / judge not enabled despite consent-gated Evaluation Lab | Users form wrong data-flow expectations | **Fixed:** Settings, SessionGate, Builder accurately state loopback default, workspace opt-in, per-request consent and uncalibrated estimates |
| UX-05 | Metric summaries omitted valid n, missing count and ITT denominators | Means looked complete when queries failed or were undefined | **Fixed:** run tables/chart tables show valid n, missing, ITT mean/n and ineligible counts; Compare shows Holm and d_z |
| UX-06 | Query Inspector grade badge ignored relevance threshold | Verdict disagreed with metrics for nondefault thresholds | **Fixed:** threshold-aware judge/badge helper; default 1 |
| UX-07 | Source links accepted unsafe schemes/malformed URLs | Unsafe clickable URL from provider data | **Fixed:** `safeHttpUrl` http/https allowlist, withheld notice, unit tests |
| UX-08 | Responsive/collapsed navigation lost accessible names; route changes lacked title/focus/announcement | Screen-reader/keyboard navigation confusing | **Fixed:** always-present aria-label, document title, main focus and polite route status |
| UX-09 | Negative remaining ETA values could render | Looks broken/untrustworthy | **Fixed:** server/UI clamp non-negative duration |
| UX-10 | Background refetch errors wiped rendered run/compare evidence | Users lose context during transient network/API failure | **Fixed:** all evidence-bearing views retain loaded data with warning and Retry (or redirect to cached latest); only no-data errors use ErrorBlock. Invalidate-then-reject tests cover RunDashboard, Compare, Overview, Runs, ResultsRedirect, Reports, Query Inspector, Evaluation Lab, StoredJudgeEstimates, Settings, BenchmarkBuilder, Datasets and Providers. Deliberate fail-closed exceptions: WorkspaceGate statusQuery (security boundary) and BenchmarkBuilder preflightQuery (fresh per payload, gcTime0; stale preflight cannot authorize start). AppShell status indicator is not evidence. |
| UX-11 | Wording said “right/left is better/worse” when rankings were withheld | Reintroduced ranking judgement blocked by comparability | **Fixed:** diagnostic wording “scored higher on this metric; rankings withheld” |
| UX-12 | Evaluation Lab async file read/import race | Slow older read could replace newer selection | **Fixed:** monotonic generation guard discards stale completions/errors; regression test uses deferred slow read |
| UX-13 | Long-running Lab generation/judge had no progress/cancel | UI appears frozen; navigation loses sense of activity | **Partial:** elapsed seconds, client-side AbortController Stop waiting, and beforeunload warning; server work can continue, no job cancel/recovery, SPA navigation unblocked; registry |
| UX-14 | Axe smoke lacks contrast/aria-prohibited checks and mobile widths | Accessibility defects may escape CI | **Partial:** tablet/mobile Playwright projects now run responsive axe including color-contrast, overflow, skip-link focus and reading order; manual screen-reader/AT and broader keyboard-only audit remain open; registry |
| UX-15 | Interim Report preview/download labeling | Partial reports could be mistaken for terminal evidence | **Open/partial:** copy must consistently label interim and name downloads accordingly; registry |
| UX-16 | Provider cards derive readiness from labels instead of readiness fields | Could present unavailable provider as ready | **Open/partial:** consume authoritative registry readiness; registry |

## Trust and information architecture

The hierarchy is sound: Overview (workspace health) → Datasets/Providers (evidence and capability inputs) → Benchmarks (configuration) → Runs/Results (evidence) → Compare (paired inference) → Reports (frozen artifact). The audit’s primary recommendation is **evidence-first semantics over decorative status badges**: every visual means must state what is comparable, what is missing and why.

## Accessibility observations

Strengths: semantic buttons/links with explicit names; visible focus; skip-to-content; reduced motion setting; keyboard command palette; charts paired with `<details>` data tables; status/empty states. Risks: many icon-only controls need verified accessible names; responsive rail label hiding was a real failure; contrast and ARIA-prohibited attributes were not covered by baseline axe rules; charts canvas needs accessible summary; table overflow requires keyboard access. Manual testing remains necessary.

## State and error UX

Loading, empty and error blocks are clear when first-loading. Preserve loaded evidence during transient background failure and show a retry banner. Avoid destructive overwrites in async workflows via sequence numbers/AbortController. Keep navigation context when generation fails. Ensure partial results remain inspectable after cancellation as **diagnostic**, not ranked evidence.
""",
)

write(
    "design/FLUENT_2_REVIEW.md",
    header(
        "Fluent 2 Review",
        "How well the application uses Microsoft Fluent 2 and Fluent UI React v9, and what remains.",
    )
    + """
## What is implemented

- **Foundation:** Fluent UI React v9 (`@fluentui/react-components` and icons) with `FluentProvider`, built-in themes and local dark/light/high-contrast selection through the theme store.
- **Layout:** application shell with brand block, command-palette trigger, grouped primary/analysis navigation, sidebar collapse (Ctrl/Cmd+B), responsive rail behavior, status bar with active run/poll state, skip link and main landmark.
- **Components:** Button (primary/secondary/subtle), Tabs, Tooltip, Dialog/Inspector, Inputs/Select/Combobox-style fields as implemented, badges/notices, cards/panels, progress bars, data tables and chart containers styled with Fluent tokens rather than hard-coded arbitrary colors.
- **Token usage:** semantic Fluent color tokens in CSS (`--colorNeutral*`, `--colorSubtle*`, `--colorStatus*` etc. as defined by app stylesheet), elevation/border radius, consistent spacing and typography scales.
- **Interaction:** command palette, keyboard shortcuts, reduce-motion preference, visible focus, tooltips for icon/collapsed controls, detail disclosure for charts.
- **Content:** product insight flows emphasize definitions, evidence and limitations rather than decorative hero/marketing layouts.

## Strengths

1. Native Microsoft visual language fits the enterprise Microsoft 365 audience.
2. Fluent components supply expected keyboard, focus and ARIA behavior where correctly labeled.
3. Evidence density is handled with tables, tabs, structured notices and progressive disclosure rather than card overload.
4. Theme/density tokens and local-first no-telemetry posture reinforce the professional audit tool feel.

## Review findings

| Area | Observation | Recommendation |
|---|---|---|
| Navigation labels | Collapsed/responsive rail hid `.nav-label` while `aria-label` was conditional | **Fixed:** persistent accessible name; keep icon+tooltip coherent at all widths |
| Density/consistency | Some bespoke CSS panels/tables on top of Fluent components | Continue migrating repeated panel/section/badge primitives to shared components; avoid forking Fluent internals |
| Page hierarchy | PageHeader/SectionHeader patterns present | Add automated heading-outline and route-title verification |
| Chart accessibility | Data tables exist under details | Ensure summary data and limitation text are reachable; add chart descriptions and test screen reader semantics |
| Feedback | Toast/live announcements exist for several actions | Add consistent accessible live notification for long jobs, filter changes and route transitions (route status added) |
| Responsive UX | Desktop-first tables and fixed-width controls | Test 320–768px widths; define responsive table overflow/sticky actions; avoid relying on hover for essential info |
| Motion | Reduce-motion option exists | Honor prefers-reduced-motion by default and ensure animations have non-motion feedback |
| Copy tone | Several stale overclaims/absolute privacy claims found | **Fixed key copy:** align all UI text with actual consent-gated behavior and uncalibrated judge status; use neutral provenance wording |

## Verdict

The app is a credible Fluent 2 enterprise workbench rather than a generic dashboard template. Its remaining design debt is refinement and accessibility coverage, not a visual-system reset. Avoid redesign churn while core scientific validation gaps remain open.
""",
)

write(
    "design/SCREEN_BY_SCREEN_REVIEW.md",
    header(
        "Screen-by-Screen Review",
        "Purpose, current strengths, defects and next step for each principal screen.",
    )
    + """
| Screen / component | User job | Strengths | Issues found / status | Recommended next improvement |
|---|---|---|---|---|
| **Session gate** | Authenticate browser tab to local engine | Clear token field, local-session model, reconnect help | Privacy copy implied no external path; **fixed** to disclose workspace opt-in/consent accurately | Keep token out of history/storage; test expired-session recovery |
| **App shell / sidebar** | Navigate and see active-run status | Grouped navigation, command palette, collapse, status bar | Responsive/collapsed accessible names and route title/focus; **fixed** | Verify narrow-width names/keyboard order in expanded axe run |
| **Overview** | Workspace health, recent runs, trends and factory reset/demo controls | Actionable counts, synthetic/demo path, status widgets | Trends could mix snapshots/synthetic; **fixed data/UI identities**; background errors still replace content in places | Keep last data on refetch errors; make seed/demo provenance prominent |
| **Datasets** | Inventory, inspect, import, validate and generate datasets | Schema/ACL/qrels visibility, explicit synthetic warnings, guarded mutations | “Real/imported” label overstated; **fixed neutral copy**; provider/readiness visual checks remain | Show manifest provenance digest and export sidecars in dataset detail |
| **Providers** | Understand configured providers, readiness and limits | Capability/limits shown, test-independent status fields | Some readiness labels inferred rather than authority; **open** | Render runnable_now/modes/auth readiness from typed registry; disclose fixture vs live |
| **Benchmarks (Builder)** | Configure dataset/providers/metrics/execution/consent | Staged flow, preflight, disclaimer, defaults preserve user edits | Stale “judge not enabled” notice; **fixed** accurate Evaluation Lab copy and consent caveat | Surface manifest/query-subset/failure policy and preflight blockers before submit |
| **Runs list** | Find, filter and manage benchmark runs | Status/provenance labels, retry-failed path | “Imported/real” label overstated; **fixed neutral copy** | Highlight incomplete/paused runs as diagnostic in list |
| **Run dashboard** | Monitor execution, review evidence and metrics | Live progress, controls, provider table, charts, failures, Inspector | Interim snapshots could look comparable; tables lacked valid n/ITT; refetch error wiped view; ETA negative; **fixed** completeness check, denominator display, retained data, clamp | Add cancellation/progress polish and large-run virtualization after profiling |
| **Query explorer & Query Inspector** | Verify per-query metrics, evidence, trace and raw-safe data | Query-level visibility, threshold-aware badges, metric definitions, accessible charts/tables | Unsafe URL handling/threshold issue; **fixed** URL allowlist and threshold prop | Preserve data on transient error; test threshold=0/>1 and withheld-source paths |
| **Compare studio** | Paired comparison with uncertainty and gate | Same-snapshot guard, difference plot, query disagreements, CI/p-value/d_z/Holm, gate panel | Dropped failures/false pass/order-dependent sampling at baseline; **fixed backend+UI**; withheld wording and result retention **fixed** | Add power/MDE hints and clearer ITT denominator legends |
| **Evaluation Lab** | Evaluate answer artifacts and opt-in models | Deterministic citation/lexical checks separated from judge; explicit consent; provenance | Async file read race fixed; elapsed/client cancel-waiting and beforeunload partial; server job cancellation, SPA block and manual AT review open | Add server-side job cancellation, navigation/result recovery, calibrated-judge labeling everywhere |
| **Reports** | Preview/download run/dataset reports | Multiple formats, safe escaping, raw omission, dataset selections | **fixed** interim badge/notice, progress-keyed regeneration and interim filename; preserve data on errors | Add snapshot identity beyond interim label; preserve data on errors |
| **Settings** | Privacy/retention/about defaults | Preserves defaults from config, clear local-first status | External upload/judge claims inaccurate; **fixed** copy | Show backup/at-rest encryption limitations and dependency/version provenance |
| **Command palette** | Jump/search quickly | Keyboard-first access | Verify all actions have permission/state guards and accessible names | Add recent/section status and no-result explanations |
| **Global errors / empty / loading states** | Understand and recover | Consistent panels and retry controls | Some background errors replace usable content; **partial** | Preserve data + non-blocking stale warning consistently |
""",
)

write(
    "design/DESIGN_IMPROVEMENTS.md",
    header(
        "Design Improvements",
        "Prioritized UX/design work remaining after the honesty and accessibility-critical fixes.",
    )
    + """
## Completed in this program

Trust-critical copy and meaning fixes (provenance labels, privacy/consent disclosure, judge calibration status), comparability withholding for interim runs, dataset/synthetic trend identity, metric n/missing/ITT display, safe URLs, threshold-aware inspector badges, non-negative ETA, accessible route/sidebar names, and evidence-view stale-data retention with warning and Retry (invalidates rejected and cached content retained across the UI). WorkspaceGate remains intentionally fail-closed on status errors and preflight stays fresh per payload; both exceptions are documented. Automated tests/typecheck cover the changed components (see quality scorecard for measured evidence).

## High-priority remaining improvements

| Priority | Improvement | Acceptance |
|---|---|---|
| P1 | Evaluation Lab long-request progress and stop-waiting control | Show elapsed/stage state and let the user abort browser waiting while stating server/remote work may continue |

| P1 | Progress/cancel for long generation/judge jobs | User sees elapsed stage and can cancel without losing completed artifact; no unhandled update after unmount |
| P1 | Interim report labels/download names | Active/nonterminal run exports visibly marked interim in preview, filename and metadata |
| P1 | Responsive accessibility test matrix | Axe contrast/aria rules at mobile/tablet/desktop; keyboard-only and screen-reader manual checklist |
| P1 | Provider readiness authority | Provider cards use runnable_now/execution/readiness fields, never infer availability from labels |
| P2 | Large-table virtualization | Profiled thresholds and virtualization for query/dataset tables; sticky headers and keyboard scroll |
| P2 | Comparable-run context summary | Compare header restates same snapshot, query set, K, threshold, filter/ACL/ranking/fixture checks and failed-call penalty |
| P2 | Statistical interpretation assistance | Inline definitions for Holm p, d_z, non-inferiority tolerance and valid n; avoid generic effect-size labels |
| P2 | Reports visual provenance | Include manifest/content digests, synthetic flag, metric version and chart/table captions consistent with app |
| P2 | Query support/evidence inspectability | Show supporting evidence/judgment rationale and conflicting qrels when present |

## Later ideas

- Saved comparison presets pinned to dataset snapshot/manifest/metric version.
- Filterable failure notebook with copy-safe error codes (never raw secrets).
- Accessible heatmap/table alternative for per-query performance across providers.
- Visual calibration report comparing human vs judge agreement once a real gold set exists.
- Dark/high-contrast contrast audit and reduced-motion polish.

## Explicit non-goals

No decorative redesign, no mobile-native application, no drag-and-drop agent canvas, no composite “RAG score” dial, no AI-generated marketing claims without evidence.
""",
)

# ---------------------------------------------------------------------------
# Planning documents
# ---------------------------------------------------------------------------
write(
    "planning/ROADMAP.md",
    header(
        "Roadmap",
        "Evidence-gated delivery from corrected local foundation toward validated enterprise benchmark capability.",
    )
    + """
## Current position

The program completed baseline capture, high-severity correctness/reliability/security remediation and a first documentation/traceability refresh. The repository is **not at a 9.4 maturity claim**: representative data, human judge calibration, live Microsoft tenant evidence, transport cancellation, power analysis, packaging and cross-platform CI evidence remain open.

## Phase 0 — Baseline and audit (complete)

Commit `73fe86361aeeeab3392c1f496c7a99ad45295047` captured the pre-remediation tree. Evidence: 289 Python tests, 81 UI tests, 83% Python coverage, four Playwright flows, performance probe and environment manifest stored outside the repo under `/tmp/copilot-rag-audit-baseline-20261219/`.

## Phase 1 — Correctness remediation (complete for identified defects)

Ship metric v2.0 semantics (ranking-policy gating, zero-gain duplicate slots), paired ITT failure penalties, sign-flip/d_z/Holm, three-outcome non-inferiority gate, manifest-frozen provenance, sidecar-preserving interchange, Parquet deny-all fix and locked/atomic dataset save.

## Phase 2 — Lifecycle hardening (complete for identified defects)

Ship database run leases/heartbeat, atomic finalization, orphan cancellation, correct checkpoint-error classification and migration v1→v2. Regression tests cover duplicate executor, cancel-last-call, orphan cancel and checkpoint fault recovery.

## Phase 3 — Scientific honesty and UX trust (partial)

Completed: unranked/missing-score semantics, provider filter refusal, content-protection withholding, outbound policy/consent gates, loopback key omission, valid n/missing/ITT display, interim-run ranking withholding, safe URLs/CSV/redaction, privacy/provenance copy and responsive nav accessible names.

Remaining: representative dataset, human calibration, semantic groundedness/completeness, power/MDE, cluster-aware resampling, Evaluation Lab long-request progress/cancellation, expanded accessibility matrix.

## Phase 4 — Provider completeness (plans ready; live blockers)

- Add Work IQ schema digest/type validation and live preview checks with a delegated enabled tenant.
- Implement Graph cursor/page traversal (capability now honestly declares unsupported) and validate trimming/throttling.
- Validate cancellation/deadline behavior under DNS/connect faults and retain socket-level regression coverage.
- Secure a tenant with Copilot Retrieval licence entitlement; capture sanitized live smoke evidence.

## Phase 5 — Data program and research validation

Recruit consenting enterprise pilot; define datasheet/licence/annotation protocol; human-review synthetic and collected qrels; run judge calibration and semantic evaluator validation; publish negative and positive results.

## Phase 6 — Reliability evidence and performance qualification

Add API idempotency, concurrent SQLite soak, HTTP stall/cancel tests, large synthetic runs, backup/restore and integrity audit command. Keep deterministic local probe in release evidence.

## Phase 7 — CI and release hardening

Execute Linux/macOS/Windows CI, expand browser accessibility matrix, generate SBOM/third-party notices, run advisory scans, add mutation/fuzz coverage. Complete Tauri build/signing/installer verification only after clean-machine evidence.

## Release gates

A public “production-ready” claim requires all of: P0/P1 correctness defects closed with regressions; representative consented dataset; calibrated judge/grounding evidence if those metrics are advertised; live provider evidence matching claims; SBOM/dependency checks; cross-platform CI; transport cancellation/load evidence; packaging if binaries are offered.
""",
)

write(
    "planning/PHASES.md",
    header(
        "Phases and Exit Criteria",
        "Phase 0–9 work packages, deliverables, acceptance evidence and current status.",
    )
    + """
| Phase | Scope | Key deliverables | Acceptance / evidence | Status |
|---|---|---|---|---|
| 0 | Baseline & audit | Commit, environment/source manifest, test/coverage/E2E/perf baseline, defect catalog | Reproducible commit; artifacts saved; baseline numbers recorded | Complete |
| 1 | Metrics & statistics | Metric v2.0, ITT/eligibility, three-outcome gate, sign-flip/d_z/Holm, tests/docs | 795 Python tests incl. worked hardening/statistical tests and 250 randomized metric-oracle cases; formulas documented | Complete for found defects; external library differential/power open |
| 2 | Runner/store reliability | Lease/heartbeat, atomic finalization, orphan cancel, checkpoint error recovery, v2 schema migration | Race/fault-injection tests pass; migration tests pass | Complete for tested paths |
| 3 | Provenance/data integrity | Manifest digest freeze, sidecars, empty ACL, typed errors, concurrent saves | Roundtrip/concurrency/rewrite rejection tests pass | Complete for offline interchange; representative data open |
| 4 | Privacy/provider safety | Content-protection gate, workspace upload opt-in, loopback key omission, recursive/free-form redaction, provider-bound credentials, path containment, cooperative cancellation | Security/policy tests; content withheld before model call; redaction and credential tests; socket cancellation/deadline tests | Largely complete; Work IQ live schema validation/remote evidence open |
| 5 | UX trust | Withholding, sample/ITT labels, synthetic trend identity, safe links, copy, accessible nav | UI tests/typecheck; E2E + axe smoke; docs screen review | Core fixes complete; async Lab/WCAG matrix open |
| 6 | Documentation & traceability | Required product/benchmark/engineering/design/planning docs; 221-item registry; scorecard/tracker | Generated docs + existing verifier scripts + link checks | Complete for this program snapshot |
| 7 | Representative data & calibration | Consented enterprise dataset, annotation protocol, human/rubric calibration, semantic measures | Datasheet, inter-annotator & judge-human agreement CIs, frozen held-out set | Not started; blocker for quality claims |
| 8 | Live/provider & performance qualification | Licensed Microsoft tenant pilot, live judge/generator validation, HTTP cancellation, load/soak, idempotency | Sanitized live evidence, transport/load test reports, no unresolved P1 | Blocked/partly implementable |
| 9 | Release hardening | SBOM/notices, advisory scans, cross-OS CI, Tauri build/signing/installers, docs final audit | Clean-machine install, signed artifacts, green matrices, no open Must | Not achieved |
""",
)

write(
    "planning/ESTIMATES.md",
    header(
        "Planning Estimates",
        "Planning-level effort ranges for open work. They are not delivery commitments.",
    )
    + f"""
## Size convention

{table(["Size", "Planning range", "Typical scope"], [["S", EFFORT_DAYS["S"], "Contained fix or test"], ["M", EFFORT_DAYS["M"], "Module change with tests and docs"], ["L", EFFORT_DAYS["L"], "Cross-module feature or validation campaign"], ["XL", EFFORT_DAYS["XL"], "Program-level data, packaging or platform work"]])}

## Registry effort distribution

{table(["Effort", "Item count", "Open/partial/deferred count"], [[e, sum(1 for i in ITEMS if i["effort"] == e), sum(1 for i in ITEMS if i["effort"] == e and i["current"] in {"needs", "partial", "missing", "planned", "live_blocked", "deferred"})] for e in ["S", "M", "L", "XL"]])}

## Program-level estimate

The registry spans {len(ITEMS)} candidates, including completed baseline capabilities and deliberately deferred non-goals; summing all effort sizes would double-count maintenance and non-goals. The actionable remaining program is estimated in the ranges below. These are planning estimates only and depend on external tenant access, legal/consent approvals and data availability.

| Workstream | Estimate | Confidence | Assumption / dependency |
|---|---|---|---|
| Total transport deadline/cancellation | 5–10 days | Medium | Local HTTP server tests; provider contracts unchanged |
| Lab long-job progress/cancel, stale-refetch retention, wider accessibility tests | 5–10 days | Medium-High | UI test harness; no major redesign |
| Statistical power/MDE simulation and cluster bootstrap | 5–10 days | Medium | Defined target effects and dataset structure |
| Work IQ schema checks + Graph pagination honesty/live checks | 5–15 days | Low-Medium | Delegated, enabled Microsoft 365 tenant and stable preview access |
| Representative consented dataset + annotation + adjudication | 15–60+ days | Low | Legal/privacy approval, annotator availability, representative tenant corpus |
| Human judge calibration + semantic groundedness/completeness validation | 15–40 days | Low | Gold dataset, rubric, model endpoint access, annotator budget |
| Idempotency, load/soak, backup/restore command and HTTP fault tests | 8–20 days | Medium | Test environment; stable schema |
| SBOM/notices, advisory scans, Linux/Windows CI evidence, mutation/fuzz | 8–20 days | Medium-High | CI platform and package registry availability |
| Tauri signed packaging/installers/clean-machine verification | 20–60 days | Low | Rust toolchain/cache, code-signing identities, updater/release infrastructure |

## Completed in this remediation snapshot

The changes span 50+ files, including metric/statistics corrections, runner/store lease/finalization, data provenance, privacy normalization, UI trust fixes, randomized independent metric-oracle checks, and additional Python/UI regression tests. At the latest measured snapshot Python had 600 passing tests versus 289 at baseline, UI had 83 passing tests versus 81, and Playwright had 4 passing flows. This is a factual summary, not an estimate of effort or productivity.
""",
)

score_dims = [
    ("Scientific and mathematical correctness", 9.3, 0.15, "Metric v2.0 ranks/duplicates/ordering corrected with worked tests, 250 randomized independent slot-model oracle cases, expanded dataset-quality/evidence diagnostics, content/target-hash-bound dataset review lineage append-only human annotations over judge estimates that preserve original uncalibrated values and optional human-supplied required-fact lexical coverage and multi-judge disagreement inspection via CLI/API controlled evidence-order/prompt-variant/claim-position perturbations with provenance and uncalibrated judge agreement bootstrap uncertainty; external trec_eval/ir_measures differential, calibrated human studies and representative live data remain."),
    ("Statistical validity", 7.3, 0.12, "ITT/sign-flip/d_z/Holm/non-inferiority gate and seeded bootstrap uncertainty for judge metrics/agreement (labeled uncalibrated) implemented; power/MDE, cluster resampling and equivalence testing missing."),
    ("Reproducibility and provenance", 8.6, 0.10, "Content+manifest digest, metric version, environment, deterministic seeds, locks, append-only review lineage, paired declared index-snapshot metadata with optional shared-key HMAC snapshot signing/verification CLI and optional shared-key HMAC experiment-manifest signing/verification; shared-key snapshots are locally verifiable but external provider state cannot be frozen and independent identity/public-key attestation remains external."),
    ("Runner reliability and lifecycle", 8.8, 0.10, "Leases, atomic finalization, orphan recovery, checkpoint error handling, context-propagated cooperative HTTP cancellation, absolute socket watchdogs, per-provider adaptive concurrency and 7-cycle local SQLite contention soak verified with fault/socket/invariant tests; production-scale/cross-host/crash-recovery evidence remain."),
    ("Provider correctness and honesty", 8.5, 0.10, "Fixture contracts/ranking/filter/content protection hardened; Graph pagination honestly declared unsupported; provider-bound credential env, HTTP-date Retry-After, total socket deadline, cooperative cancellation, declared index-snapshot comparisons and Azure AI Search/custom REST adapter fixture, mapping, auth and SSRF tests. Live external service evidence remains limited or unverified; Copilot 403, Work IQ schema drift/cursor pagination unimplemented."),
    ("Security and privacy posture", 8.3, 0.10, "Loopback auth, upload gate, consent, contentProtection, recursive/free-form redaction, provider-bound credentials, URL/CSV hardening, Python/Node CycloneDX SBOMs, collected licence-text bundle with explicit unresolved entries, optional HMAC-SHA256 manifest authentication, and opt-in pre-import SHA-256 plugin source pinning with provenance; no fresh advisory scan, encryption at rest, or runtime plugin sandbox."),
    ("Test and verification quality", 9.4, 0.10, "795 Python tests with enforced 87.5% exact coverage floor (measured 87.66%, displayed 88%) in the local Python verifier and CI command; includes 250 randomized oracle cases, cancellation/deadlines, adaptive throttling, review-ledger/override-history/idempotency, schema v5 migrations, parser-fuzz, synthetic challenges, snapshot/SBOM/HMAC, evaluation workflow, required-fact coverage, mutation-probe, parser-fuzz and coverage-guided parser fuzz, judge-ensemble API, judge prompt/position perturbations, SQLite soak invariants, snapshot HMAC, judge uncertainty intervals, cooperative server-side LLM request cancellation, normalized tokenizer delimiter hardening, streaming JSON/Markdown/CSV/HTML reports, offline embedding weight pinning, encrypted backup roundtrip, plugin subprocess/macOS OS sandbox/static policy/pin provenance and Azure/custom REST adapter regressions, plus 118 UI tests, 8 E2E tests, offline Cargo build/test and ruff/typecheck/build; broader mutation/fuzzing and manual accessibility evidence remain."),
    ("UX and accessibility", 8.2, 0.08, "Trust-critical labeling/denominators/withholding/nav fixes and Lab stale-file-read race guard; long model-job progress/cancel, stale-refetch consistency closed with invalidate/reject tests and fail-closed WorkspaceGate exception; full WCAG audit open."),
    ("Performance and scalability", 7.1, 0.06, "Small deterministic probe shows no material regression, SQLite soak evidence exists and JSON reports stream in bounded chunks over HTTP; Markdown/HTML rendering, large corpus/concurrency/API/frontend load remain incomplete."),
    ("Architecture and maintainability", 8.5, 0.04, "Clear shared engine with schema-v5 additive migrations, append-only review and judge-annotation ledgers, read-only cross-stage evaluation workflow with separate CLI/API contracts, deterministic SBOM/licence generators, verified offline Tauri scaffold/dev launcher and enforced coverage threshold; runtime plugin containment, signed packaging and clean-machine release verification remain."),
    ("Documentation and traceability", 8.5, 0.05, "221-item registry, 33 generated required documents and hashed licence-bundle/SBOM manifests align with evidence; live/representative validation gaps remain disclosed."),
]
weighted_score = round(sum(score * weight for _, score, weight, _ in score_dims), 2)
score_rows = [[name, f"{score:.1f}", f"{weight:.2f}", f"{score * weight:.2f}", note] for name, score, weight, note in score_dims]
write(
    "planning/QUALITY_SCORECARD.md",
    header(
        "Quality Scorecard",
        "Evidence-based maturity assessment at the post-remediation snapshot. Target is ≥9.4; current assessment is below target.",
    )
    + f"""
## Executive assessment

**Weighted quality score: {weighted_score} / 10. Target: ≥9.4. Gap: {9.4 - weighted_score:.2f}.** The product is a credible local-first Microsoft retrieval audit foundation with materially improved scientific and reliability integrity. It is **not yet** a fully validated enterprise evaluation platform because representative data, judge calibration, licensed live provider evidence, transport/load qualification and release packaging remain incomplete. No score is inflated to reach the target.

## Weighted dimensions

{table(["Dimension", "Score /10", "Weight", "Contribution", "Basis / gap"], score_rows)}

## Measured verification evidence

Measurements on this working tree (macOS arm64, local machine) unless marked baseline. Generated docs are non-behavioral; code verification was run after the last code changes and before final documentation refresh.

| Check | Result | Evidence / boundary |
|---|---|---|
| Python test suite | **795 passed** (baseline 289), 60 warnings, ~39.2 s with coverage | `uv run pytest`; includes statistical validity, content policy, hardening, 250 randomized oracle cases, cancellation/deadlines, adaptive throttling, parser fuzz contracts, review-ledger/override-history/idempotency, schema v5 migration, cross-run snapshot checks, evaluation workflow, plugin SHA-256 pins, SBOM/HMAC, Azure/custom REST adapters and advanced synthetic tests |
| Python coverage | **88%** statements (`11245 stmts, 1121 miss, 4086 branch, 575 partial`), baseline 83% | `uv run pytest --cov=copilot_rag_benchmark --cov-report=term-missing:skip-covered`; not all modules/branches exercised |
| Python lint | **passed** | `uv run ruff check src tests --no-cache` |
| UI component tests | **18 files / 116 tests passed** (baseline 16 files / 81) | `pnpm --dir apps/app test` |
| UI typecheck | **passed** | `pnpm --dir apps/app typecheck` (`tsc --noEmit`) |
| UI production build | **passed** | `pnpm --dir apps/app build`; production Vite bundle (baseline 20 chunks) |
| Browser E2E + axe smoke | **8 passed** | `node scripts/verify-e2e.mjs`; 4 desktop flows plus 4 responsive tablet/mobile tests; responsive axe includes color-contrast; manual screen-reader audit remains open |
| Performance probe | median **0.0600 s** post vs **0.0615 s** baseline, 54 pairs, 52 docs/27 queries/99 judgments | `uv run python scripts/performance_probe.py --copies 1 --trials 3 --json`; small synthetic local workload; no speedup claim |
| Schema/security/regression gates | covered by Python suites and verifier scripts | `node scripts/verify-security.mjs`, `verify-regression-gate.mjs`, schema/docs/scorecard verifiers; exact final command results recorded in final handoff |
| Rust/Tauri offline build | **verified scaffold** | Fresh 2026-12-19 `node scripts/verify-desktop.mjs`: fmt, clippy warnings-denied, cargo check, Rust loopback URL test and 6 launcher tests passed; `cargo check --offline`, debug and release `cargo build --offline` exited 0 (~3.2 MB optimized binary). No signed installer, bundled sidecar or clean-machine claim |
| Live Microsoft 365 provider validation | **limited/blocked** | Graph smoke only; Copilot Retrieval HTTP 403 licence; Work IQ not enabled. Not broad live validation |
| Dependency advisory/SBOM | **not completed** | CI scripts/workflow defined; no fresh online audit, SBOM or third-party notices in this snapshot |

## Capability maturity matrix

{table(["Capability", "Maturity", "What is verified", "What is missing"], [
    ["Retrieval metric mathematics", "Strong / hardening", "Rank-policy gating, duplicate zero-gain, precision/recall/hit/MRR/MAP/nDCG/coverage; worked edge tests + 250 randomized independent oracle cases", "Established trec_eval/ir_measures differential, sensitivity reporting for nondefault threshold, larger adversarial corpora"],
    ["Paired statistics & regression gate", "Credible / bounded", "ITT penalties, paired bootstrap, sign-flip, d_z, Holm, three-outcome non-inferiority gate", "Power/MDE, cluster/dependence-aware bootstrap, formal equivalence tests"],
    ["Runner and SQLite lifecycle", "Strong locally", "Leases/heartbeat, atomic finalization, cancel/orphan/checkpoint fault tests, schema migration", "In-flight transport cancel, sustained contention, load/soak, idempotency"],
    ["Dataset integrity & interchange", "Strong offline", "Content/manifest digests, sidecars, ACL/empty-list preservation, typed errors, locked atomic save", "Representative dataset, automatic version archive, annotation history, remote index snapshot"],
    ["Providers", "Fixture-strong / live-limited", "Graph/Copilot/Work IQ/local contracts, conservative ranking/filter/content policies; Graph pagination declared unsupported; provider-bound credentials", "Licensed live Copilot/Work IQ pilot, Graph cursor pagination/trimming/throttle evidence, Work IQ schema drift"],
    ["Security/privacy", "Improved / bounded", "Loopback auth/CSP, upload opt-in, per-call consent, contentProtection, loopback no-key, recursive/free-form redaction, URL/CSV hardening, provider-bound credential env", "Advisory scan/SBOM, Work IQ schema/runtime isolation limits, encryption at rest, best-effort text redaction"],
    ["Answer/grounding/judge", "Experimental", "Answer artifact contract, deterministic citation/lexical checks, extractive and consent-gated model workflow, strict JSON judge, calibration packet utilities", "Semantic groundedness, completeness, human calibration, live model validation, bias testing, confidence"],
    ["UX and accessibility", "Good / incomplete", "Fluent 2 workbench, evidence-first screens, interim withholding, denominators, safe links, nav names, guarded async file reads, tested key fixes", "Lab long-job progress/cancel, stale-refetch consistency everywhere, broader WCAG/viewport test matrix, large tables"],
    ["Packaging and operations", "Scaffold only", "Tauri/Rust scaffold and launcher tests; local CLI/API", "Offline build qualification, signed installers, updater, clean-machine evidence, cross-OS CI"],
])}

## Target path to 9.4

Closing the {9.4 - weighted_score:.2f}-point gap is not a documentation task. The dominant missing evidence is scientific validity of generation/grounding and representative data, plus live provider verification and release hardening. Required order: (1) representative consented dataset and human annotation; (2) judge calibration and validated semantic metrics; (3) licensed live provider pilots; (4) transport cancellation/load/idempotency; (5) SBOM/advisory/cross-OS CI; (6) packaging only if distribution claims are made.

## Residual limitations

- This is a self-assessed engineering scorecard with declared weights, not an independent certification.
- Baseline and post-fix performance samples are small; repeat on representative CI hardware.
- UI/E2E verification is Chromium-based in this harness; cross-browser, screen-reader and contrast evidence is incomplete.
- Docs describe current implementation and limitations; historical research documents remain design input, not proof of implemented capability.
""",
)

write(
    "planning/RISK_REGISTER.md",
    header(
        "Risk Register",
        "Scientific, product, security, delivery and operational risks with triggers and mitigations.",
    )
    + """
| ID | Risk | Likelihood | Impact | Early trigger | Mitigation / contingency | Owner role |
|---|---|---|---|---|---|---|
| R-01 | Uncalibrated judge/LLM scores are interpreted as ground truth | High | High | UI/report lacks uncalibrated label; decisions cite judge raw score | Mandatory estimate label, no judge ranking; complete human calibration before claim; separate deterministic checks | Evaluation science lead |
| R-02 | Synthetic benchmark results generalized to enterprise/Microsoft 365 quality | High | High | Report drops synthetic/source disclosure | Manifest digest tags synthetic; reports carry label; representative dataset is release blocker | Product + science |
| R-03 | Representative consented dataset not obtained | Medium | Critical | No legal/tenant approval by phase exit | Treat 9.4 as unmet; use only synthetic claims; recruit design partners; define minimum viable gold set | Product/legal |
| R-04 | Live Microsoft entitlement/tenant blockers persist (Copilot 403, Work IQ disabled) | High | High | Live smoke denied/not enabled | Publish limited evidence; keep fixtures labelled; pursue licensed pilot; never infer live quality from fixtures | Partnerships/engineering |
| R-05 | Work IQ preview schema/tool drift | Medium | High | tools/list schema hash changes or validation errors | Record schema digest, strict validation, pin expected schema, fail closed; contract tests | Provider engineering |
| R-06 | Graph/API pagination, trimming or throttling semantics mismatch live | Medium | High | Results differ under filters/pages/throttles; missing results | Honest capabilities; live pilot tests with page/ACL matrix; implement cursor traversal or declare no pagination | Provider engineering |
| R-07 | External index/model changes invalidate reproducibility claim | High | Medium | Rerun score shifts without config change | Label best-effort external reproducibility; record freshness/binding/model provenance; frozen datasets for local | Benchmark engineering |
| R-08 | Unscoped filter executed or cross-engine semantics assumed equivalent | Low | High | Filtered query mis-scoped; mixed engines appear comparable | Refuse externalItem filters, block mixed filter semantics/ACL gaps; preflight validation | Provider engineering |
| R-09 | Secret leakage through error strings/config/report | Medium | High | Authorization-like token or secret in payload/log | Redact recursively/labels; avoid raw provider messages; review logs; advisory scan; tests; never persist secrets | Security engineering |
| R-10 | Outbound enterprise content leaves workspace unintentionally | Low | Critical | Non-loopback call without opt-in/consent or contentProtection allowed | Workspace opt-in + per-request consent + contentProtection gate + loopback no-key; tests; clear UI disclosure; egress review | Security engineering |
| R-11 | Prompt injection/control token escapes structured boundary | Medium | Medium | Judge/generator follows passage instructions or returns malformed JSON | Fixed prompt, single JSON payload, strict parsing, untrusted text role, output validation; endpoint tokenizer hardening; human review | Evaluation/security |
| R-12 | Run duplication, stale finalization or lost evidence during crash/cancel | Low | High | Lease conflict; paused while provider call succeeded; duplicate charges | Lease+heartbeat, atomic finalize, checkpoints, fault/race tests; idempotency keys still needed | Runtime engineering |
| R-13 | Transport hangs/retries past budget | Medium | Medium | Cancel takes timeout; stalled header body; Retry-After far future | Per-attempt timeouts, 16 MiB body cap, inter-chunk deadline, remaining-budget body socket timeout and HTTP-date Retry-After parse; still add total header deadline/cooperative cancellation tests | Runtime engineering |
| R-14 | SQLite/file corruption or unreadable backup | Low–Medium | High | Integrity errors; replace during reads; lost directory | WAL, locked atomic replacement, migration guards; add backup/restore + integrity audit; stop processes before copy | Data engineering |
| R-15 | Dataset manifest/provenance mutation invalidates old run | Low | High | Analysis/resume raises manifest mismatch | Fail closed; export version/run manifest; archive dataset versions rather than replace | Data engineering |
| R-16 | Non-allowlisted content or unsafe link/formula harms reviewer | Low | Medium | Clickable javascript URL; spreadsheet formula; raw HTML | URL allowlist, CSV neutralization, HTML/Markdown escaping, contentProtection withholding; tests | Frontend + security |
| R-17 | Accessibility barriers exclude keyboard/screen-reader users | Medium | Medium | Axe/keyboard/manual failures at narrow widths | Responsive labels, titles/focus, skip link, reduced motion; expand automated matrix/manual audit | Design/accessibility |
| R-18 | UI state loss/races during long or background work | Medium | Medium | Loaded data vanishes on refetch error; old file read overwrites new; cancel unavailable | Retain data with warning, abort/sequence async reads, job progress/cancel; component tests | Frontend |
| R-19 | Dependency supply-chain/licence issue blocks release | Medium | High | Advisory in transitive package; missing notices/SBOM | Lockfiles, advisory scan, SBOM/notices, review before distribution; pin/update process | Release engineering |
| R-20 | Desktop packaging cannot be built/installed/signed reliably | Medium | Medium | Offline cargo fails; clean-machine launch fails; signing unavailable | Keep desktop “scaffold” label; build with network/caches; CI matrix; clean-VM install/signing tests before claim | Desktop engineering |
| R-21 | Team mistakes local benchmark for finished 9.4 product | Medium | High | Roadmap/claim ignores open calibration, live, packaging gaps | This scorecard and registry; release gates; status labels; require evidence per Must | Program lead |
| R-22 | Over-broad connector/platform expansion dilutes quality | Medium | Medium | Provider list grows without semantic conformance tests | Non-goals; minimum validated contract; fixture suite; defer vector stores/SaaS | Product lead |

Review cadence: each phase exit and before any public quality/performance/security claim. Risks are accepted only by named owner with expiry and evidence note.
""",
)

write(
    "planning/QUICK_WINS.md",
    header(
        "Quick Wins",
        "High-value small/medium tasks and completed trust fixes that delivered disproportionate integrity benefit.",
    )
    + f"""
## Completed trust-critical quick wins

- Withhold MRR/MAP/nDCG on unranked responses and render a clear diagnostic state.
- Zero out duplicate/unmapped ranking slots; version metric contract.
- Clamp negative ETA and hide ETA for paused runs.
- Neutral provenance labels and accurate privacy/consent copy.
- Safe external URLs and spreadsheet formula neutralization.
- Recursive provider-setting redaction; omit loopback model authorization.
- Parquet empty ACL deny-all preservation and typed malformed-evidence errors.
- Preserve loaded dashboard/compare data on background refresh error.
- Accessible labels in collapsed navigation; route title/focus/announcement.

## Recommended remaining quick wins (S/M, open)

{top_table(QUICK_WINS[:15])}

## Execution notes

Always add the regression test in the same change and update the registry evidence/status. Avoid quick fixes that bypass comparability gates, loosen truthfulness copy, or introduce a second metric implementation.
""",
)

write(
    "planning/DECISION_LOG.md",
    header(
        "Decision Log",
        "Architecture and methodology decisions taken during the audit/remediation program.",
    )
    + """
| ADR | Decision | Rationale | Consequences |
|---|---|---|---|
| ADR-001 | Metric implementation version **2.0**; unranked responses withhold MRR/MAP/nDCG | Provider ordering guarantees differ; computing rank metrics on unordered arrays invents information | Some providers only report set metrics; historical v1 rank values are not silently compared |
| ADR-002 | Duplicate/unmapped hit consumes a rank slot with zero gain | Preserves returned rank position and penalizes repetition; promotes nothing | MAP/nDCG/MRR reflect actual candidate list; tests updated |
| ADR-003 | Paired comparison/regression gate uses intent-to-treat failure penalties with structural eligibility | Conditioning only on queries where both sides succeed biases comparisons and drops reliability | Failed eligible calls enter as 0 higher-is-better / 1 lower-is-better; structurally undefined failures remain excluded and counted |
| ADR-004 | Regression gate has explicit non-inferiority pass and inconclusive outcome | “Not statistically significant” is not evidence of no regression | CI/CLI require exact `no_regression_detected` for pass; inconclusive fails closed; tolerance recorded |
| ADR-005 | Paired bootstrap reports sign-flip p-value, Cohen d_z, Holm adjustment and legacy probability-renamed definition | More complete statistical evidence and multiplicity transparency | More fields and interpretation obligations; no Bayesian probability claim |
| ADR-006 | Dataset content digest and manifest provenance digest are separate and both frozen for runs | Content-equivalent datasets can have fabricated/changed synthetic/source provenance | Provenance rewrite blocks analysis/resume; exports must retain manifest/source sidecars |
| ADR-007 | Standard interchange formats get project metadata sidecars; unknown provenance is not invented | BEIR/CSV/Parquet omit project fields; lossless roundtrip requires explicit extension data | Import validates sidecars; generic BEIR imports preserve what exists and label source path |
| ADR-008 | SQLite schema version 2 adds run leases; additive explicit v1→v2 migration | Multiple executors/worktrees sharing workspace must not duplicate paid work or clobber finalization | Lock/lease contention can surface retryable ownership errors; migrations must be additive and versioned |
| ADR-009 | Atomic finalization derives terminal status from persisted state in one transaction | Control requests can race the last provider call | Cancel/pause correctly wins unsettled boundaries; no job status guessing in API manager |
| ADR-010 | Checkpoint persistence errors are worker/supervisor errors, not provider adapter failures | Provider failure counts/penalties would misclassify local database faults | Run pauses for recovery; failed-item metric semantics stay about provider calls |
| ADR-011 | Workspace upload opt-in gates non-loopback model endpoints; loopback endpoints stay local without opt-in and receive no server API key | Existing privacy flag must correspond to actual transport behavior; local models need not be treated as external uploads | Remote calls require config+per-request consent; copy/docs must disclose loopback distinction |
| ADR-012 | Content protection is allowlist-only: explicit `allowed`; missing/blocked/failed/unrecognized withheld | Unknown statuses cannot justify exporting protected enterprise content | Legacy unsafe rows are refused at outbound boundary; filtered slots do not consume top-K budget |
| ADR-013 | Work IQ order is `unranked`; Copilot derives ranking only if all returned hits have numeric scores | Neither API guarantees relevance order for unscored/mixed output; Copilot scores are optional | No score-magnitude comparison; missing scores recorded; tie-break deterministic when derivation applies |
| ADR-014 | Standard report exports omit raw responses; UI/API keep explicit local storage controls | Minimizes accidental sensitive-content spread and CSV/HTML injection surface | Debugging raw responses requires intentional local access; threat model still includes local plaintext SQLite |
| ADR-015 | No composite RAG score and no hidden-reasoning reverse engineering | Layers answer distinct questions; composite/guesswork claims are scientifically indefensible | Users see separate retrieval/answer/judge/end-to-end evidence; product positioning focuses on fair comparison |
| ADR-016 | Desktop remains a scaffold until build/signing/clean-install evidence exists | Offline cargo failure and absence of installers do not support distribution claims | README/docs/roadmap label desktop boundary; packaging is Phase 9 |
| ADR-017 | Single structured item registry generates documentation counts, MoSCoW and graph | Prevents contradictory counts/stale claims across 33 required deliverable files | Regenerate docs when status/evidence changes; generated docs supersede isolated stale numbers |
| ADR-018 | Overall quality score stays below 9.4 until calibration/data/live/packaging evidence exists | Integrity of the self-assessment matters more than hitting an arbitrary target | Scorecard reports the weighted score from measured dimensions and an explicit path to improvement |
| ADR-019 | Free-form redaction is defense-in-depth and provider credentials bind explicitly to their canonical environment/keyring scope | Guessing a keyring token by env-name substring can mix credential scopes; logging credentials must remain prohibited | Custom `token_env` absent from environment returns null; redaction covers schemes/camelCase/quoted values before truncation but is not taint tracking |
| ADR-020 | Graph Search declares pagination unsupported while only `from=0` is implemented | A capability flag must describe shipped behavior; cursor traversal is not needed for the current top-K first-page contract | Provider selection shows no pagination capability for Graph until page traversal is implemented and live-tested |
""",
)

DEFECTS = [
    ("RAG-DEF-001", "Regression gate ambiguous/non-significant pass", "Critical", "analysis.py gate", "Three-outcome gate + strict CLI", "Fixed / verified", "tests/test_regression_gate.py"),
    ("RAG-DEF-002", "Paired comparison drops one-sided failures / biased complete-case", "Critical", "analysis.py paired series", "ITT failure-penalized eligibility", "Fixed / verified", "tests/test_statistical_validity.py"),
    ("RAG-DEF-003", "Rank metrics computed for unranked/mixed-order responses", "Critical", "metrics.py providers", "ranking_policy gating; Work IQ unranked", "Fixed / verified", "tests/test_metrics.py; test_microsoft_adapters.py"),
    ("RAG-DEF-004", "Duplicate/unmapped hits do not occupy rank slots", "Critical", "metrics.py ranking", "zero-gain slot model + metric v2.0", "Fixed / verified", "tests/test_metrics.py"),
    ("RAG-DEF-005", "nDCG/MAP/MRR denominator and tie semantics inconsistent", "High", "metrics.py", "Exponential gain/idCG; min(R,K) AP; policy/tie tests", "Fixed / verified", "tests/test_metrics.py"),
    ("RAG-DEF-006", "Failed-call penalty/eligibility missing in summaries", "High", "statistics.py", "ITT summary fields and eligibility", "Fixed / verified", "tests/test_statistical_validity.py"),
    ("RAG-DEF-007", "Comparison seed/sample order-dependent; no p-value/effect/multiplicity", "High", "analysis.py statistics.py", "Symmetric seed/min samples; sign-flip, d_z, Holm", "Fixed / verified", "tests/test_statistical_validity.py; test_runner.py"),
    ("RAG-DEF-008", "Run finalization race overwrote cancel/pause with completed/paused", "Critical", "runner.py store.py", "Atomic finalize from persisted state", "Fixed / verified", "tests/test_hardening_regressions.py"),
    ("RAG-DEF-009", "Duplicate concurrent execution had no cross-process ownership", "Critical", "runner.py store.py", "SQLite run lease + heartbeat", "Fixed / verified", "tests/test_hardening_regressions.py"),
    ("RAG-DEF-010", "Orphaned cancelling/running state dead-end recovery", "High", "runner.py store.py", "Lease ownership/orphan cancel settle", "Fixed / verified", "tests/test_hardening_regressions.py"),
    ("RAG-DEF-011", "Checkpoint persistence failures misclassified as provider failure", "High", "runner.py", "Narrow provider error boundary + worker supervisor", "Fixed / verified", "tests/test_hardening_regressions.py"),
    ("RAG-DEF-012", "Manifest provenance not frozen; rewritten synthetic/source undetected", "High", "datasets.py analysis.py", "dataset_manifest_sha256 frozen/checked", "Fixed / verified", "tests/test_hardening_regressions.py"),
    ("RAG-DEF-013", "BEIR/CSV/Parquet export lost provenance/structured extension fields", "High", "datasets.py", "Provenance sidecars for portable formats", "Fixed / verified", "tests/test_hardening_regressions.py"),
    ("RAG-DEF-014", "Parquet native empty ACL widened to unrestricted", "Critical", "datasets.py parquet parser", "Preserve [] deny-all", "Fixed / verified", "tests/test_hardening_regressions.py"),
    ("RAG-DEF-015", "Malformed supporting_evidence JSON raw exception", "Medium", "datasets.py", "Typed DatasetValidationError", "Fixed / verified", "tests/test_hardening_regressions.py"),
    ("RAG-DEF-016", "Concurrent dataset save/replacement non-atomic/race", "High", "datasets.py", "Advisory lock + atomic replace + unique backups", "Fixed / verified", "tests/test_hardening_regressions.py"),
    ("RAG-DEF-017", "Work IQ contentProtection missing/blocked/failed bypass", "Critical", "workiq.py", "Allowlist-only withholding; legacy outbound refusal", "Fixed / verified", "tests/test_content_policy.py; test_microsoft_adapters.py"),
    ("RAG-DEF-018", "Missing scores and Work IQ array order treated as relevance ranking", "Critical", "copilot_retrieval.py workiq.py", "Unranked when any score missing; Work IQ unranked", "Fixed / verified", "tests/test_microsoft_adapters.py"),
    ("RAG-DEF-019", "Copilot tie-break unstable; externalItem filter silently unscoped risk", "High", "copilot_retrieval.py filters.py", "Canonical tie-break; connector filters refused", "Fixed / verified", "tests/test_microsoft_adapters.py; test_filters.py"),
    ("RAG-DEF-020", "Workspace external-upload setting not enforced; loopback key could leak", "Critical", "llm_*.py config.py", "Workspace gate for remote; no loopback Authorization", "Fixed / verified", "tests/test_hardening_regressions.py; test_llm_answer_generation.py"),
    ("RAG-DEF-021", "Nested/camelCase provider secret metadata not redacted", "High", "util.py analysis.py", "Recursive normalized redaction", "Fixed / verified", "tests/test_hardening_regressions.py"),
    ("RAG-DEF-022", "Fixture path traversal/outside-workspace read", "High", "registry.py", "Resolve + workspace containment", "Fixed / verified", "tests/test_hardening_regressions.py"),
    ("RAG-DEF-023", "Unsafe source URL schemes clickable in Query Inspector", "Medium", "url.ts QueryInspector.tsx", "http/https allowlist + withheld notice", "Fixed / verified", "apps/app/src/lib/url.test.ts"),
    ("RAG-DEF-024", "CSV formula injection with leading whitespace/newline", "High", "reporting.py", "Neutralize formula prefixes after whitespace", "Fixed / verified", "tests/test_hardening_regressions.py"),
    ("RAG-DEF-025", "Comparability/trend UI mixed partial/synthetic/snapshot evidence", "High", "analysis.py Overview.tsx charts.tsx", "Run completeness gate; dataset/synthetic/sample identity", "Fixed / verified", "apps/app/src/components/charts.test.tsx; tests/test_api.py"),
    ("RAG-DEF-026", "Misleading privacy/provenance copy; ETA negative; lost data on refetch error", "Medium", "Settings/SessionGate/Lab/RunDashboard/Compare/format", "Accurate copy, clamp, retain data + warning (run/compare)", "Fixed core / partial elsewhere", "tests/test_hardening_regressions.py; UI tests"),
    ("RAG-DEF-027", "Lab async answer-file read race allowed stale file/error to overwrite newer selection", "Medium", "EvaluationLab.tsx", "Generation guard invalidates stale completions/errors", "Fixed / verified", "apps/app/src/pages/EvaluationLab.test.tsx"),
    ("RAG-DEF-028", "Rust/Tauri build and release hardening unverified", "Medium", "apps/desktop, release", "Offline Cargo cache blocked; no installers/SBOM", "Open external/tooling", "Scorecard evidence gaps"),
    ("RAG-DEF-029", "Free-form secret redaction missed Basic/camelCase/quoted values and could truncate before redaction", "High", "providers/http.py", "Expanded schemes/secret keys/quoted pass; redact full message before 300-char slice", "Fixed / verified", "tests/test_hardening_regressions.py"),
    ("RAG-DEF-030", "Credential keyring fallback could borrow graph token for a custom/unrelated env name", "High", "microsoft_common.py + adapters", "Explicit provider binding; keyring only for canonical env variable", "Fixed / verified", "tests/test_hardening_regressions.py"),
    ("RAG-DEF-031", "Graph capability over-declared pagination while adapter fetched only first page", "Medium", "graph_search.py", "Declared pagination=false and corrected capability note", "Fixed / verified", "tests/test_hardening_regressions.py"),
    ("RAG-DEF-032", "Retry-After parser ignored HTTP-date values; slow body could outlive per-attempt budget", "Medium", "providers/http.py", "HTTP-date parse with past/invalid handling; per-read remaining socket timeout", "Fixed / verified", "tests/test_hardening_regressions.py"),
]
write(
    "planning/REMEDIATION_TRACKER.md",
    header(
        "Remediation Tracker",
        "Defect ledger, implemented fixes, regression evidence and open items.",
    )
    + f"""
## Summary

- **{sum(1 for d in DEFECTS if d[5] == 'Fixed / verified')} defects fixed and verified** with regression tests.
- **{sum(1 for d in DEFECTS if d[5].startswith('Fixed core'))} partially fixed / broader hardening open.**
- **{sum(1 for d in DEFECTS if d[5] in {'Open', 'Open external/tooling'})} open delivery items** recorded below.
- Product opportunity/task registry: **{len(ITEMS)} items** in [program_registry.json](../audit/program_registry.json).

## Defect ledger

{table(["ID", "Defect", "Severity", "Area", "Remediation", "Status", "Regression evidence"], [list(d) for d in DEFECTS])}

## Verification protocol

Every fixed defect was represented by targeted tests added/updated in this working tree and then exercised by the full Python and UI suites. Hardening tests are in `tests/test_hardening_regressions.py`, statistical tests in `tests/test_statistical_validity.py`, and content-policy tests in `tests/test_content_policy.py`. Performance and coverage were re-measured after the code changes; measured results are in [QUALITY_SCORECARD.md](QUALITY_SCORECARD.md).

## Residual defects/gaps not closed

The tracker must not be read as “all issues closed.” Open items include long-running Evaluation Lab generation/judge progress and cancellation, consistent stale-data retention on every screen, manual accessibility review, Work IQ schema drift validation, Graph cursor pagination implementation, extended load/soak testing, backup/restore, complete SBOM/advisory/licence-text packaging, cross-OS CI and Tauri packaging. Representative enterprise data and human judge calibration remain the dominant scientific blockers.
""",
)

# ---------------------------------------------------------------------------
# Persist registry and print a deterministic summary.
# ---------------------------------------------------------------------------
write("audit/program_registry.json", json.dumps(REGISTRY_EXPORT, indent=2, ensure_ascii=False) + "\n")
print(
    f"Generated {len(ITEMS)} registry items "
    f"(Must={len(BY_MOSCOW['Must'])}, Should={len(BY_MOSCOW['Should'])}, "
    f"Could={len(BY_MOSCOW['Could'])}, Won't={len(BY_MOSCOW['Won' + chr(39) + 't'])}); "
    f"score={weighted_score}; status={dict(BY_STATUS)}"
)
