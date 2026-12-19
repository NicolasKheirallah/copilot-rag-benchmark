"""Uncalibrated judge uncertainty: seeded agreement bootstrap intervals and honest labels."""

from __future__ import annotations

from copilot_rag_benchmark.llm_judge import summarize_judge_evaluations


def _result(faithfulness: float, claim_agreement: float, relevance_agreement: float, kappa: float) -> dict:
    return {
        "status": "answered",
        "metrics": {"faithfulness": faithfulness, "answer_relevance": 0.5},
        "agreement": {
            "claim_verdict_agreement": claim_agreement,
            "answer_relevance_ordinal_agreement": relevance_agreement,
            "claim_verdict_fleiss_kappa": kappa,
        },
        "repeats": [], "repeats_valid": 2, "repeats_failed": 0,
    }


def test_judge_agreement_intervals_are_seeded_and_explicitly_uncalibrated() -> None:
    results = [
        _result(0.2, 0.5, 0.5, 0.2),
        _result(0.8, 1.0, 1.0, 0.6),
        _result(0.5, 1.0, 0.5, 0.6),
    ]
    first = summarize_judge_evaluations(results, bootstrap_samples=100, seed=7)
    assert first == summarize_judge_evaluations(results, bootstrap_samples=100, seed=7)
    agreement = first["agreement"]
    for key in (
        "claim_verdict_agreement_ci",
        "answer_relevance_ordinal_agreement_ci",
        "claim_verdict_fleiss_kappa_ci",
    ):
        interval = agreement[key]
        assert interval["n"] == 3
        assert interval["ci_low"] <= interval["mean"] <= interval["ci_high"]
    assert agreement["claim_verdict_agreement_ci"]["ci_low"] <= 0.5 <= agreement["claim_verdict_agreement_ci"]["ci_high"]
    uncertainty = agreement["uncertainty"]
    assert uncertainty["calibrated_confidence_or_probability"] is False
    assert uncertainty["human_calibration_performed"] is False
    assert uncertainty["small_sample_warning"] is True
    assert "not probability of truth" in uncertainty["note"]
    assert first["metrics"]["faithfulness"]["ci_low"] is not None


def test_single_answer_agreement_interval_undefined_not_fabricated() -> None:
    summary = summarize_judge_evaluations([_result(0.5, 0.5, 0.5, 0.4)], bootstrap_samples=100)
    agreement = summary["agreement"]
    assert agreement["claim_verdict_agreement_ci"] == {
        "mean": 0.5, "ci_low": None, "ci_high": None, "n": 1,
    }
    assert agreement["uncertainty"]["small_sample_warning"] is True
    assert summarize_judge_evaluations([])["agreement"]["uncertainty"]["method"]
