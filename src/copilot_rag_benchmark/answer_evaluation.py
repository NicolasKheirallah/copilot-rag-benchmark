"""Deterministic grounded-answer artifact evaluation (experimental v0.2 slice).

This module evaluates imported answer artifacts. It does not generate answers
and does not call an LLM. Its deterministic metrics measure:

* whether claim citations resolve to the provider's in-context retrieved hits;
* whether cited documents are judged relevant at the configured threshold;
* whether optional quotes occur as a normalized token sequence in the cited hit;
* normalized token overlap / exact match against the dataset's expected answer.

Those are structural and lexical signals. They are **not** semantic
groundedness, claim entailment, faithfulness, answer relevance, or an
LLM-as-judge score. No composite score is computed.
"""

from __future__ import annotations

import hashlib
import json
import re
import unicodedata
from collections import Counter, defaultdict
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

from pydantic import ValidationError

from .errors import ConfigError
from .models import (
    ANSWER_SCHEMA_VERSION,
    AnswerArtifact,
    AnswerArtifactDocument,
    Query,
    RetrievedHit,
)
from .statistics import bootstrap_mean_ci
from .store import RunStore
from .workspace import Workspace

ANSWER_EVALUATOR: dict[str, str] = {
    "id": "deterministic-citation-reference-v1",
    "name": "Deterministic citation and reference-overlap evaluator",
    "version": "1.0",
    "kind": "deterministic",
}

ANSWER_METRIC_DEFINITIONS: dict[str, dict[str, Any]] = {
    "citation_in_context_rate": {
        "label": "Citation in-context rate",
        "definition": (
            "Share of citation occurrences whose hit_rank resolves to one of the provider's "
            "in-context retrieved hits (the recorded top-K evidence passed to the answer producer). "
            "Invalid or out-of-range ranks count as invalid. Undefined when no citations are supplied."
        ),
        "higher_is_better": True,
        "range": "0–1",
    },
    "citation_relevant_rate": {
        "label": "Citation judged-relevant rate",
        "definition": (
            "Share of citation occurrences whose resolved in-context hit maps to a document judged "
            "relevant at the run's threshold. Invalid, unmapped, unjudged and below-threshold citations "
            "count as non-relevant. Undefined when no citations are supplied."
        ),
        "higher_is_better": True,
        "range": "0–1",
    },
    "claim_citation_coverage": {
        "label": "Claim citation coverage",
        "definition": (
            "Share of supplied claims with at least one citation resolving to an in-context retrieved hit. "
            "A claim with only invalid ranks counts as uncovered. Undefined when no claims are supplied."
        ),
        "higher_is_better": True,
        "range": "0–1",
    },
    "claim_relevant_citation_rate": {
        "label": "Claims with judged-relevant citation",
        "definition": (
            "Share of supplied claims with at least one citation whose resolved in-context document is "
            "judged relevant at the threshold. This is a bibliographic relevance proxy from qrels, "
            "not proof that the cited text entails the claim. Undefined when no claims are supplied."
        ),
        "higher_is_better": True,
        "range": "0–1",
    },
    "citation_quote_match_rate": {
        "label": "Citation quote match rate",
        "definition": (
            "Share of citations that supplied a quote whose normalized token sequence occurs within the "
            "cited in-context hit text. Matching ignores case, NFKC-compatible forms, punctuation and "
            "whitespace runs; it does not verify entailment. Undefined when no citation supplies a quote."
        ),
        "higher_is_better": True,
        "range": "0–1",
    },
    "reference_token_f1": {
        "label": "Reference token F1",
        "definition": (
            "Multiset token F1 between the normalized answer tokens and the dataset's expected_answer tokens. "
            "Undefined when the query has no expected_answer. An abstained answer scores 0 when a reference "
            "exists. Lexical overlap only; not semantic correctness."
        ),
        "higher_is_better": True,
        "range": "0–1",
    },
    "reference_exact_match": {
        "label": "Reference exact match",
        "definition": (
            "1.0 when the normalized answer token sequence exactly equals the expected_answer token sequence, "
            "otherwise 0.0. Undefined when the query has no expected_answer. An abstained answer scores 0 "
            "when a reference exists. Lexical only."
        ),
        "higher_is_better": True,
        "range": "0–1",
    },
    "required_fact_coverage": {
        "label": "Required fact lexical coverage",
        "definition": (
            "Share of human/rubric-supplied query.required_facts whose normalized token sequence appears "
            "contiguously in the normalized answer text. Undefined when the query declares no required_facts. "
            "An abstained answer scores 0 when required facts exist. Lexical phrase presence only: paraphrases "
            "may score poorly, a present phrase may be negated, and this is not semantic completeness or truth."
        ),
        "higher_is_better": True,
        "range": "0–1",
    },
}

ANSWER_LIMITATIONS: list[str] = [
    "This evaluator does not generate answers or call an LLM judge; answers, claims and citations must be supplied by the caller (a separate deterministic extractive baseline can produce an artifact).",
    "Citation checks are structural/qrel-based: a citation resolving to a judged-relevant retrieved document is not proof that the cited text entails the claim.",
    "Quote matching checks normalized token containment only; it does not verify semantic support.",
    "Reference token F1 and exact match are lexical overlap against expected_answer; paraphrases can score poorly and high overlap is not semantic correctness.",
    "Required fact coverage checks contiguous normalized token presence of human-supplied facts only; it ignores negation, paraphrase and factual entailment and is not semantic completeness.",
    "Groundedness, faithfulness, answer relevance and citation entailment require a separately versioned evaluator with model/rubric/prompt metadata; they are not computed here.",
    "Metrics are unweighted macro means over evaluated answers with a defined value; check each metric's n. Bootstrap intervals cover query-sampling variability only.",
    "Citation hit_rank refers to the in-context top-K evidence of this run/provider; citations to other contexts are invalid.",
]

_TOKEN_RE = re.compile(r"[^\W_]+", re.UNICODE)


def answer_tokens(text: str) -> list[str]:
    """Normalize for reference/quote comparison: NFKC, case-fold, Unicode alnum."""

    normalized = unicodedata.normalize("NFKC", text).casefold()
    return _TOKEN_RE.findall(normalized)


def _contains_token_sequence(haystack: Sequence[str], needle: Sequence[str]) -> bool:
    if not needle or len(needle) > len(haystack):
        return False
    width = len(needle)
    return any(list(haystack[index : index + width]) == list(needle) for index in range(len(haystack) - width + 1))


def _canonical_json_sha256(value: Any) -> str:
    encoded = json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def validate_answer_artifact_payload(
    payload: object, *, source: str | Path | None = None
) -> AnswerArtifactDocument:
    """Validate an already-decoded answer artifact object for CLI or API callers."""

    label = f" {source}" if source is not None else ""
    if not isinstance(payload, dict):
        raise ConfigError(f"Answer artifact document{label} must be a JSON object with a top-level 'answers' array.")
    try:
        return AnswerArtifactDocument.model_validate(payload)
    except ValidationError as exc:
        details = "; ".join(
            f"{'.'.join(str(part) for part in error.get('loc', ())) or '<root>'}: {error.get('msg', 'invalid')}"
            for error in exc.errors()[:8]
        )
        raise ConfigError(f"Invalid answer artifact document{label}: {details}") from exc


def load_answer_artifact_document(path: str | Path) -> AnswerArtifactDocument:
    """Read and validate an answer artifact document, raising a user-facing ConfigError."""

    source = Path(path).expanduser()
    try:
        raw = source.read_text(encoding="utf-8")
    except OSError as exc:
        raise ConfigError(f"Could not read answer artifact file {source}: {exc}") from exc
    try:
        payload = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise ConfigError(f"Answer artifact file {source} is not valid JSON: {exc}") from exc
    return validate_answer_artifact_payload(payload, source=source)


def _empty_metrics() -> dict[str, float | None]:
    return {key: None for key in ANSWER_METRIC_DEFINITIONS}


def evaluate_answer_artifact(
    artifact: AnswerArtifact,
    *,
    query: Query,
    hits: Sequence[RetrievedHit],
    judgments: Mapping[str, int] | None = None,
    relevance_threshold: int = 1,
) -> dict[str, Any]:
    """Evaluate one imported answer artifact against one run/provider's evidence.

    ``hits`` must be the provider's in-context evidence (top-K, in ranked order)
    for this query. ``judgments`` maps corpus document id to grade. The result
    includes every metric key; undefined metrics are None, never imputed zero.
    """

    if artifact.query_id != query.id:
        raise ConfigError(
            f"Answer artifact query_id {artifact.query_id!r} does not match query {query.id!r}."
        )
    if relevance_threshold < 1:
        raise ConfigError("relevance_threshold must be at least 1.")
    grades = dict(judgments or {})
    context = list(hits)
    metrics = _empty_metrics()

    diagnostics: dict[str, int] = {
        "retrieved_hits_considered": len(context),
        "claims_total": len(artifact.claims),
        "claims_with_any_citation": 0,
        "claims_with_valid_citation": 0,
        "claims_with_relevant_citation": 0,
        "citation_occurrences": 0,
        "citations_in_context": 0,
        "citations_out_of_range": 0,
        "citations_unmapped": 0,
        "citations_unjudged": 0,
        "citations_below_threshold": 0,
        "citations_relevant": 0,
        "citations_with_quote": 0,
        "citation_quotes_matched": 0,
        "answer_token_count": len(answer_tokens(artifact.answer_text)),
        "reference_token_count": 0,
        "required_facts_total": len(query.required_facts),
        "required_facts_matched": 0,
    }
    claim_details: list[dict[str, Any]] = []
    cited_ranks: set[int] = set()

    for claim in artifact.claims:
        has_any = bool(claim.citations)
        has_valid = False
        has_relevant = False
        citation_details: list[dict[str, Any]] = []
        for citation in claim.citations:
            diagnostics["citation_occurrences"] += 1
            rank = citation.hit_rank
            cited_ranks.add(rank)
            in_context = 1 <= rank <= len(context)
            hit = context[rank - 1] if in_context else None
            document_id = hit.document_id if hit is not None else None
            grade = grades.get(document_id) if document_id is not None else None
            judged_relevant = grade is not None and grade >= relevance_threshold
            quote_supplied = bool(isinstance(citation.quote, str) and citation.quote.strip())
            quote_matched: bool | None = None
            if quote_supplied:
                diagnostics["citations_with_quote"] += 1
            if in_context:
                diagnostics["citations_in_context"] += 1
                has_valid = True
                if document_id is None:
                    diagnostics["citations_unmapped"] += 1
                elif grade is None:
                    diagnostics["citations_unjudged"] += 1
                elif judged_relevant:
                    diagnostics["citations_relevant"] += 1
                    has_relevant = True
                else:
                    diagnostics["citations_below_threshold"] += 1
                if quote_supplied:
                    quote_tokens = answer_tokens(citation.quote or "")
                    quote_matched = _contains_token_sequence(answer_tokens(hit.text), quote_tokens)
                    if quote_matched:
                        diagnostics["citation_quotes_matched"] += 1
            else:
                diagnostics["citations_out_of_range"] += 1
            citation_details.append(
                {
                    "hit_rank": rank,
                    "in_context": in_context,
                    "document_id": document_id,
                    "judged_grade": grade,
                    "judged_relevant": judged_relevant if in_context else False,
                    "quote_supplied": quote_supplied,
                    "quote_matched": quote_matched,
                }
            )
        if has_any:
            diagnostics["claims_with_any_citation"] += 1
        if has_valid:
            diagnostics["claims_with_valid_citation"] += 1
        if has_relevant:
            diagnostics["claims_with_relevant_citation"] += 1
        claim_details.append(
            {
                "claim_id": claim.id,
                "citations": citation_details,
                "has_valid_citation": has_valid,
                "has_relevant_citation": has_relevant,
            }
        )

    occurrences = diagnostics["citation_occurrences"]
    if occurrences:
        metrics["citation_in_context_rate"] = diagnostics["citations_in_context"] / occurrences
        metrics["citation_relevant_rate"] = diagnostics["citations_relevant"] / occurrences
    claim_count = diagnostics["claims_total"]
    if claim_count:
        metrics["claim_citation_coverage"] = diagnostics["claims_with_valid_citation"] / claim_count
        metrics["claim_relevant_citation_rate"] = diagnostics["claims_with_relevant_citation"] / claim_count
    if diagnostics["citations_with_quote"]:
        metrics["citation_quote_match_rate"] = (
            diagnostics["citation_quotes_matched"] / diagnostics["citations_with_quote"]
        )

    reference_tokens = answer_tokens(query.expected_answer or "")
    diagnostics["reference_token_count"] = len(reference_tokens)
    if reference_tokens:
        produced_tokens = [] if artifact.status == "abstained" else answer_tokens(artifact.answer_text)
        if produced_tokens:
            overlap = sum((Counter(produced_tokens) & Counter(reference_tokens)).values())
            precision = overlap / len(produced_tokens)
            recall = overlap / len(reference_tokens)
            f1 = (2 * precision * recall / (precision + recall)) if (precision + recall) else 0.0
            exact = 1.0 if produced_tokens == reference_tokens else 0.0
        else:
            f1 = 0.0
            exact = 0.0
        metrics["reference_token_f1"] = f1
        metrics["reference_exact_match"] = exact

    if query.required_facts:
        produced = [] if artifact.status == "abstained" else answer_tokens(artifact.answer_text)
        matched = 0
        for fact in query.required_facts:
            fact_tokens = answer_tokens(fact)
            if _contains_token_sequence(produced, fact_tokens):
                matched += 1
        diagnostics["required_facts_matched"] = matched
        metrics["required_fact_coverage"] = matched / len(query.required_facts)

    return {
        "query_id": query.id,
        "status": artifact.status,
        "answer_sha256": _canonical_json_sha256(artifact.model_dump(mode="json")),
        "metrics": metrics,
        "diagnostics": diagnostics,
        "claims": claim_details,
        "cited_ranks": sorted(cited_ranks),
    }


def summarize_answer_evaluations(
    results: Sequence[Mapping[str, Any]],
    *,
    bootstrap_samples: int = 1000,
    seed: int = 20260717,
) -> dict[str, Any]:
    """Macro-average each defined per-answer metric with a seeded query bootstrap CI."""

    metrics: dict[str, dict[str, Any]] = {}
    for key, definition in ANSWER_METRIC_DEFINITIONS.items():
        values = [
            float(result["metrics"][key])
            for result in results
            if isinstance(result.get("metrics", {}).get(key), (int, float))
            and not isinstance(result["metrics"].get(key), bool)
        ]
        summary = bootstrap_mean_ci(
            values,
            samples=bootstrap_samples,
            seed=seed + sum(ord(character) for character in f"answer:{key}"),
        )
        summary.update(
            {
                "label": definition["label"],
                "definition": definition["definition"],
                "higher_is_better": definition["higher_is_better"],
                "range": definition["range"],
                "missing": len(results) - len(values),
            }
        )
        metrics[key] = summary
    return {
        "answers_evaluated": len(results),
        "status_counts": {
            "answered": sum(1 for result in results if result.get("status") == "answered"),
            "abstained": sum(1 for result in results if result.get("status") == "abstained"),
        },
        "metrics": metrics,
    }


def evaluate_answers_for_run(
    *,
    store: RunStore,
    workspace: Workspace,
    run_id: str,
    provider_id: str,
    answer_document: AnswerArtifactDocument,
    allow_partial: bool = False,
    bootstrap_samples: int | None = None,
) -> dict[str, Any]:
    """Evaluate an answer-artifact document against one provider in a stored run.

    Every selected query must normally have both a completed retrieval record and
    an answer artifact. ``allow_partial=True`` evaluates the intersection and
    records the missing ids; coverage is never hidden.
    """

    from .analysis import get_run_context
    from .runner import selected_queries

    record, bundle = get_run_context(store, workspace, run_id)
    provider = next((item for item in record.config.providers if item.id == provider_id), None)
    if provider is None:
        raise ConfigError(f"Provider '{provider_id}' is not part of run {run_id}.")
    expected_ids = selected_queries(bundle, record.config)
    expected_set = set(expected_ids)
    unknown_answers = [artifact.query_id for artifact in answer_document.answers if artifact.query_id not in expected_set]
    if unknown_answers:
        raise ConfigError(
            "Answer artifact references query ids outside the run's selected queries: "
            + ", ".join(unknown_answers[:10])
        )
    query_by_id = {query.id: query for query in bundle.queries}
    artifact_by_id = {artifact.query_id: artifact for artifact in answer_document.answers}
    item_by_query = {
        item["query_id"]: item
        for item in store.items(run_id)
        if item["provider_id"] == provider_id
    }
    completed_context_ids = {
        query_id
        for query_id, item in item_by_query.items()
        if item["status"] == "completed" and item.get("response") is not None
    }
    missing_answer_ids = [query_id for query_id in expected_ids if query_id not in artifact_by_id]
    missing_retrieval_ids = [query_id for query_id in expected_ids if query_id not in completed_context_ids]
    evaluable_ids = [
        query_id
        for query_id in expected_ids
        if query_id in artifact_by_id and query_id in completed_context_ids
    ]
    if not evaluable_ids:
        raise ConfigError(
            "No selected query has both a completed retrieval context and an answer artifact for this provider."
        )
    if not allow_partial and (missing_answer_ids or missing_retrieval_ids):
        parts: list[str] = []
        if missing_answer_ids:
            parts.append(f"{len(missing_answer_ids)} missing answer artifact(s)")
        if missing_retrieval_ids:
            parts.append(f"{len(missing_retrieval_ids)} selected quer(y/ies) without a completed retrieval context")
        raise ConfigError(
            "Answer evaluation is incomplete for this run/provider: "
            + "; ".join(parts)
            + ". Supply every selected query or pass allow_partial/--allow-partial to evaluate the intersection explicitly."
        )

    judgments_by_query: dict[str, dict[str, int]] = defaultdict(dict)
    for judgment in bundle.judgments:
        judgments_by_query[judgment.query_id][judgment.document_id] = judgment.grade

    results: list[dict[str, Any]] = []
    for query_id in evaluable_ids:
        query = query_by_id[query_id]
        artifact = artifact_by_id[query_id]
        response = item_by_query[query_id]["response"]
        context_hits = list(response.hits[: record.config.k])
        results.append(
            evaluate_answer_artifact(
                artifact,
                query=query,
                hits=context_hits,
                judgments=judgments_by_query.get(query_id, {}),
                relevance_threshold=record.config.relevance_threshold,
            )
        )

    samples = record.config.bootstrap_samples if bootstrap_samples is None else bootstrap_samples
    summary = summarize_answer_evaluations(
        results,
        bootstrap_samples=samples,
        seed=record.config.seed,
    )
    return {
        "schema_version": ANSWER_SCHEMA_VERSION,
        "kind": "grounded_answer_evaluation",
        "evaluator": {**ANSWER_EVALUATOR, "metric_definitions": ANSWER_METRIC_DEFINITIONS},
        "run": {
            "id": record.id,
            "name": record.config.name,
            "status": record.status,
            "dataset_id": record.config.dataset_id,
            "dataset_version": record.config.dataset_version,
            "dataset_sha256": record.config.dataset_sha256,
            "k": record.config.k,
            "relevance_threshold": record.config.relevance_threshold,
            "seed": record.config.seed,
            "bootstrap_samples": samples,
        },
        "provider": {"id": provider.id, "provider": provider.provider, "name": provider.name},
        "answer_artifact": {
            "schema_version": answer_document.schema_version,
            "producer": answer_document.producer,
            "answers_supplied": len(answer_document.answers),
            "answers_sha256": _canonical_json_sha256(answer_document.model_dump(mode="json")),
        },
        "coverage": {
            "expected_queries": len(expected_ids),
            "evaluated_queries": len(results),
            "missing_answer_ids": missing_answer_ids,
            "missing_retrieval_ids": missing_retrieval_ids,
            "partial": bool(missing_answer_ids or missing_retrieval_ids),
        },
        "results": results,
        "summary": summary,
        "limitations": ANSWER_LIMITATIONS,
    }
