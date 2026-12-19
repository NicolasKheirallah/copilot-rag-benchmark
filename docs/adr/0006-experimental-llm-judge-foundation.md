# ADR 0006: Experimental OpenAI-compatible LLM-judge foundation

- Status: Accepted (experimental, opt-in CLI; uncalibrated); amended by the Phase 4.4 read-only-persistence addendum
- Date: 2026-12-19
- Context: Phase 4 / P1 LLM-judge groundwork

## Context

Deterministic citation/qrel and lexical reference checks do not measure whether a claim is semantically supported by evidence or whether an answer addresses the question. Those need model-based judgment. An LLM judge without recorded prompt/rubric identity, raw outputs, repeat handling, consent before content upload, and an explicit uncalibrated boundary would create false authority. Paid providers and external content uploads must remain optional; contributors need deterministic, offline tests.

## Decision

- Add `llm_judge.py` as a separate experimental module; it does not alter deterministic answer evaluation, retrieval runs, reports or provider comparison.
- Define `JudgeModelConfig` with a versioned transport contract: `provider="openai-compatible"`, chat-completions `endpoint`, `model`, `temperature`, optional `top_p`, `max_tokens`, optional `seed`, `repeats` (1–10), `timeout_seconds`, and bounded context settings (`max_context_chars`, `max_chars_per_evidence`). Endpoint validation allows HTTPS or loopback HTTP only, rejects embedded credentials and query/fragment components, and requires an API key for non-loopback endpoints. The key comes from an environment variable (CLI default `COPILOT_RAG_JUDGE_API_KEY`), is placed only in the Authorization header, and is never written to config or results.
- Require explicit consent (`consent_to_send_content=True` / `--allow-content-upload`) before constructing a transport call. Without consent, or without a key on a remote endpoint, no content is sent. `answers judge` documents the consent flag and instructs the caller to review endpoint data policies first.
- Use one fixed system prompt and rubric (`judge-rubric-v1`) with the full prompt text and SHA-256 recorded. Send a JSON payload of question, answer status, answer text, supplied claims and a bounded, ranked evidence list with `E1…En` identifiers. The system instruction treats all payload values as untrusted data and forbids following instructions inside them. This is prompt-level containment, not a security boundary.
- Context policy: use the selected provider’s recorded top-K hits in rank order; truncate each passage to `max_chars_per_evidence`, then omit later passages when `max_context_chars` is exhausted. Per-answer evidence metadata, included char counts, truncation flags and omitted ranks record exactly what the judge saw. No partial answer-set coverage is allowed in this slice.
- Judge outputs are strict JSON: one verdict (`supported`, `unsupported`, or `contradicted`) for every supplied claim, each with at least one valid `evidence_id` for supported/contradicted verdicts, plus `answer_relevance.ordinal` 0–4. Claim ids must match exactly once and evidence ids must be in the supplied evidence set. Missing/extra/duplicate claims, unknown ids, unsupported shapes and invalid JSON make that repeat `invalid_output`; no verdict is guessed or coerced.
- Two metrics are reported, never as ground truth: `faithfulness` is each answer’s fraction of supplied claims judged supported, averaged over valid repeats, then macro-averaged over answers; `answer_relevance` maps ordinal 0–4 to 0/0.25/0.5/0.75/1, averaged per answer over valid repeats, then macro-averaged. Undefined values stay `null`; each summary reports valid `n`, missing, seeded bootstrap CI and definitions. Faithfulness covers only supplied claims; there is no claim extraction, completeness, or separate groundedness metric.
- Repeats (`repeats=1..10`) issue the same request. Every repeat stores timestamp, request SHA-256, status, raw content (when a response arrived), response id and usage when present; errors are isolated per repeat. Raw modal agreement is reported for claim verdicts and relevance ordinals only when at least two valid repeats exist. Claim-verdict Fleiss κ is additionally reported when at least two valid repeats and two claims have category variation; it is chance-corrected repeat consistency, not inter-rater reliability or human calibration. The result is explicitly `uncalibrated`, `single_judge`, no human calibration.
- This slice has no persistent judge store, API route, UI, provider leaderboard, threshold pass/fail, or integration with the Evaluation Lab. `--output`/`--json` are the only ways to keep a result. Transport tests use fake injected transports; no live judge provider was called.

## Consequences

- Contributors can exercise a judge end to end offline. Semantic estimates are labeled uncalibrated and can be ignored by workflows that need only deterministic evidence.
- Model estimates vary by provider, model snapshot, prompt, decoding settings and repeated calls. Recorded identities, raw outputs and request hashes support audit and re-scoring, but do not prove correctness.
- Repeated identical requests with low temperature may agree trivially; `seed` is best-effort. Raw agreement is descriptive only.
- Before UI/API exposure or release claims, add human calibration on a sample, chance-corrected agreement against human labels, a second rubric/judge sensitivity check, persistent immutable evaluator records, and explicit content-upload policy/review flows.
- A changed prompt/rubric/model must be recorded as a new evaluator version and must not overwrite prior results.

## Evidence

`src/copilot_rag_benchmark/llm_judge.py`, `cli.py` `answers judge`, `tests/test_llm_judge.py`, `EVALUATION_METHODOLOGY.md`, `scripts/verify-llm-judge.mjs` (gate G11), and [docs/QUALITY_SCORECARD.md](../QUALITY_SCORECARD.md).

## Addendum — Phase 4.4 read-only persisted judge records (2026-12-19)

The original “no persistent judge store, API route, UI” boundary described the Phase 4.3 CLI slice. Phase 4.4 adds the `judge_evaluations` SQLite table, immutable run-scoped `judge_…` records (append-only; cascade with the run), and authenticated read-only `GET` routes for list/detail. `answers judge` auto-stores a completed result and adds `evaluation_id`/`evaluated_at`; no record is written before consent or when the call raises without a result. The Evaluation Lab adds a separate **Stored LLM-judge estimates** panel showing the existing uncalibrated/single-judge labels, metrics/CI/missing, repeat counts, agreement, per-query estimates and limitations.

This addendum does **not** add a browser-triggered judge call or any API-key/endpoint input to the browser, a POST judge route, deterministic-score integration, provider comparison, calibrated semantic claim or leaderboard. Raw model responses, prompt/config snapshots and repeat details are persisted locally and may echo answer or evidence text; APIs remain bearer-protected. Human calibration, independent human inter-rater reliability, sensitivity analysis, claim extraction and a separate groundedness/completeness metric remain future work; defined-case claim-verdict Fleiss κ is descriptive repeat consistency only. Evidence: `tests/test_judge_persistence.py`, judge CLI auto-store assertions, the read-only API test, `apps/app/src/pages/EvaluationLab.test.tsx`, and gate G14 `scripts/verify-judge-persistence.mjs`.

## Addendum — Phase 4.16 human-review calibration worksheet/scorer (2026-12-19)

`answers calibration-template` and `answers calibration-score` add CLI-only human-review support without creating labels or persisting calibration results. The template requires a stored evaluation plus the exact answer artifact (hash and complete query coverage checked), reconstructs the bounded evidence from recorded context (verified against stored evidence metadata), and writes question/answer/claim text, rubric and stable item ids with null labels. It omits judge verdicts and reasons from items for procedural blinding. The scorer validates the worksheet and reports coverage, confusion matrices, claim-verdict Cohen's κ and answer-relevance exact/within-one/quadratic-weighted κ, with undefined coefficients as null and up to 50 disagreement rows.

This addendum does not turn the judge into a calibrated evaluator: no human labels have been collected, no annotation is persisted, there is no API/UI calibration flow, no confidence interval or inter-annotator reliability study, and sampling is not pre-registered. The stored evaluation remains explicitly uncalibrated and single-judge. Evidence: `src/copilot_rag_benchmark/judge_calibration.py`, `tests/test_judge_calibration.py`, CLI commands above, `EVALUATION_METHODOLOGY.md`, gate G22 `scripts/verify-judge-calibration.mjs`.


## Addendum — Phase 4.18 multi-annotator agreement (2026-12-19)

`answers calibration-agreement <judge-evaluation-id> --labels-file A.json --labels-file B.json [...]` adds a CLI-only pairwise agreement report for two or more filled copies of the same worksheet. Each copy uses the calibration-score provenance/expected-item/label-domain checks; annotator ids must be unique after blank-id fallback and empty annotators are refused. Each pair uses only items both annotators labelled: claim verdicts report raw agreement and Cohen's κ; answer relevance reports exact, within-one and quadratic-weighted κ. Summary fields count pairs with defined κ and average defined values only. There is no consensus label, overall multi-rater coefficient, confidence interval, adjudication or annotator training check. Missingness can make pair n differ. No human annotations have been collected; the command prepares for a future independently-labelled study and does not make the judge calibrated. Evidence: `tests/test_judge_calibration.py`, gate G24 `scripts/verify-annotator-agreement.mjs`, `EVALUATION_METHODOLOGY.md`.

## Addendum — Phase 4.19 calibration coefficient bootstrap intervals (2026-12-19)

`answers calibration-score` and `answers calibration-agreement` accept `--bootstrap-samples` (default 1000; 0 disables). A seeded (20260717) paired-item percentile bootstrap resamples labels for both members of each item pair together, recomputes Cohen's κ for claim verdicts or quadratic-weighted κ for relevance (both per annotator pair), and reports 95% bounds only when at least 95% of resamples define the coefficient. Each interval records `low`/`high`, defined/undefined counts, total samples and `threshold_met`; the top-level `bootstrap` object records the seed, confidence, required defined share and method.

The interval covers item-resampling variability for the labelled subset only—not annotation error, dataset construction, missingness, multiple comparisons or population sampling design. No human labels have been collected and this does not make the judge calibrated. Evidence: the bootstrap tests and CLI metadata assertions in `tests/test_judge_calibration.py` (run by G22; the three-annotator test is run by G24), `EVALUATION_METHODOLOGY.md`, and the Phase 4.19 scorecard section.
