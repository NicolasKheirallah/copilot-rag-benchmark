"""Query-level aggregation, bootstrap uncertainty, and paired comparisons.

All intervals are percentile bootstrap intervals over queries, with a seeded
PRNG stored in the run configuration. They quantify sampling variability over
this benchmark's queries; they do not cover dataset-construction bias,
annotation error, provider drift, or other non-sampling uncertainty.
"""

from __future__ import annotations

import math
import random
from collections.abc import Iterable, Mapping, Sequence
from statistics import NormalDist
from typing import Any

from .metrics import (
    LOWER_IS_BETTER_METRIC_BASES,
    METRIC_DEFINITIONS,
    RANK_SENSITIVE_METRIC_BASES,
    RETRIEVAL_METRIC_NAMES,
    micro_coverage,
)
from .models import QueryEvaluation

# A decision gate must not rely on a handful of resamples: one or two draws
# can make a single observed difference look artificially conclusive.
MIN_BOOTSTRAP_SAMPLES_FOR_DECISION = 100


def _finite_float(value: float) -> float:
    cleaned = float(value)
    if not math.isfinite(cleaned):
        raise ValueError("statistical inputs must be finite numbers")
    return cleaned


def _small_sample_warning(n: int) -> str | None:
    if n < 30:
        return (
            f"Small sample (n={n}): percentile bootstrap intervals and randomization "
            "tests are low-resolution and may be unstable; do not treat a non-significant "
            "result as evidence of equivalence."
        )
    return None


_RELEVANCE_ELIGIBLE_BASES = frozenset({"recall", "capped_recall", "hit_rate", "mrr", "map", "coverage", "r_precision"})


def _failure_is_eligible(evaluation: QueryEvaluation, base: str) -> bool:
    """Whether a failed call belongs in a metric's failure-penalized denominator.

    Structurally undefined metrics are excluded for completed calls; failed
    calls must follow the same eligibility rule instead of turning an
    unanswerable/no-positive-qrel query into an artificial zero.
    """

    relevant_count = max(evaluation.relevant_count, len(evaluation.relevant_ids))
    if base in RANK_SENSITIVE_METRIC_BASES and evaluation.rank_sensitive_allowed is False:
        return False
    if base in LOWER_IS_BETTER_METRIC_BASES or base == "precision":
        return True
    if base in _RELEVANCE_ELIGIBLE_BASES:
        return relevant_count > 0
    if base == "ndcg":
        if evaluation.graded_count is not None:
            return evaluation.graded_count > 0
        # Older checkpoint compatibility: thresholded relevance is the best
        # available eligibility signal when graded_count was not recorded.
        return relevant_count > 0
    return True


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
    if not 0.0 < confidence < 1.0:
        raise ValueError("confidence must be between 0 and 1")
    cleaned = [_finite_float(value) for value in values]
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


def paired_sign_flip_test(
    differences: Sequence[float],
    *,
    samples: int = 2000,
    seed: int = 20260717,
) -> dict[str, float | int | str | None]:
    """Two-sided paired sign-flip randomization test of a zero mean difference.

    The exact permutation distribution is enumerated for at most 14 non-zero
    paired differences. Larger samples use a seeded Monte Carlo approximation
    with the plus-one correction. This tests a symmetric-null mean shift; it
    assumes exchangeable paired differences under the null and is not a test of
    practical significance or provider superiority.
    """

    cleaned = [_finite_float(value) for value in differences]
    nonzero = [value for value in cleaned if value != 0.0]
    n_effective = len(nonzero)
    if n_effective == 0:
        return {
            "p_value": 1.0,
            "method": "paired sign-flip (all differences are zero)",
            "effective_n": 0,
        }
    observed = abs(sum(nonzero) / n_effective)
    tolerance = 1e-12
    if n_effective <= 14:
        permutations = 1 << n_effective
        exceed = 0
        for mask in range(permutations):
            total = 0.0
            for index, value in enumerate(nonzero):
                total += value if (mask >> index) & 1 else -value
            if abs(total / n_effective) >= observed - tolerance:
                exceed += 1
        return {
            "p_value": exceed / permutations,
            "method": f"exact two-sided paired sign-flip ({permutations} sign patterns)",
            "effective_n": n_effective,
        }
    draws = max(2000, int(samples))
    rng = random.Random(seed)
    exceed = 0
    for _ in range(draws):
        total = 0.0
        for value in nonzero:
            total += value if rng.getrandbits(1) else -value
        if abs(total / n_effective) >= observed - tolerance:
            exceed += 1
    return {
        "p_value": (exceed + 1) / (draws + 1),
        "method": f"two-sided paired sign-flip Monte Carlo ({draws} draws, plus-one correction)",
        "effective_n": n_effective,
    }


def paired_effect_size_cohens_dz(differences: Sequence[float]) -> float | None:
    """Signed Cohen's d_z for paired differences: mean(diff) / sd(diff).

    Returns ``None`` for fewer than two differences or a zero standard
    deviation; a standardized effect size is undefined in those cases.
    """

    cleaned = [_finite_float(value) for value in differences]
    n = len(cleaned)
    if n < 2:
        return None
    mean = sum(cleaned) / n
    variance = sum((value - mean) ** 2 for value in cleaned) / (n - 1)
    if variance <= 1e-24:
        return None
    return mean / math.sqrt(variance)


def paired_power_guidance(
    differences: Sequence[float], *, alpha: float = 0.05, target_power: float = 0.80
) -> dict[str, Any]:
    """Approximate two-sided paired mean-difference MDE / sample-size planning.

    This is a normal-approximation planning aid, not a significance test or a
    guarantee. It treats the observed per-query differences as a plausible
    effect/variance model, ignores multiplicity, clustering and non-normality,
    and uses the two-sided z critical value with the standard normal quantile
    for the requested power. For a true mean difference delta, sd sigma and n
    pairs: MDE = (z_(1-alpha/2) + z_target_power) * sigma / sqrt(n).
    """

    if not 0.0 < alpha < 1.0:
        raise ValueError("alpha must be strictly between 0 and 1")
    if not 0.0 < target_power < 1.0:
        raise ValueError("target_power must be strictly between 0 and 1")
    cleaned = [_finite_float(value) for value in differences]
    n = len(cleaned)
    base: dict[str, Any] = {
        "method": "normal-approximation paired mean-difference planning (two-sided)",
        "alpha": alpha,
        "target_power": target_power,
        "observed_n": n,
        "assumptions": (
            "Treats observed per-query differences as the effect/variance model; ignores "
            "multiplicity, clustering and non-normality. Planning aid only; not a significance test."
        ),
    }
    if n < 2:
        return {**base, "available": False, "reason": "At least two paired differences are required."}
    mean = sum(cleaned) / n
    variance = sum((value - mean) ** 2 for value in cleaned) / (n - 1)
    sd = math.sqrt(variance)
    if sd <= 1e-15:
        return {
            **base,
            "available": False,
            "reason": "Observed paired differences have zero variance; the normal approximation is undefined.",
            "observed_mean_difference": mean,
            "observed_sd_difference": 0.0,
        }
    normal = NormalDist()
    z_alpha = normal.inv_cdf(1.0 - alpha / 2.0)
    z_power = normal.inv_cdf(target_power)
    shift = abs(mean) * math.sqrt(n) / sd
    power_at_observed = 1.0 - normal.cdf(z_alpha - shift) + normal.cdf(-z_alpha - shift)
    required: int | None = None
    if abs(mean) > 1e-15:
        required = max(2, math.ceil(((z_alpha + z_power) * sd / abs(mean)) ** 2))
    return {
        **base,
        "available": True,
        "observed_mean_difference": mean,
        "observed_sd_difference": sd,
        "observed_effect_dz": mean / sd,
        "mde_at_observed_n": (z_alpha + z_power) * sd / math.sqrt(n),
        "required_pairs_for_observed_effect": required,
        "achievable_power_at_observed_n": power_at_observed,
    }


def paired_power_simulation(
    differences: Sequence[float],
    *,
    n_pairs: int | None = None,
    effects: Sequence[float] | None = None,
    alpha: float = 0.05,
    simulations: int = 1000,
    seed: int = 0,
    tolerance: float = 0.05,
) -> dict[str, Any]:
    """Seeded Monte Carlo power planning over a paired mean-difference grid.

    Uses the observed paired SD but treats the effect grid as hypothesised
    mean differences. Samples are normal: sample_mean ~ N(effect, sd^2/n), and
    two-sided rejection is |sample_mean| > z_(1-alpha/2) * sd/sqrt(n). This
    checks the closed-form normal planning approximation; it is not a test, a
    guarantee, or a substitute for simulation over the actual data distribution.
    """
    if not 0.0 < alpha < 1.0:
        raise ValueError("alpha must be strictly between 0 and 1")
    if not 0.0 < tolerance <= 1.0:
        raise ValueError("tolerance must be in (0, 1]")
    if isinstance(simulations, bool) or not isinstance(simulations, int) or simulations < 2:
        raise ValueError("simulations must be an integer of at least 2")
    cleaned = [_finite_float(value) for value in differences]
    observed_n = len(cleaned)
    n = observed_n if n_pairs is None else n_pairs
    base: dict[str, Any] = {
        "method": "seeded Monte Carlo paired mean-difference power planning (normal model, two-sided)",
        "alpha": alpha,
        "simulations": simulations,
        "seed": seed,
        "tolerance": tolerance,
        "observed_n": observed_n,
        "n_pairs": n,
        "assumptions": (
            "Normal-sample mean model using the observed paired SD and a hypothesised effect grid; "
            "ignores multiplicity, clustering and non-normality. Planning aid only; not a significance test."
        ),
    }
    if observed_n < 2:
        return {**base, "available": False, "reason": "At least two observed paired differences are required."}
    if isinstance(n, bool) or not isinstance(n, int) or n < 2:
        raise ValueError("n_pairs must be an integer of at least 2")
    mean = sum(cleaned) / observed_n
    sd = math.sqrt(sum((value - mean) ** 2 for value in cleaned) / (observed_n - 1))
    if sd <= 1e-15:
        return {**base, "available": False, "reason": "Observed paired differences have zero variance."}
    effect_values = [abs(_finite_float(value)) for value in (effects if effects is not None else [mean])]
    if not effect_values:
        raise ValueError("effects must include at least one value")
    z_alpha = NormalDist().inv_cdf(1.0 - alpha / 2.0)
    threshold = z_alpha * sd / math.sqrt(n)
    rng = random.Random(seed)
    z_ci = NormalDist().inv_cdf(0.975)
    rows = []
    for effect in effect_values:
        hits = sum(1 for _ in range(simulations) if abs(rng.gauss(effect, sd / math.sqrt(n))) > threshold)
        p = hits / simulations
        denom = 1.0 + z_ci * z_ci / simulations
        centre = (p + z_ci * z_ci / (2 * simulations)) / denom
        half = z_ci / denom * math.sqrt(p * (1 - p) / simulations + z_ci * z_ci / (4 * simulations * simulations))
        shift = effect / (sd / math.sqrt(n))
        analytic = 1.0 - NormalDist().cdf(z_alpha - shift) + NormalDist().cdf(-z_alpha - shift)
        rows.append(
            {
                "effect": effect,
                "power_estimate": p,
                "monte_carlo_standard_error": math.sqrt(p * (1 - p) / simulations),
                "power_ci_low": max(0.0, centre - half),
                "power_ci_high": min(1.0, centre + half),
                "analytic_power": analytic,
                "within_tolerance": abs(p - analytic) <= tolerance,
            }
        )
    return {**base, "available": True, "observed_mean_difference": mean, "observed_sd_difference": sd, "effect_rows": rows}


def paired_tost_equivalence(
    differences: Sequence[float], *, margin: float, alpha: float = 0.05
) -> dict[str, Any]:
    """Two one-sided normal-approximation tests (TOST) for a paired mean difference.

    The caller must pre-register ``margin`` in the metric's original units. The
    TOST rejects both |mean| >= margin nulls when the 1-2*alpha normal CI lies
    entirely inside (-margin, margin). This is an approximate equivalence
    statement about this sample's mean, not proof of practical equivalence and
    not a claim about future runs or provider populations.
    """
    margin = _finite_float(margin)
    if margin <= 0:
        raise ValueError("margin must be a positive finite number")
    if not 0.0 < alpha < 0.5:
        raise ValueError("alpha must be strictly between 0 and 0.5")
    cleaned = [_finite_float(value) for value in differences]
    n = len(cleaned)
    base: dict[str, Any] = {
        "method": "two one-sided normal-approximation tests (TOST) for paired mean difference",
        "margin": margin,
        "alpha": alpha,
        "n": n,
        "assumptions": (
            "Caller-declared equivalence margin in original metric units; normal approximation of the paired "
            "mean difference using observed sample SD. Assumes an unbiased symmetric sampling model, ignores "
            "multiplicity, clustering and non-normality. Equivalence is about this sample mean only; not proof "
            "of practical equivalence, future stability or provider population equivalence."
        ),
    }
    if n < 2:
        return {**base, "available": False, "reason": "At least two paired differences are required."}
    mean = sum(cleaned) / n
    sd = math.sqrt(sum((value - mean) ** 2 for value in cleaned) / (n - 1))
    if sd <= 1e-15:
        return {
            **base,
            "available": False,
            "reason": "Observed paired differences have zero variance; the normal-approximation TOST is undefined.",
            "mean_difference": mean,
            "sd_difference": 0.0,
        }
    se = sd / math.sqrt(n)
    z = NormalDist().inv_cdf(1.0 - alpha)
    lower_p = 1.0 - NormalDist().cdf((mean + margin) / se)
    upper_p = NormalDist().cdf((mean - margin) / se)
    tost_p = max(lower_p, upper_p)
    ci_low, ci_high = mean - z * se, mean + z * se
    return {
        **base,
        "available": True,
        "mean_difference": mean,
        "sd_difference": sd,
        "standard_error": se,
        "ci_low": ci_low,
        "ci_high": ci_high,
        "ci_level": 1.0 - 2.0 * alpha,
        "p_value_lower": lower_p,
        "p_value_upper": upper_p,
        "p_value": tost_p,
        "equivalent": ci_low > -margin and ci_high < margin,
    }


def holm_adjust_p_values(p_values: Mapping[str, float | None]) -> dict[str, float | None]:
    """Holm-Bonferroni adjusted p-values for the family of defined tests."""

    defined: list[tuple[str, float]] = []
    for key, raw in p_values.items():
        if raw is None:
            continue
        value = _finite_float(raw)
        if not 0.0 <= value <= 1.0:
            raise ValueError("p-values must be between 0 and 1")
        defined.append((key, value))
    defined.sort(key=lambda pair: (pair[1], pair[0]))
    family_size = len(defined)
    adjusted: dict[str, float | None] = {key: None for key in p_values}
    running_max = 0.0
    for rank, (key, value) in enumerate(defined, start=1):
        candidate = min(1.0, (family_size - rank + 1) * value)
        running_max = max(running_max, candidate)
        adjusted[key] = running_max
    return adjusted


def paired_bootstrap_difference(
    left: Mapping[str, float],
    right: Mapping[str, float],
    *,
    samples: int = 1000,
    seed: int = 20260717,
    confidence: float = 0.95,
) -> dict[str, float | int | None]:
    """Paired right-minus-left bootstrap, randomization test, and effect size.

    ``probability_improved`` is retained for API compatibility. It is the
    fraction of bootstrap resamples whose mean difference is positive, not a
    posterior probability or a significance test.
    """

    shared = sorted(key for key in left.keys() & right.keys() if left[key] is not None and right[key] is not None)
    left_values = [_finite_float(left[key]) for key in shared]
    right_values = [_finite_float(right[key]) for key in shared]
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
            "bootstrap_samples": samples,
            "p_value": None,
            "p_value_method": None,
            "effect_size_cohens_dz": None,
            "power_guidance": paired_power_guidance([]),
            "small_sample_warning": "No paired observations with a defined metric on both sides.",
            "ci_method": "paired percentile bootstrap (not computed: n=0)",
            "probability_improved_definition": (
                "Fraction of paired bootstrap resamples with a positive mean difference; "
                "descriptive only, not a posterior probability or significance test."
            ),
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
            "bootstrap_samples": samples,
            "p_value": None,
            "p_value_method": None,
            "effect_size_cohens_dz": None,
            "power_guidance": paired_power_guidance(differences),
            "small_sample_warning": _small_sample_warning(n),
            "ci_method": "paired percentile bootstrap (not computed: n<2 or samples<=0)",
            "probability_improved_definition": (
                "Fraction of paired bootstrap resamples with a positive mean difference; "
                "descriptive only, not a posterior probability or significance test."
            ),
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
    sign_flip = paired_sign_flip_test(differences, samples=samples, seed=seed + 104729)
    return {
        "left_mean": left_mean,
        "right_mean": right_mean,
        "difference": difference,
        "ci_low": _quantile(sorted_differences, alpha),
        "ci_high": _quantile(sorted_differences, 1.0 - alpha),
        "probability_improved": improved,
        "n": n,
        "bootstrap_samples": samples,
        "p_value": sign_flip["p_value"],
        "p_value_method": sign_flip["method"],
        "effect_size_cohens_dz": paired_effect_size_cohens_dz(differences),
        "power_guidance": paired_power_guidance(differences),
        "small_sample_warning": _small_sample_warning(n),
        "ci_method": "paired percentile bootstrap over query-level differences",
        "probability_improved_definition": (
            "Fraction of paired bootstrap resamples with a positive mean difference; "
            "descriptive only, not a posterior probability or significance test."
        ),
    }


def clustered_paired_bootstrap_difference(
    left: Mapping[str, float],
    right: Mapping[str, float],
    clusters: Mapping[str, object],
    *,
    samples: int = 1000,
    seed: int = 20260717,
    confidence: float = 0.95,
) -> dict[str, Any]:
    """Paired cluster percentile bootstrap for right-minus-left mean differences.

    The caller supplies an exchangeable cluster label per query (for example a
    topic category). Whole clusters are resampled with replacement and all
    paired queries in a sampled cluster are retained. This addresses within-
    cluster dependence descriptively; it is not a significance test and a
    small number of clusters remains low resolution.
    """
    shared = sorted(
        key for key in left.keys() & right.keys() if left[key] is not None and right[key] is not None
    )
    differences = {key: _finite_float(right[key]) - _finite_float(left[key]) for key in shared}
    missing = [key for key in shared if key not in clusters]
    if missing:
        raise ValueError(f"Missing cluster label for paired query id(s): {missing[:5]}")
    grouped: dict[str, list[float]] = {}
    for key in shared:
        grouped.setdefault(str(clusters[key]), []).append(differences[key])
    labels = sorted(grouped)
    n = len(shared)
    base: dict[str, Any] = {
        "n": n,
        "clusters": len(labels),
        "left_mean": (sum(_finite_float(left[key]) for key in shared) / n) if n else None,
        "right_mean": (sum(_finite_float(right[key]) for key in shared) / n) if n else None,
        "difference": (sum(differences.values()) / n) if n else None,
        "ci_low": None,
        "ci_high": None,
        "probability_improved": None,
        "max_cluster_size": max((len(grouped[label]) for label in labels), default=0),
        "singleton_clusters": sum(1 for label in labels if len(grouped[label]) == 1),
        "ci_method": "cluster percentile bootstrap (resample clusters with replacement; retain all paired queries in sampled cluster)",
        "assumptions": (
            "Caller-supplied cluster labels; clusters are exchangeable and independent, observations within a "
            "cluster may be dependent. Resampling clusters reflects that dependence but does not identify "
            "clusters, justify labels, or measure between-cluster variation in cluster definitions."
        ),
        "probability_improved_definition": (
            "Fraction of cluster-bootstrap resamples with positive mean paired difference; descriptive only, "
            "not a posterior probability or significance test."
        ),
    }
    if n == 0:
        return {**base, "available": False, "small_sample_warning": "No paired observations with a defined metric on both sides."}
    if len(labels) < 2 or samples <= 0:
        return {
            **base,
            "available": False,
            "small_sample_warning": (
                "Cluster bootstrap requires at least two cluster labels and positive resample count; "
                "the ordinary query bootstrap is not independence-valid when clusters are real."
            ),
        }
    rng = random.Random(seed)
    resampled: list[float] = []
    for _ in range(samples):
        total = 0.0
        count = 0
        for _ in range(len(labels)):
            label = labels[rng.randrange(len(labels))]
            values = grouped[label]
            total += sum(values)
            count += len(values)
        resampled.append(total / count)
    sorted_resampled = sorted(resampled)
    alpha = (1.0 - confidence) / 2.0
    probability = sum(1 for value in sorted_resampled if value > 0.0) / samples
    warning = (
        f"Only {len(labels)} cluster(s): cluster-bootstrap intervals are low resolution and may be unstable; "
        "do not treat a non-significant or narrow result as equivalence."
        if len(labels) < 8
        else None
    )
    return {
        **base,
        "available": True,
        "ci_low": _quantile(sorted_resampled, alpha),
        "ci_high": _quantile(sorted_resampled, 1.0 - alpha),
        "probability_improved": probability,
        "small_sample_warning": warning,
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
        {
            f"{base}@{k}"
            for base in RETRIEVAL_METRIC_NAMES
            if base != "coverage"
        }
        | {key for evaluation in completed for key in evaluation.metrics},
        key=lambda name: (
            ["precision", "recall", "capped_recall", "hit_rate", "mrr", "map", "ndcg", "r_precision", "duplicate_rate", "missing_source_rate"].index(
                name.split("@", 1)[0]
            )
            if name.split("@", 1)[0]
            in {"precision", "recall", "capped_recall", "hit_rate", "mrr", "map", "ndcg", "r_precision", "duplicate_rate", "missing_source_rate"}
            else 99,
            name,
        ),
    )
    metric_summaries: dict[str, dict[str, Any]] = {}
    for key in metric_keys:
        base = key.split("@", 1)[0]
        lower_is_better = base in LOWER_IS_BETTER_METRIC_BASES
        values = [evaluation.metrics.get(key) for evaluation in completed]
        numeric = [float(value) for value in values if value is not None]
        summary = bootstrap_mean_ci(
            numeric,
            samples=bootstrap_samples,
            seed=seed + sum(ord(char) for char in f"{provider_id}:{key}"),
        )
        penalty = 1.0 if lower_is_better else 0.0
        penalized_failed = sum(1 for evaluation in failed if _failure_is_eligible(evaluation, base))
        penalized_n = len(numeric) + penalized_failed
        penalized_mean = (
            (sum(numeric) + penalty * penalized_failed) / penalized_n if penalized_n else None
        )
        summary.update(
            {
                "key": key,
                "name": base,
                "value": summary["mean"],
                "unit": "0–1",
                "definition": METRIC_DEFINITIONS.get(base, ""),
                "missing": len(completed) - len(numeric),
                "higher_is_better": not lower_is_better,
                "failure_penalized_mean": penalized_mean,
                "failure_penalized_n": penalized_n,
                "failure_penalized_failed_queries": penalized_failed,
                "failure_penalized_ineligible_failed_queries": len(failed) - penalized_failed,
                "failure_penalty_value": penalty if penalized_failed else None,
            }
        )
        metric_summaries[key] = summary

    coverage = micro_coverage(completed)
    all_relevant_union: set[str] = set()
    completed_retrieved_union: set[str] = set()
    for evaluation in mine:
        all_relevant_union.update(evaluation.relevant_ids)
        if evaluation.status == "completed":
            completed_retrieved_union.update(
                document_id for document_id in evaluation.retrieved_ids if document_id is not None
            )
    penalized_coverage = (
        len(all_relevant_union & completed_retrieved_union) / len(all_relevant_union)
        if all_relevant_union
        else None
    )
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
        "failure_penalized_mean": penalized_coverage,
        "failure_penalized_n": len(mine),
        "failure_penalized_failed_queries": sum(
            1
            for evaluation in failed
            if max(evaluation.relevant_count, len(evaluation.relevant_ids)) > 0
        ),
        "failure_penalized_ineligible_failed_queries": sum(
            1
            for evaluation in failed
            if max(evaluation.relevant_count, len(evaluation.relevant_ids)) == 0
        ),
        "failure_penalty_value": 0.0 if failed else None,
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


def failure_penalized_metric_series(
    evaluations: Sequence[QueryEvaluation],
    *,
    provider_id: str,
    metric_key: str,
) -> dict[str, float | None]:
    """Intent-to-treat per-query series: failed calls receive the worst bounded score.

    Higher-is-better metrics use 0.0 for failed calls; lower-is-better rates
    use 1.0. Completed but structurally undefined metrics remain ``None`` and
    are excluded from that metric's denominator rather than coerced to zero.
    """

    base = metric_key.split("@", 1)[0]
    penalty = 1.0 if base in LOWER_IS_BETTER_METRIC_BASES else 0.0
    series: dict[str, float | None] = {}
    for evaluation in evaluations:
        if evaluation.provider_id != provider_id:
            continue
        if evaluation.status == "failed":
            series[evaluation.query_id] = (
                penalty if _failure_is_eligible(evaluation, base) else None
            )
        elif evaluation.status == "completed":
            value = evaluation.metrics.get(metric_key)
            series[evaluation.query_id] = None if value is None else float(value)
    return series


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
    failure_penalized: bool = False,
) -> dict[str, Any]:
    if failure_penalized:
        left = failure_penalized_metric_series(
            evaluations, provider_id=left_provider, metric_key=metric_key
        )
        right = failure_penalized_metric_series(
            evaluations, provider_id=right_provider, metric_key=metric_key
        )
    else:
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
            "failure_penalized": failure_penalized,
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
