"""Independent worked examples for retrieval metric and uncertainty semantics."""

from __future__ import annotations

import math

import pytest

from copilot_rag_benchmark.metrics import (
    average_precision_at_k,
    capped_recall_at_k,
    dcg_at_k,
    dedupe_retrieved_ids,
    evaluate_retrieval,
    failed_query_evaluation,
    micro_coverage,
    ndcg_at_k,
    precision_at_k,
    r_precision_at_k,
    ranking_slot_ids,
    recall_at_k,
    reciprocal_rank_at_k,
    threshold_sensitivity_evaluations,
)
from copilot_rag_benchmark.models import (
    ErrorRecord,
    QueryEvaluation,
    RelevanceJudgment,
    RetrievalResponse,
    RetrievedHit,
)
from copilot_rag_benchmark.statistics import (
    bootstrap_mean_ci,
    latency_summary,
    paired_bootstrap_difference,
)


def _hit(rank: int, document_id: str | None, *, source_url: str | None = None) -> RetrievedHit:
    return RetrievedHit(rank=rank, document_id=document_id, title=document_id or "", source_url=source_url)


def _response(hits: list[RetrievedHit], provider_id: str = "p", query_id: str = "q") -> RetrievalResponse:
    return RetrievalResponse(provider_id=provider_id, query_id=query_id, hits=hits)


def _worked_evaluation() -> QueryEvaluation:
    # a: grade 3 relevant, b: grade 0 explicitly non-relevant, c: grade 1, d: grade 2.
    judgments = [
        RelevanceJudgment(query_id="q", document_id="a", grade=3),
        RelevanceJudgment(query_id="q", document_id="b", grade=0),
        RelevanceJudgment(query_id="q", document_id="c", grade=1),
        RelevanceJudgment(query_id="q", document_id="d", grade=2),
        RelevanceJudgment(query_id="other", document_id="a", grade=3),
    ]
    response = _response([_hit(1, "a"), _hit(2, "b"), _hit(3, "c"), _hit(4, "d")])
    return evaluate_retrieval(
        query_id="q",
        provider_id="p",
        response=response,
        judgments=judgments,
        k=4,
    )


def test_worked_example_matches_hand_computed_values() -> None:
    result = _worked_evaluation()
    assert result.status == "completed"
    assert result.metrics["precision@4"] == pytest.approx(3 / 4)
    assert result.metrics["recall@4"] == pytest.approx(1.0)
    assert result.metrics["hit_rate@4"] == pytest.approx(1.0)
    assert result.metrics["mrr@4"] == pytest.approx(1.0)
    assert result.metrics["map@4"] == pytest.approx((1 / 1 + 2 / 3 + 3 / 4) / 3)
    expected_dcg = 7 + 0 + 1 / math.log2(4) + 3 / math.log2(5)
    expected_ideal = 7 + 3 / math.log2(3) + 1 / math.log2(4)
    assert result.metrics["ndcg@4"] == pytest.approx(expected_dcg / expected_ideal)
    assert result.metrics["duplicate_rate@4"] == pytest.approx(0.0)
    assert result.metrics["missing_source_rate@4"] == pytest.approx(0.0)
    assert result.relevant_count == 3
    assert result.retrieved_count == 4
    assert result.unjudged_count == 0
    assert result.retrieved_ids == ["a", "b", "c", "d"]
    assert result.relevant_ids == ["a", "c", "d"]


def test_k_truncation_divides_precision_by_k_and_caps_ideal_dcg() -> None:
    # Worked by hand for K=2: relevant at rank 1 and 3; grade 2 at rank 1, grade 1 at rank 3.
    grades = {"a": 2, "c": 1, "d": 1}
    ids = ["a", "x", "c"]
    assert precision_at_k(ids, {"a", "c", "d"}, 2) == pytest.approx(1 / 2)
    assert recall_at_k(ids, {"a", "c", "d"}, 2) == pytest.approx(1 / 3)
    assert reciprocal_rank_at_k(ids, {"a", "c", "d"}, 2) == pytest.approx(1.0)
    # Only 'a' is retrieved within K=2; R=3, so AP@2 = (1/1) / min(3, 2) = 0.5.
    assert average_precision_at_k(ids, {"a", "c", "d"}, 2) == pytest.approx(0.5)
    ideal = 3 + 1 / math.log2(3)
    assert ndcg_at_k(ids, grades, 2) == pytest.approx(3 / ideal)


def test_large_k_boundaries_and_result_cap_use_top_maximum_k_slots() -> None:
    judgments = [
        RelevanceJudgment(query_id="q", document_id="a", grade=2),
        RelevanceJudgment(query_id="q", document_id="b", grade=1),
    ]
    response = _response([_hit(1, "a"), _hit(2, "x", source_url="https://example.test/x")])
    result = evaluate_retrieval(query_id="q", provider_id="p", response=response, judgments=judgments, k=1000)
    assert result.metrics["precision@1000"] == pytest.approx(1 / 1000)
    assert result.metrics["recall@1000"] == pytest.approx(1 / 2)
    assert result.metrics["hit_rate@1000"] == 1.0
    assert result.metrics["mrr@1000"] == 1.0
    assert result.metrics["map@1000"] == pytest.approx(1 / 2)
    assert result.metrics["ndcg@1000"] == pytest.approx(3 / (3 + 1 / math.log2(3)))
    assert result.metrics["duplicate_rate@1000"] == 0.0
    assert result.metrics["missing_source_rate@1000"] == 0.0
    assert result.retrieved_count == 2 and result.unjudged_count == 1

    # At the allowed K maximum, a provider response with one extra result must
    # truncate before every metric and diagnostic; a relevant document beyond
    # the cap cannot improve the score.
    oversized = _response([_hit(rank, f"d{rank}") for rank in range(1, 1002)])
    capped = evaluate_retrieval(
        query_id="q",
        provider_id="p",
        response=oversized,
        judgments=[RelevanceJudgment(query_id="q", document_id="d1001", grade=1)],
        k=1000,
    )
    assert capped.retrieved_count == 1000
    assert capped.metrics["precision@1000"] == 0.0
    assert capped.metrics["recall@1000"] == 0.0
    assert capped.metrics["ndcg@1000"] == 0.0
    assert capped.unjudged_count == 1000


def test_mapped_duplicates_keep_a_zero_gain_slot_and_do_not_promote_later_hits() -> None:
    judgments = [
        RelevanceJudgment(query_id="q", document_id="a", grade=1),
        RelevanceJudgment(query_id="q", document_id="b", grade=1),
    ]
    response = _response([_hit(1, "a"), _hit(2, "a"), _hit(3, "b")])
    result = evaluate_retrieval(query_id="q", provider_id="p", response=response, judgments=judgments, k=3)
    assert result.retrieved_ids == ["a", "b"]
    assert result.metrics["precision@3"] == pytest.approx(2 / 3)
    assert result.metrics["recall@3"] == pytest.approx(1.0)
    assert result.metrics["mrr@3"] == pytest.approx(1.0)
    assert result.metrics["map@3"] == pytest.approx((1.0 + 2.0 / 3.0) / 2.0)
    assert result.metrics["ndcg@3"] == pytest.approx(
        (1.0 / math.log2(2) + 1.0 / math.log2(4)) / (1.0 + 1.0 / math.log2(3))
    )
    assert result.metrics["duplicate_rate@3"] == pytest.approx(1 / 3)
    assert result.duplicate_count == 1
    assert result.unique_count == 2
    assert result.retrieved_count == 3
    assert dedupe_retrieved_ids(["a", "a", "b", "a", "c"], 3) == ["a", "b", "c"]
    assert ranking_slot_ids(["a", "a", "b", "a", "c"], 3) == ["a", None, "b"]


def test_unranked_responses_withhold_rank_sensitive_metrics_only() -> None:
    judgments = [RelevanceJudgment(query_id="q", document_id="a", grade=1)]
    response = _response([_hit(1, "a"), _hit(2, "x")]).model_copy(
        update={"ranking_policy": "unranked"}
    )
    result = evaluate_retrieval(
        query_id="q", provider_id="p", response=response, judgments=judgments, k=2
    )
    assert result.metrics["precision@2"] == pytest.approx(0.5)
    assert result.metrics["recall@2"] == pytest.approx(1.0)
    assert result.metrics["hit_rate@2"] == pytest.approx(1.0)
    assert result.metrics["mrr@2"] is None
    assert result.metrics["map@2"] is None
    assert result.metrics["ndcg@2"] is None


def test_duplicate_after_cutoff_does_not_change_k_metrics_or_slots() -> None:
    judgments = [
        RelevanceJudgment(query_id="q", document_id="a", grade=1),
        RelevanceJudgment(query_id="q", document_id="b", grade=1),
    ]
    clean = evaluate_retrieval(
        query_id="q",
        provider_id="p",
        response=_response([_hit(1, "a"), _hit(2, "b")]),
        judgments=judgments,
        k=2,
    )
    duplicated_later = evaluate_retrieval(
        query_id="q",
        provider_id="p",
        response=_response([_hit(1, "a"), _hit(2, "b"), _hit(3, "a")]),
        judgments=judgments,
        k=2,
    )
    assert duplicated_later.metrics == clean.metrics


def test_unmapped_hits_keep_their_rank_slot() -> None:
    judgments = [RelevanceJudgment(query_id="q", document_id="a", grade=1)]
    response = _response([_hit(1, None), _hit(2, "a")])
    result = evaluate_retrieval(query_id="q", provider_id="p", response=response, judgments=judgments, k=2)
    assert result.retrieved_ids == [None, "a"]
    assert result.mapped_count == 1
    assert result.missing_source_count == 1
    assert result.metrics["precision@2"] == pytest.approx(1 / 2)
    assert result.metrics["recall@2"] == pytest.approx(1.0)
    assert result.metrics["mrr@2"] == pytest.approx(1 / 2)
    assert result.metrics["map@2"] == pytest.approx(1 / 2)
    # The only ideal relevant document has grade 1 at the ideal rank 1: gain 1.
    # Retrieved relevant document is at rank 2: gain 1 / log2(3).
    assert result.metrics["ndcg@2"] == pytest.approx(1 / math.log2(3))
    assert result.metrics["missing_source_rate@2"] == pytest.approx(1 / 2)
    assert result.unjudged_count == 0


def test_unmapped_duplicates_are_not_counted_as_mapped_duplicates() -> None:
    result = dedupe_retrieved_ids([None, None, "a", None], 3)
    assert result == [None, None, "a"]
    judgments = [RelevanceJudgment(query_id="q", document_id="a", grade=1)]
    evaluation = evaluate_retrieval(
        query_id="q",
        provider_id="p",
        response=_response([_hit(1, None), _hit(2, None), _hit(3, "a")]),
        judgments=judgments,
        k=3,
    )
    assert evaluation.duplicate_count == 0
    assert evaluation.metrics["precision@3"] == pytest.approx(1 / 3)
    assert evaluation.metrics["mrr@3"] == pytest.approx(1 / 3)


def test_hits_beyond_k_do_not_change_top_k_metrics_or_diagnostics() -> None:
    judgments = [
        RelevanceJudgment(query_id="q", document_id="a", grade=0),
        RelevanceJudgment(query_id="q", document_id="b", grade=1),
    ]
    at_k = evaluate_retrieval(
        query_id="q",
        provider_id="p",
        response=_response([_hit(1, "a"), _hit(2, "a")]),
        judgments=judgments,
        k=2,
    )
    over_k = evaluate_retrieval(
        query_id="q",
        provider_id="p",
        response=_response(
            [_hit(1, "a"), _hit(2, "a"), _hit(3, "b"), RetrievedHit(rank=4, document_id=None)]
        ),
        judgments=judgments,
        k=2,
    )
    assert over_k.retrieved_ids == at_k.retrieved_ids == ["a"]
    assert over_k.metrics == at_k.metrics
    assert over_k.retrieved_count == at_k.retrieved_count == 2
    assert over_k.mapped_count == at_k.mapped_count == 2
    assert over_k.duplicate_count == at_k.duplicate_count == 1
    assert over_k.missing_source_count == at_k.missing_source_count == 0


def test_no_positive_judgment_leaves_recall_type_metrics_undefined() -> None:
    judgments = [RelevanceJudgment(query_id="q", document_id="a", grade=0)]
    response = _response([_hit(1, "a")])
    result = evaluate_retrieval(query_id="q", provider_id="p", response=response, judgments=judgments, k=2)
    assert result.relevant_count == 0
    assert result.metrics["precision@2"] == pytest.approx(0.0)
    for key in ("recall@2", "hit_rate@2", "mrr@2", "map@2", "ndcg@2"):
        assert result.metrics[key] is None
    # a has a grade 0 judgment, so it is judged rather than unjudged.
    assert result.unjudged_count == 0


def test_empty_result_set_has_defined_zero_scores_but_undefined_rates() -> None:
    judgments = [RelevanceJudgment(query_id="q", document_id="a", grade=2)]
    result = evaluate_retrieval(
        query_id="q",
        provider_id="p",
        response=_response([]),
        judgments=judgments,
        k=3,
    )
    assert result.metrics["precision@3"] == 0.0
    assert result.metrics["recall@3"] == 0.0
    assert result.metrics["hit_rate@3"] == 0.0
    assert result.metrics["mrr@3"] == 0.0
    assert result.metrics["map@3"] == 0.0
    assert result.metrics["ndcg@3"] == 0.0
    assert result.metrics["duplicate_rate@3"] is None
    assert result.metrics["missing_source_rate@3"] is None


def test_ndcg_rejects_unjudged_as_relevant() -> None:
    with pytest.raises(ValueError, match="non-relevant"):
        ndcg_at_k(["a"], {"a": 1}, 1, unjudged_relevance=1)
    assert dcg_at_k({"a": 1}, ["a"], 1) == pytest.approx(1.0)


def test_evaluation_rejects_mismatched_identifiers() -> None:
    with pytest.raises(ValueError, match="query_id"):
        evaluate_retrieval(
            query_id="expected",
            provider_id="p",
            response=_response([], query_id="wrong"),
            judgments=[],
            k=1,
        )
    with pytest.raises(ValueError, match="provider_id"):
        evaluate_retrieval(
            query_id="q",
            provider_id="expected",
            response=_response([], provider_id="wrong"),
            judgments=[],
            k=1,
        )


def test_failed_evaluation_keeps_error_and_never_emits_scores() -> None:
    error = ErrorRecord(code="RATE_LIMITED", message="slow down", error_class="ProviderError", retryable=True, http_status=429)
    result = failed_query_evaluation(
        query_id="q",
        provider_id="p",
        error=error,
        judgments=[RelevanceJudgment(query_id="q", document_id="a", grade=2)],
        k=3,
    )
    assert result.status == "failed"
    assert result.metrics == {}
    assert result.error == error
    assert result.relevant_ids == ["a"]
    with pytest.raises(ValueError, match="k must be at least 1"):
        precision_at_k(["a"], {"a"}, 0)


def test_micro_coverage_and_duplicate_diagnostics() -> None:
    completed_one = QueryEvaluation(
        query_id="q1",
        provider_id="p",
        status="completed",
        retrieved_ids=["a", None, "b"],
        relevant_ids=["a", "c"],
        duplicate_count=1,
        retrieved_count=4,
    )
    completed_two = QueryEvaluation(
        query_id="q2",
        provider_id="p",
        status="completed",
        retrieved_ids=["b"],
        relevant_ids=["b"],
        duplicate_count=0,
        retrieved_count=1,
    )
    failed = QueryEvaluation(query_id="q3", provider_id="p", status="failed", retrieved_ids=["a"], relevant_ids=["z"])
    assert micro_coverage([completed_one, completed_two, failed]) == pytest.approx(2 / 3)
    assert micro_coverage([]) is None
    assert micro_coverage([failed]) is None


def test_bootstrap_is_deterministic_and_has_expected_bounds() -> None:
    values = [0.0, 0.25, 0.5, 0.75, 1.0]
    first = bootstrap_mean_ci(values, samples=200, seed=11)
    second = bootstrap_mean_ci(values, samples=200, seed=11)
    other = bootstrap_mean_ci(values, samples=200, seed=12)
    assert first == second
    assert first["mean"] == pytest.approx(0.5)
    assert first["n"] == 5
    assert first["ci_low"] <= first["mean"] <= first["ci_high"]
    assert first != other  # deterministic but seed-sensitive
    assert bootstrap_mean_ci([]) == {"mean": None, "ci_low": None, "ci_high": None, "n": 0}
    assert bootstrap_mean_ci([0.4], samples=200) == {"mean": 0.4, "ci_low": None, "ci_high": None, "n": 1}
    assert bootstrap_mean_ci([0.4, 0.6], samples=0)["ci_low"] is None


def test_paired_bootstrap_excludes_missing_and_is_seed_reproducible() -> None:
    left = {"q1": 0.0, "q2": 0.5, "q3": 1.0, "q4": None}
    right = {"q1": 0.5, "q2": 1.0, "q3": 1.0, "q5": 1.0}
    first = paired_bootstrap_difference(left, right, samples=300, seed=7)
    second = paired_bootstrap_difference(left, right, samples=300, seed=7)
    assert first == second
    assert first["n"] == 3
    assert first["left_mean"] == pytest.approx(0.5)
    assert first["right_mean"] == pytest.approx(5 / 6)
    assert first["difference"] == pytest.approx(1 / 3)
    assert first["ci_low"] <= first["difference"] <= first["ci_high"]
    assert 0.0 <= (first["probability_improved"] or 0.0) <= 1.0
    empty = paired_bootstrap_difference({"q": 1.0}, {"q": None}, samples=100)
    assert empty["n"] == 0 and empty["difference"] is None and empty["ci_low"] is None
    single = paired_bootstrap_difference({"q": 0.2}, {"q": 0.4}, samples=100)
    assert single["difference"] == pytest.approx(0.2)
    assert single["ci_low"] is None


def test_latency_summary_uses_linear_interpolation() -> None:
    summary = latency_summary([10.0, 20.0, 30.0, 40.0, None])  # type: ignore[list-item]
    assert summary["n"] == 4
    assert summary["mean_ms"] == pytest.approx(25.0)
    assert summary["p50_ms"] == pytest.approx(25.0)
    assert summary["p95_ms"] == pytest.approx(38.5)
    assert latency_summary([])["n"] == 0
    assert latency_summary([])["p95_ms"] is None


def test_threshold_sensitivity_evaluations_show_set_metric_shift_and_stable_ndcg() -> None:
    judgments = [
        RelevanceJudgment(query_id="q", document_id="a", grade=2),
        RelevanceJudgment(query_id="q", document_id="b", grade=1),
        RelevanceJudgment(query_id="q", document_id="c", grade=0),
    ]
    response = _response([_hit(1, "a"), _hit(2, "b"), _hit(3, "c")])
    results = threshold_sensitivity_evaluations(
        query_id="q", provider_id="p", response=response, judgments=judgments, k=3, thresholds=[3, 1, 2, 1]
    )
    assert list(results) == [1, 2, 3]
    assert results[1].relevant_ids == ["a", "b"]
    assert results[2].relevant_ids == ["a"]
    assert results[3].relevant_ids == []
    assert results[1].metrics["precision@3"] == pytest.approx(2 / 3)
    assert results[2].metrics["precision@3"] == pytest.approx(1 / 3)
    assert results[3].metrics["precision@3"] == 0.0
    assert results[3].metrics["recall@3"] is None and results[3].metrics["hit_rate@3"] is None
    assert results[1].metrics["ndcg@3"] == results[2].metrics["ndcg@3"] == results[3].metrics["ndcg@3"]
    with pytest.raises(ValueError, match="at least one"):
        threshold_sensitivity_evaluations(query_id="q", provider_id="p", response=response, judgments=judgments, k=3, thresholds=[])
    with pytest.raises(ValueError, match="integer of at least 1"):
        threshold_sensitivity_evaluations(query_id="q", provider_id="p", response=response, judgments=judgments, k=3, thresholds=[0])
    with pytest.raises(ValueError, match="integer of at least 1"):
        threshold_sensitivity_evaluations(query_id="q", provider_id="p", response=response, judgments=judgments, k=3, thresholds=["1"])


def test_micro_coverage_can_be_perfect_when_relevant_documents_are_swapped_between_queries() -> None:
    evaluations = [
        QueryEvaluation(
            query_id="q1",
            provider_id="p",
            status="completed",
            retrieved_ids=["b"],
            relevant_ids=["a"],
            retrieved_count=1,
        ),
        QueryEvaluation(
            query_id="q2",
            provider_id="p",
            status="completed",
            retrieved_ids=["a"],
            relevant_ids=["b"],
            retrieved_count=1,
        ),
    ]
    assert all(recall_at_k(item.retrieved_ids, item.relevant_ids, 1) == 0.0 for item in evaluations)
    assert micro_coverage(evaluations) == 1.0


def test_r_precision_caps_cutoff_at_relevant_count_and_k_and_respects_rank_gating() -> None:
    assert r_precision_at_k(["a", "b", "c"], {"a", "c"}, 3) == pytest.approx(0.5)
    assert r_precision_at_k(["a", "b", "c"], {"a", "b", "c", "d", "e"}, 3) == pytest.approx(1.0)
    assert r_precision_at_k(["a", "b"], set(), 2) is None
    assert r_precision_at_k(["a", "b"], {"a"}, 2, ranked=False) is None
    with pytest.raises(ValueError):
        r_precision_at_k(["a"], {"a"}, 0)


def test_capped_recall_normalizes_by_attainable_ceiling_and_is_undefined_for_no_relevant() -> None:
    assert capped_recall_at_k(["a", "b", "c"], {"a", "b", "c", "d", "e"}, 3) == pytest.approx(1.0)
    assert capped_recall_at_k(["a", "x", "b"], {"a", "b", "c"}, 3) == pytest.approx(2 / 3)
    assert capped_recall_at_k(["a", "x", "y"], {"a", "b", "c", "d", "e"}, 3) == pytest.approx(1 / 3)
    assert capped_recall_at_k(["a"], set(), 1) is None
    with pytest.raises(ValueError):
        capped_recall_at_k(["a"], {"a"}, 0)



def test_failed_query_evaluation_requires_both_code_and_message_attributes() -> None:
    class CodeOnlyError(Exception):
        code = "CODE_ONLY"

    result = failed_query_evaluation(
        query_id="q", provider_id="p", error=CodeOnlyError("partial error shape"),
        judgments=[], k=5,
    )
    assert result.error is not None
    assert result.error.code == "UNEXPECTED_ERROR"
    assert result.error.error_class == "CodeOnlyError"
