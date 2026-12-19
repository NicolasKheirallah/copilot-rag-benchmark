"""Read-side analysis: run summaries, query-level evidence, and comparisons."""

from __future__ import annotations

from collections import defaultdict
from typing import Any

from .comparability import evaluate_cross_run_checks
from .datasets import DatasetStore, content_sha256, dataset_stats
from .errors import ConfigError, NotFoundError, RunStateError
from .metrics import METRIC_DEFINITIONS
from .models import BenchmarkRunRecord
from .providers import create_provider
from .runner import preflight_config
from .statistics import paired_bootstrap_difference, summarize_provider
from .store import RunStore
from .util import parse_utc
from .workspace import Workspace


def _public_provider_config(provider: Any) -> dict[str, Any]:
    data = provider.model_dump(mode="json")
    settings = dict(data.get("settings") or {})
    # Provider configs must never contain secrets; also avoid exporting machine-
    # specific fixture paths in reports and comparison payloads.
    if "fixture_path" in settings and isinstance(settings["fixture_path"], str):
        settings["fixture_path"] = settings["fixture_path"].replace("\\", "/").rsplit("/", 1)[-1]
    data["settings"] = settings
    return data


def get_run_context(store: RunStore, workspace: Workspace, run_id: str) -> tuple[BenchmarkRunRecord, Any]:
    record = store.require_run(run_id)
    bundle = DatasetStore(workspace).load(record.config.dataset_id, record.config.dataset_version)
    if record.config.dataset_sha256 and content_sha256(bundle) != record.config.dataset_sha256:
        raise ConfigError(
            "The dataset changed after this run was created; refusing to present results against different judgments."
        )
    return record, bundle


def _run_comparability(record: BenchmarkRunRecord, workspace: Workspace, bundle: Any) -> dict[str, Any]:
    try:
        return preflight_config(record.config, workspace=workspace, bundle=bundle)["comparability"]
    except Exception as exc:  # analysis must stay available even if a provider config can no longer construct
        return {
            "status": "not_comparable",
            "rankings_allowed": False,
            "cross_provider": len(record.config.providers) > 1,
            "summary": "Comparability could not be revalidated for this run; provider rankings are withheld.",
            "checks": [
                {
                    "id": "revalidation_error",
                    "title": "Comparability revalidation failed",
                    "passed": False,
                    "severity": "blocker",
                    "impact": "blocks_ranking",
                    "detail": f"{type(exc).__name__}: {str(exc)[:300]}",
                    "remediation": "Repair the provider configuration or dataset snapshot, then re-run the benchmark.",
                }
            ],
            "blockers": [],
            "warnings": [],
            "provider_ids": [provider.id for provider in record.config.providers],
            "k": record.config.k,
        }


def _costs_for_provider(items: list[dict[str, Any]], provider_id: str) -> dict[str, Any]:
    completed = [
        item
        for item in items
        if item["provider_id"] == provider_id and item["status"] == "completed" and item["response"] is not None
    ]
    calls_known = 0
    calls_unknown = 0
    credits_known = 0.0
    credits_unknown = 0
    basis_amounts: dict[str, float] = defaultdict(float)
    basis_unknown: dict[str, int] = defaultdict(int)
    bases: set[str] = set()
    unknown_cost_queries = 0
    retries = 0
    throttled = 0
    notes: list[str] = []
    pricing_sources: set[str] = set()
    for item in completed:
        response = item["response"]
        usage = response.usage
        if usage.api_calls is None:
            calls_unknown += 1
        else:
            calls_known += int(usage.api_calls)
        if usage.copilot_credits is None:
            credits_unknown += 1
        else:
            credits_known += float(usage.copilot_credits)
        cost = response.cost
        bases.add(cost.basis)
        if cost.amount is None:
            unknown_cost_queries += 1
            basis_unknown[cost.basis] += 1
        else:
            basis_amounts[cost.basis] += float(cost.amount)
        if cost.note and cost.note not in notes:
            notes.append(cost.note)
        if cost.pricing_source:
            pricing_sources.add(cost.pricing_source)
        retries += int(response.retry_count)
        throttled += int(response.throttled_count)
    for item in items:
        if item["provider_id"] != provider_id or item["status"] != "failed":
            continue
        evaluation = item.get("evaluation")
        if evaluation is not None:
            retries += int(evaluation.retry_count)
            throttled += int(evaluation.throttled_count)

    def known_basis_total(name: str) -> float | None:
        if name not in bases or basis_unknown[name]:
            return None
        return basis_amounts.get(name, 0.0)

    has_unknown = unknown_cost_queries > 0 or calls_unknown > 0 or credits_unknown > 0
    return {
        "provider_id": provider_id,
        "completed_queries": len(completed),
        "api_calls_observed": calls_known if calls_unknown == 0 else None,
        "api_calls_observed_minimum": calls_known if calls_unknown > 0 else calls_known,
        "api_calls_unknown_queries": calls_unknown,
        "copilot_credits_observed": credits_known if credits_unknown == 0 else None,
        "copilot_credits_unknown_queries": credits_unknown,
        "estimated_cost_usd": known_basis_total("estimated"),
        "measured_cost_usd": known_basis_total("measured"),
        "not_billed_usd": known_basis_total("not_billed"),
        "unknown_cost_queries": unknown_cost_queries,
        "cost_bases": sorted(bases),
        "cost_complete_for_completed_queries": not has_unknown and unknown_cost_queries == 0,
        "retry_count": retries,
        "throttled_count": throttled,
        "billing_notes": notes,
        "pricing_sources": sorted(pricing_sources),
    }


def _throughput_for_provider(items: list[dict[str, Any]], provider_id: str) -> dict[str, Any]:
    """Observed call throughput using only terminal calls with both timestamps.

    The span is from the earliest recorded start to the latest recorded finish for
    that provider. It includes this run's concurrency, retries, pause gaps and
    scheduling overhead, so it is an observed run measurement rather than an
    intrinsic provider throughput limit.
    """

    observed = [
        item
        for item in items
        if item["provider_id"] == provider_id
        and item["status"] in {"completed", "failed"}
        and item.get("started_at")
        and item.get("finished_at")
    ]
    window_seconds: float | None = None
    if observed:
        starts = [parse_utc(item["started_at"]) if isinstance(item["started_at"], str) else item["started_at"] for item in observed]
        finishes = [parse_utc(item["finished_at"]) if isinstance(item["finished_at"], str) else item["finished_at"] for item in observed]
        window_seconds = max(0.0, (max(finishes) - min(starts)).total_seconds())
    completed_count = sum(1 for item in observed if item["status"] == "completed")
    terminal_count = len(observed)
    positive_window = window_seconds is not None and window_seconds > 0
    return {
        "window_seconds": round(window_seconds, 3) if window_seconds is not None else None,
        "completed_calls_per_second": round(completed_count / window_seconds, 3) if positive_window else None,
        "terminal_calls_per_second": round(terminal_count / window_seconds, 3) if positive_window else None,
        "completed_calls_in_window": completed_count,
        "terminal_calls_in_window": terminal_count,
        "definition": (
            "Observed completed and terminal (completed or failed) calls per second over this provider's "
            "earliest recorded start to latest recorded finish for calls with both timestamps. Includes the "
            "run's concurrency, retries, pause gaps and scheduling overhead; it is not an intrinsic provider limit."
        ),
    }


def _failure_breakdown_for_provider(items: list[dict[str, Any]], provider_id: str) -> dict[str, Any]:
    """Aggregate failed calls by safe diagnostic fields (never message text)."""

    counts: dict[tuple[str, str, bool], int] = defaultdict(int)
    failed_calls = 0
    for item in items:
        if item["provider_id"] != provider_id or item["status"] != "failed":
            continue
        failed_calls += 1
        error = item.get("error")
        if error is None:
            key = ("UNKNOWN_ERROR", "UnknownError", False)
        else:
            key = (str(error.code), str(error.error_class), bool(error.retryable))
        counts[key] += 1
    categories = [
        {"code": code, "error_class": error_class, "retryable": retryable, "count": count}
        for (code, error_class, retryable), count in sorted(
            counts.items(), key=lambda entry: (-entry[1], entry[0][0], entry[0][1], entry[0][2])
        )
    ]
    return {"failed_calls": failed_calls, "categories": categories}


def build_provider_summaries(
    record: BenchmarkRunRecord,
    items: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    evaluations = [
        item["evaluation"]
        for item in items
        if item.get("evaluation") is not None
    ]
    config = record.config
    summaries: list[dict[str, Any]] = []
    for provider in config.providers:
        summary = summarize_provider(
            evaluations,
            provider_id=provider.id,
            k=config.k,
            bootstrap_samples=config.bootstrap_samples,
            seed=config.seed,
        )
        summary["name"] = provider.name
        summary["provider_key"] = provider.provider
        summary["execution_mode"] = provider.execution_mode
        summary["cost"] = _costs_for_provider(items, provider.id)
        summary["throughput"] = _throughput_for_provider(items, provider.id)
        summary["failure_breakdown"] = _failure_breakdown_for_provider(items, provider.id)
        summary["config_public"] = _public_provider_config(provider)
        summaries.append(summary)
    return summaries


def _run_clock(record: BenchmarkRunRecord) -> dict[str, Any]:
    elapsed = None
    if record.started_at:
        end = record.finished_at or record.updated_at
        elapsed = max(0.0, (end - record.started_at).total_seconds())
    return {
        "elapsed_seconds": round(elapsed, 3) if elapsed is not None else None,
        "started_at": record.started_at.isoformat() if record.started_at else None,
        "finished_at": record.finished_at.isoformat() if record.finished_at else None,
    }


def build_query_matrix(
    record: BenchmarkRunRecord,
    bundle: Any,
    items: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    by_pair = {(item["query_id"], item["provider_id"]): item for item in items}
    query_ids = {item["query_id"] for item in items}
    rows: list[dict[str, Any]] = []
    for query in bundle.queries:
        if query.id not in query_ids:
            continue
        provider_cells: dict[str, Any] = {}
        for provider in record.config.providers:
            item = by_pair.get((query.id, provider.id))
            if item is None:
                continue
            evaluation = item.get("evaluation")
            provider_cells[provider.id] = {
                "status": item["status"],
                "metrics": evaluation.metrics if evaluation else {},
                "latency_ms": item.get("latency_ms"),
                "attempts": item.get("attempts", 0),
                "retrieved_count": evaluation.retrieved_count if evaluation else 0,
                "relevant_count": evaluation.relevant_count if evaluation else 0,
                "error": item.get("error").model_dump(mode="json") if item.get("error") else None,
            }
        rows.append(
            {
                "query_id": query.id,
                "text": query.text,
                "language": query.language,
                "category": query.category,
                "difficulty": query.difficulty,
                "filters": query.filters,
                "has_access_context": query.access_context is not None,
                "providers": provider_cells,
            }
        )
    return rows


def build_query_detail(
    record: BenchmarkRunRecord,
    bundle: Any,
    items: list[dict[str, Any]],
    query_id: str,
    *,
    include_raw: bool = True,
) -> dict[str, Any]:
    query = next((candidate for candidate in bundle.queries if candidate.id == query_id), None)
    if query is None:
        raise NotFoundError(f"Query not found in run dataset: {query_id}")
    judgments = [
        {
            "document_id": judgment.document_id,
            "grade": judgment.grade,
            "rationale": judgment.rationale,
            "title": next(
                (doc.title for doc in bundle.documents if doc.id == judgment.document_id),
                judgment.document_id,
            ),
        }
        for judgment in bundle.judgments
        if judgment.query_id == query_id
    ]
    documents_by_id = {document.id: document for document in bundle.documents}
    provider_details: list[dict[str, Any]] = []
    for provider in record.config.providers:
        item = next(
            (entry for entry in items if entry["query_id"] == query_id and entry["provider_id"] == provider.id),
            None,
        )
        if item is None:
            continue
        evaluation = item.get("evaluation")
        response = item.get("response")
        response_payload: dict[str, Any] | None = None
        if response is not None:
            response_payload = response.model_dump(mode="json")
            if not include_raw:
                response_payload.pop("raw_response", None)
        hits: list[dict[str, Any]] = []
        if response is not None:
            for hit in response.hits:
                hit_payload = hit.model_dump(mode="json")
                document = documents_by_id.get(hit.document_id or "")
                hit_payload["document_exists_in_corpus"] = document is not None
                hit_payload["document_metadata"] = document.metadata if document else None
                hit_payload["judged_grade"] = next(
                    (
                        judgment["grade"]
                        for judgment in judgments
                        if judgment["document_id"] == hit.document_id
                    ),
                    None,
                )
                hits.append(hit_payload)
        provider_details.append(
            {
                "provider_id": provider.id,
                "name": provider.name,
                "provider_key": provider.provider,
                "execution_mode": provider.execution_mode,
                "status": item["status"],
                "attempts": item.get("attempts", 0),
                "started_at": item.get("started_at"),
                "finished_at": item.get("finished_at"),
                "latency_ms": item.get("latency_ms"),
                "metrics": evaluation.metrics if evaluation else {},
                "error": item["error"].model_dump(mode="json") if item.get("error") else None,
                "relevant_count": evaluation.relevant_count if evaluation is not None else None,
                "retrieved_count": evaluation.retrieved_count if evaluation is not None else None,
                "retry_count": evaluation.retry_count if evaluation is not None else 0,
                "throttled_count": evaluation.throttled_count if evaluation is not None else 0,
                "response": response_payload,
                "hits": hits,
            }
        )
    return {
        "query": query.model_dump(mode="json"),
        "judgments": judgments,
        "providers": provider_details,
    }


def limitations_for_run(
    record: BenchmarkRunRecord,
    bundle: Any,
    comparability: dict[str, Any],
) -> list[str]:
    limitations = [
        "Retrieval metrics use relevance judgments and returned order; native provider scores are diagnostics and are never compared numerically across providers.",
        "Unjudged documents are treated as non-relevant. Absolute scores depend on judgment completeness; unjudged top-K hit counts are reported separately.",
        "Bootstrap confidence intervals reflect query-sampling variability only; they do not cover annotation error, dataset-construction bias, provider index drift, or model-judge uncertainty.",
        "Latency is end-to-end client wall time for provider calls, including adapter overhead and bounded retries — not server-side latency or time to first token.",
        "Provider-side billing for failed or retried calls may be unobserved. Unknown costs are shown as unknown, never estimated without an explicit pricing basis.",
        "No grounded-answer, citation-correctness, or LLM-judge metrics are computed by this v0.1 retrieval benchmark run.",
    ]
    if bundle.manifest.synthetic:
        limitations.insert(
            0,
            "SYNTHETIC DATASET: results validate benchmark machinery and regression behavior; they are not evidence of real enterprise or vendor performance.",
        )
    if any(provider.execution_mode == "fixture" for provider in record.config.providers):
        limitations.insert(
            0,
            "FIXTURE EXECUTION: at least one provider used recorded raw fixtures. These validate adapter behavior, not live API performance.",
        )
    if not comparability.get("rankings_allowed", False):
        limitations.insert(
            0,
            "RANKINGS WITHHELD: comparability checks found integrity limitations. Side-by-side values remain diagnostic only.",
        )
    return limitations


def build_run_detail(
    store: RunStore,
    workspace: Workspace,
    run_id: str,
    *,
    include_queries: bool = True,
    include_query_hits: bool = True,
    include_raw: bool = False,
) -> dict[str, Any]:
    record, bundle = get_run_context(store, workspace, run_id)
    items = store.items(run_id)
    comparability = _run_comparability(record, workspace, bundle)
    provider_summaries = build_provider_summaries(record, items)
    totals = {
        "queries": len({item["query_id"] for item in items}),
        "provider_calls_total": len(items),
        "calls_completed": sum(1 for item in items if item["status"] == "completed"),
        "calls_failed": sum(1 for item in items if item["status"] == "failed"),
        "calls_cancelled": sum(1 for item in items if item["status"] == "cancelled"),
        "calls_pending": sum(1 for item in items if item["status"] == "pending"),
    }
    query_results: list[dict[str, Any]] = []
    if include_queries:
        if include_query_hits:
            for query in bundle.queries:
                if any(item["query_id"] == query.id for item in items):
                    query_results.append(
                        build_query_detail(record, bundle, items, query.id, include_raw=include_raw)
                    )
        else:
            query_results = build_query_matrix(record, bundle, items)
    run_payload = record.model_dump(mode="json")
    run_payload["name"] = record.config.name
    run_payload["clock"] = _run_clock(record)
    run_payload["config"]["providers"] = [
        _public_provider_config(provider) for provider in record.config.providers
    ]
    return {
        "run": run_payload,
        "progress": store.progress(run_id),
        "dataset": {
            "manifest": bundle.manifest.model_dump(mode="json"),
            "stats": dataset_stats(bundle),
        },
        "comparability": comparability,
        "totals": totals,
        "providers": provider_summaries,
        "query_results": query_results,
        "metric_definitions": METRIC_DEFINITIONS,
        "limitations": limitations_for_run(record, bundle, comparability),
        "events": store.events(run_id),
        "run_artifacts_note": "Raw provider responses are retained in the local SQLite database when store_raw_responses=true and are omitted from exported reports by default.",
    }


def _metric_names(summary_metrics: dict[str, Any]) -> set[str]:
    return set(summary_metrics)


def compare_runs(
    store: RunStore,
    workspace: Workspace,
    *,
    left_run_id: str,
    left_provider_id: str,
    right_run_id: str,
    right_provider_id: str,
    bootstrap_samples: int | None = None,
) -> dict[str, Any]:
    """Paired comparison of two run/provider results on the same frozen dataset."""

    left_record, left_bundle = get_run_context(store, workspace, left_run_id)
    right_record, right_bundle = get_run_context(store, workspace, right_run_id)
    if left_record.config.dataset_sha256 != right_record.config.dataset_sha256:
        raise ConfigError(
            "Refusing to compare runs from different dataset snapshots. Re-run both providers on the same dataset version."
        )
    for label, record, provider_id in (
        ("left", left_record, left_provider_id),
        ("right", right_record, right_provider_id),
    ):
        if provider_id not in {provider.id for provider in record.config.providers}:
            raise ConfigError(f"The {label} provider '{provider_id}' is not part of run {record.id}.")
    left_items = [item for item in store.items(left_run_id) if item["provider_id"] == left_provider_id]
    right_items = [item for item in store.items(right_run_id) if item["provider_id"] == right_provider_id]
    if not any(item["status"] == "completed" for item in left_items) or not any(
        item["status"] == "completed" for item in right_items
    ):
        raise RunStateError("Both sides need at least one completed query before they can be compared.")
    left_evals = [item["evaluation"] for item in left_items if item.get("evaluation") is not None]
    right_evals = [item["evaluation"] for item in right_items if item.get("evaluation") is not None]
    samples = bootstrap_samples if bootstrap_samples is not None else right_record.config.bootstrap_samples
    seed = right_record.config.seed
    # Build provider summaries with the requested comparison sample count.
    left_summary = summarize_provider(
        left_evals,
        provider_id=left_provider_id,
        k=left_record.config.k,
        bootstrap_samples=samples,
        seed=left_record.config.seed,
    )
    right_summary = summarize_provider(
        right_evals,
        provider_id=right_provider_id,
        k=right_record.config.k,
        bootstrap_samples=samples,
        seed=right_record.config.seed,
    )
    same_k = left_record.config.k == right_record.config.k
    same_relevance_threshold = (
        left_record.config.relevance_threshold == right_record.config.relevance_threshold
    )
    left_metric_keys = _metric_names(left_summary["metrics"])
    right_metric_keys = _metric_names(right_summary["metrics"])
    common_metric_keys = sorted(left_metric_keys & right_metric_keys) if same_k else []
    left_provider = next(p for p in left_record.config.providers if p.id == left_provider_id)
    right_provider = next(p for p in right_record.config.providers if p.id == right_provider_id)
    left_comparability = _run_comparability(left_record, workspace, left_bundle)
    right_comparability = _run_comparability(right_record, workspace, right_bundle)
    cross_check_errors: list[str] = []

    def selected_capabilities(record: BenchmarkRunRecord, bundle: Any, provider_id: str) -> Any:
        provider_config = next(p for p in record.config.providers if p.id == provider_id)
        try:
            return create_provider(provider_config, workspace=workspace, bundle=bundle).capabilities
        except Exception as exc:
            cross_check_errors.append(f"{provider_id}: {type(exc).__name__}: {str(exc)[:200]}")
            return None

    left_capabilities = selected_capabilities(left_record, left_bundle, left_provider_id)
    right_capabilities = selected_capabilities(right_record, right_bundle, right_provider_id)
    if left_capabilities is not None and right_capabilities is not None:
        cross_checks = evaluate_cross_run_checks(
            left_provider=left_provider,
            left_capabilities=left_capabilities,
            right_provider=right_provider,
            right_capabilities=right_capabilities,
        )
    else:
        cross_checks = [
            {
                "id": check_id,
                "title": title,
                "passed": False,
                "severity": "blocker",
                "impact": "blocks_ranking",
                "detail": "Could not construct selected provider capabilities: "
                + "; ".join(cross_check_errors),
                "remediation": "Repair provider configuration or data access, then re-run preflight.",
            }
            for check_id, title in (
                ("cross_run_result_unit", "Selected providers compare the same result unit"),
                ("cross_run_freshness", "Selected providers declare equivalent index freshness"),
            )
        ]
    cross_ok = all(check["passed"] for check in cross_checks)
    left_completed_ids = {e.query_id for e in left_evals if e.status == "completed"}
    right_completed_ids = {e.query_id for e in right_evals if e.status == "completed"}
    paired_query_ids = sorted(left_completed_ids & right_completed_ids)
    overlap_passed = len(paired_query_ids) >= 2
    overlap_detail = (
        f"{len(paired_query_ids)} query id(s) completed on both sides; "
        "paired bootstrap comparison requires at least 2 shared completed queries."
    )
    rankings_allowed = bool(
        left_comparability.get("rankings_allowed")
        and right_comparability.get("rankings_allowed")
        and same_k
        and same_relevance_threshold
        and cross_ok
        and overlap_passed
    )
    checks = [
        {
            "id": "same_dataset_snapshot",
            "title": "Runs use the same frozen dataset snapshot",
            "passed": True,
            "severity": "pass",
            "impact": "blocks_ranking",
            "detail": f"Both runs use dataset {left_bundle.manifest.id}@{left_bundle.manifest.version} with matching content digest.",
            "remediation": None,
        },
        {
            "id": "same_top_k",
            "title": "Both runs evaluate the same top-K",
            "passed": same_k,
            "severity": "warning",
            "impact": "blocks_ranking",
            "detail": f"Left k={left_record.config.k}; right k={right_record.config.k}.",
            "remediation": "Re-run both sides with the same K before comparing metrics.",
        },
        {
            "id": "same_relevance_threshold",
            "title": "Both runs use the same relevance threshold",
            "passed": same_relevance_threshold,
            "severity": "pass" if same_relevance_threshold else "warning",
            "impact": "blocks_ranking",
            "detail": (
                f"Left relevance threshold={left_record.config.relevance_threshold}; "
                f"right relevance threshold={right_record.config.relevance_threshold}."
            ),
            "remediation": None
            if same_relevance_threshold
            else "Re-run both sides with the same relevance threshold before comparing metrics.",
        },
        {
            "id": "same_query_set",
            "title": "Both sides have defined paired observations",
            "passed": overlap_passed,
            "severity": "pass" if overlap_passed else "warning",
            "impact": "blocks_ranking",
            "detail": overlap_detail
            + f" Left completed queries={left_summary['queries_completed']}, right completed queries={right_summary['queries_completed']}.",
            "remediation": None
            if overlap_passed
            else "Run both providers on at least two shared queries before comparing rankings.",
        },
        *cross_checks,
        {
            "id": "left_run_comparability",
            "title": "Left run passed comparability checks",
            "passed": bool(left_comparability.get("rankings_allowed")),
            "severity": "warning",
            "impact": "blocks_ranking",
            "detail": left_comparability.get("summary", ""),
            "remediation": "Open the left run to inspect its comparability findings.",
        },
        {
            "id": "right_run_comparability",
            "title": "Right run passed comparability checks",
            "passed": bool(right_comparability.get("rankings_allowed")),
            "severity": "warning",
            "impact": "blocks_ranking",
            "detail": right_comparability.get("summary", ""),
            "remediation": "Open the right run to inspect its comparability findings.",
        },
    ]
    metric_results: dict[str, Any] = {}
    for key in common_metric_keys:
        # Align paired observations by query id using each side's own evaluations.
        left_series = {
            evaluation.query_id: evaluation.metrics.get(key)
            for evaluation in left_evals
            if evaluation.status == "completed"
        }
        right_series = {
            evaluation.query_id: evaluation.metrics.get(key)
            for evaluation in right_evals
            if evaluation.status == "completed"
        }
        paired = paired_bootstrap_difference(
            left_series,
            right_series,
            samples=samples,
            seed=seed + sum(ord(char) for char in f"{left_provider_id}:{right_provider_id}:{key}"),
        )
        paired.update(
            {
                "metric_key": key,
                "definition": METRIC_DEFINITIONS.get(key.split("@", 1)[0], ""),
                "unit": "0–1",
                "direction": "right_minus_left",
                "left_summary": left_summary["metrics"].get(key, {}),
                "right_summary": right_summary["metrics"].get(key, {}),
            }
        )
        metric_results[key] = paired
    query_metrics: dict[str, dict[str, dict[str, Any]]] = {"left": {}, "right": {}}
    for side, evaluations in (("left", left_evals), ("right", right_evals)):
        for evaluation in evaluations:
            query_metrics[side].setdefault(evaluation.query_id, {})[evaluation.provider_id] = {
                "status": evaluation.status,
                "metrics": evaluation.metrics,
                "relevant_count": evaluation.relevant_count,
                "retrieved_count": evaluation.retrieved_count,
                "error": evaluation.error.model_dump(mode="json") if evaluation.error else None,
            }
    if not same_k or not cross_ok or not paired_query_ids:
        status = "not_comparable"
    elif rankings_allowed and not any(not check["passed"] for check in checks):
        status = "comparable"
    else:
        status = "limited"
    return {
        "left": {
            "run_id": left_run_id,
            "run_name": left_record.config.name,
            "provider_id": left_provider_id,
            "provider_name": left_provider.name,
            "provider_key": left_provider.provider,
            "execution_mode": left_provider.execution_mode,
            "k": left_record.config.k,
            "status": left_record.status,
            "created_at": left_record.created_at.isoformat(),
            "summary": left_summary,
            "comparability": left_comparability,
        },
        "right": {
            "run_id": right_run_id,
            "run_name": right_record.config.name,
            "provider_id": right_provider_id,
            "provider_name": right_provider.name,
            "provider_key": right_provider.provider,
            "execution_mode": right_provider.execution_mode,
            "k": right_record.config.k,
            "status": right_record.status,
            "created_at": right_record.created_at.isoformat(),
            "summary": right_summary,
            "comparability": right_comparability,
        },
        "dataset": {
            "id": left_bundle.manifest.id,
            "version": left_bundle.manifest.version,
            "synthetic": left_bundle.manifest.synthetic,
            "sha256": left_bundle.manifest.content_sha256,
        },
        "status": status,
        "rankings_allowed": rankings_allowed,
        "same_k": same_k,
        "checks": checks,
        "metrics": metric_results,
        "query_metrics": query_metrics,
        "query_meta": {
            query.id: {
                "text": query.text,
                "category": query.category,
                "language": query.language,
                "difficulty": query.difficulty,
            }
            for query in left_bundle.queries
        },
        "samples": samples,
        "limitations": limitations_for_run(
            right_record,
            right_bundle,
            {
                "rankings_allowed": rankings_allowed,
            },
        ),
        "comparison_summary": (
            "Paired comparison uses only queries with a defined metric on both sides; confidence intervals are seeded percentile bootstrap intervals over right minus left."
        ),
    }


_LOWER_IS_BETTER_METRIC_BASES = frozenset({"duplicate_rate", "missing_source_rate"})


def regression_gate(comparison: dict[str, Any], metric_key: str, max_drop: float) -> dict[str, Any]:
    """Evaluate one pre-declared regression gate on an already paired comparison.

    The gate is a deterministic decision about a chosen metric and tolerance; it
    is not a new test and does not turn a limited comparability warning into a
    ranking claim. ``max_drop`` is in the metric's 0–1 units.
    """

    if isinstance(max_drop, bool) or not isinstance(max_drop, (int, float)) or not 0.0 <= max_drop <= 1.0:
        raise ConfigError("max_drop must be a finite number between 0 and 1.")
    result: dict[str, Any] = {
        "metric": metric_key,
        "max_drop": float(max_drop),
        "decision": "not_evaluated",
        "regressed": False,
        "comparison_status": comparison.get("status"),
        "rankings_allowed": bool(comparison.get("rankings_allowed")),
    }
    if not comparison.get("rankings_allowed"):
        result["reason"] = (
            "Comparison rankings are withheld by the comparability checks; the gate is not evaluated. "
            "This is not evidence of no regression."
        )
        return result
    metric = comparison.get("metrics", {}).get(metric_key)
    if metric is None:
        result["reason"] = "Metric is not present on both sides (check top-K and metric key)."
        return result
    lower_is_better = metric_key.split("@", 1)[0] in _LOWER_IS_BETTER_METRIC_BASES
    result["direction"] = "lower_is_better" if lower_is_better else "higher_is_better"
    difference = metric.get("difference")
    ci_low = metric.get("ci_low")
    ci_high = metric.get("ci_high")
    n = int(metric.get("n") or 0)
    if difference is None or ci_low is None or ci_high is None or n < 2:
        result["reason"] = (
            "Not enough paired observations / bootstrap draws to evaluate a regression. "
            "This is not evidence of no regression."
        )
        result["decision"] = "insufficient_evidence"
        result["n"] = n
        return result
    if lower_is_better:
        regressed = difference >= abs(max_drop) and ci_low > 0
        rule = (
            "Regress only when the paired difference >= max_drop AND the 95% percentile bootstrap CI lower "
            "bound > 0 (a higher duplicate/missing-source rate is worse)."
        )
    else:
        regressed = difference <= -abs(max_drop) and ci_high < 0
        rule = (
            "Regress only when the paired difference <= -max_drop AND the 95% percentile bootstrap CI upper "
            "bound < 0."
        )
    result.update(
        {
            "decision": "regression_detected" if regressed else "no_regression_detected",
            "regressed": regressed,
            "difference": difference,
            "ci_low": ci_low,
            "ci_high": ci_high,
            "n": n,
            "rule": rule,
            "caveat": (
                "Gate uses paired query-level CI for one metric only; it does not model annotation error, "
                "non-stationarity, or multiple comparisons."
            ),
        }
    )
    return result
