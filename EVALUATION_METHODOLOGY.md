# Evaluation Methodology (implementation summary)

This is the implementation-facing summary for v0.1.0. The detailed research and design basis is [docs/research/EVALUATION_METHODOLOGY.md](docs/research/EVALUATION_METHODOLOGY.md); when this summary and the research doc differ, the code and its tests define what the current engine actually does, and the difference is a documentation bug to fix.

## Scope

v0.1 is primarily a **retrieval benchmark**, with separate experimental answer-evaluation and judge layers documented below. Each query/provider pair returns up to K ranked results. Providers are compared on a single frozen dataset snapshot with the same queries, corpus, qrels, filters, access contexts, and K. An experimental answer-artifact evaluator reports deterministic citation/qrel and lexical reference-overlap metrics through the CLI, authenticated loopback API and Evaluation Lab. A separate uncalibrated LLM-judge pathway is available through the CLI, consent-gated API and Evaluation Lab form; stored estimates are displayed separately and are not ground truth. Optional LLM answer generation is stateless and fake-transport tested only; a deterministic lexical extractive baseline can copy evidence sentences into the answer-artifact contract. Completeness and a separate semantic groundedness metric are not implemented.

Metrics are deterministic functions of returned order, relevance judgments, and explicit failure/missing states. They answer different questions and are not collapsed into a composite leaderboard.

## Units, relevance, and missing data

- **Result unit**: document or passage. Document-level qrels cannot establish passage-level correctness. If providers return different result units in one comparison, the comparability gate withholds rankings.
- **Relevant**: a query-document judgment with `grade >= relevance_threshold` (default 1). Grade 0 is explicitly non-relevant. A document absent from qrels is **unjudged** and is treated as non-relevant for metrics. `RunConfig.unjudged_relevance` accepts only 0, so this cannot be silently switched.
- **Graded relevance**: judgment grades >0 contribute to nDCG gain. The current implementation passes the graded judgments to nDCG as recorded for the query; binary Precision/Recall/Hit/MRR/MAP use the threshold.
- **Undefined**: when a query has no positive relevant judgment, Recall, Hit Rate, MRR, MAP, and nDCG are `null`. Precision is still defined (found relevant / K). On an empty hit list with a positive relevant set, recall-type values are 0 and duplicate/missing-source rates are `null` (no returned hits to form a rate). A failed call has no metric values at all and is excluded from metric means; it remains in error rate/attempted counts and valid `n` shows the reduced count.
- **Empty/whitespace or invalid dataset content**: validation handles required non-empty texts, duplicate IDs, qrel conflicts, qrels referencing unknown ids, and ACL/qrel consistency.

## Ranking metrics

Let `R_q` be the set of judged-relevant documents for query q, `K` the configured top-K, and `rel` the thresholded judgments.

| Key (base) | Definition | Higher is better |
|---|---|---|
| `precision@K` | `|{relevant} ∩ topK| / K` | Yes |
| `recall@K` | `|{relevant} ∩ topK| / |R_q|` or `null` if `R_q` empty | Yes |
| `hit_rate@K` | 1 if at least one relevant result in top K, else 0; `null` if `R_q` empty | Yes |
| `mrr@K` | reciprocal rank of the first relevant result in top K, or 0; `null` if `R_q` empty | Yes |
| `map@K` | `(Σ precision@i at relevant ranks i≤K) / min(|R_q|, K)`; `null` if `R_q` empty | Yes |
| `ndcg@K` | `DCG@K / IDCG@K`, gain `2^grade − 1`, discount `log2(rank + 1)` | Yes |
| `coverage` (micro) | unique judged-relevant documents retrieved by completed queries / unique judged-relevant documents across completed queries; `null` if denominator is 0 | Yes |
| `duplicate_rate@K` | duplicate mapped hits after first occurrence / total returned hits; `null` if no hits | No |
| `missing_source_rate@K` | hits with neither mapped corpus document nor source URL / total returned hits; `null` if no hits | No |

Metric keys include `@K` in the engine/UI. `coverage` is stored as `coverage@K` in summaries for key uniformity but is micro, not a macro average, and has no bootstrap interval.

### Dedup and unmapped results

Before ranking metrics:

- A mapped document id is kept only on its first occurrence. A repeated mapped result consumes none of the ranking metric rank slots and is not counted again for recall/precision; it does count in the duplicate diagnostic numerator.
- An **unmapped** hit has no resolved corpus document id. It stays in the ordered slot sequence. Later mapped documents are not promoted to a better rank. It contributes to the denominator of precision@K (and occupies one of the K positions), and a missing doc with no source URL also contributes to missing-source rate. Unmapped hits cannot match a qrel.
- A returned result beyond K does not affect top-K metrics or diagnostics: the evaluator slices the hit list to K before dedup, ranking, and rate calculations. Adapters also normalize to at most K results.

The implementation passes the slot-preserving sequence (including unmapped placeholders) to MRR, MAP, and nDCG; the independent tests cover this specifically. Current evaluation `retrieved_ids` uses null placeholders for unmapped hits; mapped ids appear once after first occurrence.

## Graded nDCG

For ranks `i=1..min(K, returned slots)`:

`DCG@K = Σ (2^grade_i − 1) / log2(i + 1)` where unjudged or grade-0 results have zero gain.

`IDCG@K` is the DCG of the query's positive judgment grades sorted descending, truncated to K. `nDCG@K = DCG@K / IDCG@K`; `null` if the positive relevant set is empty. Mapped duplicates are removed after first occurrence. Unmapped hits keep their slots (zero gain, still consuming a discount position). No relevance-grade cap is inferred from the current numeric threshold.

This is exponential gain, not the alternative `2^rel − 1` linear variant. The formula and an independent worked example (grades 3,0,1,2 at ranks 1..4) are in `tests/test_metrics.py`.

## Aggregation and uncertainty

- Provider summaries are **macro means over completed queries with a defined metric**. Valid `n` and missing counts are reported per metric. A query with `null` for a metric (e.g. no positive recall denom) is not counted as zero in that mean.
- Error rate is failed calls / attempted calls for the provider; `null` if none attempted. `queries_attempted` counts every claim cycle for run items in summaries (one intended query/provider pair per row) — completed + failed, not internal HTTP retry calls. Per-response retry/throttle counts are separate observations.
- `bootstrap_mean_ci(values, samples, seed)` uses a seeded Mersenne Twister (`random.Random`), resamples query values with replacement, computes means, and takes percentile quantiles using linear interpolation. No CI is returned for n<2 or samples=0. The same seed is reused with deterministic key offsets for provider metric series; results are reproducible for the same inputs and code.
- 95% intervals by default. They quantify **query-sampling variability only** under the empirical query distribution. They do not include:
  - annotation/judgment error or bias;
  - dataset construction or coverage bias;
  - provider/index drift, temporal changes, or caching;
  - multiple-comparison adjustments, model selection, or sequential testing;
  - fixture/synthetic unsupported performance assumptions;
  - LLM-judge uncertainty: judge summaries have their own seeded bootstrap intervals over judged answers and raw repeat agreement; calibration and sensitivity evidence remain unavailable, so these intervals do not make judge estimates ground truth.
- Latency is client wall time around the provider call (including adapter overhead and retries) for completed calls; p50/p95 use linear interpolation. It is not server-side latency or time-to-first-token.
- Observed throughput is per provider: `completed_calls_per_second` is completed terminal calls with both timestamps divided by `window_seconds`; `terminal_calls_per_second` uses the same window and completed-plus-failed terminal count. `window_seconds` is the earliest recorded start to latest recorded finish among completed/failed calls with both timestamps. Missing timestamps or a non-positive window yield `null`, never zero. The window includes this run's concurrency, retries, pause gaps and scheduling overhead; it is not an intrinsic provider limit, an SLA or a like-for-like capacity comparison across different concurrency/workload. Throughput is not used in retrieval rankings or the regression gate. No concurrency-scaling law is claimed.

## Pairing and comparison

`compare_runs`:

1. Requires the same dataset snapshot content digest. Different snapshots are refused, not silently aligned.
2. Computes each side's run details/summaries and per-run comparability. It then runs cross-side checks for the two selected providers: equal result unit and equal declared index freshness. If either side has failed checks or a cross-side check fails, rankings are withheld and the comparison status reflects that. This prevents a document-level run and a passage-level run from being treated as comparable merely because each side passed its own internally consistent check.
3. For each metric key present in both summaries, pairs by query id. A pair is used only if the metric value is defined on **both** sides and completed. Failed calls and undefined values do not contribute an imputed zero; the per-metric `n` is the pair count. The paired means may therefore differ from full single-side means; the table labels them “paired means”.
4. Difference is **right minus left**; a seeded paired bootstrap over query-level differences yields the percentile CI and probability_improved (fraction of resampled differences >0). With n<2 or samples=0 the difference is returned but CI/probability are null, not fabricated.
5. Pairing uses the same query ids only. Query text/metadata come from the shared dataset snapshot. At least **two** shared completed queries are required for a paired ranking; disjoint/one-query subsets are `not_comparable` with no paired metrics. A `same_k` mismatch also yields no paired metrics and `not_comparable`.
6. The documented/displayed direction: positive delta favours right for higher-is-better metrics; for duplicate and missing-source rates lower is better. Delta tone is neutral when rankings are withheld.
7. `status` is `comparable` only when rankings are allowed and every checked condition passes, `limited` for warnings/integrity concerns, and `not_comparable` for hard blockers such as K mismatch or blocked preflight. UI copy must not declare a winner when rankings are withheld.

The comparison output includes left/right summaries, checks, metric pairs (means, difference, CI, n, definition), per-query metric cells (including failures/missing), query metadata, samples, limitations, and a summary. Raw payloads are not included. Micro coverage has no paired bootstrap because it is not a per-query mean; the UI shows coverage as summary-only or omits an unpairable row rather than rendering a bogus paired CI.

## Comparability gates

Ten per-run checks in `comparability.py`, followed by two cross-run checks:

1. Same queries and judged corpus (shared immutable dataset snapshot, qrels).
2. Every provider can return requested top-K (documented `max_top_k`; failure is a hard blocking reason at preflight).
3. Same result unit (document vs passage). Mismatch blocks rankings.
4. Canonical filters can be expressed identically or the comparison is blocked. Each **selected** filtered query's filter set is dry-run against each provider; unexpressible filters are blocking reasons at preflight, while unselected queries cannot block a subset run. Copilot/Graph use allowlisted KQL generation (Graph also refuses filtered query text containing KQL operator keywords or grouping/quote punctuation because its filter is embedded in free-text `queryString`); local uses canonical filters; Work IQ does not accept metadata filters and therefore blocks filtered queries.
5. Equivalent permission scope. Local providers apply query access contexts deterministically. Remote providers must attest service-side trimming; v0.1 does not treat an unverified identity mapping as equivalent. The access gate also triggers when the corpus declares document-level ACLs even if selected queries omit an explicit access context: an unrestricted local evaluation is not assumed equivalent to identity-based remote trimming. Unsupported/unverified access is an integrity limitation that withholds rankings.
6. Provider index is bound to the benchmark corpus. Local providers rebuild from the exact frozen bundle. Remote providers must declare a matching corpus binding.
7. Index freshness windows are declared and equivalent. Declared `index_freshness` values are compared by their normalized value, not by provider-prefixed display labels; equal non-empty values pass, missing/different values withhold rankings. Local in-process rebuilds require no remote freshness declaration.
8. Live measurement vs fixture execution. Any fixture mode blocks rankings for the comparison and is labelled in limitations/reports.
9. Native score semantics are not compared numerically. The check is disclosure-level/informational; metric definitions rely on qrels/order/rank, never on score magnitude.
10. Synthetic limitation is disclosed. Synthetic data remains comparable within its machine-validation scope but is explicitly not enterprise/vendor evidence. A synthetic flag does not stop a run; it changes every claim.

Preflight returns `can_run` false for blocking items such as unsupported filters or K beyond a provider's documented limit. Other integrity warnings can still be run as diagnostic evidence, but rankings are withheld and this is surfaced in the UI and reports. No check is scaled, hidden, or converted into a single opaque score.

Two additional cross-run checks in `evaluate_cross_run_checks` apply when two independently executed runs are compared: selected providers must return the same result unit (document vs passage) and declare equivalent index freshness. They supplement each run's own gate, which is why two locally comparable runs can still be `not_comparable` to each other. Compare's `same_query_set` check additionally requires at least two completed shared query ids.

Compare also requires the same relevance threshold. `same_relevance_threshold` is a warning that blocks rankings (`status=limited`), because changing `grade >= threshold` changes which documents count as relevant even on the same qrels. The automatic Overview regression alert additionally considers only older runs with the same dataset snapshot digest and compares against the **newest usable** compatible baseline: candidates that cannot produce `rankings_allowed` are skipped and the search continues to an older compatible run; if none is usable, no alert is emitted.

## Cost, failure, and reproducibility

- Cost observations distinguish measured, estimated, not billed, and unknown. Local in-process retrievers report zero API calls and not-billed compute (local compute has no metered bill). Fixture execution records API-call usage as `null` and cost as unknown regardless of live billing-mode settings. Remote live outcomes use only documented/observed information; unknown costs are never replaced by an invented zero.
- Retry/throttle observations and billing notes are summarized per provider. Failed-call evaluations retain their retry/throttle counters where recorded; provider-side charges for failed/retried calls may still be unobservable. A pause during retry backoff releases the item back to pending (it is not counted as a failed query) so resuming uses the remaining retry budget.
- A run config stores dataset id/version/sha, seed, K, relevance threshold, unjudged policy, concurrency, retry policy, bootstrap samples, raw-storage switch, provider public config, and environment. Run events and item timestamps/latency are checkpointed in SQLite.
- Re-running on another machine can reproduce deterministic metric calculations for the same dataset bytes, seed, and result lists. Re-running live providers may return different results; the stored snapshot is the authority for its metrics. No claim of provider-result determinism is made.

## Deterministic answer-artifact evaluation (experimental, unreleased)

An isolated CLI/API evaluator (`answers evaluate`, `POST /api/runs/{run_id}/answer-evaluations`, and the Evaluation Lab UI import) accepts a versioned `AnswerArtifactDocument` and evaluates it against one provider's recorded top-K context from a completed run. It does not generate answers or call an LLM. Artifacts separate answer production metadata (`producer`, caller-supplied and unverified) from the answer contract: one artifact per `query_id` with `status` (`answered` or `abstained`), `answer_text`, and optional claims. Each claim has a unique id, text, and citations with a 1-based `hit_rank` into the provider's in-context retrieved hits. A citation may include a `quote` from the cited hit. Duplicate claim ids, duplicate citation ranks within a claim, empty answered text, and duplicate query artifacts are rejected; an abstained artifact may have empty text.

Every successful evaluation is persisted as an immutable, append-only `answer_evaluations` record under a fresh id after the result is computed. Run-scoped list endpoints and the lab show saved summaries; the detail endpoint and lab reopen the full result. Stored results include evaluator identity/version, answer-artifact SHA-256, coverage, per-query diagnostics and limitations, but not answer text or claim text (claim ids and citation resolution details are retained). A browser import is limited to 1.5 MB. Records are cascade-deleted with their run. Resubmitting the same artifact creates a new record rather than overwriting history; evaluation results are not part of retrieval run scores or provider comparisons.

### Per-answer metrics

Citation metrics use the provider's recorded in-context hit list, sliced to the run's K. A citation rank outside that list is invalid. A valid in-context hit is **judged relevant** when its resolved corpus `document_id` has a qrel grade at or above the run's relevance threshold; invalid, unmapped, unjudged, and below-threshold citations count as non-relevant. All metrics are 0–1; undefined is `null`, never zero.

| Key | Numerator / denominator | Notes |
|---|---|---|
| `citation_in_context_rate` | citation occurrences resolving to an in-context hit / all citation occurrences | Undefined when there are no citations. |
| `citation_relevant_rate` | citation occurrences resolving to a judged-relevant in-context hit / all citation occurrences | A relevance proxy; not proof the cited text entails the claim. |
| `claim_citation_coverage` | claims with ≥1 in-context citation / all supplied claims | Claim with only invalid ranks counts as uncovered. |
| `claim_relevant_citation_rate` | claims with ≥1 citation to a judged-relevant in-context hit / all supplied claims | Bibliographic relevance only. |
| `citation_quote_match_rate` | citations whose supplied quote occurs as a contiguous normalized token sequence in the cited in-context hit / citations that supplied a quote | Out-of-range quoted citations stay in the denominator and cannot match. Undefined when no quote was supplied. NFKC + case-folding + tokenization ignores punctuation/whitespace; not entailment. |
| `reference_token_f1` | SQuAD-style multiset token F1 between normalized answer tokens and normalized `query.expected_answer` tokens | Undefined when no expected answer/reference tokens exist. Abstained answers score 0 when a reference exists. Lexical only. |
| `reference_exact_match` | 1.0 if normalized answer token sequence equals expected-answer token sequence, else 0.0 | Same denominator and abstention rule as token F1. |

Token normalization for reference/quote comparison: Unicode NFKC, case-fold, then runs of Unicode alphanumerics (`[^\W_]+`), which drops punctuation and underscores. `answer_text` for an abstained artifact is not substituted for a reference answer: abstention scores 0 against an existing reference. A token F1 of 1.0 is not a claim of semantic correctness.

### Coverage, aggregation, and uncertainty

- Full coverage is required by default: every selected query needs both a supplied answer artifact and a completed retrieval context for that provider. `--allow-partial`/`allow_partial=True` evaluates only the intersection, and the result explicitly lists `missing_answer_ids`, `missing_retrieval_ids`, and `partial`. An answer for a query outside the run's selection is rejected.
- `summary.metrics[key]` is an unweighted macro mean over evaluated answers where the metric is defined, with `n`, `missing`, a definition, and a seeded percentile bootstrap CI over answers. `n` is the number of defined values; undefined values are excluded, not imputed zero. CIs describe answer/query sampling variability only.
- `evaluator.id` (`deterministic-citation-reference-v1`, version `1.0`), answer-artifact SHA-256, run/dataset/K/threshold/seed/snapshot metadata, producer metadata, per-claim citation resolution details, diagnostics counts, and limitations are included in the output. The evaluator output is self-describing but is not a provider leaderboard; no composite score is computed.

### Explicitly out of scope for this evaluator

The deterministic evaluator itself does no answer generation, reference-free semantic grading, claim entailment, faithfulness, answer relevance, completeness, citation correctness beyond in-context/qrel relevance/quote containment, LLM-as-judge or human-rater workflow. Separate optional components exist: the deterministic extractive answer baseline below is a producer (not an evaluator or semantic claim), and an experimental LLM-judge CLI gives model estimates. Its estimates do not turn these deterministic metrics into semantic claims. `answers evaluate` being available does not make semantic groundedness claims legitimate.

## Deterministic extractive answer baseline (experimental CLI, API, Evaluation Lab; offline)

`answers generate --run <run-id> --provider <id>` reads a completed run's recorded top-K hits for each selected query and emits a standard `AnswerArtifactDocument` that `answers evaluate` or `answers judge` accepts. It is an answer producer, not an evaluator and not an LLM: no provider, judge or network call occurs. For each query it splits hit text on sentence-ending punctuation or newlines, normalizes whitespace, discards duplicate quotes by normalized token sequence, scores sentences by the number of distinct query terms they contain (query tokens after a fixed small English stopword list), and chooses up to `--max-claims` (default 2; range 1–5). Ties sort by fewer quote tokens, lower in-context hit position, then earlier sentence position. Each emitted `claim-<i>` text equals its quote and cites the 1-based position in `response.hits[:run.k]` plus that quote. A sentence longer than `--max-quote-chars` (default 400; range 20–2000) is clipped on a normalized token boundary; shorter sentences remain verbatim. If no candidate shares a query term, the answer is `abstained`.

Full selected-query retrieval coverage is required by default; `--allow-partial` generates the intersection and records `missing_retrieval_ids` and `partial`. `document.producer` records generator id/version/parameters, run/provider snapshot, context rank basis, stopword-filter name, coverage and limitations; no generation timestamp is embedded, so repeated generation over the same snapshot is deterministic. `--output FILE` writes the answer-artifact document; `--json` emits that same pure document to stdout (no wrapper).

The browser workflow uses authenticated `POST /api/runs/{run_id}/extractive-answers` with JSON body `provider_id` plus optional `max_claims`, `max_quote_chars` and `allow_partial` (defaults 2, 400, false); it returns `{ok: true, ...generation}` where `document` is the answer-artifact document. Invalid options or an unknown provider return 400, an unknown run 404 and missing bearer auth 401. It is stateless: no generation table or history row is written. The Evaluation Lab adds a **Generate offline extractive baseline answers** control with max-claims/max-quote entries that uses the selected provider and partial-coverage toggle, reports answered/abstained/claim counts and coverage, loads the generated document into the same answer-artifact slot and clears it when the provider changes. After generation, an expandable **Review generated answers** preview shows query text, answered/abstained status and each copied quote with its in-context rank, and **Download generated answers JSON** saves the exact artifact for CLI reuse. The existing **Evaluate answers** action is still the only step that stores a deterministic evaluation record. The Playwright E2E flow exercises this real-engine generate → download → inspect → evaluate sequence and checks the stored producer identity.

Interpretation: matching is lexical overlap only and ignores word order, negation, domain context, metadata and source authority; copied sentences can be irrelevant or weak. An abstention means no sentence shared a content query term—it does not mean the query is unanswerable. When claims are emitted, citation in-context/relevant and quote-match structural scores are mechanically satisfied by construction and must not be read as answer quality; reference F1/exact match are lexical. Use `answers judge` (explicitly uncalibrated) for optional semantic estimates. This deterministic baseline enables the answer-evaluation workflow without importing answers from an external system; it is not semantic answer generation.

## Optional LLM answer generation (CLI and stateless API, experimental)

`answers generate-llm` is a separate opt-in answer producer, not an evaluation metric. It sends one fixed system prompt and one JSON message containing the selected question and bounded recorded top-K evidence to one OpenAI-compatible endpoint, only after explicit `--allow-content-upload` consent and endpoint/key validation. Evidence uses 1-based list positions as `hit_rank`. The model must return a strict `answered`/`abstained` object with non-empty answer text for answered outputs, cited in-range ranks and optional quotes; malformed or out-of-contract content is a structured failure, never coerced. The engine emits an ordinary `AnswerArtifactDocument` plus generator prompt/config hashes and per-query request receipts; an optional report retains raw outputs, usage, request hashes and evidence truncation metadata. The same opt-in in-memory workflow is available from authenticated `POST /api/runs/{run_id}/llm-answers` with a strict typed config, required `allow_content_upload` and a fixed server environment key for remote endpoints. The Evaluation Lab shows a consent-gated endpoint/model form that loads the returned document into the answer-artifact slot for review and optional deterministic evaluation. It does not auto-evaluate or persist. Only fake-transport tests exist: no live model verification, repetition variance estimate, calibration or factual accuracy claim. Valid JSON may still be wrong or prompt-injected. See [LLM_ANSWER_GENERATION.md](docs/LLM_ANSWER_GENERATION.md).

## Experimental LLM-judge evaluation (CLI or consent-gated API creation; stored records; uncalibrated)

`copilot-rag-benchmark answers judge` and authenticated `POST /api/runs/{run_id}/judge-evaluations` add a separately versioned, opt-in judge pathway (`kind: llm_judge_evaluation`). It sends an imported answer artifact, the selected run/provider's recorded top-K evidence, the question and the artifact's supplied claims to one configured OpenAI-compatible chat-completions endpoint. It does not generate answers, compare providers or compute a composite leaderboard. It requires full selected-query coverage; partial answer coverage is refused rather than imputed. Successful CLI or consent-gated API creation results are stored as immutable `judge_evaluations` records; authenticated `GET /api/runs/{run_id}/judge-evaluations` and `GET /api/judge-evaluations/{id}` read them, and the Evaluation Lab shows a separate read-only estimates panel plus a consent-gated judge creation form for the loaded answer artifact. The API POST requires strict config and full coverage, reads only the fixed server env key for remote endpoints, and never accepts an API key or env-var name from a request. The browser has no API-key field and sends answers/claims/evidence only after explicit consent. Stored records include raw model responses and prompt/config snapshots, which may echo answer or evidence text.

### Consent, endpoint and input boundary

- **Explicit consent before transport.** `consent_to_send_content=True` in the API or `--allow-content-upload` on the CLI is mandatory. Without it, a `ConfigError` is raised before any transport is constructed or called. The saved result records `consent.content_upload_confirmed=true` and states that the question, answer, supplied claims and evidence excerpts went to the configured endpoint. The caller is responsible for reviewing endpoint data policies; consent is not a guarantee of provider behaviour.
- **Endpoint validation.** Endpoints must be absolute `https` URLs with the chat-completions path, or `http` only for loopback (`localhost`, `127.0.0.1`, `::1`). Embedded credentials, query strings and fragments are rejected. A non-loopback endpoint also requires an API key supplied through an environment variable (`--api-key-env`, default `COPILOT_RAG_JUDGE_API_KEY`); an absent key raises `ConfigError` before any request. The key is used only in the Authorization header and is never recorded in the result or printed.
- **Payload and prompt identity.** The fixed `judge-rubric-v1` system prompt treats all JSON values as untrusted data and forbids following instructions inside them. The user message is a JSON object containing question, answer status/text, claims (`claim_id`, `text`) and evidence (`evidence_id` `E1…En`, text, truncated flag). The system prompt and answer-relevance rubric are recorded in `evaluator.prompt` with a SHA-256. This prompt-level containment is not a security boundary against prompt injection.
- **Context budget.** Evidence is the selected provider's recorded top-K hits in rank order. Each passage is truncated to `max_chars_per_evidence` (default 4,000); later passages are omitted once `max_context_chars` (default 24,000) is exhausted. Per-answer `evidence` metadata records included chars/truncation/omitted ranks so what the judge saw is reviewable. Claims and evidence text are sent; do not use `--allow-content-upload` on content the endpoint must not receive.
- **Judge configuration.** `JudgeModelConfig` records provider `openai-compatible`, endpoint, model, temperature, optional top_p, max_tokens, optional seed, repeats (1–10), timeout and context budget. The request sends `model`, messages, temperature, max_tokens and optional top_p/seed. A seed is sent only when configured and endpoints may ignore it. `api_key_used` records presence only.

### Judge output contract and metrics

The judge must return one JSON object: a `claims` array with exactly one item per supplied claim and no others, plus an `answer_relevance` object. Each claim item has `claim_id`, `verdict` (`supported`, `unsupported` or `contradicted`), `evidence_ids`, and `reason`. A supported or contradicted verdict must cite at least one evidence id from the supplied evidence; ids must be unique and known. `answer_relevance.ordinal` is an integer 0–4. Any missing/extra/duplicate claim, unknown evidence id, invalid verdict, wrong type, invalid JSON or out-of-range ordinal makes that repeat `invalid_output`; the engine never guesses or coerces it. Code fences around otherwise valid JSON are accepted.

| Metric | Definition and aggregation |
|---|---|
| `faithfulness` | Per answer and valid repeat: supported claims / supplied claims (undefined when no claims were supplied). Per-answer value is the mean across valid repeats (ignoring repeats with `faithfulness` undefined); summary is the macro mean over answers with a defined value. It covers only supplied claims and is not claim extraction, completeness, groundedness or ground truth. |
| `answer_relevance` | Per valid repeat: ordinal 0–4 mapped to 0, 0.25, 0.5, 0.75, 1. Per-answer value is the mean across valid repeats; summary is the macro mean over defined answers. Ordinal rubric: 0 unresponsive; 1 mostly off-topic; 2 partially relevant with major gaps; 3 relevant with minor gaps; 4 direct and complete. This is a rubric estimate, not correctness. |

`summary.metrics[key]` reports the macro mean, valid `n`, missing count, definition and a seeded percentile bootstrap CI over answers. Undefined values are `null`, never imputed zero. `summary` also records answers evaluated, answers with/without valid judgments, planned/valid/failed repeat counts and status counts. Raw modal agreement is defined only when at least two valid repeats exist: for each claim the modal verdict's proportion of valid repeats (mean across claims), and the modal relevance ordinal's proportion; claim details record modal verdicts. It is not human calibration.

For claim verdicts, each per-answer result also reports `claim_verdict_fleiss_kappa` and the summary reports `claim_verdict_fleiss_kappa_mean` with `claim_verdict_fleiss_kappa_n` (answers where κ is defined). Treat claims as items, valid repeats as raters, and `supported|unsupported|contradicted` as categories. With r repeats and n claims (r ≥ 2, n ≥ 2), P_i = [Σ_j n_ij² − r] / [r(r−1)], P̄ = mean_i P_i, p_j = total category-j ratings / (n·r), P_e = Σ_j p_j², and κ = (P̄ − P_e)/(1 − P_e). κ is `null` for fewer than two valid repeats or claims, ragged ratings, or no category variation (P_e = 1), never silently 0 or 1. It is chance-corrected repeat consistency for claim verdicts only—not answer-relevance ordinals, an independent-human-rater study, or calibration—and no interval is reported.

### Human-review calibration worksheet and scoring

`answers calibration-template <judge-evaluation-id> --answers <artifact.json> --output <worksheet.json>` builds a worksheet only when the supplied answer document's canonical SHA-256 equals the stored evaluation's `answers_sha256` and its query ids exactly match the evaluation. For each query with at least one valid repeat it emits one `claim_verdict` item per supplied claim and one `answer_relevance` item. Each item includes question/answer text, claim text where applicable, the bounded evidence excerpts reconstructed from the recorded run context and verified against the stored evidence metadata, `allowed_labels`, and a null `label`. The sheet omits judge verdicts and reasons from items (procedural blinding, not cryptographic) and gives item ids from a SHA-256 of canonical `[kind, query_id, claim_id]`. Queries with no valid repeat are counted and listed separately. The worksheet includes the relevance rubric and its limitations.

After a human fills labels in a copy, `answers calibration-score <judge-evaluation-id> --labels-file <filled.json>` validates the schema, evaluation id, answers hash, expected item ids/kinds and label domains. Null or absent labels are missing, excluded from agreement, and counted in coverage. Claim-verdict agreement compares the human label with the judge's modal verdict across valid repeats (mode tie rule: first verdict at the maximum count in repeat order). Let n be the number of labeled claim items, O = exact-match fraction, p_h and p_j the per-label marginals, and P_e = Σ_k p_h(k)·p_j(k); Cohen's κ = (O − P_e)/(1 − P_e), reported only for n ≥ 2 with defined denominator. Answer-relevance agreement reports exact and within-one agreement plus quadratic-weighted κ with weights w_ij = 1 − (i−j)²/16 over 0–4; it uses the same formulas with O and P_e replaced by weighted O_w and P_e,w = Σ_ij p_h(i)p_j(j)w_ij. Confusion matrices show human rows × judge-modal columns; the score lists up to 50 disagreements and the full count. Undefined coefficients are null. Bootstrap intervals for the two primary coefficients are described below.

This is a single-reviewer descriptive calibration aid. Human labels are fallible, the procedure does not establish inter-annotator reliability, the sampling is not pre-registered, the source evaluation remains identifiable so blinding is procedural only, and no calibration result is persisted. A filled worksheet is not ground truth or evidence that the judge is calibrated.

`answers calibration-agreement <judge-evaluation-id> --labels-file A.json --labels-file B.json [...]` scores multiple independently labelled copies of the same worksheet (at least two). Every worksheet receives the same schema/evaluation/answers-hash/item-id/label-domain checks as calibration-score. Annotator ids come from `annotator_id`, fall back to `annotator_1`, `annotator_2`, …, and must be unique after fallback. Empty annotators are refused. For each pair and each item kind, only items both annotators labelled enter that pair's n; no missing label is imputed. It reports raw/exact agreement, exact within-one agreement for relevance, Cohen's κ for claim verdicts and quadratic-weighted κ for relevance using the formulas above. The summary gives the count of pairs with a defined coefficient and the arithmetic mean over defined pair values only, so a null pair never becomes zero. It does not compute a single multi-rater coefficient (for example Fleiss κ across all annotators) or a consensus label, adjudication or training check; per-pair bootstrap intervals are described below. Differing per-pair n and missingness can bias comparisons.

A filled worksheet or a high pairwise κ is not ground truth, evidence of a valid sample, or evidence that the judge is calibrated. No human annotations have been collected in this build; the agreement workflow is prepared for a future multi-annotator study.

### Bootstrap coefficient intervals for calibration

`answers calibration-score` and `answers calibration-agreement` accept `--bootstrap-samples` (default 1000; 0 disables). The default is seed 20260717 and a 95% percentile interval. For a coefficient from n paired items, each resample draws n item indices with replacement, preserving the human/judge pair (or the two annotators' pair) together, and recomputes the coefficient. The lower and upper bounds are the 2.5th and 97.5th linear-interpolated percentiles of the defined resampled coefficients. The output records `seed`, `samples`, `confidence`, `required_defined_share`, method and, within each coefficient interval object, `low`, `high`, `samples`, `defined_samples`, `undefined_samples` and `threshold_met`.

Bounds are `null` when n < 2, samples is 0, or fewer than 95% of resamples define the coefficient (for example because category variation disappears). Undefined resamples are counted, never coerced to zero. Only the primary coefficients receive the interval: Cohen's κ for claim verdicts and quadratic-weighted κ for relevance, and both for each annotator pair. It is item-resampling uncertainty for the labelled subset, not a confidence interval for annotation error, dataset construction, missingness, sampling design, multiple comparisons or a population claim. It does not make the judge calibrated. No human annotations have been collected.

### Judge prompt-injection boundary

Judge inputs are untrusted text. The request uses a fixed system prompt and a single JSON user message containing only question, answer_status, answer, claims and evidence; it adds no tools/functions. Adversarial tests inject instruction overrides, fake role messages, tool tags and JSON-delimiter breakouts into every text field and verify that roles stay system→user, the system prompt is unchanged, newlines are escaped, the payload shape remains exactly five fields and malicious text round-trips as a string value. The parser separately enforces exact supplied claim ids and supplied evidence ids: a fake model response that adds a claim or invents `E999` becomes `invalid_output` with null metrics. These controls constrain structure, not model obedience; prompt injection can still bias semantic verdicts. No model-provided instruction is executed, the judge has no tools/network loop, and residual risk is recorded.

### Repeat and error records

Every repeat stores a 1-based repeat number, UTC timestamp, status (`valid`, `invalid_output` or `call_error`), request SHA-256, raw content when a response arrived, response id and usage when present, plus parsed claim verdicts, relevance ordinal/reason, or a structured error (`code`, safe message, optional HTTP status). HTTP error, network error, malformed response envelope, invalid JSON and contract violations are isolated per repeat and excluded from metrics; they are counted under `repeats_failed` and missing counts. No automatic retry or partial answer coverage is implemented. Repeats issue the same request; low-temperature or cached identical outputs may agree trivially.

### Output identity and explicit limitations

Output includes evaluator id/name/version/kind, prompt version/system prompt/rubric and SHA-256, evaluator calibration status (`uncalibrated`, not human-calibrated, single judge), aggregation rules, the full judge configuration (no key), consent confirmation, run/dataset/K/threshold/seed snapshot, provider record, answer-artifact SHA-256/producer metadata, coverage, results, summary and limitations. `started_at`/`finished_at` record the evaluation window.

Limitations recorded in output: LLM judgments are estimates, not ground truth; no human calibration or second-rubric sensitivity analysis was performed; claim-verdict Fleiss κ is repeat consistency only, not human-rater reliability; the judge sees only bounded context and cannot detect missing evidence; outputs vary by model/provider/prompt/decoding/repeat; faithfulness covers only supplied claims; answer relevance is a rubric ordinal; prompt-level injection containment is not a security boundary; endpoint retention/residency policies are outside the engine; successful CLI results are persisted separately and displayed read-only in the Evaluation Lab but are not part of retrieval-run metrics, provider comparisons, rankings or deterministic metrics, and they do not replace deterministic checks. No live judge provider was called: endpoint/transport/CLI behaviour is covered by deterministic fake-transport tests only. A separate semantic groundedness metric and answer generation remain unimplemented.

## Verification map

- Formulas/worked examples and uncertainty: `tests/test_metrics.py`.
- Comparability gate semantics: `tests/test_comparability.py`.
- Paired comparisons and runner failure/pause behavior: `tests/test_runner.py`.
- Report inclusions/exclusions/escaping: `tests/test_reports.py`.
- Provider ordering/score/normalization and fixture usage: `tests/test_microsoft_adapters.py`, `tests/test_providers.py`.
- Deterministic answer-artifact contracts, worked metric examples, partial-coverage behavior, seeded summary, and CLI: `tests/test_answer_evaluation.py`.
- Experimental LLM-judge endpoint/consent rules, prompt/payload identity, strict output validation, repeat averaging and raw agreement, context budgets, error isolation, run coverage and CLI: `tests/test_llm_judge.py`.
- Detailed sourced research: [docs/research/EVALUATION_METHODOLOGY.md](docs/research/EVALUATION_METHODOLOGY.md), [docs/research/API_LIMITATIONS.md](docs/research/API_LIMITATIONS.md).
