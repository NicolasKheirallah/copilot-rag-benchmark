"""CLI-only human-review calibration template and scoring for LLM-judge labels.

This does not create human labels or persist calibration results. It exports a
blind worksheet from a stored judge evaluation plus the matching answer
artifact, then scores a hand-labelled copy against the judge's repeat modes.
Single-annotator agreement is not inter-annotator reliability or calibration
of truth.
"""

from __future__ import annotations

import random
from collections import Counter
from collections.abc import Callable, Mapping, Sequence
from types import SimpleNamespace
from typing import Any

from .errors import ConfigError
from .llm_judge import ANSWER_RELEVANCE_RUBRIC, _prepare_evidence
from .models import AnswerArtifactDocument, RetrievedHit
from .util import canonical_json, sha256_text

CALIBRATION_SCHEMA_VERSION = "1.0"
CALIBRATION_KIND = "llm_judge_calibration_packet"
CALIBRATION_BOOTSTRAP_SAMPLES = 1000
CALIBRATION_BOOTSTRAP_SEED = 20260717
CALIBRATION_BOOTSTRAP_CONFIDENCE = 0.95
CALIBRATION_BOOTSTRAP_DEFINED_SHARE = 0.95
CLAIM_LABELS = ("supported", "unsupported", "contradicted")
RELEVANCE_LABELS = (0, 1, 2, 3, 4)

CALIBRATION_LIMITATIONS: list[str] = [
    (
        "Human labels are fallible reviewer judgments, not ground truth. A single annotator's agreement "
        "does not establish inter-annotator reliability or validate a judge."
    ),
    (
        "This packet is procedurally blind: judge verdicts/reasons are omitted from items, but the source "
        "evaluation is identified and remains separately accessible. It is not cryptographic blinding."
    ),
    (
        "The scorer reports descriptive agreement for the labeled subset only. The optional item-bootstrap "
        "interval covers resampling variability over those labels, not dataset-construction or annotation "
        "bias, a pre-registered sampling plan, or correction for multiple comparisons."
    ),
    (
        "The worksheet includes bounded evidence excerpts reconstructed from the recorded run context. "
        "Human labels judge claims against that shown context, not against external truth."
    ),
]


def _modal_label(labels: Sequence[Any]) -> Any:
    if not labels:
        return None
    counts = Counter(labels)
    top = max(counts.values())
    return next(label for label, count in counts.items() if count == top)


def _item_id(kind: str, query_id: str, claim_id: str | None = None) -> str:
    prefix = "claim" if kind == "claim_verdict" else "relevance"
    digest = sha256_text(canonical_json([kind, query_id, claim_id]))[:24]
    return f"{prefix}_{digest}"


def answer_document_sha256(document: AnswerArtifactDocument) -> str:
    return sha256_text(canonical_json(document.model_dump(mode="json")))


def _valid_repeats(result: Mapping[str, Any]) -> list[Mapping[str, Any]]:
    return [repeat for repeat in result.get("repeats", []) if repeat.get("status") == "valid"]


def _evaluation_judge_labels(result: Mapping[str, Any]) -> tuple[dict[str, tuple[str, Any]], list[str]]:
    """Derive the judge's repeat-mode labels for the template's item ids.

    This works with one valid repeat as well as agreement fields being undefined.
    Returns (item-id -> (kind, modal-label), query ids without valid repeats).
    """

    labels: dict[str, tuple[str, Any]] = {}
    skipped: list[str] = []
    query_id = str(result.get("query_id", ""))
    valid = _valid_repeats(result)
    if not valid:
        return labels, [query_id]
    claim_ids: list[str] = []
    for claim in valid[0].get("claims", []):
        claim_id = str(claim["claim_id"])
        if claim_id not in claim_ids:
            claim_ids.append(claim_id)
    for claim_id in claim_ids:
        verdicts = []
        for repeat in valid:
            match = next(
                (claim for claim in repeat.get("claims", []) if claim.get("claim_id") == claim_id), None
            )
            if match is None:
                raise ConfigError(
                    f"Stored judge evaluation is inconsistent: claim {claim_id!r} is missing from a valid repeat."
                )
            verdicts.append(match["verdict"])
        labels[_item_id("claim_verdict", query_id, claim_id)] = ("claim_verdict", _modal_label(verdicts))
    ordinals = [int(repeat["answer_relevance_ordinal"]) for repeat in valid]
    labels[_item_id("answer_relevance", query_id)] = ("answer_relevance", _modal_label(ordinals))
    return labels, skipped


def _expected_evaluation_labels(result: Mapping[str, Any]) -> dict[str, tuple[str, Any]]:
    labels: dict[str, tuple[str, Any]] = {}
    for per_query in result.get("results", []):
        per_query_labels, _ = _evaluation_judge_labels(per_query)
        labels.update(per_query_labels)
    return labels


def _evidence_for_result(
    result: Mapping[str, Any], hits: Sequence[RetrievedHit], judge_config: Mapping[str, Any]
) -> list[dict[str, Any]]:
    budget = SimpleNamespace(
        max_chars_per_evidence=int(judge_config.get("max_chars_per_evidence", 4000)),
        max_context_chars=int(judge_config.get("max_context_chars", 24000)),
    )
    payload, metadata, _omitted = _prepare_evidence(list(hits), budget)
    if metadata != result.get("evidence", []):
        raise ConfigError(
            "Recorded run context no longer matches the evidence metadata stored in this judge evaluation."
        )
    return [
        {**meta, "text": text["text"], "truncated": bool(text["truncated"])}
        for meta, text in zip(metadata, payload, strict=True)
    ]


def build_calibration_template(
    *,
    evaluation: Mapping[str, Any],
    answer_document: AnswerArtifactDocument,
    query_texts: Mapping[str, str],
    contexts: Mapping[str, Sequence[RetrievedHit]],
) -> dict[str, Any]:
    """Build a blind JSON worksheet for human labelling of judge outputs."""

    evaluation_id = evaluation.get("evaluation_id")
    if not isinstance(evaluation_id, str) or not evaluation_id:
        raise ConfigError("Judge evaluation has no evaluation_id; provide a stored judge-evaluation result.")
    expected_sha = (evaluation.get("answer_artifact") or {}).get("answers_sha256")
    actual_sha = answer_document_sha256(answer_document)
    if actual_sha != expected_sha:
        raise ConfigError(
            "The answer artifact does not match this judge evaluation's answers_sha256; use the exact answers used for judging."
        )
    results = list(evaluation.get("results", []))
    results_by_query = {str(result["query_id"]): result for result in results}
    artifact_by_query = {artifact.query_id: artifact for artifact in answer_document.answers}
    missing_answers = sorted(set(results_by_query) - set(artifact_by_query))
    unknown_answers = sorted(set(artifact_by_query) - set(results_by_query))
    if missing_answers or unknown_answers:
        details = []
        if missing_answers:
            details.append("missing answers for " + ", ".join(missing_answers[:5]))
        if unknown_answers:
            details.append("answers outside this evaluation for " + ", ".join(unknown_answers[:5]))
        raise ConfigError("Calibration answer artifact must match the evaluation's query coverage: " + "; ".join(details) + ".")

    judge_config = evaluation.get("judge") or {}
    items: list[dict[str, Any]] = []
    skipped: list[str] = []
    for query_id, result in results_by_query.items():
        valid = _valid_repeats(result)
        if not valid:
            skipped.append(query_id)
            continue
        artifact = artifact_by_query[query_id]
        question = query_texts.get(query_id)
        if question is None:
            raise ConfigError(f"Question text is unavailable for query '{query_id}'.")
        evidence = _evidence_for_result(result, contexts.get(query_id, ()), judge_config)
        for claim in artifact.claims:
            items.append(
                {
                    "item_id": _item_id("claim_verdict", query_id, claim.id),
                    "kind": "claim_verdict",
                    "query_id": query_id,
                    "claim_id": claim.id,
                    "question": question,
                    "answer_text": artifact.answer_text,
                    "claim_text": claim.text,
                    "evidence": evidence,
                    "allowed_labels": list(CLAIM_LABELS),
                    "label": None,
                }
            )
        items.append(
            {
                "item_id": _item_id("answer_relevance", query_id),
                "kind": "answer_relevance",
                "query_id": query_id,
                "question": question,
                "answer_text": artifact.answer_text,
                "allowed_labels": list(RELEVANCE_LABELS),
                "label": None,
            }
        )
    if not items:
        raise ConfigError("No calibration items could be built: this evaluation has no queries with valid judge repeats.")
    counts = {
        "claim_items": sum(1 for item in items if item["kind"] == "claim_verdict"),
        "answer_relevance_items": sum(1 for item in items if item["kind"] == "answer_relevance"),
        "total_items": len(items),
        "skipped_queries_without_valid_repeats": len(skipped),
    }
    return {
        "schema_version": CALIBRATION_SCHEMA_VERSION,
        "kind": CALIBRATION_KIND,
        "judge_evaluation_id": evaluation_id,
        "answers_sha256": actual_sha,
        "source_evaluated_at": evaluation.get("evaluated_at"),
        "annotator_id": "",
        "instructions": [
            "For each claim_verdict item, use only the shown evidence: supported means it entails the claim; contradicted means it conflicts with the claim; unsupported means the shown evidence does not establish it.",
            "For each answer_relevance item, assign the ordinal 0-4 from answer_relevance_rubric using the question and answer.",
            "Fill each item's label field. Leave it null to omit that item from scoring. Do not change item ids, query ids, claim ids or other provenance fields.",
            "Record an annotator id if you will retain the worksheet. Human labels are reviewer judgments, not ground truth.",
        ],
        "answer_relevance_rubric": ANSWER_RELEVANCE_RUBRIC,
        "items": items,
        "counts": counts,
        "skipped_query_ids": skipped,
        "limitations": CALIBRATION_LIMITATIONS,
    }


def _cohen_kappa(
    human: Sequence[str], judge: Sequence[str], *, categories: Sequence[str]
) -> float | None:
    total = len(human)
    if total < 2:
        return None
    observed = sum(1 for left, right in zip(human, judge, strict=True) if left == right) / total
    human_counts = Counter(human)
    judge_counts = Counter(judge)
    expected = sum(human_counts[label] * judge_counts[label] for label in categories) / (total * total)
    if expected >= 1.0 - 1e-12:
        return None
    return (observed - expected) / (1.0 - expected)


def _quadratic_weighted_kappa(human: Sequence[int], judge: Sequence[int]) -> float | None:
    total = len(human)
    if total < 2:
        return None
    size = 5
    weights = [
        [1.0 - ((left - right) ** 2) / ((size - 1) ** 2) for right in range(size)]
        for left in range(size)
    ]
    human_counts = Counter(human)
    judge_counts = Counter(judge)
    observed = sum(weights[left][right] for left, right in zip(human, judge, strict=True)) / total
    expected = sum(
        human_counts[left] * judge_counts[right] * weights[left][right]
        for left in range(size)
        for right in range(size)
    ) / (total * total)
    if expected >= 1.0 - 1e-12:
        return None
    return (observed - expected) / (1.0 - expected)


def _matrix(
    human: Sequence[Any], judge: Sequence[Any], *, categories: Sequence[Any]
) -> dict[str, dict[str, int]]:
    table = {str(row): {str(column): 0 for column in categories} for row in categories}
    for h, j in zip(human, judge, strict=True):
        table[str(h)][str(j)] += 1
    return table


def _validated_calibration_labels(
    evaluation: Mapping[str, Any], annotated: Mapping[str, Any]
) -> tuple[dict[str, Any], str, dict[str, tuple[str, Any]]]:
    """Validate one filled worksheet and return its labels, annotator id and expected map."""

    evaluation_id = evaluation.get("evaluation_id")
    if not isinstance(annotated, dict) or annotated.get("kind") != CALIBRATION_KIND:
        raise ConfigError("Calibration file must be a judge calibration packet.")
    if annotated.get("schema_version") != CALIBRATION_SCHEMA_VERSION:
        raise ConfigError(
            f"Unsupported calibration schema_version: {annotated.get('schema_version')!r}; expected {CALIBRATION_SCHEMA_VERSION}."
        )
    if annotated.get("judge_evaluation_id") != evaluation_id:
        raise ConfigError("Calibration packet belongs to a different judge evaluation id.")
    if annotated.get("answers_sha256") != (evaluation.get("answer_artifact") or {}).get("answers_sha256"):
        raise ConfigError("Calibration packet answers_sha256 does not match the stored judge evaluation.")
    items = annotated.get("items")
    if not isinstance(items, list):
        raise ConfigError("Calibration packet items must be a list.")
    expected = _expected_evaluation_labels(evaluation)
    if not expected:
        raise ConfigError("Stored judge evaluation has no valid-repeat labels to calibrate against.")
    labels: dict[str, Any] = {}
    for index, item in enumerate(items):
        if not isinstance(item, dict):
            raise ConfigError(f"Calibration item {index} must be an object.")
        item_id = item.get("item_id")
        if not isinstance(item_id, str) or item_id not in expected:
            raise ConfigError(f"Calibration item {index} has an unknown or missing item_id.")
        if item_id in labels:
            raise ConfigError(f"Calibration packet repeats item_id {item_id}.")
        kind = item.get("kind")
        expected_kind = expected[item_id][0]
        if kind != expected_kind:
            raise ConfigError(f"Calibration item {item_id} kind does not match its expected {expected_kind}.")
        label = item.get("label")
        if label is None:
            labels[item_id] = None
            continue
        if kind == "claim_verdict":
            if label not in CLAIM_LABELS:
                raise ConfigError(
                    f"Calibration item {item_id} claim verdict must be one of {', '.join(CLAIM_LABELS)} or null."
                )
        else:
            if isinstance(label, bool) or not isinstance(label, int) or label not in RELEVANCE_LABELS:
                raise ConfigError(f"Calibration item {item_id} answer relevance must be an integer 0-4 or null.")
        labels[item_id] = label
    for item_id in sorted(set(expected) - set(labels)):
        labels[item_id] = None
    annotator_id = annotated.get("annotator_id", "")
    if annotator_id is None:
        annotator_id = ""
    if not isinstance(annotator_id, str):
        raise ConfigError("Calibration packet annotator_id must be a string when provided.")
    return labels, annotator_id, expected


def _mean_defined(values: Sequence[float | None]) -> float | None:
    defined = [float(value) for value in values if value is not None]
    return sum(defined) / len(defined) if defined else None


def _percentile(values: Sequence[float], probability: float) -> float:
    if not values:
        raise ValueError("cannot take a quantile of an empty sample")
    if len(values) == 1:
        return float(values[0])
    position = (len(values) - 1) * probability
    lower_index = int(position)
    upper_index = min(lower_index + 1, len(values) - 1)
    fraction = position - lower_index
    return float(values[lower_index] + (values[upper_index] - values[lower_index]) * fraction)


def _bootstrap_coefficient_interval(
    left: Sequence[Any],
    right: Sequence[Any],
    *,
    statistic: Callable[[Sequence[Any], Sequence[Any]], float | None],
    samples: int,
    seed: int,
) -> dict[str, Any]:
    """Paired-item percentile interval; null unless enough resamples define the coefficient."""

    n = len(left)
    result: dict[str, Any] = {
        "low": None,
        "high": None,
        "samples": samples,
        "defined_samples": 0,
        "undefined_samples": max(0, samples),
        "threshold_met": False,
    }
    if n < 2 or samples <= 0:
        return result
    rng = random.Random(seed)
    values: list[float] = []
    for _ in range(samples):
        indexes = [rng.randrange(n) for _ in range(n)]
        value = statistic([left[index] for index in indexes], [right[index] for index in indexes])
        if value is not None:
            values.append(float(value))
    result["defined_samples"] = len(values)
    result["undefined_samples"] = samples - len(values)
    result["threshold_met"] = len(values) / samples >= CALIBRATION_BOOTSTRAP_DEFINED_SHARE
    if result["threshold_met"] and values:
        ordered = sorted(values)
        alpha = (1.0 - CALIBRATION_BOOTSTRAP_CONFIDENCE) / 2.0
        result["low"] = _percentile(ordered, alpha)
        result["high"] = _percentile(ordered, 1.0 - alpha)
    return result


def _bootstrap_metadata(samples: int) -> dict[str, Any]:
    return {
        "samples": samples,
        "seed": CALIBRATION_BOOTSTRAP_SEED,
        "confidence": CALIBRATION_BOOTSTRAP_CONFIDENCE,
        "required_defined_share": CALIBRATION_BOOTSTRAP_DEFINED_SHARE,
        "method": "paired-item percentile bootstrap; interval null unless enough resamples define the coefficient",
    }


def score_calibration(
    evaluation: Mapping[str, Any],
    annotated: Mapping[str, Any],
    *,
    bootstrap_samples: int = CALIBRATION_BOOTSTRAP_SAMPLES,
) -> dict[str, Any]:
    """Score a filled calibration worksheet against the judge's repeat-mode labels."""

    if bootstrap_samples < 0:
        raise ConfigError("bootstrap_samples must be zero or greater.")
    labels, annotator_id, expected = _validated_calibration_labels(evaluation, annotated)
    evaluation_id = evaluation.get("evaluation_id")
    claim_items = sorted(key for key, (kind, _) in expected.items() if kind == "claim_verdict")
    relevance_items = sorted(key for key, (kind, _) in expected.items() if kind == "answer_relevance")
    claim_human = [str(labels[key]) for key in claim_items if labels[key] is not None]
    claim_judge = [str(expected[key][1]) for key in claim_items if labels[key] is not None]
    relevance_human = [int(labels[key]) for key in relevance_items if labels[key] is not None]
    relevance_judge = [int(expected[key][1]) for key in relevance_items if labels[key] is not None]
    if not claim_human and not relevance_human:
        raise ConfigError("No labels have been filled in. Set at least one item's label before scoring.")
    disagreements = [
        {
            "item_id": item_id,
            "kind": expected[item_id][0],
            "human_label": labels[item_id],
            "judge_modal_label": expected[item_id][1],
        }
        for item_id in [*claim_items, *relevance_items]
        if labels[item_id] is not None and labels[item_id] != expected[item_id][1]
    ]
    claim_kappa_ci = _bootstrap_coefficient_interval(
        claim_human,
        claim_judge,
        statistic=lambda left, right: _cohen_kappa(
            [str(value) for value in left], [str(value) for value in right], categories=CLAIM_LABELS
        ),
        samples=bootstrap_samples,
        seed=CALIBRATION_BOOTSTRAP_SEED,
    )
    relevance_kappa_ci = _bootstrap_coefficient_interval(
        relevance_human,
        relevance_judge,
        statistic=_quadratic_weighted_kappa,
        samples=bootstrap_samples,
        seed=CALIBRATION_BOOTSTRAP_SEED,
    )
    return {
        "schema_version": CALIBRATION_SCHEMA_VERSION,
        "kind": "llm_judge_calibration_score",
        "bootstrap": _bootstrap_metadata(bootstrap_samples),
        "judge_evaluation_id": evaluation_id,
        "answers_sha256": annotated.get("answers_sha256"),
        "annotator_id": annotator_id,
        "coverage": {
            "claim_items": len(claim_items),
            "claim_labeled": len(claim_human),
            "claim_missing": len(claim_items) - len(claim_human),
            "answer_relevance_items": len(relevance_items),
            "answer_relevance_labeled": len(relevance_human),
            "answer_relevance_missing": len(relevance_items) - len(relevance_human),
            "total_labeled": len(claim_human) + len(relevance_human),
        },
        "claim_verdict": {
            "n": len(claim_human),
            "raw_agreement": (
                sum(1 for left, right in zip(claim_human, claim_judge, strict=True) if left == right) / len(claim_human)
                if claim_human
                else None
            ),
            "cohen_kappa": _cohen_kappa(claim_human, claim_judge, categories=CLAIM_LABELS),
            "cohen_kappa_ci": claim_kappa_ci,
            "confusion": _matrix(claim_human, claim_judge, categories=CLAIM_LABELS),
        },
        "answer_relevance": {
            "n": len(relevance_human),
            "exact_agreement": (
                sum(1 for left, right in zip(relevance_human, relevance_judge, strict=True) if left == right)
                / len(relevance_human)
                if relevance_human
                else None
            ),
            "within_one_agreement": (
                sum(1 for left, right in zip(relevance_human, relevance_judge, strict=True) if abs(left - right) <= 1)
                / len(relevance_human)
                if relevance_human
                else None
            ),
            "quadratic_weighted_kappa": _quadratic_weighted_kappa(relevance_human, relevance_judge),
            "quadratic_weighted_kappa_ci": relevance_kappa_ci,
            "confusion": _matrix(relevance_human, relevance_judge, categories=RELEVANCE_LABELS),
        },
        "disagreement_count": len(disagreements),
        "disagreements": disagreements[:50],
        "limitations": CALIBRATION_LIMITATIONS,
    }


ANNOTATOR_AGREEMENT_LIMITATIONS: list[str] = [
    (
        "This describes agreement among the listed annotators only. It is not correctness, adjudicated truth "
        "or a representative sample unless that sampling was independently designed."
    ),
    (
        "Each pairwise coefficient uses only items both annotators labeled; different pair n values mean "
        "missing labels can bias comparisons. No imputation is performed."
    ),
    (
        "Chance correction is specific to the coefficient and label scale. Agreement does not validate the "
        "judge, and no consensus label is created."
    ),
    (
        "Pairwise kappa intervals cover item resampling for mutually labelled items only; there is no "
        "adjudication workflow, annotator training check, overall multi-rater coefficient or "
        "cross-annotator generalization beyond the listed reviewers."
    ),
]


def score_annotator_agreement(
    evaluation: Mapping[str, Any],
    annotated_packets: Sequence[Mapping[str, Any]],
    *,
    bootstrap_samples: int = CALIBRATION_BOOTSTRAP_SAMPLES,
) -> dict[str, Any]:
    """Report pairwise human agreement for multiple labelled copies of one worksheet."""

    if bootstrap_samples < 0:
        raise ConfigError("bootstrap_samples must be zero or greater.")
    if len(annotated_packets) < 2:
        raise ConfigError("At least two annotations are required to calculate annotator agreement.")
    parsed: list[tuple[str, dict[str, Any], dict[str, tuple[str, Any]]]] = []
    names: list[str] = []
    for index, packet in enumerate(annotated_packets):
        labels, annotator_id, expected = _validated_calibration_labels(evaluation, packet)
        name = annotator_id.strip() or f"annotator_{index + 1}"
        if name in names:
            raise ConfigError(
                "Annotator ids must be unique when scoring multiple annotations; set a distinct annotator_id in each packet."
            )
        if not any(label is not None for label in labels.values()):
            raise ConfigError(f"Annotator {name!r} has no labels filled in.")
        names.append(name)
        parsed.append((name, labels, expected))
    expected = parsed[0][2]
    claim_items = sorted(key for key, (kind, _) in expected.items() if kind == "claim_verdict")
    relevance_items = sorted(key for key, (kind, _) in expected.items() if kind == "answer_relevance")

    annotators = []
    for name, labels, _ in parsed:
        annotators.append(
            {
                "id": name,
                "claim_labeled": sum(1 for key in claim_items if labels[key] is not None),
                "answer_relevance_labeled": sum(1 for key in relevance_items if labels[key] is not None),
            }
        )
    pairs: list[dict[str, Any]] = []
    for left_index in range(len(parsed)):
        left_name, left_labels, _ = parsed[left_index]
        for right_index in range(left_index + 1, len(parsed)):
            right_name, right_labels, _ = parsed[right_index]
            claim_keys = [
                key
                for key in claim_items
                if left_labels[key] is not None and right_labels[key] is not None
            ]
            relevance_keys = [
                key
                for key in relevance_items
                if left_labels[key] is not None and right_labels[key] is not None
            ]
            claim_left = [str(left_labels[key]) for key in claim_keys]
            claim_right = [str(right_labels[key]) for key in claim_keys]
            relevance_left = [int(left_labels[key]) for key in relevance_keys]
            relevance_right = [int(right_labels[key]) for key in relevance_keys]
            pairs.append(
                {
                    "left": left_name,
                    "right": right_name,
                    "claim_verdict": {
                        "n": len(claim_keys),
                        "raw_agreement": (
                            sum(1 for a, b in zip(claim_left, claim_right, strict=True) if a == b) / len(claim_keys)
                            if claim_keys
                            else None
                        ),
                        "cohen_kappa": _cohen_kappa(claim_left, claim_right, categories=CLAIM_LABELS),
                        "cohen_kappa_ci": _bootstrap_coefficient_interval(
                            claim_left,
                            claim_right,
                            statistic=lambda a, b: _cohen_kappa(
                                [str(value) for value in a], [str(value) for value in b], categories=CLAIM_LABELS
                            ),
                            samples=bootstrap_samples,
                            seed=CALIBRATION_BOOTSTRAP_SEED,
                        ),
                    },
                    "answer_relevance": {
                        "n": len(relevance_keys),
                        "exact_agreement": (
                            sum(1 for a, b in zip(relevance_left, relevance_right, strict=True) if a == b)
                            / len(relevance_keys)
                            if relevance_keys
                            else None
                        ),
                        "within_one_agreement": (
                            sum(1 for a, b in zip(relevance_left, relevance_right, strict=True) if abs(a - b) <= 1)
                            / len(relevance_keys)
                            if relevance_keys
                            else None
                        ),
                        "quadratic_weighted_kappa": _quadratic_weighted_kappa(relevance_left, relevance_right),
                        "quadratic_weighted_kappa_ci": _bootstrap_coefficient_interval(
                            relevance_left,
                            relevance_right,
                            statistic=_quadratic_weighted_kappa,
                            samples=bootstrap_samples,
                            seed=CALIBRATION_BOOTSTRAP_SEED,
                        ),
                    },
                }
            )
    claim_kappas = [pair["claim_verdict"]["cohen_kappa"] for pair in pairs]
    relevance_kappas = [pair["answer_relevance"]["quadratic_weighted_kappa"] for pair in pairs]
    return {
        "schema_version": CALIBRATION_SCHEMA_VERSION,
        "kind": "llm_judge_calibration_annotator_agreement",
        "bootstrap": _bootstrap_metadata(bootstrap_samples),
        "judge_evaluation_id": evaluation.get("evaluation_id"),
        "answers_sha256": (evaluation.get("answer_artifact") or {}).get("answers_sha256"),
        "annotators": annotators,
        "pairwise": pairs,
        "summary": {
            "annotator_count": len(annotators),
            "pair_count": len(pairs),
            "claim_pairs_with_defined_kappa": sum(value is not None for value in claim_kappas),
            "claim_mean_pairwise_raw_agreement": _mean_defined(
                [pair["claim_verdict"]["raw_agreement"] for pair in pairs]
            ),
            "claim_mean_pairwise_cohen_kappa": _mean_defined(claim_kappas),
            "answer_relevance_pairs_with_defined_kappa": sum(value is not None for value in relevance_kappas),
            "answer_relevance_mean_pairwise_exact_agreement": _mean_defined(
                [pair["answer_relevance"]["exact_agreement"] for pair in pairs]
            ),
            "answer_relevance_mean_pairwise_within_one_agreement": _mean_defined(
                [pair["answer_relevance"]["within_one_agreement"] for pair in pairs]
            ),
            "answer_relevance_mean_pairwise_quadratic_weighted_kappa": _mean_defined(relevance_kappas),
        },
        "limitations": ANNOTATOR_AGREEMENT_LIMITATIONS,
    }
