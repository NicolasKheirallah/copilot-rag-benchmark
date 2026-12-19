"""Read-only end-to-end evaluation workflow over persisted retrieval, answer and judge artifacts."""

from __future__ import annotations

from typing import Any

from .analysis import build_provider_summaries, get_run_context
from .errors import ConfigError
from .store import RunStore
from .workspace import Workspace

EVALUATION_WORKFLOW_SCHEMA = "copilot-rag-benchmark-evaluation-workflow-v1"


def _judge_usage(result: dict[str, Any]) -> dict[str, Any]:
    calls = 0
    prompt_tokens = 0
    completion_tokens = 0
    total_tokens = 0
    unknown_usage_repeats = 0
    for row in result.get("results") or []:
        for repeat in row.get("repeats") or []:
            calls += 1
            usage = repeat.get("usage") if isinstance(repeat.get("usage"), dict) else None
            if not usage:
                unknown_usage_repeats += 1
                continue
            for key, target in (
                ("prompt_tokens", "prompt"),
                ("completion_tokens", "completion"),
                ("total_tokens", "total"),
            ):
                value = usage.get(key)
                if isinstance(value, int) and not isinstance(value, bool) and value >= 0:
                    if target == "prompt":
                        prompt_tokens += value
                    elif target == "completion":
                        completion_tokens += value
                    else:
                        total_tokens += value
    return {
        "calls_attempted": calls,
        # Observed sums are retained even when another repeat lacks usage;
        # usage_complete + repeats_without_usage prevent treating them as full.
        "prompt_tokens": prompt_tokens,
        "completion_tokens": completion_tokens,
        "total_tokens": total_tokens,
        "repeats_without_usage": unknown_usage_repeats,
        "usage_complete": unknown_usage_repeats == 0 and calls > 0,
        "cost_amount": None,
        "cost_note": "Judge calls may occur externally; billing cost is not recorded or estimated here.",
    }


def build_evaluation_workflow(
    store: RunStore,
    workspace: Workspace,
    run_id: str,
    *,
    provider_id: str,
    answers_sha256: str | None = None,
) -> dict[str, Any]:
    """Join stored retrieval, answer/citation evaluation and uncalibrated judge estimates.

    Scores remain separate by stage; this function computes no combined score
    and makes no network call. Original judge evaluations stay immutable even
    when human annotations exist.
    """

    record, _bundle = get_run_context(store, workspace, run_id)
    if record.status not in {"completed", "completed_with_errors", "failed", "cancelled"}:
        raise ConfigError(f"Evaluation workflow requires a terminal run; {run_id} is {record.status}.")
    provider = next((item for item in record.config.providers if item.id == provider_id), None)
    if provider is None:
        raise ConfigError(f"Provider '{provider_id}' is not part of run {run_id}.")
    summaries = build_provider_summaries(record, store.items(run_id))
    retrieval = next(item for item in summaries if item["provider_id"] == provider_id)
    answer_items = store.list_answer_evaluations(run_id)
    judge_items = store.list_judge_evaluations(run_id)
    answer_items = [item for item in answer_items if item["provider_id"] == provider_id]
    judge_items = [item for item in judge_items if item["provider_id"] == provider_id]
    candidate_shas = sorted(
        {
            str(item["answers_sha256"])
            for item in [*answer_items, *judge_items]
            if item.get("answers_sha256")
        }
    )
    if answers_sha256 is not None:
        selected_sha: str | None = answers_sha256.strip()
        if not selected_sha:
            raise ConfigError("answers_sha256 must be non-empty when supplied.")
        if selected_sha not in candidate_shas:
            raise ConfigError(
                f"No stored answer or judge evaluation for provider '{provider_id}' matches answers_sha256 '{selected_sha}'."
            )
    elif len(candidate_shas) > 1:
        raise ConfigError(
            "Multiple stored answer artifacts exist for this provider; select one with "
            f"--answers-sha256. Available: {', '.join(candidate_shas)}"
        )
    else:
        selected_sha = candidate_shas[0] if candidate_shas else None
    selected_answers = (
        [item for item in answer_items if item.get("answers_sha256") == selected_sha]
        if selected_sha is not None
        else []
    )
    selected_judges = (
        [item for item in judge_items if item.get("answers_sha256") == selected_sha]
        if selected_sha is not None
        else []
    )
    answer_evaluations: list[dict[str, Any]] = []
    for item in selected_answers:
        result = store.get_answer_evaluation(item["evaluation_id"])["result"]
        answer_evaluations.append(
            {
                "evaluation_id": item["evaluation_id"],
                "evaluated_at": result.get("evaluated_at"),
                "evaluator": {
                    key: (result.get("evaluator") or {}).get(key)
                    for key in ("id", "version", "kind")
                },
                "schema_version": result.get("schema_version"),
                "answer_producer": (result.get("answer_artifact") or {}).get("producer"),
                "coverage": result.get("coverage"),
                "summary": result.get("summary"),
            }
        )
    judge_evaluations: list[dict[str, Any]] = []
    for item in selected_judges:
        result = store.get_judge_evaluation(item["evaluation_id"])["result"]
        evaluator = result.get("evaluator") or {}
        judge = result.get("judge") or {}
        override_history = store.list_judge_overrides(item["evaluation_id"])
        judge_evaluations.append(
            {
                "evaluation_id": item["evaluation_id"],
                "evaluated_at": result.get("evaluated_at"),
                "evaluator": {
                    "id": evaluator.get("id"),
                    "version": evaluator.get("version"),
                    "prompt_version": evaluator.get("prompt_version"),
                    "calibration": evaluator.get("calibration"),
                },
                "judge_model": judge.get("model"),
                "evidence_order": result.get("evidence_order", "ranked"),
                "schema_version": result.get("schema_version"),
                "coverage": result.get("coverage"),
                "summary": result.get("summary"),
                "usage_tokens": _judge_usage(result),
                "human_annotation_records": len(override_history),
                "human_confirmed_records": sum(1 for row in override_history if row.decision == "confirm"),
                "human_override_records": sum(1 for row in override_history if row.decision == "override"),
                "original_estimates_immutable": True,
            }
        )
    has_answers = bool(answer_evaluations)
    has_judge = bool(judge_evaluations)
    return {
        "ok": True,
        "schema": EVALUATION_WORKFLOW_SCHEMA,
        "run_id": run_id,
        "run_status": record.status,
        "provider": {"id": provider.id, "provider": provider.provider, "name": provider.name},
        "dataset": {
            "id": record.config.dataset_id,
            "version": record.config.dataset_version,
            "sha256": record.config.dataset_sha256,
        },
        "selected_answers_sha256": selected_sha,
        "available_answers_sha256": candidate_shas,
        "stages": {
            "retrieval": {
                "status": "available",
                "metrics": retrieval.get("metrics", {}),
                "latency": retrieval.get("latency"),
                "throughput": retrieval.get("throughput"),
                "cost": retrieval.get("cost"),
                "failure_breakdown": retrieval.get("failure_breakdown"),
            },
            "generation": {
                "status": "available" if selected_sha else "missing",
                "answers_sha256": selected_sha,
                "latest_answer_producer": answer_evaluations[0].get("answer_producer") if answer_evaluations else None,
                "note": "Persisted answer artifacts are referenced by hash; generation latency and cost are not recorded by the workflow.",
            },
            "deterministic_answer_and_citation": {
                "status": "available" if has_answers else "missing",
                "evaluations": answer_evaluations,
                "note": "Structural/lexical metrics only; citation coverage is not semantic groundedness.",
            },
            "uncalibrated_judge_estimates": {
                "status": "available" if has_judge else "missing",
                "evaluations": judge_evaluations,
                "note": "Model estimates, not truth; human annotations are separate append-only records and never edit originals.",
            },
        },
        "latency_cost": {
            "retrieval": {
                "latency": retrieval.get("latency"),
                "throughput": retrieval.get("throughput"),
                "cost": retrieval.get("cost"),
            },
            "generation": {"latency_ms": None, "cost": None, "status": "not_recorded"},
            "judge": {
                "usage_tokens_by_evaluation": {
                    item["evaluation_id"]: item["usage_tokens"] for item in judge_evaluations
                },
                "cost": None,
                "status": "not_recorded" if judge_evaluations else "missing",
            },
            "note": "Stages are reported separately; no blended composite or estimated missing cost is produced.",
        },
        "lineage": {
            "answer_evaluation_ids": [item["evaluation_id"] for item in answer_evaluations],
            "judge_evaluation_ids": [item["evaluation_id"] for item in judge_evaluations],
            "latest_evaluation_at": max(
                [str(item.get("evaluated_at") or "") for item in [*answer_evaluations, *judge_evaluations]] or [""]
            ) or None,
        },
        "limitations": [
            "Retrieval, deterministic answer/citation checks and uncalibrated judge estimates remain separate; no combined quality score is computed.",
            "Deterministic answer metrics are lexical/structural and do not establish semantic correctness or completeness.",
            "LLM judge outputs are uncalibrated estimates; semantic groundedness/faithfulness requires separately labelled human calibration.",
            "Generation latency/cost and judge monetary cost are not recorded in stored evaluation documents; they remain unknown rather than estimated.",
            "This workflow only reads persisted local artifacts and makes no provider or judge network call.",
        ],
    }
