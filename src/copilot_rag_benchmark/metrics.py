"""Retrieval metrics with explicit, documented conventions.

Conventions (also recorded in docs/research/EVALUATION_METHODOLOGY.md):

* A judgment grade >= the run's relevance threshold defines a binary relevant
  document. Unjudged documents are never assumed relevant.
* Mapped duplicate document ids occupy a zero-gain, non-relevant rank slot after
  their first occurrence. They are counted in the duplicate-rate diagnostic and
  never promote later hits. Unmapped hits likewise keep their rank slots.
* Precision@K divides by K, not by the number of returned hits.
* Recall@K and Hit Rate@K are undefined when a query has no relevant documents.
* AP@K divides by min(number of relevant documents, K).
* nDCG@K uses exponential gain (2**grade - 1), discount 1/log2(rank + 1), and
  an ideal ranking built from all judged grade>0 documents for the query.
* Rank-sensitive metrics (MRR, MAP, nDCG, R-Precision@K) are undefined for responses whose
  provider-declared ranking policy is ``unranked``. Set metrics (Precision,
  Recall, Hit Rate) and coverage remain defined over the returned top-K set.
* Document coverage is micro: the union of relevant documents retrieved across
  completed queries divided by the union of relevant documents for those
  queries.
"""

from __future__ import annotations

import math
from collections import Counter
from collections.abc import Iterable, Mapping

from .models import ErrorRecord, QueryEvaluation, RelevanceJudgment, RetrievalResponse

METRIC_IMPLEMENTATION_VERSION = "2.0"

RETRIEVAL_METRIC_NAMES = (
    "precision",
    "recall",
    "capped_recall",
    "hit_rate",
    "mrr",
    "map",
    "ndcg",
    "r_precision",
    "coverage",
    "duplicate_rate",
    "missing_source_rate",
)

METRIC_DEFINITIONS: dict[str, str] = {
    "precision": "Relevant retrieved documents in the top K divided by K.",
    "recall": "Relevant documents retrieved in the top K divided by all judged relevant documents for the query.",
    "capped_recall": "Capped recall@K: relevant documents in the top K divided by min(R,K), where R is the judged relevant count; normalized to the maximum Recall@K attainable at this K; undefined for R=0.",
    "hit_rate": "1 when at least one judged relevant document appears in the top K, otherwise 0.",
    "mrr": "1 / rank of the first judged relevant document in the top K, or 0 when none is retrieved; undefined for unranked responses.",
    "map": "Mean average precision: sum of precision@i at relevant ranks, divided by min(R, K); undefined for unranked responses.",
    "ndcg": "Exponential-gain nDCG@K: DCG = sum((2**grade - 1) / log2(rank + 1)); unjudged gains are 0; undefined for unranked responses.",
    "r_precision": "Capped R-Precision@K: precision among the top min(R, K) ranked slots, where R is the number of judged relevant documents; undefined for R=0 or unranked responses.",
    "coverage": "Micro document coverage: unique judged relevant documents retrieved / unique judged relevant documents across completed queries.",
    "duplicate_rate": "Duplicate mapped hits divided by all returned hits, per query; undefined when no hits were returned.",
    "missing_source_rate": "Hits with neither a resolved corpus document nor a source URL, divided by all returned hits; undefined when no hits were returned.",
}

LOWER_IS_BETTER_METRIC_BASES = frozenset({"duplicate_rate", "missing_source_rate"})
RANK_SENSITIVE_METRIC_BASES = frozenset({"mrr", "map", "ndcg", "r_precision"})


def dedupe_retrieved_ids(retrieved_ids: Iterable[str | None], k: int) -> list[str | None]:
    """Collapse repeated mapped ids for coverage/storage; unmapped hits keep their slots.

    The result is deliberately *not* used for rank-sensitive metric computation:
    collapsing a duplicate would promote every later hit.
    """

    seen: set[str] = set()
    result: list[str | None] = []
    for document_id in retrieved_ids:
        if len(result) >= k:
            break
        if document_id is not None:
            if document_id in seen:
                continue
            seen.add(document_id)
        result.append(document_id)
    return result


def ranking_slot_ids(retrieved_ids: Iterable[str | None], k: int) -> list[str | None]:
    """Return top-K rank slots, with duplicates and unmapped hits represented as ``None``.

    ``None`` is not a judged document id, so a repeated or unmapped hit occupies
    a slot with zero gain and does not shift a later document to a better rank.
    """

    seen: set[str] = set()
    slots: list[str | None] = []
    for document_id in retrieved_ids:
        if len(slots) >= k:
            break
        if document_id is None or document_id in seen:
            slots.append(None)
            continue
        seen.add(document_id)
        slots.append(document_id)
    return slots


def _validate_k(k: int) -> None:
    if k < 1:
        raise ValueError("k must be at least 1")


def capped_recall_at_k(retrieved_ids: list[str | None], relevant_ids: set[str], k: int) -> float | None:
    """Recall@K normalized by its attainable maximum: top-K relevant / min(R, K)."""
    _validate_k(k)
    if not relevant_ids:
        return None
    ceiling = min(len(relevant_ids), k)
    return sum(1 for doc_id in retrieved_ids[:k] if doc_id in relevant_ids) / ceiling


def precision_at_k(retrieved_ids: list[str | None], relevant_ids: set[str], k: int) -> float:
    _validate_k(k)
    return sum(1 for doc_id in retrieved_ids[:k] if doc_id in relevant_ids) / k


def recall_at_k(retrieved_ids: list[str | None], relevant_ids: set[str], k: int) -> float | None:
    _validate_k(k)
    if not relevant_ids:
        return None
    return sum(1 for doc_id in retrieved_ids[:k] if doc_id in relevant_ids) / len(relevant_ids)


def r_precision_at_k(
    retrieved_ids: list[str | None], relevant_ids: set[str], k: int, *, ranked: bool = True
) -> float | None:
    """Capped R-Precision@K: precision among the top min(R, K) ranked slots.

    R is the number of judged relevant documents. Undefined for no relevant
    documents, or when the provider response is unranked.
    """
    _validate_k(k)
    if not ranked or not relevant_ids:
        return None
    cutoff = min(len(relevant_ids), k)
    return precision_at_k(retrieved_ids, relevant_ids, cutoff)


def hit_rate_at_k(retrieved_ids: list[str | None], relevant_ids: set[str], k: int) -> float | None:
    _validate_k(k)
    if not relevant_ids:
        return None
    return 1.0 if any(doc_id in relevant_ids for doc_id in retrieved_ids[:k]) else 0.0


def reciprocal_rank_at_k(retrieved_ids: list[str | None], relevant_ids: set[str], k: int) -> float | None:
    _validate_k(k)
    if not relevant_ids:
        return None
    for rank, doc_id in enumerate(retrieved_ids[:k], start=1):
        if doc_id in relevant_ids:
            return 1.0 / rank
    return 0.0


def average_precision_at_k(retrieved_ids: list[str | None], relevant_ids: set[str], k: int) -> float | None:
    _validate_k(k)
    if not relevant_ids:
        return None
    relevant_seen = 0
    precision_sum = 0.0
    for rank, doc_id in enumerate(retrieved_ids[:k], start=1):
        if doc_id in relevant_ids:
            relevant_seen += 1
            precision_sum += relevant_seen / rank
    return precision_sum / min(len(relevant_ids), k)


def dcg_at_k(grades_by_id: Mapping[str, int], retrieved_ids: list[str | None], k: int) -> float:
    _validate_k(k)
    dcg = 0.0
    for rank, doc_id in enumerate(retrieved_ids[:k], start=1):
        grade = max(0, int(grades_by_id.get(doc_id, 0)))
        gain = (2**grade) - 1
        dcg += gain / math.log2(rank + 1)
    return dcg


def ndcg_at_k(
    retrieved_ids: list[str | None],
    grades_by_id: Mapping[str, int],
    k: int,
    *,
    unjudged_relevance: int = 0,
) -> float | None:
    """Exponential-gain nDCG.

    `unjudged_relevance` is accepted only for signature compatibility; the
    benchmark treats unjudged documents as non-relevant to avoid rewarding
    missing judgments. Positive values raise ValueError.
    """

    _validate_k(k)
    if unjudged_relevance != 0:
        raise ValueError("unjudged documents must be treated as non-relevant (unjudged_relevance=0)")
    ideal_grades = sorted((grade for grade in grades_by_id.values() if grade > 0), reverse=True)[:k]
    if not ideal_grades:
        return None
    ideal_dcg = sum(((2**grade) - 1) / math.log2(rank + 1) for rank, grade in enumerate(ideal_grades, start=1))
    return dcg_at_k(grades_by_id, retrieved_ids, k) / ideal_dcg


def _has_usable_source(hit_id: str | None, source_url: str | None) -> bool:
    return bool(hit_id) or bool(source_url and source_url.strip())


def evaluate_retrieval(
    *,
    query_id: str,
    provider_id: str,
    response: RetrievalResponse,
    judgments: list[RelevanceJudgment],
    k: int,
    relevance_threshold: int = 1,
) -> QueryEvaluation:
    """Evaluate one provider response against query-level relevance judgments."""

    _validate_k(k)
    if response.query_id != query_id:
        raise ValueError("response.query_id does not match the query being evaluated")
    if response.provider_id != provider_id:
        raise ValueError("response.provider_id does not match the provider being evaluated")

    query_judgments = [judgment for judgment in judgments if judgment.query_id == query_id]
    grades_by_id = {judgment.document_id: max(0, judgment.grade) for judgment in query_judgments}
    relevant_ids = sorted(doc_id for doc_id, grade in grades_by_id.items() if grade >= relevance_threshold)
    relevant_set = set(relevant_ids)

    # Top-K metrics and diagnostics are defined over at most the first K raw
    # hits. Results a misbehaving adapter appends beyond K must not promote a
    # document into the ranking after deduplication or change diagnostic rates.
    evaluated_hits = response.hits[:k]
    raw_ids = [hit.document_id for hit in evaluated_hits]
    ranking_slots = ranking_slot_ids(raw_ids, k)
    top_ids = dedupe_retrieved_ids(raw_ids, k)
    mapped_top_ids = [doc_id for doc_id in ranking_slots if doc_id is not None]
    found_relevant = sum(1 for doc_id in mapped_top_ids if doc_id in relevant_set)
    retrieved_count = len(evaluated_hits)
    mapped_raw_ids = [doc_id for doc_id in raw_ids if doc_id is not None]
    unique_mapped_count = len(set(mapped_raw_ids))
    duplicate_count = len(mapped_raw_ids) - unique_mapped_count
    mapped_count = sum(1 for hit in evaluated_hits if hit.document_id is not None)
    missing_source_count = sum(
        1 for hit in evaluated_hits if not _has_usable_source(hit.document_id, hit.source_url)
    )
    unjudged_count = sum(1 for doc_id in mapped_top_ids if doc_id not in grades_by_id)

    rank_sensitive_allowed = response.ranking_policy != "unranked"
    metrics: dict[str, float | None] = {
        f"precision@{k}": found_relevant / k,
        f"recall@{k}": (found_relevant / len(relevant_set)) if relevant_set else None,
        f"capped_recall@{k}": (
            found_relevant / min(len(relevant_set), k) if relevant_set else None
        ),
        f"hit_rate@{k}": (1.0 if found_relevant > 0 else 0.0) if relevant_set else None,
        # Duplicates and unmapped hits keep zero-gain slots. Rank-sensitive
        # metrics are withheld entirely when the provider declared its result
        # order unranked.
        f"mrr@{k}": (
            reciprocal_rank_at_k(ranking_slots, relevant_set, k) if rank_sensitive_allowed else None
        ),
        f"map@{k}": (
            average_precision_at_k(ranking_slots, relevant_set, k) if rank_sensitive_allowed else None
        ),
        f"ndcg@{k}": (
            ndcg_at_k(ranking_slots, grades_by_id, k) if rank_sensitive_allowed else None
        ),
        f"r_precision@{k}": r_precision_at_k(
            ranking_slots, relevant_set, k, ranked=rank_sensitive_allowed
        ),
        f"duplicate_rate@{k}": (duplicate_count / retrieved_count) if retrieved_count else None,
        f"missing_source_rate@{k}": (missing_source_count / retrieved_count) if retrieved_count else None,
    }
    return QueryEvaluation(
        query_id=query_id,
        provider_id=provider_id,
        status="completed",
        metrics=metrics,
        relevant_count=len(relevant_set),
        graded_count=sum(1 for grade in grades_by_id.values() if grade > 0),
        retrieved_count=retrieved_count,
        unique_count=unique_mapped_count,
        mapped_count=mapped_count,
        duplicate_count=duplicate_count,
        missing_source_count=missing_source_count,
        unjudged_count=unjudged_count,
        rank_sensitive_allowed=rank_sensitive_allowed,
        retrieved_ids=top_ids,
        relevant_ids=relevant_ids,
        latency_ms=None,
    )


def failed_query_evaluation(
    *,
    query_id: str,
    provider_id: str,
    error: ErrorRecord | Exception,
    judgments: list[RelevanceJudgment],
    k: int,
    relevance_threshold: int = 1,
    rank_sensitive_allowed: bool | None = None,
) -> QueryEvaluation:
    if isinstance(error, ErrorRecord):
        record = error
    elif hasattr(error, "code") and hasattr(error, "message"):
        record = ErrorRecord(
            code=str(error.code),
            message=str(error.message),
            error_class=type(error).__name__,
            retryable=bool(getattr(error, "retryable", False)),
            http_status=getattr(error, "http_status", None),
        )
    else:
        record = ErrorRecord(
            code="UNEXPECTED_ERROR",
            message=str(error)[:500] or "Provider call failed without a message",
            error_class=type(error).__name__,
            retryable=False,
        )
    query_judgments = [judgment for judgment in judgments if judgment.query_id == query_id]
    relevant_ids = sorted(
        judgment.document_id for judgment in query_judgments if judgment.grade >= relevance_threshold
    )
    graded_count = sum(1 for judgment in query_judgments if judgment.grade > 0)
    return QueryEvaluation(
        query_id=query_id,
        provider_id=provider_id,
        status="failed",
        relevant_count=len(relevant_ids),
        graded_count=graded_count,
        relevant_ids=relevant_ids,
        rank_sensitive_allowed=rank_sensitive_allowed,
        error=record,
    )

def threshold_sensitivity_evaluations(
    *,
    query_id: str,
    provider_id: str,
    response: RetrievalResponse,
    judgments: list[RelevanceJudgment],
    k: int,
    thresholds: Iterable[int],
) -> dict[int, QueryEvaluation]:
    """Evaluate one response at multiple binary relevance thresholds.

    Returns ordered threshold -> QueryEvaluation using the same primary
    evaluator (for example to compare a run's configured threshold 1 with a
    stricter 2). nDCG remains grade-based/all-positive while set metrics move
    with the threshold. This is an auxiliary analysis; it never changes the
    primary run's recorded metrics.
    """

    raw_thresholds = list(thresholds)
    if not raw_thresholds:
        raise ValueError("thresholds must include at least one integer")
    for threshold in raw_thresholds:
        if isinstance(threshold, bool) or not isinstance(threshold, int) or threshold < 1:
            raise ValueError("each threshold must be an integer of at least 1")
    cleaned = sorted(set(raw_thresholds))
    return {
        threshold: evaluate_retrieval(
            query_id=query_id,
            provider_id=provider_id,
            response=response,
            judgments=judgments,
            k=k,
            relevance_threshold=threshold,
        )
        for threshold in cleaned
    }


def micro_coverage(evaluations: Iterable[QueryEvaluation]) -> float | None:
    """Micro document coverage across completed query evaluations."""

    relevant_union: set[str] = set()
    retrieved_union: set[str] = set()
    for evaluation in evaluations:
        if evaluation.status != "completed":
            continue
        relevant_union.update(evaluation.relevant_ids)
        retrieved_union.update(doc_id for doc_id in evaluation.retrieved_ids if doc_id is not None)
    if not relevant_union:
        return None
    return len(relevant_union & retrieved_union) / len(relevant_union)


def duplicate_diagnostics(evaluations: Iterable[QueryEvaluation]) -> dict[str, int | float | None]:
    completed = [evaluation for evaluation in evaluations if evaluation.status == "completed"]
    hits = sum(evaluation.retrieved_count for evaluation in completed)
    duplicates = sum(evaluation.duplicate_count for evaluation in completed)
    return {
        "returned_hits": hits,
        "duplicate_hits": duplicates,
        "micro_duplicate_rate": (duplicates / hits) if hits else None,
        "completed_queries": len(completed),
    }


def unjudged_diagnostics(evaluations: Iterable[QueryEvaluation]) -> dict[str, int | float | None]:
    completed = [evaluation for evaluation in evaluations if evaluation.status == "completed"]
    top_k_total = sum(len(evaluation.retrieved_ids) for evaluation in completed)
    unjudged = sum(evaluation.unjudged_count for evaluation in completed)
    return {
        "top_k_slots": top_k_total,
        "unjudged_mapped_hits": unjudged,
        "unjudged_rate": (unjudged / top_k_total) if top_k_total else None,
    }


def count_grades(judgments: Iterable[RelevanceJudgment]) -> dict[str, int]:
    counts = Counter(str(judgment.grade) for judgment in judgments)
    return dict(sorted(counts.items(), key=lambda pair: int(pair[0])))
