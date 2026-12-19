"""Deterministic randomized differential checks against an independent slot-model oracle.

The reference below is written directly from the documented definitions and
does not call the engine's metric helper functions. It intentionally models
duplicate/unmapped slots, policy gating, cutoffs and undefined states.
"""

from __future__ import annotations

import math
import random
from typing import Any

import pytest

from copilot_rag_benchmark.metrics import evaluate_retrieval
from copilot_rag_benchmark.models import (
    RelevanceJudgment,
    RetrievalResponse,
    RetrievedHit,
)


def _oracle(
    raw_documents: list[str | None],
    source_urls: list[str | None],
    grades: dict[str, int],
    *,
    k: int,
    threshold: int,
    ranking_policy: str,
) -> dict[str, float | None]:
    top_docs = raw_documents[:k]
    top_urls = source_urls[:k]
    seen: set[str] = set()
    slots: list[str | None] = []
    duplicates = 0
    for document in top_docs:
        if document is not None and document in seen:
            duplicates += 1
        if document is None or document in seen:
            slots.append(None)
        else:
            seen.add(document)
            slots.append(document)
    relevant = {document for document, grade in grades.items() if grade >= threshold}
    found = sum(1 for document in slots if document in relevant)
    count = len(top_docs)
    result: dict[str, float | None] = {
        f"precision@{k}": found / k,
        f"recall@{k}": found / len(relevant) if relevant else None,
        f"hit_rate@{k}": (1.0 if found else 0.0) if relevant else None,
        f"duplicate_rate@{k}": duplicates / count if count else None,
        f"missing_source_rate@{k}": (
            sum(
                1
                for document, source_url in zip(top_docs, top_urls, strict=True)
                if document is None and not (source_url and source_url.strip())
            )
            / count
            if count
            else None
        ),
    }
    can_rank = ranking_policy != "unranked"
    if not can_rank:
        result[f"mrr@{k}"] = None
        result[f"map@{k}"] = None
        result[f"ndcg@{k}"] = None
        return result

    if relevant:
        reciprocal = 0.0
        precision_sum = 0.0
        relevant_seen = 0
        for rank, document in enumerate(slots, start=1):
            if document in relevant:
                relevant_seen += 1
                if reciprocal == 0.0:
                    reciprocal = 1.0 / rank
                precision_sum += relevant_seen / rank
        result[f"mrr@{k}"] = reciprocal
        result[f"map@{k}"] = precision_sum / min(len(relevant), k)
    else:
        result[f"mrr@{k}"] = None
        result[f"map@{k}"] = None

    ideal_grades = sorted((grade for grade in grades.values() if grade > 0), reverse=True)[:k]
    if ideal_grades:
        dcg = 0.0
        for rank, document in enumerate(slots, start=1):
            grade = max(0, grades.get(document, 0)) if document is not None else 0
            gain = (2**grade - 1) if grade > 0 else 0.0
            dcg += gain / math.log2(rank + 1)
        idcg = sum(
            (2**grade - 1) / math.log2(rank + 1)
            for rank, grade in enumerate(ideal_grades, start=1)
        )
        result[f"ndcg@{k}"] = dcg / idcg
    else:
        result[f"ndcg@{k}"] = None
    return result


@pytest.mark.parametrize("case", range(250))
def test_randomized_slot_model_matches_independent_reference(case: int) -> None:
    rng = random.Random(20260719 + case)
    k = rng.randint(1, 6)
    threshold = rng.choice([1, 1, 1, 2, 3])
    policy = rng.choice(["provider_order", "score_desc_derived", "unranked"])
    corpus_ids = [f"d{index}" for index in range(rng.randint(0, 6))]
    grades = {document: rng.randint(0, 3) for document in corpus_ids if rng.random() < 0.7}
    hit_count = rng.randint(0, k + 3)
    raw_documents: list[str | None] = []
    source_urls: list[str | None] = []
    for _ in range(hit_count):
        if corpus_ids and rng.random() < 0.72:
            document: str | None = rng.choice(corpus_ids)
        elif rng.random() < 0.2:
            document = "unmapped-document"
        else:
            document = None
        raw_documents.append(document)
        source_urls.append(rng.choice([None, "", "  ", "https://example.test/doc"]))

    query_id = f"q{case}"
    provider_id = "random-provider"
    judgments = [
        RelevanceJudgment(query_id=query_id, document_id=document, grade=grade)
        for document, grade in grades.items()
    ]
    response = RetrievalResponse(
        provider_id=provider_id,
        query_id=query_id,
        ranking_policy=policy,
        hits=[
            RetrievedHit(
                rank=index,
                document_id=document,
                source_url=source_url,
                text=f"hit {index}",
                score=None if document is None else float(rng.randint(0, 3)),
                score_kind="none" if document is None else "oracle_score",
            )
            for index, (document, source_url) in enumerate(
                zip(raw_documents, source_urls, strict=True), start=1
            )
        ],
    )
    actual = evaluate_retrieval(
        query_id=query_id,
        provider_id=provider_id,
        response=response,
        judgments=judgments,
        k=k,
        relevance_threshold=threshold,
    ).metrics
    expected = _oracle(
        raw_documents,
        source_urls,
        grades,
        k=k,
        threshold=threshold,
        ranking_policy=policy,
    )
    for key, expected_value in expected.items():
        actual_value: Any = actual.get(key)
        if expected_value is None:
            assert actual_value is None, (case, key, expected_value, actual_value)
        else:
            assert actual_value is not None, (case, key, expected_value, actual_value)
            assert actual_value == pytest.approx(expected_value, abs=1e-12), (
                case,
                key,
                expected_value,
                actual_value,
                raw_documents,
                grades,
                k,
                threshold,
                policy,
            )
