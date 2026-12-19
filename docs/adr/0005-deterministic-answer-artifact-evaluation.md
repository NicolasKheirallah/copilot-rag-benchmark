# ADR 0005: Answer artifacts and deterministic citation/reference evaluation

- Status: Accepted (experimental, unreleased; extended to API/persistence/Evaluation Lab in Phase 4.2)
- Date: 2026-12-19
- Context: Phase 4 / P1 groundwork

## Context

Retrieval metrics answer a different question from grounded-answer quality. Claiming citation accuracy, groundedness, faithfulness, or answer relevance from retrieval ranks would be misleading, and an LLM judge without versioned rubric/model identity, consent, prompt-injection containment, repeated judgments, and calibration evidence would create false authority. The product still needs a safe, testable entry point for answer-level evidence that can grow without compromising existing retrieval contracts.

## Decision

- Add a separate versioned contract family (`ANSWER_SCHEMA_VERSION = "1.0"`, existing run/dataset `SCHEMA_VERSION = "1.0"` unchanged): `AnswerCitation` (1-based in-context `hit_rank`, optional quote), `AnswerClaim` (unique id/text/citations with unique cited ranks), `AnswerArtifact` (one `query_id`, answered/abstained status, answer text, claims; unique claim ids; answered text non-empty), and `AnswerArtifactDocument` (schema version, caller-supplied `producer` metadata, unique query artifact).
- Import-only answer evaluation: the engine does not generate answers and does not call an LLM. The CLI command `answers evaluate` joins an answer document to one provider's recorded top-K context in a stored run and the shared qrels. Full coverage is the default; `--allow-partial` evaluates the intersection and records missing answer/retrieval ids. Answers for queries outside the run's selection are rejected. Output is self-describing JSON with evaluator/version, artifact SHA-256, run/dataset/K/threshold/seed snapshot metadata, per-claim resolution details, coverage, summary and limitations.
- Deterministic evaluator `deterministic-citation-reference-v1` computes seven 0–1 metrics with `null` for undefined values: citation in-context rate, citation judged-relevant rate, claim citation coverage, claims with a judged-relevant citation, normalized citation-quote match rate, reference token F1, and reference exact match. Citation relevance uses qrels at the run threshold and is a bibliographic proxy, not entailment. Quote containment and reference comparison use transparent normalization (NFKC, case-folding, tokenization); lexical overlap is not semantic correctness. Abstained artifacts score 0 on reference metrics when a reference exists.
- Macro means and seeded bootstrap CIs are reported per metric with valid `n` and `missing`, as with retrieval summaries. No composite score or provider ranking is derived from answer metrics.
- Keep the feature CLI-only and marked experimental for this slice. The Evaluation Lab UI remains status/design copy until API/persistence/UI and semantic judge controls exist. Docs must state what the deterministic evaluator does not measure.

## Amendment (2026-12-19, Phase 4.2)

The CLI-only boundary in the decision above was the initial slice; it is superseded for the deterministic evaluator by the following persisted API/UI integration. The metric definitions, normalizations, coverage rules and semantic exclusions are unchanged.

- Add the workspace SQLite `answer_evaluations` table (`id`, `run_id` with cascade delete, `provider_id`, evaluator id/version, answer-artifact SHA-256, `created_at`, full `result_json`). Successful CLI, API and UI evaluations are stored append-only under fresh `answer_…` ids; re-submission creates a new record. `evaluation_id` and `evaluated_at` are added to the stored result.
- Add authenticated loopback routes: `POST /api/runs/{run_id}/answer-evaluations` (201 stored record; 400 for invalid artifact/provider or incomplete coverage without `allow_partial`), `GET /api/runs/{run_id}/answer-evaluations` (newest-first summaries), and `GET /api/answer-evaluations/{id}` (full result; 404 unknown). Existing bearer, Host and Origin rules apply.
- Replace the Evaluation Lab status page with an import workflow: choose a run with completed retrieval evidence and a provider, choose a JSON answer-artifact document (browser limit 1.5 MB), optionally allow partial coverage, evaluate, inspect metric definitions/CI/n/missing, coverage, evaluator/artifact metadata, limitations and expandable per-query citation resolution, reopen stored evaluations, and download the result JSON. Loading/error/empty/validation states are explicit.
- Answer text is not retained in stored results; claim text is not included in the result payload either (claim ids and citation details are). Do not describe stored answer evaluation as retaining the source answer.
- Semantic judges remain disabled and require their own versioned contract, consent/upload boundary, repeated judgments and calibration evidence. This amendment authorizes only deterministic answer-artifact evaluation persistence and UI.

## Consequences

- Users can test citation plumbing and reference overlap reproducibly without Microsoft credentials or paid services. Tests include hand-computed worked examples, undefined/abstained behavior, contract rejection, partial coverage and CLI JSON/output.
- These metrics can be gamed by constructing claims/citations to judged-relevant documents; they are not a substitute for semantic evaluation or human review. Reports must not call them faithfulness/groundedness.
- Answer artifact identity is tied to top-K rank positions from one run/provider; using answers with a different context invalidates citations. The artifact document hash and run snapshot metadata allow detecting/reproducing the input used.
- Semantic/LLM judge work needs its own versioned contract and explicit consent/upload controls; it must not mutate historical deterministic results or reuse deterministic metric names for judge outputs.
- Existing retrieval contracts, reports, comparability rules, and UI are unchanged by this slice.

## Evidence

`src/copilot_rag_benchmark/answer_evaluation.py`, answer contracts in `models.py`, `store.py` `answer_evaluations` methods, `api.py` answer-evaluation routes, `cli.py` `answers evaluate`, `apps/app/src/pages/EvaluationLab.tsx`, `tests/test_answer_evaluation.py`, `tests/test_api.py`, `apps/app/src/pages/EvaluationLab.test.tsx`, `examples/answer-artifacts.example.json`, [EVALUATION_METHODOLOGY.md](../../EVALUATION_METHODOLOGY.md), `scripts/verify-answer-evaluation.mjs` (gate G9), and `scripts/verify-answer-lab.mjs` (gate G10).

## Addendum — deterministic extractive answer producer (Phase 4.5, 2026-12-19)

A separate offline producer, `answers generate` (`extractive_answers.py`), writes the same `AnswerArtifactDocument` contract from a completed run/provider's recorded top-K context. It copies query-overlapping sentences verbatim with exact in-context `hit_rank` citations, or emits an explicit `abstained` artifact. It does not change this ADR's evaluator metrics, coverage rules or semantic exclusions, and it is not an LLM answer-generation claim. Structural citation/quote metrics are satisfied by construction when it emits claims; reference overlap remains lexical. The initial Phase 4.5 slice had no API or UI generation control; the Phase 4.6 addendum below adds them while keeping generation stateless. Semantic judges remain separate and uncalibrated. Evidence: `tests/test_extractive_answers.py` and gate G16 `scripts/verify-extractive-answers.mjs`.

## Addendum — extractive baseline API and Evaluation Lab integration (Phase 4.6, 2026-12-19)

Authenticated `POST /api/runs/{run_id}/extractive-answers` exposes the same generator with validated `provider_id`, `max_claims`, `max_quote_chars` and `allow_partial` options. It returns the generated document in memory and stores no generation history; the Evaluation Lab **Generate extractive answers** control loads the document into the answer-artifact slot and clears it on provider change. Only the existing deterministic answer-evaluation submission persists a result. No evaluator metric, artifact contract or semantic exclusion changes. Evidence: `tests/test_api.py`, `apps/app/src/pages/EvaluationLab.test.tsx`, gate G17 `scripts/verify-extractive-integration.mjs`.
