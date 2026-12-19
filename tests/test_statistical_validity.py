"""Regression tests for paired uncertainty, intent-to-treat failures, and gates."""

from __future__ import annotations

from pathlib import Path

import pytest

from copilot_rag_benchmark.analysis import build_run_detail, compare_runs, regression_gate
from copilot_rag_benchmark.datasets import DatasetStore, content_sha256
from copilot_rag_benchmark.errors import ProviderRateLimitError
from copilot_rag_benchmark.models import (
    DatasetBundle,
    DatasetManifest,
    Document,
    Query,
    QueryEvaluation,
    RelevanceJudgment,
    RunConfig,
)
from copilot_rag_benchmark.providers.local_rag import LocalRetrievalProvider
from copilot_rag_benchmark.providers.registry import default_provider_config
from copilot_rag_benchmark.runner import run_benchmark
from copilot_rag_benchmark.statistics import (
    clustered_paired_bootstrap_difference,
    failure_penalized_metric_series,
    holm_adjust_p_values,
    paired_bootstrap_difference,
    paired_effect_size_cohens_dz,
    paired_power_guidance,
    paired_power_simulation,
    paired_sign_flip_test,
    paired_tost_equivalence,
    summarize_provider,
)
from copilot_rag_benchmark.store import RunStore
from copilot_rag_benchmark.workspace import Workspace


def test_paired_sign_flip_exact_small_sample_values() -> None:
    positive = paired_sign_flip_test([0.1, 0.2, 0.3], samples=10, seed=7)
    assert positive["p_value"] == pytest.approx(0.25)
    assert positive["effective_n"] == 3
    assert "exact" in str(positive["method"])
    symmetric = paired_sign_flip_test([0.1, -0.1], samples=10, seed=7)
    assert symmetric["p_value"] == pytest.approx(1.0)
    all_zero = paired_sign_flip_test([0.0, 0.0], samples=10, seed=7)
    assert all_zero["p_value"] == 1.0 and all_zero["effective_n"] == 0
    monte_carlo = paired_sign_flip_test([0.1] * 20, samples=200, seed=7)
    assert 0.0 < monte_carlo["p_value"] < 0.01
    assert "Monte Carlo" in str(monte_carlo["method"])


def test_cohens_dz_is_undefined_for_zero_variance_and_reports_signed_effect() -> None:
    assert paired_effect_size_cohens_dz([1.0, 2.0, 3.0]) == pytest.approx(2.0)
    assert paired_effect_size_cohens_dz([0.2, 0.2, 0.2]) is None
    assert paired_effect_size_cohens_dz([0.2]) is None


def test_holm_adjustment_is_monotone_and_ignores_undefined_p_values() -> None:
    adjusted = holm_adjust_p_values(
        {"a": 0.01, "b": 0.02, "c": 0.04, "missing": None}
    )
    assert adjusted == {
        "a": pytest.approx(0.03),
        "b": pytest.approx(0.04),
        "c": pytest.approx(0.04),
        "missing": None,
    }
    assert holm_adjust_p_values({"one": 0.03})["one"] == pytest.approx(0.03)
    with pytest.raises(ValueError, match="between 0 and 1"):
        holm_adjust_p_values({"bad": 1.2})


def test_paired_bootstrap_reports_tests_and_effect_without_claiming_posterior_probability() -> None:
    result = paired_bootstrap_difference(
        {"q1": 0.1, "q2": 0.2, "q3": 0.3},
        {"q1": 0.2, "q2": 0.4, "q3": 0.5},
        samples=500,
        seed=11,
    )
    assert result["n"] == 3
    assert result["difference"] == pytest.approx(0.5 / 3)
    assert result["p_value"] == pytest.approx(0.25)
    assert result["effect_size_cohens_dz"] is not None
    assert result["ci_low"] <= result["difference"] <= result["ci_high"]
    assert result["probability_improved"] == 1.0
    assert "not a posterior probability" in str(result["probability_improved_definition"])
    assert result["small_sample_warning"]
    assert result["power_guidance"] == paired_power_guidance([0.1, 0.2, 0.2])
    no_pairs = paired_bootstrap_difference({}, {}, samples=10, seed=11)
    assert no_pairs["power_guidance"]["available"] is False


def test_failure_penalized_series_and_summary_treat_failures_as_worst_bounded_score() -> None:
    completed = QueryEvaluation(
        query_id="q1",
        provider_id="p",
        status="completed",
        metrics={"ndcg@5": 0.8, "duplicate_rate@5": 0.0, "recall@5": None},
        relevant_ids=["a", "b"],
        retrieved_ids=["a"],
    )
    failed = QueryEvaluation(
        query_id="q2",
        provider_id="p",
        status="failed",
        relevant_ids=["a", "b", "c"],
        retrieved_ids=[],
    )
    no_positive_qrels = QueryEvaluation(
        query_id="q3",
        provider_id="p",
        status="failed",
        relevant_ids=[],
        graded_count=0,
        retrieved_ids=[],
    )
    assert failure_penalized_metric_series(
        [completed, failed], provider_id="p", metric_key="ndcg@5"
    ) == {"q1": 0.8, "q2": 0.0}
    assert failure_penalized_metric_series(
        [completed, failed], provider_id="p", metric_key="duplicate_rate@5"
    ) == {"q1": 0.0, "q2": 1.0}
    assert failure_penalized_metric_series(
        [completed, failed], provider_id="p", metric_key="recall@5"
    ) == {"q1": None, "q2": 0.0}
    assert failure_penalized_metric_series(
        [completed, failed, no_positive_qrels], provider_id="p", metric_key="ndcg@5"
    ) == {"q1": 0.8, "q2": 0.0, "q3": None}
    summary = summarize_provider(
        [completed, failed], provider_id="p", k=5, bootstrap_samples=20, seed=3
    )
    ndcg = summary["metrics"]["ndcg@5"]
    assert ndcg["value"] == pytest.approx(0.8)
    assert ndcg["n"] == 1
    assert ndcg["failure_penalized_mean"] == pytest.approx(0.4)
    assert ndcg["failure_penalized_n"] == 2
    assert ndcg["failure_penalized_failed_queries"] == 1
    duplicate = summary["metrics"]["duplicate_rate@5"]
    assert duplicate["failure_penalized_mean"] == pytest.approx(0.5)
    coverage = summary["metrics"]["coverage@5"]
    assert coverage["value"] == pytest.approx(0.5)
    assert coverage["failure_penalized_mean"] == pytest.approx(1 / 3)
    assert summary["queries_failed"] == 1 and summary["error_rate"] == pytest.approx(0.5)


def test_all_failure_metric_registry_keys_and_eligible_penalty_counts() -> None:
    eligible_a = QueryEvaluation(
        query_id="q1", provider_id="p", status="failed", relevant_ids=["a", "b"],
        rank_sensitive_allowed=True, retrieved_ids=[],
    )
    eligible_b = QueryEvaluation(
        query_id="q2", provider_id="p", status="failed", relevant_ids=["a"],
        rank_sensitive_allowed=True, retrieved_ids=[],
    )
    no_qrels = QueryEvaluation(
        query_id="q3", provider_id="p", status="failed", relevant_ids=[], graded_count=0,
        rank_sensitive_allowed=True, retrieved_ids=[],
    )
    summary = summarize_provider(
        [eligible_a, eligible_b, no_qrels], provider_id="p", k=5,
        bootstrap_samples=100, seed=3,
    )
    metrics = summary["metrics"]
    # A total outage still exposes every applicable registry metric@K.
    for base in ("precision", "recall", "capped_recall", "hit_rate", "mrr", "map", "ndcg", "r_precision"):
        assert f"{base}@5" in metrics
        assert metrics[f"{base}@5"]["value"] is None
    assert "duplicate_rate@5" in metrics and "missing_source_rate@5" in metrics
    recall = metrics["recall@5"]
    assert recall["value"] is None and recall["n"] == 0
    assert recall["failure_penalized_mean"] == 0.0
    assert recall["failure_penalized_n"] == 2
    assert recall["failure_penalized_failed_queries"] == 2
    assert recall["failure_penalized_ineligible_failed_queries"] == 1
    precision = metrics["precision@5"]
    assert precision["failure_penalized_mean"] == 0.0
    assert precision["failure_penalized_n"] == 3
    assert precision["failure_penalized_failed_queries"] == 3
    assert precision["failure_penalized_ineligible_failed_queries"] == 0


def test_unranked_failures_do_not_receive_rank_sensitive_penalties() -> None:
    unranked_completed = QueryEvaluation(
        query_id="q1", provider_id="p", status="completed",
        metrics={"mrr@5": None, "precision@5": 1.0}, relevant_ids=["a"],
        retrieved_ids=["a"], rank_sensitive_allowed=False,
    )
    unranked_failed = QueryEvaluation(
        query_id="q2", provider_id="p", status="failed", relevant_ids=["a", "b"],
        retrieved_ids=[], rank_sensitive_allowed=False,
    )
    assert failure_penalized_metric_series(
        [unranked_completed, unranked_failed], provider_id="p", metric_key="mrr@5"
    ) == {"q1": None, "q2": None}
    unranked_summary = summarize_provider(
        [unranked_completed, unranked_failed], provider_id="p", k=5,
        bootstrap_samples=100, seed=3,
    )
    mrr = unranked_summary["metrics"]["mrr@5"]
    assert mrr["value"] is None
    assert mrr["failure_penalized_mean"] is None
    assert mrr["failure_penalized_n"] == 0
    assert mrr["failure_penalized_failed_queries"] == 0
    # Set metrics remain defined and penalize the failed call normally.
    assert unranked_summary["metrics"]["precision@5"]["failure_penalized_n"] == 2

    ranked_completed = unranked_completed.model_copy(
        update={"rank_sensitive_allowed": True, "metrics": {"mrr@5": 1.0, "precision@5": 1.0}}
    )
    ranked_failed = unranked_failed.model_copy(update={"rank_sensitive_allowed": True})
    ranked_summary = summarize_provider(
        [ranked_completed, ranked_failed], provider_id="p", k=5,
        bootstrap_samples=100, seed=3,
    )
    ranked_mrr = ranked_summary["metrics"]["mrr@5"]
    assert ranked_mrr["failure_penalized_n"] == 2
    assert ranked_mrr["failure_penalized_mean"] == pytest.approx(0.5)
    assert ranked_mrr["failure_penalized_failed_queries"] == 1


def _tiny_bundle() -> DatasetBundle:
    return DatasetBundle(
        manifest=DatasetManifest(id="stat-tiny", version="1.0.0", name="Stats tiny"),
        documents=[
            Document(id="d0", title="Travel", text="travel expense policy reimbursement"),
            Document(id="d1", title="Security", text="security badge and visitor policy"),
        ],
        queries=[
            Query(id="q0", text="travel expense policy"),
            Query(id="q1", text="security visitor policy"),
        ],
        judgments=[
            RelevanceJudgment(query_id="q0", document_id="d0", grade=2),
            RelevanceJudgment(query_id="q1", document_id="d1", grade=2),
        ],
    )


def _config(bundle: DatasetBundle, name: str) -> RunConfig:
    return RunConfig(
        name=name,
        dataset_id=bundle.manifest.id,
        dataset_version=bundle.manifest.version,
        dataset_sha256=content_sha256(bundle),
        providers=[default_provider_config("local-bm25")],
        k=5,
        concurrency=1,
        max_retries=0,
        backoff_seconds=0.0,
        timeout_seconds=2.0,
        bootstrap_samples=250,
        seed=20260717,
    )


def test_compare_penalizes_one_sided_failure_and_gate_is_inconclusive(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    bundle = _tiny_bundle()
    workspace = Workspace(tmp_path / "workspace")
    workspace.initialize()
    DatasetStore(workspace).save(bundle)
    original_execute = LocalRetrievalProvider.execute

    with RunStore(workspace) as store:
        baseline = run_benchmark(
            store=store,
            workspace=workspace,
            bundle=bundle,
            config=_config(bundle, "Baseline"),
        )
        assert baseline["status"] == "completed"

        def fail_q1(self, query, *, limit, timeout_seconds):
            if query.id == "q1":
                raise ProviderRateLimitError("synthetic failure for ITT test", retry_after_seconds=0.0)
            return original_execute(self, query, limit=limit, timeout_seconds=timeout_seconds)

        monkeypatch.setattr(LocalRetrievalProvider, "execute", fail_q1)
        candidate = run_benchmark(
            store=store,
            workspace=workspace,
            bundle=bundle,
            config=_config(bundle, "Candidate with failure"),
        )
        assert candidate["status"] == "completed_with_errors"
        candidate_detail = build_run_detail(store, workspace, candidate["run_id"], include_queries=False)
        candidate_ndcg = candidate_detail["providers"][0]["metrics"]["ndcg@5"]
        assert candidate_ndcg["failure_penalized_mean"] == pytest.approx(0.5)
        assert candidate_ndcg["value"] == pytest.approx(1.0)

        comparison = compare_runs(
            store,
            workspace,
            left_run_id=baseline["run_id"],
            left_provider_id="local-bm25",
            right_run_id=candidate["run_id"],
            right_provider_id="local-bm25",
        )
        assert comparison["rankings_allowed"] is True
        assert comparison["status"] == "limited"
        checks = {check["id"]: check for check in comparison["checks"]}
        assert checks["same_query_set"]["passed"] is True
        assert checks["paired_failure_parity"]["passed"] is False
        assert checks["paired_failure_parity"]["impact"] == "discloses_paired_failures"
        ndcg = comparison["metrics"]["ndcg@5"]
        assert ndcg["n"] == 2  # failed q1 remains in the paired ITT series
        assert ndcg["left_mean"] == pytest.approx(1.0)
        assert ndcg["right_mean"] == pytest.approx(0.5)
        assert ndcg["difference"] == pytest.approx(-0.5)
        assert ndcg["failed_calls_penalized_right"] == 1
        assert ndcg["failed_calls_penalized_left"] == 0
        assert ndcg["p_value"] == pytest.approx(1.0)
        assert ndcg["p_value_holm"] is not None
        gate = regression_gate(comparison, "ndcg@5", 0.02)
        assert gate["decision"] == "inconclusive"
        assert gate["regressed"] is False
        assert gate["non_inferior"] is False


def test_partial_overlapping_runs_are_limited_and_do_not_allow_gate() -> None:
    bundle = _tiny_bundle()
    left = {"q0": 1.0}
    right = {"q0": 0.0, "q1": 0.0}
    # paired_bootstrap_difference only consumes the shared q0; compare_runs adds
    # the explicit same-query-set blocker that prevents gating on this subset.
    shared = paired_bootstrap_difference(left, right, samples=100, seed=1)
    assert shared["n"] == 1
    gate = regression_gate(
        {
            "status": "limited",
            "rankings_allowed": False,
            "metrics": {"ndcg@5": {**shared, "n": 1}},
        },
        "ndcg@5",
        0.02,
    )
    assert gate["decision"] == "not_evaluated"
    assert bundle.queries[0].id == "q0"


def test_paired_power_guidance_formula_and_degenerate_cases() -> None:
    from statistics import NormalDist

    result = paired_power_guidance([0.0, 0.1, 0.2], alpha=0.05, target_power=0.80)
    normal = NormalDist()
    z_alpha = normal.inv_cdf(0.975)
    z_power = normal.inv_cdf(0.80)
    assert result["available"] is True
    assert result["observed_n"] == 3
    assert result["observed_mean_difference"] == pytest.approx(0.1)
    assert result["observed_sd_difference"] == pytest.approx(0.1)
    assert result["observed_effect_dz"] == pytest.approx(1.0)
    assert result["mde_at_observed_n"] == pytest.approx((z_alpha + z_power) * 0.1 / 3**0.5)
    assert result["required_pairs_for_observed_effect"] == 8
    shift = 0.1 * 3**0.5 / 0.1
    assert result["achievable_power_at_observed_n"] == pytest.approx(
        1.0 - normal.cdf(z_alpha - shift) + normal.cdf(-z_alpha - shift)
    )

    too_short = paired_power_guidance([0.2])
    assert too_short["available"] is False and too_short["observed_n"] == 1
    constant = paired_power_guidance([0.1, 0.1])
    assert constant["available"] is False and "zero variance" in constant["reason"]
    zero_mean = paired_power_guidance([-0.1, 0.1])
    assert zero_mean["available"] is True and zero_mean["required_pairs_for_observed_effect"] is None
    with pytest.raises(ValueError, match="alpha"):
        paired_power_guidance([0.1, 0.2], alpha=0.0)
    with pytest.raises(ValueError, match="target_power"):
        paired_power_guidance([0.1, 0.2], target_power=1.0)


def test_paired_power_simulation_matches_analytic_and_is_reproducible() -> None:
    differences = [0.0, 0.1, 0.2, 0.3, 0.4]
    result = paired_power_simulation(
        differences, effects=[0.0, 0.2, 0.4], simulations=2000, seed=77, tolerance=0.05
    )
    assert result["available"] is True
    assert result["observed_n"] == 5 and result["n_pairs"] == 5
    assert [row["effect"] for row in result["effect_rows"]] == [0.0, 0.2, 0.4]
    assert all(row["within_tolerance"] for row in result["effect_rows"])
    low = result["effect_rows"][0]
    high = result["effect_rows"][-1]
    assert low["power_estimate"] < high["power_estimate"]
    assert low["power_ci_low"] <= low["power_estimate"] <= low["power_ci_high"]
    repeated = paired_power_simulation(
        differences, effects=[0.0, 0.2, 0.4], simulations=2000, seed=77, tolerance=0.05
    )
    assert repeated == result
    larger = paired_power_simulation(differences, n_pairs=20, effects=[0.2], simulations=1000, seed=77)
    assert larger["effect_rows"][0]["power_estimate"] > result["effect_rows"][1]["power_estimate"]


def test_paired_power_simulation_degenerate_and_invalid_inputs() -> None:
    unavailable = paired_power_simulation([0.1, 0.1])
    assert unavailable["available"] is False
    assert paired_power_simulation([0.1])["available"] is False
    with pytest.raises(ValueError):
        paired_power_simulation([0.1, 0.2], alpha=1.0)
    with pytest.raises(ValueError):
        paired_power_simulation([0.1, 0.2], simulations=1)
    with pytest.raises(ValueError):
        paired_power_simulation([0.1, 0.2], n_pairs=1)
    with pytest.raises(ValueError):
        paired_power_simulation([0.1, 0.2], effects=[])


def test_paired_tost_equivalence_reports_ci_and_rejects_or_accepts_declared_margin() -> None:
    equivalent = paired_tost_equivalence([0.01, -0.01, 0.0, 0.02, -0.02], margin=0.05)
    assert equivalent["available"] is True
    assert equivalent["equivalent"] is True
    assert equivalent["p_value"] < 0.05
    assert equivalent["ci_level"] == pytest.approx(0.9)
    assert -0.05 < equivalent["ci_low"] < equivalent["mean_difference"] < equivalent["ci_high"] < 0.05
    nonequivalent = paired_tost_equivalence([0.2, 0.3, 0.25, 0.15, 0.25], margin=0.05)
    assert nonequivalent["available"] is True and nonequivalent["equivalent"] is False
    assert nonequivalent["p_value"] > 0.05
    assert nonequivalent["ci_low"] > 0.05
    assert paired_tost_equivalence([0.1], margin=0.05)["available"] is False
    assert paired_tost_equivalence([0.1, 0.1], margin=0.05)["available"] is False
    with pytest.raises(ValueError):
        paired_tost_equivalence([0.1, 0.2], margin=0.0)
    with pytest.raises(ValueError):
        paired_tost_equivalence([0.1, 0.2], margin=0.05, alpha=0.5)


def test_clustered_bootstrap_keeps_cluster_pairs_and_reduces_to_ordinary_when_singletons() -> None:
    left = {"q1": 0.2, "q2": 0.4, "q3": 0.1, "q4": 0.7}
    right = {"q1": 0.3, "q2": 0.4, "q3": 0.5, "q4": 0.6}
    singleton = clustered_paired_bootstrap_difference(
        left, right, {key: key for key in left}, samples=200, seed=44
    )
    ordinary = paired_bootstrap_difference(left, right, samples=200, seed=44)
    assert singleton["available"] is True and singleton["clusters"] == 4
    assert singleton["ci_low"] == pytest.approx(ordinary["ci_low"])
    assert singleton["ci_high"] == pytest.approx(ordinary["ci_high"])
    clustered = clustered_paired_bootstrap_difference(
        left, right, {"q1": "topic-a", "q2": "topic-a", "q3": "topic-b", "q4": "topic-b"},
        samples=200, seed=44,
    )
    assert clustered["clusters"] == 2 and clustered["singleton_clusters"] == 0
    assert clustered["max_cluster_size"] == 2 and clustered["difference"] == pytest.approx(0.1)
    assert clustered["available"] is True and clustered["ci_low"] <= clustered["ci_high"]
    assert clustered["small_sample_warning"] is not None
    repeated = clustered_paired_bootstrap_difference(
        left, right, {"q1": "topic-a", "q2": "topic-a", "q3": "topic-b", "q4": "topic-b"},
        samples=200, seed=44,
    )
    assert repeated["ci_low"] == clustered["ci_low"] and repeated["ci_high"] == clustered["ci_high"]
    with pytest.raises(ValueError, match="Missing cluster label"):
        clustered_paired_bootstrap_difference(left, right, {"q1": "a"}, samples=10)
    single = clustered_paired_bootstrap_difference(
        {"q1": 0.2}, {"q1": 0.3}, {"q1": "only"}, samples=10
    )
    assert single["available"] is False and single["clusters"] == 1


def test_compare_runs_closes_capability_probe_providers(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    bundle = _tiny_bundle()
    workspace = Workspace(tmp_path / "workspace")
    workspace.initialize()
    DatasetStore(workspace).save(bundle)
    with RunStore(workspace) as store:
        baseline = run_benchmark(
            store=store, workspace=workspace, bundle=bundle, config=_config(bundle, "Baseline")
        )
        candidate = run_benchmark(
            store=store, workspace=workspace, bundle=bundle, config=_config(bundle, "Candidate")
        )
        closed: list[str] = []
        monkeypatch.setattr(
            LocalRetrievalProvider, "close", lambda self: closed.append(self.config.id)
        )
        compare_runs(
            store,
            workspace,
            left_run_id=baseline["run_id"],
            left_provider_id="local-bm25",
            right_run_id=candidate["run_id"],
            right_provider_id="local-bm25",
        )
        assert closed == ["local-bm25"] * 4  # two capability probes + two preflight comparability checks
