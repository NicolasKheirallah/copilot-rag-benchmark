"""Deterministic lexical extractive answer baseline (experimental).

This module is an *answer producer*, not an evaluator. It reads the selected
queries and a provider's already-recorded top-K retrieval context, copies up to
N query-overlapping sentences from those hits, and emits the existing
``AnswerArtifactDocument`` contract with exact in-context hit ranks and verbatim
quote text. It never calls a provider, LLM or judge.

The baseline exists to make the answer-artifact -> deterministic evaluation ->
optional judge workflow usable without an external answer generator. Its
structural citation/quote metrics are satisfied by construction when it emits
claims; they are not evidence of answer quality.
"""

from __future__ import annotations

import re
from collections.abc import Sequence
from typing import Any

from .answer_evaluation import answer_tokens
from .errors import ConfigError
from .models import (
    ANSWER_SCHEMA_VERSION,
    AnswerArtifact,
    AnswerArtifactDocument,
    AnswerCitation,
    AnswerClaim,
    Query,
    RetrievedHit,
)
from .store import RunStore
from .workspace import Workspace

EXTRACTIVE_ANSWER_GENERATOR: dict[str, str] = {
    "id": "deterministic-extractive-answer-v1",
    "name": "Deterministic lexical sentence-extraction answer baseline",
    "version": "1.0",
    "kind": "extractive_answer_baseline",
}

EXTRACTIVE_ANSWER_DEFAULTS: dict[str, int] = {
    "max_claims": 2,
    "max_quote_chars": 400,
}

EXTRACTIVE_ANSWER_LIMITATIONS: list[str] = [
    "This is a deterministic lexical extraction baseline, not an LLM-generated answer: claim text is a clipped sentence copied from recorded top-K evidence; no synthesis or paraphrase occurs.",
    "Sentence selection uses distinct query-term overlap after a fixed small English stopword filter. It ignores word order, synonyms, negation, domain context, metadata and source authority; term overlap is not evidence of correctness.",
    "An abstained answer means no selected sentence shared a non-stopword query term; it does not mean the question is unanswerable from the corpus.",
    "Citation in-context/relevant and quote-match metrics are mechanically satisfied when claims are emitted (valid ranks and verbatim clipped quotes); they do not establish answer quality or entailment. Reference token F1 and exact match are lexical; use a separately labelled judge estimate for semantic signals.",
    "The generator calls no provider or judge and reads only stored retrieval context. It performs no claim extraction, completeness, entailment or semantic groundedness measurement.",
]

_STOPWORDS: frozenset[str] = frozenset(
    {
        "a",
        "about",
        "after",
        "also",
        "an",
        "and",
        "are",
        "as",
        "at",
        "be",
        "before",
        "between",
        "by",
        "can",
        "could",
        "did",
        "do",
        "does",
        "for",
        "from",
        "has",
        "have",
        "how",
        "i",
        "if",
        "in",
        "into",
        "is",
        "it",
        "its",
        "me",
        "my",
        "no",
        "not",
        "of",
        "on",
        "or",
        "our",
        "over",
        "per",
        "should",
        "than",
        "that",
        "the",
        "their",
        "them",
        "then",
        "there",
        "these",
        "this",
        "those",
        "to",
        "under",
        "use",
        "using",
        "via",
        "was",
        "we",
        "were",
        "what",
        "when",
        "where",
        "which",
        "who",
        "why",
        "will",
        "with",
        "would",
        "you",
        "your",
    }
)
_SENTENCE_BOUNDARY_RE = re.compile(r"(?<=[.!?])\s+|\n+")


def _split_sentences(text: str) -> list[str]:
    cleaned_parts = [" ".join(part.split()) for part in _SENTENCE_BOUNDARY_RE.split(text)]
    return [part for part in cleaned_parts if part and answer_tokens(part)]


def _query_terms(query_text: str) -> set[str]:
    tokens = answer_tokens(query_text)
    content = {token for token in tokens if token not in _STOPWORDS}
    return content or set(tokens)


def _clip_quote(sentence: str, max_quote_chars: int) -> str:
    """Return a token-boundary prefix so the quote still token-matches the hit."""
    if len(sentence) <= max_quote_chars:
        return sentence
    kept: list[str] = []
    length = 0
    for token in answer_tokens(sentence):
        extra = len(token) + (1 if kept else 0)
        if length + extra > max_quote_chars:
            break
        kept.append(token)
        length += extra
    return " ".join(kept)


def _validate_parameters(*, max_claims: int, max_quote_chars: int) -> None:
    if not 1 <= max_claims <= 5:
        raise ConfigError("max_claims must be between 1 and 5.")
    if not 20 <= max_quote_chars <= 2000:
        raise ConfigError("max_quote_chars must be between 20 and 2000.")


def generate_extractive_answer(
    query: Query,
    hits: Sequence[RetrievedHit],
    *,
    max_claims: int = 2,
    max_quote_chars: int = 400,
) -> dict[str, Any]:
    """Create one answer artifact by selecting query-overlapping sentences.

    ``hits`` is the in-context top-K list in ranked order. The emitted citation
    ``hit_rank`` is the 1-based position in that list (not ``RetrievedHit.rank``,
    which may encode a provider-native rank). Sentence selection is deterministic:
    distinct query-term matches descending, quoted-token count ascending,
    hit position ascending, sentence position ascending.
    """

    _validate_parameters(max_claims=max_claims, max_quote_chars=max_quote_chars)
    query_terms = _query_terms(query.text)
    candidates: list[dict[str, Any]] = []
    seen_quote_tokens: set[tuple[str, ...]] = set()
    for hit_position, hit in enumerate(hits, start=1):
        for sentence_position, sentence in enumerate(_split_sentences(hit.text)):
            quote = _clip_quote(sentence, max_quote_chars)
            quote_token_tuple = tuple(answer_tokens(quote))
            if not quote_token_tuple or quote_token_tuple in seen_quote_tokens:
                continue
            matched_terms = sorted(query_terms.intersection(quote_token_tuple))
            if not matched_terms:
                continue
            seen_quote_tokens.add(quote_token_tuple)
            candidates.append(
                {
                    "hit_rank": hit_position,
                    "sentence_position": sentence_position,
                    "quote": quote,
                    "matched_query_terms": matched_terms,
                    "quote_token_count": len(quote_token_tuple),
                    "sentence_token_count": len(answer_tokens(sentence)),
                }
            )

    candidates.sort(
        key=lambda candidate: (
            -len(candidate["matched_query_terms"]),
            candidate["quote_token_count"],
            candidate["hit_rank"],
            candidate["sentence_position"],
        )
    )
    selected = candidates[:max_claims]
    claims: list[AnswerClaim] = []
    if not selected:
        artifact = AnswerArtifact(query_id=query.id, status="abstained", answer_text="", claims=[])
    else:
        claims = [
            AnswerClaim(
                id=f"claim-{index}",
                text=selected_sentence["quote"],
                citations=[
                    AnswerCitation(hit_rank=selected_sentence["hit_rank"], quote=selected_sentence["quote"])
                ],
            )
            for index, selected_sentence in enumerate(selected, start=1)
        ]
        artifact = AnswerArtifact(
            query_id=query.id,
            status="answered",
            answer_text=" ".join(claim.text for claim in claims),
            claims=claims,
        )

    return {
        "artifact": artifact,
        "diagnostics": {
            "query_id": query.id,
            "query_terms": sorted(query_terms),
            "candidate_sentence_count": len(candidates),
            "selected_claims": [
                {
                    "claim_id": claim.id,
                    "hit_rank": detail["hit_rank"],
                    "matched_query_terms": detail["matched_query_terms"],
                    "quote_token_count": detail["quote_token_count"],
                    "sentence_token_count": detail["sentence_token_count"],
                }
                for claim, detail in zip(claims, selected, strict=True)
            ],
            "status": artifact.status,
        },
    }


def generate_extractive_answers_for_run(
    *,
    store: RunStore,
    workspace: Workspace,
    run_id: str,
    provider_id: str,
    max_claims: int = 2,
    max_quote_chars: int = 400,
    allow_partial: bool = False,
) -> dict[str, Any]:
    """Generate an answer-artifact document for a stored run/provider.

    The selected queries and recorded top-K context are read from the same
    immutable run state used by deterministic answer evaluation. Full retrieval
    coverage is required unless ``allow_partial=True``; missing retrieval ids are
    always recorded and never filled in.
    """

    from .analysis import get_run_context
    from .runner import selected_queries

    _validate_parameters(max_claims=max_claims, max_quote_chars=max_quote_chars)
    record, bundle = get_run_context(store, workspace, run_id)
    provider = next((item for item in record.config.providers if item.id == provider_id), None)
    if provider is None:
        raise ConfigError(f"Provider '{provider_id}' is not part of run {run_id}.")
    expected_ids = selected_queries(bundle, record.config)
    query_by_id = {query.id: query for query in bundle.queries}
    item_by_query = {
        item["query_id"]: item for item in store.items(run_id) if item["provider_id"] == provider_id
    }
    completed_context_ids = {
        query_id
        for query_id, item in item_by_query.items()
        if item["status"] == "completed" and item.get("response") is not None
    }
    missing_retrieval_ids = [query_id for query_id in expected_ids if query_id not in completed_context_ids]
    evaluable_ids = [query_id for query_id in expected_ids if query_id in completed_context_ids]
    if not evaluable_ids:
        raise ConfigError(
            "No selected query has a completed retrieval context for this run/provider; extractive answers cannot be generated."
        )
    if missing_retrieval_ids and not allow_partial:
        raise ConfigError(
            f"Extractive answer generation is incomplete for this run/provider: {len(missing_retrieval_ids)} "
            "selected quer(y/ies) have no completed retrieval context. Supply a completed run or pass "
            "--allow-partial/allow_partial to generate the intersection and record the missing ids explicitly."
        )

    artifacts: list[AnswerArtifact] = []
    details: list[dict[str, Any]] = []
    for query_id in evaluable_ids:
        response = item_by_query[query_id]["response"]
        context_hits = list(response.hits[: record.config.k])
        outcome = generate_extractive_answer(
            query_by_id[query_id],
            context_hits,
            max_claims=max_claims,
            max_quote_chars=max_quote_chars,
        )
        artifacts.append(outcome["artifact"])
        details.append(outcome["diagnostics"])

    coverage = {
        "expected_queries": len(expected_ids),
        "generated_answers": len(artifacts),
        "missing_retrieval_ids": missing_retrieval_ids,
        "partial": bool(missing_retrieval_ids),
    }
    summary = {
        "answers_generated": len(artifacts),
        "answered": sum(1 for artifact in artifacts if artifact.status == "answered"),
        "abstained": sum(1 for artifact in artifacts if artifact.status == "abstained"),
        "claims_generated": sum(len(artifact.claims) for artifact in artifacts),
        "queries_without_lexical_match": [
            detail["query_id"] for detail in details if detail["status"] == "abstained"
        ],
    }
    run_snapshot = {
        "id": record.id,
        "name": record.config.name,
        "status": record.status,
        "dataset_id": record.config.dataset_id,
        "dataset_version": record.config.dataset_version,
        "dataset_sha256": record.config.dataset_sha256,
        "k": record.config.k,
        "relevance_threshold": record.config.relevance_threshold,
        "seed": record.config.seed,
    }
    provider_snapshot = {"id": provider.id, "provider": provider.provider, "name": provider.name}
    parameters = {"max_claims": max_claims, "max_quote_chars": max_quote_chars}
    generator_snapshot = {**EXTRACTIVE_ANSWER_GENERATOR, "parameters": parameters}
    producer = {
        "kind": "deterministic-extractive-answer-baseline",
        "generator": generator_snapshot,
        "run": run_snapshot,
        "provider": provider_snapshot,
        "context": {
            "hit_rank_basis": "1-based position in response.hits[:run.k] recorded for this run/provider",
            "top_k": record.config.k,
            "selection": "distinct query-term matches desc; quote tokens asc; hit rank asc; sentence pos asc",
            "stopword_filter": "fixed English stopword list (see generator version)",
        },
        "coverage": coverage,
        "limitations": list(EXTRACTIVE_ANSWER_LIMITATIONS),
    }
    document = AnswerArtifactDocument(
        schema_version=ANSWER_SCHEMA_VERSION,
        producer=producer,
        answers=artifacts,
    )
    return {
        "schema_version": "1.0",
        "kind": "extractive_answer_generation",
        "generator": generator_snapshot,
        "run": run_snapshot,
        "provider": provider_snapshot,
        "document": document.model_dump(mode="json"),
        "coverage": coverage,
        "summary": summary,
        "details": details,
        "limitations": list(EXTRACTIVE_ANSWER_LIMITATIONS),
    }
