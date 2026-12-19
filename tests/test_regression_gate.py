from __future__ import annotations

import math

import pytest

from copilot_rag_benchmark.analysis import regression_gate
from copilot_rag_benchmark.errors import ConfigError


def _comparison(
    metrics: dict[str, dict],
    *,
    rankings_allowed: bool = True,
    status: str = "comparable",
) -> dict:
    return {"status": status, "rankings_allowed": rankings_allowed, "metrics": metrics, "samples": 1000}


def _metric(
    difference: float | None,
    ci_low: float | None,
    ci_high: float | None,
    *,
    n: int = 27,
) -> dict:
    return {"difference": difference, "ci_low": ci_low, "ci_high": ci_high, "n": n}


def test_higher_is_better_gate_requires_threshold_and_ci_below_zero() -> None:
    detected = regression_gate(
        _comparison({"ndcg@5": _metric(-0.05, -0.09, -0.01)}), "ndcg@5", 0.02
    )
    assert detected["decision"] == "regression_detected"
    assert detected["regressed"] is True
    assert detected["direction"] == "higher_is_better"
    assert detected["ci_high"] == -0.01
    assert "<= -max_drop" in detected["rule"]

    small_drop = regression_gate(
        _comparison({"ndcg@5": _metric(-0.01, -0.03, -0.005)}), "ndcg@5", 0.02
    )
    assert small_drop["decision"] == "inconclusive"
    assert small_drop["regressed"] is False
    assert small_drop["non_inferior"] is False

    tolerant = regression_gate(
        _comparison({"ndcg@5": _metric(-0.01, -0.015, -0.005)}), "ndcg@5", 0.02
    )
    assert tolerant["decision"] == "no_regression_detected"
    assert tolerant["regressed"] is False
    assert tolerant["non_inferior"] is True

    uncertain = regression_gate(
        _comparison({"ndcg@5": _metric(-0.05, -0.12, 0.0)}), "ndcg@5", 0.02
    )
    assert uncertain["decision"] == "inconclusive"
    assert uncertain["regressed"] is False
    assert uncertain["non_inferior"] is False


def test_lower_is_better_gate_treats_an_increase_as_regression() -> None:
    increased = regression_gate(
        _comparison({"duplicate_rate@5": _metric(0.04, 0.01, 0.07)}), "duplicate_rate@5", 0.02
    )
    assert increased["decision"] == "regression_detected"
    assert increased["regressed"] is True
    assert increased["direction"] == "lower_is_better"
    assert ">= max_drop" in increased["rule"]

    decreased = regression_gate(
        _comparison({"duplicate_rate@5": _metric(-0.04, -0.07, -0.01)}), "duplicate_rate@5", 0.02
    )
    assert decreased["decision"] == "no_regression_detected"
    assert decreased["regressed"] is False
    assert decreased["non_inferior"] is True

    uncertain = regression_gate(
        _comparison({"missing_source_rate@5": _metric(0.04, 0.0, 0.07)}), "missing_source_rate@5", 0.02
    )
    assert uncertain["decision"] == "inconclusive"
    assert uncertain["regressed"] is False
    assert uncertain["non_inferior"] is False

    tolerant = regression_gate(
        _comparison({"duplicate_rate@5": _metric(0.01, 0.0, 0.015)}), "duplicate_rate@5", 0.02
    )
    assert tolerant["decision"] == "no_regression_detected"
    assert tolerant["non_inferior"] is True


def test_gate_refuses_withheld_comparisons_missing_metrics_and_insufficient_evidence() -> None:
    withheld = regression_gate(
        _comparison(
            {"ndcg@5": _metric(-0.5, -0.8, -0.2)},
            rankings_allowed=False,
            status="not_comparable",
        ),
        "ndcg@5",
        0.02,
    )
    assert withheld["decision"] == "not_evaluated"
    assert withheld["regressed"] is False
    assert "withheld" in withheld["reason"]

    missing = regression_gate(_comparison({"ndcg@5": _metric(-0.05, -0.09, -0.01)}), "ndcg@10", 0.02)
    assert missing["decision"] == "not_evaluated"
    assert "not present on both sides" in missing["reason"]

    insufficient = regression_gate(
        _comparison({"ndcg@5": _metric(None, None, None, n=1)}), "ndcg@5", 0.02
    )
    assert insufficient["decision"] == "insufficient_evidence"
    assert insufficient["regressed"] is False
    assert "not evidence of no regression" in insufficient["reason"]
    assert insufficient["n"] == 1


@pytest.mark.parametrize("max_drop", [-0.01, 1.01, math.nan, math.inf, True, "0.02"])
def test_gate_rejects_invalid_or_non_finite_tolerances(max_drop: object) -> None:
    with pytest.raises(ConfigError, match="max_drop"):
        regression_gate(_comparison({"ndcg@5": _metric(-0.05, -0.09, -0.01)}), "ndcg@5", max_drop)  # type: ignore[arg-type]


def test_one_draw_never_decides_even_when_interval_excludes_zero() -> None:
    # Paired changes -1 and +0.5 (difference -0.25, tolerance .02). A single
    # bootstrap draw could be either entirely negative or entirely positive.
    for low, high in ((0.5, 0.5), (-1.0, -1.0)):
        comparison = _comparison({"ndcg@5": _metric(-0.25, low, high)})
        comparison["samples"] = 1
        gate = regression_gate(comparison, "ndcg@5", 0.02)
        assert gate["decision"] == "insufficient_evidence"
        assert gate["regressed"] is False
        assert gate["effective_bootstrap_samples"] == 1
        assert gate["required_bootstrap_samples"] == 100
        assert "below the documented minimum" in gate["reason"]


def test_gate_requires_documented_draw_minimum_at_boundary() -> None:
    below = _comparison({"ndcg@5": _metric(-0.25, -0.5, -0.2)})
    below["samples"] = 99
    assert regression_gate(below, "ndcg@5", 0.02)["decision"] == "insufficient_evidence"
    boundary = _comparison({"ndcg@5": _metric(-0.25, -0.5, -0.2)})
    boundary["samples"] = 100
    assert regression_gate(boundary, "ndcg@5", 0.02)["decision"] == "regression_detected"
