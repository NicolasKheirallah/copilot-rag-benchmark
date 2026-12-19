# Evaluation Methodology

- **Status:** Phase 0 research and project definitions — not measured results or implementation evidence
- **Research date:** 2026-12-18 (Europe/Stockholm)
- **Scope:** retrieval metrics, unit and missing-data handling, aggregation and uncertainty, retrieval-vs-answer evaluation, judge limitations, and comparability rules.

**Rule:** All formulas below are **project definitions** chosen for this benchmark, not vendor specifications. They draw on established IR practice illustrated by BEIR and TREC-style judged evaluation [B1][T1]; they should be validated against hand-computed cases before any reported result. No benchmark has been run and no performance value is claimed.

## 1. Evaluation object and estimand

A benchmark observation is a tuple of **query**, **provider/adapter configuration**, **run**, **evaluation unit** and **cutoff K**. The primary retrieval estimand is:

> For a fixed judged query set, corpus snapshot, scope and K, how well does provider P place relevant units in the first K returned positions, under one declared query and mapping policy?

This is deliberately narrower than "answer quality". A grounded-answer evaluation has a different object (Section 8). Retrieval scores must not be combined with answer scores into a hidden composite without explicit weights and rationale.

- **K is fixed in advance** (default proposal: 10; report 1, 3, 5 and 10 where data support it). Do not choose the best K after seeing results. K may be limited by the smallest documented provider cap; for Copilot Retrieval, any K above 25 is not directly obtainable.
- **Macro is primary.** Compute a value per query, then average queries equally. Micro-averaging would let long result lists or certain queries dominate.
- **Report the denominator.** State number of planned queries, number with at least one relevant unit, number completed, number failed and number with unjudged returns.
- **All provider runs use the same judged units and cutoffs.** Different provider output granularity is handled by mapping rules, not by changing the truth set per provider.

## 2. Units, relevance, duplicates and missing sources

### 2.1 Unit of truth

- A **document** is a canonical corpus item with a `document_id`.
- A **passage** is a bounded span with a stable `passage_id` inside a document. It exists only when the dataset provides it; a provider extract without a dataset judgment is not automatically a judged passage.
- The headline evaluation unit (`document` or `passage`) is declared **before** the run and must be the same across compared providers. If a provider's native unit is incompatible, either map it under Section 2.2 or declare it ineligible for that headline comparison. Do not average document-level and passage-level metrics together.
- Relevance grade `g_q(u)` is an ordinal label from 0 to G; 0 means non-relevant. For binary relevance, `rel_q(u) = 1[g_q(u) >= τ]` (default `τ = 1`; the threshold must be recorded). If a dataset uses a wider 0–100 scale, collapse it using an explicit, documented rubric before nDCG; do not feed arbitrary weights into gain silently.
- `R_q = {u : g_q(u) >= τ}`, and `Q⁺ = {q : |R_q| > 0}`.

### 2.2 Canonicalisation of a returned list

For provider `p`, query `q`, cutoff `K`, the raw returned list is `(r_1, …, r_K)` in provider order. If fewer than K items are returned, missing slots are treated as non-relevant (they still count in a fixed-K denominator).

For each position `i`:

1. Try to resolve `r_i` to a canonical unit **at the declared evaluation unit**. Record the evidence used (native ID, URL, dataset crosswalk). A title match alone is not sufficient.
2. If no defensible mapping exists, mark it `missing_source`; gain is 0 for primary metrics. An unjudged unit is not the same failure as an unmapped unit.
3. If the resolved unit already occurred at an earlier position (`j < i`), mark this occurrence `duplicate`; gain is 0 and it consumes its original position. This prevents ten copies of one relevant document from inflating P@K.
4. Otherwise, assign the judged gain `g_q(u)`; missing judgment uses the declared policy below.

This is a **no-shifting, first-occurrence** rule: duplicates and unmapped items remain in their slots with zero gain. A different deduplication convention would change P@K and must be listed as a sensitivity analysis, not swapped in silently.

### 2.3 Unjudged units

- **Primary policy:** `g_q(u) = 0` for unjudged returned units (configured as `unjudged_relevance = 0` in the Phase 0 RunConfig skeleton).
- Report `unjudged_count` and `unjudged_rate@K` per query and in aggregate. Unjudged results are a **validity threat**, not evidence of irrelevance.
- If one provider returns many unique unjudged documents, treating them as non-relevant unfairly penalises it. Fair comparisons therefore require:
  - exhaustive judgments for the corpus where feasible; or
  - **pooled adjudication**: judge candidates pooled from all providers plus a documented sample of other likely candidates, with the pooling rule recorded. A system that retrieves unjudged relevant content outside the pool remains a known bias.
- Never drop unjudged positions from the denominator when reporting the primary explained metrics. Dropping them can inflate precision and is not comparable to the defined metrics.

### 2.4 Missing-source, duplicate and coverage metrics

Let `n_raw = min(K, number returned)` be the number of returned positions in the raw top-K list; all rates are undefined when `n_raw = 0` (display "n/a", not 0).

- **Duplicate rate@K** — fraction of returned positions that repeat a unit already returned earlier at the declared unit:
  `dup@K = # duplicate positions / n_raw`. Unmapped items are not counted as duplicates; report them in missing-source rate.
- **Missing-source rate@K** — fraction of returned positions that cannot be defensibly mapped to a canonical judged unit:
  `missing_source@K = # unmatched positions / n_raw`.
- **Coverage** — in this project, valid-response coverage, not topical or corpus coverage:
  `coverage_p = (# planned query evaluations with completed, structurally valid responses) / (# planned query evaluations)`.
  A policy denial, auth error, schema failure, timeout, cancelled call or missing structured payload is not covered. An empty valid response **is** covered and contributes zero gains.
- Query-level values feed macro reporting alongside relevance metrics. They are diagnostics, not rewards; improvements in coverage must not be hidden inside a single composite.

## 3. Metric definitions

Let the canonical, no-shift sequence at positions `i = 1..K` have binary relevance `rel_i ∈ {0,1}` after the duplicate/missing/unjudged rules, with duplicate and unmapped positions set to 0. Let `P_i = (1/i) Σ_{j=1}^{i} rel_j`.

### Precision@K

`P@K = (1/K) Σ_{i=1}^{K} rel_i`.

Fixed denominator K: short or empty lists are not excused. Values range 0–1. Mean over `Q⁺` is macro Precision@K.

### Recall@K

`R@K = (1/|R_q|) Σ_{i=1}^{K} rel_i`, defined for `|R_q| > 0`.

Recall@K is not the same as "did the system return all relevant content in the corpus": only the top K positions are scored. Queries with no relevant unit are excluded from quality means and reported separately.

### Hit Rate@K

For one query, `HR_q@K = 1` if at least one of the first K positions is relevant after the rules above, else 0. Aggregate: `HitRate@K = (1/|Q⁺|) Σ_q HR_q@K`. This is also called a success-at-K binary outcome.

### Mean Reciprocal Rank@K

`RR_q@K = 1/r_q` where `r_q` is the rank of the first relevant position within K; `RR_q@K = 0` if none.

`MRR@K = (1/|Q⁺|) Σ_q RR_q@K`.

MRR is dominated by first-hit position and ignores later relevant recall.

### Mean Average Precision@K

For one query, with `m_q = min(|R_q|, K)`:

`AP_q@K = (1 / m_q) Σ_{i=1}^{K} P_i · rel_i`.

`MAP@K = (1/|Q⁺|) Σ_q AP_q@K`.

The denominator is `min(|R_q|, K)`, so a query with one relevant unit is not penalised for having only one. The position logic follows the no-shift duplicate rule above.

### nDCG@K — project gain definition

Use the integer grade after the documented rubric and `g_i = g_q(unit at position i)`, or 0 for duplicate, unmapped or unjudged-by-policy positions.

**Gain:** `gain(g_i) = 2^{g_i} - 1`.

**Discount:** `1 / log2(i + 1)`.

`DCG@K = Σ_{i=1}^{K} (2^{g_i} - 1) / log2(i + 1)`.

Let `g_1^* ≥ g_2^* ≥ … > 0` be all positive grades for query q, sorted descending. **Ideal DCG:**

`IDCG@K = Σ_{i=1}^{min(K, |G_q⁺|)} (2^{g_i^*} - 1) / log2(i + 1)`.

`nDCG@K = DCG@K / IDCG@K` when `IDCG@K > 0`; otherwise the query is excluded from the quality mean because there is no positive ideal. This uses the standard exponential gain convention; it is a project definition, not a claim that other tools use the same gain.

For binary relevance with `g ∈ {0,1}`, gain is 1 for a relevant unit and the formula reduces to the usual binary DCG. With arbitrary 0–100 relevance grades, exponential gain can explode; that is why grades must be collapsed to a small ordinal scale with a documented mapping first.

### Worked example (checked by hand; not a measured result)

Suppose K = 3, the top three units have grades `(2, 0, 1)`; the only positive grades are 2 and 1. Then:

- `P@3 = (1 + 0 + 1) / 3 = 2/3 ≈ 0.6667`; `R@3 = (1 + 0 + 1) / 2 = 1`.
- `HR@3 = 1`; `RR@3 = 1`.
- From the sequence, `P_1=1`, `P_2=0.5`, `P_3=2/3`; `AP@3 = (1·1 + 0·0.5 + 1·(2/3)) / min(2,3) = (1 + 2/3)/2 = 5/6 ≈ 0.8333`.
- `DCG@3 = (2²−1)/log2(2) + 0/log2(3) + (2¹−1)/log2(4) = 3 + 0.5 = 3.5`.
- `IDCG@3 = 3/log2(2) + 1/log2(3) ≈ 3.63093`; `nDCG@3 ≈ 0.9640`.

## 4. Macro aggregation, failed queries and empty results

For a quality metric `m` defined only on `Q⁺`, the **primary provider estimate** is:

`M(p) = (1 / |Q⁺|) Σ_{q ∈ Q⁺} m_{p,q}`,

where a failed, timed-out, cancelled, policy-denied or structurally invalid query contributes `m_{p,q} = 0`. This follows the principle that missing evidence must not improve a system's headline score. `|Q⁺|` is fixed from the judged dataset, not from which queries happened to succeed.

Also report:

- **coverage** (Section 2.4), **failure counts by class**, and **empty-response count**;
- a clearly labelled **success-only diagnostic macro** over completed queries, never used as the sole headline or to hide poor coverage;
- per-query distributions and at least one robustness view (e.g., percentile summaries) before claiming a winner on a mean.

Rules for degenerate queries:

| Case | Handling |
|---|---|
| No judged relevant units | Exclude from quality metrics (P, R, MAP, MRR, nDCG, HR denominators undefined or vacuous) and report `no_relevant` count. Evaluate abstention/refusal separately if the dataset labels such queries. |
| Valid empty response with judged relevant units | Covered; P, R, HR, RR, MAP and nDCG all 0. |
| Transport/auth/schema/cancel error with judged relevant units | Failed; primary metric 0 and failure/coverage reported. Do not convert to "empty". |
| Provider cap below requested K | Mark the provider ineligible for that K or evaluate at the common feasible K. Never pad with invented results. |
| Unspecified result order / wrong unit | Declare derived policy or ineligible comparison; do not silently assert a metric. |

## 5. Bootstrap confidence intervals and paired comparison

- **Interval:** nonparametric bootstrap over queries. Resample `|Q⁺|` query IDs with replacement B times (proposed default 1,000, configurable seed and recorded); recompute the macro metric in each resample; report the 2.5th and 97.5th percentiles. This captures query-sampling variability; it does not cover judgment error, provider drift or dataset bias.
- **Paired bootstrap:** for two providers A and B, resample the **same** query IDs and compute `Δ*_b = M*_A,b − M*_B,b`. Report the observed difference and the percentile interval of `Δ*`. This respects query difficulty and is preferable to comparing two marginal intervals. Values of 0 due to failed queries are included consistently for both providers.
- **Small samples:** intervals may be wide. Do not claim a meaningful difference when the interval includes zero or when only a few queries drive the result. With very few queries, interpret bootstrap intervals as unstable; report raw per-query outcomes.
- **Dependence:** queries from one document, topic or tenant are not necessarily independent. If the dataset records clusters, use a cluster bootstrap (resample clusters) as a sensitivity analysis; otherwise state the independence assumption as a limitation.
- **Missingness:** if provider success is related to query characteristics, complete-case comparisons are biased. The primary all-`Q⁺` zero-for-failure estimate plus coverage reporting is the default. Multiple imputation is out of scope.
- **Reproducibility:** persist query IDs, resampling indices/seed, B, metric implementation version and CI method with the run.

## 6. Multiple comparisons and reporting discipline

Benchmarking creates many chances to find a "winner": providers × metrics × K values × slices (language, source type, difficulty, tenant). Rules:

- Pre-register a small primary question (e.g., one metric at one K for a named provider contrast) before looking at outcomes; all other cuts are secondary/exploratory.
- Report all pre-specified results, including unfavourable ones. Do not select the best K or best metric after the fact.
- If testing many contrasts, control family-wise error (e.g., Holm) or false-discovery rate (e.g., Benjamini–Hochberg), and state the family. CIs shown without multiplicity adjustment must be labelled as such.
- Non-overlapping marginal confidence intervals are not a paired hypothesis test. Use paired differences for contrasts.
- Statistical significance is not practical importance. Report effect sizes in metric points, coverage, and operational cost/latency; with small synthetic datasets, avoid definitive ranking language.
- Do not rank providers on raw scores across different `score_kind`s or incomparable units. Reports must show the comparability boundary (allowed/ineligible contrasts).

## 7. Retrieval vs grounded-answer evaluation

| Layer | Question | Example measures | Not interchangeable with |
|---|---|---|---|
| Retrieval | Were the right judged units placed in top K? | P@K, R@K, HR@K, MRR, MAP@K, nDCG@K, coverage, duplicate/missing rates | Answer correctness, faithfulness |
| Grounded answer | Is the generated answer correct, supported and well-cited given retrieved context? | reference-answer correctness; claim support/faithfulness; citation support/precision; completeness; avoidance of unsupported claims; abstention on unanswerable queries | Retrieval recall; an LLM judge score |
| Operational | What did the run cost or suffer? | latency, errors, throttling, token usage, Copilot Credits where observable, API charges | Relevance quality |
| Comparability | Was the comparison valid? | coverage, unjudged/missing-source rates, same query/corpus/unit, judge agreement | A quality score to average in |

Grounded-answer metrics need the generated answer, the exact context actually passed to the model, and judge/version metadata. If no generation step is performed, report retrieval only. If it is performed, hold model, prompt, decoding settings, context budget and answer format constant across providers unless the experiment explicitly studies those differences.

## 8. LLM-as-judge and other evaluator-dependent estimates

Ragas' current metric catalogue includes Context Precision, Context Recall, Noise Sensitivity, Response Relevancy/Answer Relevance, Faithfulness and Factual Correctness, among others [E1]. Those are evaluator-dependent estimates; their names do **not** make them equivalent to the binary IR metrics in Section 3. For example, Ragas "Context Precision" is not this project's Precision@K. DeepEval likewise documents that almost all predefined metrics use LLM-as-a-judge, with scores between 0 and 1 and a threshold [E2]. TruLens documents groundedness/context relevance/answer relevance judges as part of its RAG evaluation [E3].

Required controls when using any judge:

1. Record judge model/provider, version or snapshot if available, prompt/rubric text, system instructions, scoring range, aggregation, decoding settings, and the evaluation library/version.
2. Blind judge to provider identity; randomise presentation order where position bias could apply. Keep the answer and context identical except for the independent variable.
3. Human-calibrate on a sample: measure agreement with an explicit rubric (e.g., percent agreement plus a chance-corrected statistic or correlation as appropriate). Report disagreements. Do not call judge labels "ground truth".
4. Report uncertainty (bootstrap over examples) and perform sensitivity analysis with a second judge/rubric when feasible. If not feasible, mark the estimate as single-judge and uncalibrated.
5. Re-score stored outputs with a changed judge/rubric only as a separate evaluation version; never overwrite the historical score.

Ragas also offers non-LLM/traditional metrics; they are still definition-dependent (tokenisation, language, normalisation). The same reporting rule applies.

## 9. Fairness and comparability requirements

Before any provider-vs-provider result is published:

- **Same queries and judgments:** same query text, track, cutoff, truth units, relevance threshold and unjudged policy. Query rewrites or spelling corrections are either identical declared transformations or a labelled experimental condition, not hidden per-provider magic.
- **Same corpus snapshot and scope:** record corpus/document hashes, date/time, tenant or local corpus version, filters and access principal or local ACL context. Microsoft indexes may contain content outside a local corpus; a closed-world benchmark must state that out-of-corpus results get no credit.
- **Same units and mapping rules:** apply the same canonicalisation, duplicate and missing-source rules. Do not resolve hits more generously for one provider.
- **Same retrieval opportunity:** compare at a K that every included provider can return. Report provider-specific caps, query length limits, rate limits and truncation; exclude a provider from a K for which it is structurally ineligible.
- **Same operating budget where possible:** record latency, calls, retries, token usage and known charges. Do not shift work (e.g., full-text fetching, reranking) into one provider's adapter without declaring it; that describes the system under test, not just the API.
- **Environment and date:** record time window, endpoint versions, model/index changes if known, network location and app version. Preview APIs can change between runs.
- **Permission scope:** live runs should use the same user/tenant scope where possible; synthetic ACL fixtures are not evidence of tenant security.
- **Uncertainty and missingness:** show CIs, coverage and denominator; do not suppress failed queries or unjudged returns.
- **Data provenance/licence:** datasets and qrels need provenance and usage rights. BEIR itself notes users remain responsible for dataset licences; do not assume redistribution rights [B1].
- **Research benchmark ≠ enterprise performance:** BEIR is a heterogeneous zero-shot benchmark, and the BEIR authors report BM25 as a robust baseline across its tasks [B1]. BEIR-style datasets or synthetic enterprise content cannot estimate a particular tenant's retrieval quality. Synthetic queries differ from real employee language, content distribution, permissions, recency and connector coverage. Use synthetic data for pipeline verification and method development, label every synthetic result, and do not extrapolate to enterprise performance. Representative tenant evaluation requires consented real content, real queries and adjudicated judgments.

## 10. Planned validation checks (not results)

Before these formulas are used for reported benchmark scores, implementation tests should cover at least:

- hand-computed examples for each metric, including K larger than the list, zero relevant, duplicate first-occurrence rule, missing source and unjudged policy;
- nDCG invariance to padding with zero-gain items after K, and exact match to the worked example;
- macro vs per-query accounting and failed-query zero policy;
- bootstrap determinism with a recorded seed and paired resampling using identical indices;
- no metric computed for an undefined denominator; displayed as `n/a`;
- cross-provider score/rank values never merged as if the same `score_kind`;
- judge outputs stored separately with evaluator version/rubric and calibration evidence.

These are planned checks. At research date there is no claim that the implementation or tests exist or pass.

## Sources

All URLs accessed **2026-12-18 (Europe/Stockholm)** via `web_fetch`; fetched means HTTP 200. Last-updated dates are shown where the page displays one.

| Tag | Title | URL | Last updated | Verification status |
|---|---|---|---|---|
| B1 | BEIR: A Heterogenous Benchmark for Zero-shot Evaluation of Information Retrieval Models | <https://arxiv.org/abs/2104.08663> | v4 2021-10-21 | Fetched; abstract, dataset count and BM25 baseline statement reviewed. |
| B2 | BEIR repository — README | <https://github.com/beir-cellar/beir> | No page date shown; accessed 2026-12-18 | Fetched via README; NDCG@k/MAP@K/Recall@K/Precision@K/MRR example and dataset-licence disclaimer reviewed. Original prompt URL redirected; verified at beir-cellar/beir. |
| T1 | Text REtrieval Conference (TREC) `trec_eval` | <https://trec.nist.gov/trec_eval/> | Date created 2008-08-28; no newer update shown | Fetched; official evaluation tool page. |
| E1 | Ragas — List of available metrics | <https://docs.ragas.io/en/stable/concepts/metrics/available_metrics/> | No last-updated date shown; accessed 2026-12-18 | Fetched HTTP 200; metric names visible in site navigation/list; page content truncated by fetcher. |
| E2 | DeepEval — Introduction to LLM Evaluation Metrics | <https://deepeval.com/docs/metrics-introduction> | No last-updated date shown; accessed 2026-12-18 | Fetched; LLM-as-judge statement, 0–1 score and threshold text reviewed. |
| E3 | TruLens — Evals and tracing for AI agents | <https://www.trulens.org/> | No last-updated date shown; accessed 2026-12-18 | Fetched; RAG triad metrics, OTel-native and instrumentation text reviewed. |

Internal references: [API_LIMITATIONS.md](API_LIMITATIONS.md), [RETRIEVAL_PROVIDERS.md](RETRIEVAL_PROVIDERS.md), [COMPETITIVE_ANALYSIS.md](COMPETITIVE_ANALYSIS.md), [FEASIBILITY_REPORT.md](FEASIBILITY_REPORT.md).
