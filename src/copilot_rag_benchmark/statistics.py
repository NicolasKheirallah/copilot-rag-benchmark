"""Query-level aggregation, bootstrap uncertainty, and paired comparisons.

All intervals are percentile bootstrap intervals over queries, with a seeded
PRNG stored in the run configuration. They quantify sampling variability over
this benchmark's queries; they do not cover dataset-construction bias,
annotation error, provider drift, or other non-sampling uncertainty.
"""

from __future__ import annotations

import random
from collections.abc import Iterable, Mapping, Sequence
from typing import Any

from .metrics import METRIC_DEFINITIONS, micro_coverage
from .models import QueryEvaluation


def _quantile(values: Sequence[float], probability: float) -> float:
    if not values:
        raise ValueError("cannot take a quantile of an empty sample")
    if len(values) == 1:
        return float(values[0])
    position = (len(values) - 1) * probability
    lower_index = int(position)
    upper_index = min(lower_index + 1, len(values) - 1)
    fraction = position - lower_index
    return float(values[lower_index] + (values[upper_index] - values[lower_index]) * fraction)


def bootstrap_mean_ci(
    values: Sequence[float],
    *,
    samples: int = 1000,
    seed: int = 20260717,
    confidence: float = 0.95,
) -> dict[str, float | int | None]:
    cleaned = [float(value) for value in values]
    n = len(cleaned)
    if n == 0:
        return {"mean": None, "ci_low": None, "ci_high": None, "n": 0}
    mean = sum(cleaned) / n
    if n < 2 or samples <= 0:
        return {"mean": mean, "ci_low": None, "ci_high": None, "n": n}
    rng = random.Random(seed)
    resampled_means: list[float] = []
    for _ in range(samples):
        total = 0.0
        for _ in range(n):
            total += cleaned[rng.randrange(n)]
        resampled_means.append(total / n)
    alpha = (1.0 - confidence) / 2.0
    return {
        "mean": mean,
        "ci_low": _quantile(sorted(resampled_means), alpha),
        "ci_high": _quantile(sorted(resampled_means), 1.0 - alpha),
        "n": n,
    }


def paired_bootstrap_difference(
    left: Mapping[str, float],
    right: Mapping[str, float],
    *,
    samples: int = 1000,
    seed: int = 20260717,
    confidence: float = 0.95,
) -> dict[str, float | int | None]:
    """Bootstrap right - left over queries present with a defined metric on both sides."""

    shared = sorted(key for key in left.keys() & right.keys() if left[key] is not None and right[key] is not None)
    left_values = [float(left[key]) for key in shared]
    right_values = [float(right[key]) for key in shared]
    n = len(shared)
    if n == 0:
        return {
            "left_mean": None,
            "right_mean": None,
            "difference": None,
            "ci_low": None,
            "ci_high": None,
            "probability_improved": None,
            "n": 0,
        }
    differences = [b - a for a, b in zip(left_values, right_values, strict=True)]
    left_mean = sum(left_values) / n
    right_mean = sum(right_values) / n
    difference = sum(differences) / n
    if n < 2 or samples <= 0:
        return {
            "left_mean": left_mean,
            "right_mean": right_mean,
            "difference": difference,
            "ci_low": None,
            "ci_high": None,
            "probability_improved": None,
            "n": n,
        }
    rng = random.Random(seed)
    resampled_differences: list[float] = []
    for _ in range(samples):
        total = 0.0
        for _ in range(n):
            total += differences[rng.randrange(n)]
        resampled_differences.append(total / n)
    sorted_differences = sorted(resampled_differences)
    alpha = (1.0 - confidence) / 2.0
    improved = sum(1 for value in sorted_differences if value > 0.0) / samples
    return {
        "left_mean": left_mean,
        "right_mean": right_mean,
        "difference": difference,
        "ci_low": _quantile(sorted_differences, alpha),
        "ci_high": _quantile(sorted_differences, 1.0 - alpha),
        "probability_improved": improved,
        "n": n,
    }


def percentile(values: Sequence[float], probability: float) -> float | None:
    if not values:
        return None
    return _quantile(sorted(float(value) for value in values), probability)


def latency_summary(values: Iterable[float]) -> dict[str, float | int | None]:
    cleaned = [float(value) for value in values if value is not None]
    return {
        "n": len(cleaned),
        "mean_ms": (sum(cleaned) / len(cleaned)) if cleaned else None,
        "p50_ms": percentile(cleaned, 0.50),
        "p95_ms": percentile(cleaned, 0.95),
        "min_ms": min(cleaned) if cleaned else None,
        "max_ms": max(cleaned) if cleaned else None,
    }


def summarize_provider(
    evaluations: Sequence[QueryEvaluation],
    *,
    provider_id: str,
    k: int,
    bootstrap_samples: int,
    seed: int,
) -> dict[str, Any]:
    """Aggregate per-query evaluations into macro metrics plus explicit diagnostics."""

    mine = [evaluation for evaluation in evaluations if evaluation.provider_id == provider_id]
    completed = [evaluation for evaluation in mine if evaluation.status == "completed"]
    failed = [evaluation for evaluation in mine if evaluation.status == "failed"]
    metric_keys = sorted(
        {key for evaluation in completed for key in evaluation.metrics},
        key=lambda name: (
            ["precision", "recall", "hit_rate", "mrr", "map", "ndcg", "duplicate_rate", "missing_source_rate"].index(
                name.split("@", 1)[0]
            )
            if name.split("@", 1)[0]
            in {"precision", "recall", "hit_rate", "mrr", "map", "ndcg", "duplicate_rate", "missing_source_rate"}
            else 99,
            name,
        ),
    )
    metric_summaries: dict[str, dict[str, Any]] = {}
    for key in metric_keys:
        base = key.split("@", 1)[0]
        values = [evaluation.metrics.get(key) for evaluation in completed]
        numeric = [float(value) for value in values if value is not None]
        summary = bootstrap_mean_ci(
            numeric,
            samples=bootstrap_samples,
            seed=seed + sum(ord(char) for char in f"{provider_id}:{key}"),
        )
        summary.update(
            {
                "key": key,
                "name": base,
                "value": summary["mean"],
                "unit": "0–1",
                "definition": METRIC_DEFINITIONS.get(base, ""),
                "missing": len(completed) - len(numeric),
                "higher_is_better": base
                not in {"duplicate_rate", "missing_source_rate"},
            }
        )
        metric_summaries[key] = summary

    coverage = micro_coverage(completed)
    metric_summaries[f"coverage@{k}"] = {
        "key": f"coverage@{k}",
        "name": "coverage",
        "value": coverage,
        "mean": coverage,
        "ci_low": None,
        "ci_high": None,
        "n": len(completed),
        "missing": 0,
        "unit": "0–1",
        "definition": METRIC_DEFINITIONS["coverage"],
        "higher_is_better": True,
        "micro": True,
    }

    attempts = len(mine)
    latencies = [evaluation.latency_ms for evaluation in completed if evaluation.latency_ms is not None]
    return {
        "provider_id": provider_id,
        "k": k,
        "queries_attempted": attempts,
        "queries_completed": len(completed),
        "queries_failed": len(failed),
        "error_rate": (len(failed) / attempts) if attempts else None,
        "metrics": metric_summaries,
        "latency": latency_summary(latencies),
        "counts": {
            "returned_hits": sum(e.retrieved_count for e in completed),
            "mapped_hits": sum(e.mapped_count for e in completed),
            "unjudged_top_k_hits": sum(e.unjudged_count for e in completed),
            "failed_queries": len(failed),
        },
    }


def query_metric_series(
    evaluations: Sequence[QueryEvaluation],
    *,
    provider_id: str,
    metric_key: str,
) -> dict[str, float | None]:
    return {
        evaluation.query_id: evaluation.metrics.get(metric_key)
        for evaluation in evaluations
        if evaluation.provider_id == provider_id and evaluation.status == "completed"
    }


def compare_query_metric_series(
    evaluations: Sequence[QueryEvaluation],
    *,
    left_provider: str,
    right_provider: str,
    metric_key: str,
    bootstrap_samples: int,
    seed: int,
) -> dict[str, Any]:
    left = query_metric_series(evaluations, provider_id=left_provider, metric_key=metric_key)
    right = query_metric_series(evaluations, provider_id=right_provider, metric_key=metric_key)
    result = paired_bootstrap_difference(
        left,
        right,
        samples=bootstrap_samples,
        seed=seed + sum(ord(char) for char in f"{left_provider}:{right_provider}:{metric_key}"),
    )
    result.update(
        {
            "metric_key": metric_key,
            "left_provider": left_provider,
            "right_provider": right_provider,
            "unit": "0–1",
            "direction": "right_minus_left",
        }
    )
    return result


def compare_provider_metrics(
    evaluations: Sequence[QueryEvaluation],
    *,
    left_provider: str,
    right_provider: str,
    metric_keys: Sequence[str],
    bootstrap_samples: int,
    seed: int,
) -> dict[str, Any]:
    return {
        key: compare_query_metric_series(
            evaluations,
            left_provider=left_provider,
            right_provider=right_provider,
            metric_key=key,
            bootstrap_samples=bootstrap_samples,
            seed=seed,
        )
        for key in metric_keys
    }
