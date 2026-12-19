"""Append-only human confirmation/override annotations over stored judge estimates."""

from __future__ import annotations

import math
from typing import Any

from .errors import ConfigError, NotFoundError
from .models import JudgeOverride
from .store import RunStore
from .util import new_id


def _validated_score(value: Any, label: str) -> float | None:
    if value is None:
        return None
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ConfigError(f"{label} must be a finite number from 0 to 1 or null.")
    numeric = float(value)
    if not math.isfinite(numeric) or not 0.0 <= numeric <= 1.0:
        raise ConfigError(f"{label} must be a finite number from 0 to 1.")
    return numeric


def _evaluation_and_query(
    store: RunStore, evaluation_id: str, query_id: str | None
) -> tuple[dict[str, Any], dict[str, Any] | None]:
    evaluation = store.get_judge_evaluation(evaluation_id)
    if evaluation is None:
        raise NotFoundError(f"Judge evaluation not found: {evaluation_id}")
    results = (evaluation.get("result") or {}).get("results") or []
    if query_id is None:
        return evaluation, None
    match = next(
        (row for row in results if isinstance(row, dict) and row.get("query_id") == query_id),
        None,
    )
    if match is None:
        raise NotFoundError(f"Query '{query_id}' is not present in judge evaluation {evaluation_id}.")
    return evaluation, match


def _snapshot(evaluation: dict[str, Any], query_result: dict[str, Any]) -> dict[str, Any]:
    metrics = query_result.get("metrics") or {}
    return {
        "evaluation_id": evaluation["id"],
        "run_id": evaluation["run_id"],
        "provider_id": evaluation["provider_id"],
        "evaluator_id": evaluation["evaluator_id"],
        "prompt_version": evaluation["prompt_version"],
        "judge_model": evaluation["judge_model"],
        "answers_sha256": evaluation["answers_sha256"],
        "query_id": query_result.get("query_id"),
        "metrics": {
            "faithfulness": metrics.get("faithfulness"),
            "answer_relevance": metrics.get("answer_relevance"),
        },
        "answer_status": query_result.get("status"),
        "repeats_valid": query_result.get("repeats_valid"),
        "repeats_failed": query_result.get("repeats_failed"),
        "evidence_order": query_result.get("evidence_order"),
    }


def record_judge_override(
    store: RunStore,
    evaluation_id: str,
    *,
    query_id: str,
    reviewer: str,
    decision: str,
    rationale: str,
    faithfulness: float | None = None,
    answer_relevance: float | None = None,
) -> JudgeOverride:
    """Append a human decision without modifying the stored judge evaluation."""

    clean_reviewer, clean_rationale = reviewer.strip(), rationale.strip()
    if not clean_reviewer or len(clean_reviewer) > 128:
        raise ConfigError("reviewer must be non-empty and at most 128 characters.")
    if not clean_rationale or len(clean_rationale) > 4000:
        raise ConfigError("rationale must be non-empty and at most 4000 characters.")
    if decision not in {"confirm", "override"}:
        raise ConfigError("decision must be 'confirm' or 'override'.")
    faithfulness_score = _validated_score(faithfulness, "faithfulness")
    relevance_score = _validated_score(answer_relevance, "answer_relevance")
    if decision == "confirm" and (faithfulness_score is not None or relevance_score is not None):
        raise ConfigError("Confirm decisions must not supply replacement scores.")
    if decision == "override" and faithfulness_score is None and relevance_score is None:
        raise ConfigError("Override decisions require at least one human score.")
    evaluation, query_result = _evaluation_and_query(store, evaluation_id, query_id)
    assert query_result is not None
    override = JudgeOverride(
        id=new_id("jov"),
        judge_evaluation_id=evaluation["id"],
        run_id=evaluation["run_id"],
        query_id=query_id,
        reviewer=clean_reviewer,
        decision=decision,
        faithfulness=faithfulness_score,
        answer_relevance=relevance_score,
        rationale=clean_rationale,
        original_snapshot=_snapshot(evaluation, query_result),
    )
    return store.create_judge_override(override)


def judge_override_report(store: RunStore, evaluation_id: str) -> dict[str, Any]:
    """Return original estimates, latest human annotations and effective annotated view."""

    evaluation, _ = _evaluation_and_query(store, evaluation_id, None)
    history = store.list_judge_overrides(evaluation_id)
    latest: dict[str, JudgeOverride] = {}
    for item in history:
        previous = latest.get(item.query_id)
        if previous is None or (item.created_at, item.id) >= (previous.created_at, previous.id):
            latest[item.query_id] = item
    queries: list[dict[str, Any]] = []
    for raw in (evaluation.get("result") or {}).get("results") or []:
        if not isinstance(raw, dict) or not isinstance(raw.get("query_id"), str):
            continue
        query_id = raw["query_id"]
        metrics = raw.get("metrics") or {}
        original = {
            "faithfulness": metrics.get("faithfulness"),
            "answer_relevance": metrics.get("answer_relevance"),
        }
        effective = dict(original)
        annotation = latest.get(query_id)
        overridden_fields: list[str] = []
        if annotation is not None and annotation.decision == "override":
            for field, value in (
                ("faithfulness", annotation.faithfulness),
                ("answer_relevance", annotation.answer_relevance),
            ):
                if value is not None:
                    effective[field] = value
                    overridden_fields.append(field)
        queries.append(
            {
                "query_id": query_id,
                "original_metrics": original,
                "effective_metrics": effective,
                "human_decision": annotation.decision if annotation else None,
                "human_reviewer": annotation.reviewer if annotation else None,
                "override_id": annotation.id if annotation else None,
                "overridden_fields": overridden_fields,
            }
        )
    return {
        "ok": True,
        "schema": "copilot-rag-benchmark-judge-overrides-v1",
        "judge_evaluation_id": evaluation["id"],
        "run_id": evaluation["run_id"],
        "queries": queries,
        "history": [item.model_dump(mode="json") for item in history],
        "counts": {
            "history_records": len(history),
            "queries_confirmed": sum(1 for item in latest.values() if item.decision == "confirm"),
            "queries_overridden": sum(1 for item in latest.values() if item.decision == "override"),
        },
        "limitations": [
            "Original stored judge estimates are immutable and never edited by overrides.",
            "Effective annotated values combine uncalibrated model estimates with human annotations and are not consensus truth.",
            "The append-only ledger records reviewer identity as asserted locally; it is not authenticated identity or signed attestation.",
            "Later records for the same query supersede earlier annotations in the effective view while full history remains.",
        ],
    }
