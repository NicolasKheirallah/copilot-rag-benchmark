"""Conservative multi-judge disagreement summaries over persisted judge evaluations."""

from __future__ import annotations

from collections import Counter, defaultdict
from collections.abc import Mapping, Sequence
from typing import Any

from .errors import ConfigError

JUDGE_ENSEMBLE_SCHEMA = "copilot-rag-benchmark-judge-ensemble-v1"


def _metric_summary(entries: Sequence[tuple[str, Mapping[str, Any]]], metric: str) -> dict[str, Any]:
    values_by_evaluation: dict[str, float | None] = {}
    values: list[float] = []
    for evaluation_id, result in entries:
        metrics = result.get("metrics") or {}
        value = metrics.get(metric)
        if isinstance(value, (int, float)) and not isinstance(value, bool):
            numeric = float(value)
            values_by_evaluation[evaluation_id] = numeric
            values.append(numeric)
        else:
            values_by_evaluation[evaluation_id] = None
    enough = len(values) >= 2
    return {
        "n_defined": len(values),
        "values_by_evaluation": values_by_evaluation,
        "spread": max(values) - min(values) if enough else None,
        "disagreement": len(set(values)) > 1 if enough else None,
    }


def _modal_claim_verdicts(result: Mapping[str, Any]) -> dict[str, str]:
    counts: dict[str, Counter[str]] = defaultdict(Counter)
    for repeat in result.get("repeats") or []:
        if repeat.get("status") != "valid":
            continue
        for claim in repeat.get("claims") or []:
            claim_id, verdict = claim.get("claim_id"), claim.get("verdict")
            if isinstance(claim_id, str) and isinstance(verdict, str):
                counts[claim_id][verdict] += 1
    modal: dict[str, str] = {}
    for claim_id, verdict_counts in counts.items():
        top = max(verdict_counts.values())
        leaders = sorted(label for label, count in verdict_counts.items() if count == top)
        modal[claim_id] = leaders[0] if len(leaders) == 1 else "mixed"
    return modal


def summarize_judge_ensemble(evaluations: Sequence[Mapping[str, Any]]) -> dict[str, Any]:
    """Describe disagreement across stored judge evaluations; never average consensus as truth."""

    if len(evaluations) < 2:
        raise ConfigError("A judge ensemble summary needs at least two judge evaluations.")
    identities: list[dict[str, Any]] = []
    contexts: set[tuple[Any, Any, Any]] = set()
    seen_ids: set[str] = set()
    by_query: dict[str, list[tuple[str, Mapping[str, Any]]]] = defaultdict(list)
    for index, evaluation in enumerate(evaluations):
        evaluation_id = str(evaluation.get("evaluation_id") or f"evaluation-{index + 1}")
        if evaluation_id in seen_ids:
            raise ConfigError(f"Judge ensemble contains a duplicate evaluation_id: {evaluation_id}")
        seen_ids.add(evaluation_id)
        run_id = (evaluation.get("run") or {}).get("id")
        provider_id = (evaluation.get("provider") or {}).get("id")
        answers_sha256 = (evaluation.get("answer_artifact") or {}).get("answers_sha256")
        contexts.add((run_id, provider_id, answers_sha256))
        evaluator = evaluation.get("evaluator") or {}
        prompt = evaluator.get("prompt") or {}
        judge = evaluation.get("judge") or {}
        identities.append(
            {
                "evaluation_id": evaluation_id,
                "evaluator_id": evaluator.get("id"),
                "evaluator_version": evaluator.get("version"),
                "prompt_version": evaluator.get("prompt_version"),
                "prompt_variant": prompt.get("prompt_variant", "standard"),
                "prompt_sha256": prompt.get("prompt_sha256"),
                "judge_model": judge.get("model"),
                "evidence_order": evaluation.get("evidence_order"),
            }
        )
        for result in evaluation.get("results") or []:
            query_id = result.get("query_id")
            if not isinstance(query_id, str):
                raise ConfigError(f"Judge evaluation {evaluation_id} has a result without a string query_id.")
            by_query[query_id].append((evaluation_id, result))
    if len(contexts) != 1 or any(item is None for item in next(iter(contexts))):
        raise ConfigError(
            "Judge ensemble evaluations must all use the same run, provider and answer artifact answers_sha256."
        )

    per_query: list[dict[str, Any]] = []
    metric_totals = {
        "faithfulness": {"queries_compared": 0, "queries_with_disagreement": 0, "max_spread": None},
        "answer_relevance": {"queries_compared": 0, "queries_with_disagreement": 0, "max_spread": None},
    }
    all_repeat_statuses: Counter[str] = Counter()
    queries_with_claim_disagreement = 0
    claims_compared = 0
    claim_disagreements = 0
    for query_id in sorted(by_query):
        entries = by_query[query_id]
        metric_summaries = {
            metric: _metric_summary(entries, metric) for metric in ("faithfulness", "answer_relevance")
        }
        for metric, summary in metric_summaries.items():
            if summary["spread"] is not None:
                metric_totals[metric]["queries_compared"] += 1
                if summary["disagreement"]:
                    metric_totals[metric]["queries_with_disagreement"] += 1
                current = metric_totals[metric]["max_spread"]
                metric_totals[metric]["max_spread"] = (
                    summary["spread"] if current is None else max(current, summary["spread"])
                )
        verdicts_by_evaluation: dict[str, dict[str, str]] = {}
        for evaluation_id, result in entries:
            verdicts_by_evaluation[evaluation_id] = _modal_claim_verdicts(result)
            for repeat in result.get("repeats") or []:
                all_repeat_statuses[str(repeat.get("status") or "unknown")] += 1
        claim_ids = sorted({claim_id for verdicts in verdicts_by_evaluation.values() for claim_id in verdicts})
        disagreed_claim_ids: list[str] = []
        compared_claims_this_query = 0
        for claim_id in claim_ids:
            labels = [
                verdicts[claim_id]
                for verdicts in verdicts_by_evaluation.values()
                if claim_id in verdicts and verdicts[claim_id] != "mixed"
            ]
            if len(labels) >= 2:
                claims_compared += 1
                compared_claims_this_query += 1
                if len(set(labels)) > 1:
                    claim_disagreements += 1
                    disagreed_claim_ids.append(claim_id)
        if disagreed_claim_ids:
            queries_with_claim_disagreement += 1
        per_query.append(
            {
                "query_id": query_id,
                "metrics": metric_summaries,
                "claims_compared": compared_claims_this_query,
                "disagreement_claim_ids": disagreed_claim_ids,
                "judges": [
                    {
                        "evaluation_id": evaluation_id,
                        "repeats_valid": result.get("repeats_valid", 0),
                        "repeats_failed": result.get("repeats_failed", 0),
                    }
                    for evaluation_id, result in entries
                ],
            }
        )
    return {
        "schema": JUDGE_ENSEMBLE_SCHEMA,
        "evaluation_count": len(evaluations),
        "judge_identities": identities,
        "distinct_judge_models": len(
            {item["judge_model"] for item in identities if item["judge_model"] is not None}
        ),
        "distinct_prompt_versions": len(
            {item["prompt_version"] for item in identities if item["prompt_version"] is not None}
        ),
        "distinct_prompt_variants": len({item["prompt_variant"] for item in identities}),
        "queries": per_query,
        "metrics": metric_totals,
        "claim_disagreement": {
            "queries_with_any_claim_disagreement": queries_with_claim_disagreement,
            "claims_compared": claims_compared,
            "claims_with_modal_verdict_disagreement": claim_disagreements,
        },
        "repeat_status_counts": dict(sorted(all_repeat_statuses.items())),
        "queries_with_no_valid_judgment": sum(
            1 for query in per_query if all(int(judge["repeats_valid"]) == 0 for judge in query["judges"])
        ),
        "limitations": [
            "Descriptive disagreement only; no majority ensemble score or consensus verdict is produced.",
            "Repeated evaluations from the same judge model/prompt are not independent judges.",
            "Uncalibrated judge estimates remain estimates; disagreement is not truth or inter-human agreement.",
            "Claim modal verdicts are per judge over valid repeats; mixed ties are excluded from comparisons.",
        ],
    }
