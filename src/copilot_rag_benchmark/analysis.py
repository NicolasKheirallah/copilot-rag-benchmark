"""Read-side analysis: run summaries, query-level evidence, and comparisons."""

from __future__ import annotations

import contextlib
from collections import defaultdict
from typing import Any

from .comparability import evaluate_cross_run_checks
from .datasets import DatasetStore, content_sha256, dataset_manifest_sha256, dataset_stats
from .errors import ConfigError, NotFoundError, RunStateError
from .metrics import LOWER_IS_BETTER_METRIC_BASES, METRIC_DEFINITIONS, threshold_sensitivity_evaluations
from .models import BenchmarkRunRecord
from .providers import create_provider
from .providers.registry import provider_capabilities
from .runner import preflight_config
from .statistics import (
    MIN_BOOTSTRAP_SAMPLES_FOR_DECISION,
    clustered_paired_bootstrap_difference,
    failure_penalized_metric_series,
    holm_adjust_p_values,
    paired_bootstrap_difference,
    paired_power_simulation,
    paired_tost_equivalence,
    summarize_provider,
)
from .store import RunStore
from .util import parse_utc, redact_mapping
from .workspace import Workspace


def public_provider_config(provider: Any) -> dict[str, Any]:
    data = provider.model_dump(mode="json")
    settings = dict(data.get("settings") or {})
    # Provider configs must never contain secrets; also avoid exporting machine-
    # specific fixture paths in reports and comparison payloads.
    if "fixture_path" in settings and isinstance(settings["fixture_path"], str):
        settings["fixture_path"] = settings["fixture_path"].replace("\\", "/").rsplit("/", 1)[-1]
    data["settings"] = redact_mapping(settings)
    return data


def get_run_context(store: RunStore, workspace: Workspace, run_id: str) -> tuple[BenchmarkRunRecord, Any]:
    record = store.require_run(run_id)
    bundle = DatasetStore(workspace).load(record.config.dataset_id, record.config.dataset_version)
    if record.config.dataset_sha256 and content_sha256(bundle) != record.config.dataset_sha256:
        raise ConfigError(
            "The dataset changed after this run was created; refusing to present results against different judgments."
        )
    if (
        record.config.dataset_manifest_sha256 is not None
        and dataset_manifest_sha256(bundle) != record.config.dataset_manifest_sha256
    ):
        raise ConfigError(
            "The dataset manifest/provenance changed after this run was created; refusing to present "
            "results under rewritten provenance."
        )
    return record, bundle


def _observed_ranking_check(record: BenchmarkRunRecord, items: list[dict[str, Any]] | None) -> dict[str, Any] | None:
    if not items:
        return None
    provider_ids = {provider.id for provider in record.config.providers}
    observed: dict[str, set[str]] = {}
    for item in items:
        if item["provider_id"] not in provider_ids or item["status"] != "completed":
            continue
        response = item.get("response")
        if response is None:
            continue
        observed.setdefault(item["provider_id"], set()).add(response.ranking_policy)
    if not observed:
        return None
    all_policies = set().union(*observed.values())
    stable_single_policy = all(len(policies) == 1 for policies in observed.values())
    passed = stable_single_policy and all_policies != {"unranked"}
    text = "; ".join(
        f"{provider_id}={','.join(sorted(policies))}" for provider_id, policies in sorted(observed.items())
    )
    return {
        "id": "observed_ranking_semantics",
        "title": "Persisted responses support their declared ranking semantics",
        "passed": passed,
        "severity": "pass" if passed else "warning",
        "impact": "blocks_ranking",
        "detail": (
            f"Observed response ranking policies: {text}."
            + (
                " All completed responses use one rank-bearing policy."
                if passed
                else " Unranked or policy-changing responses make cross-query ranking interpretation unsafe."
            )
        ),
        "remediation": (
            "Keep one rank-bearing ordering policy across completed responses, or analyze the affected "
            "queries as separate limited diagnostics without gating on rank metrics."
        ),
    }


def _observed_capability_contract_check(record: BenchmarkRunRecord, items: list[dict[str, Any]] | None) -> dict[str, Any] | None:
    """Compare persisted responses with declared provider capabilities.

    Declared ranked policies may degrade to ``unranked`` when a response lacks
    the evidence needed to rank. An ``unranked`` declaration cannot emit a
    ranked policy, and source unit, numeric-score and max-top-K declarations
    are hard contracts for completed responses.
    """
    if not items:
        return None
    providers = {provider.id: provider for provider in record.config.providers}
    violations: list[str] = []
    observed = 0
    for item in items:
        provider_id = item["provider_id"]
        if provider_id not in providers or item["status"] != "completed":
            continue
        response = item.get("response")
        if response is None:
            continue
        observed += 1
        capabilities = provider_capabilities(providers[provider_id])
        if response.source_unit != capabilities.result_unit:
            violations.append(
                f"{provider_id}: response source_unit={response.source_unit!r}, "
                f"declared {capabilities.result_unit!r}"
            )
        allowed_policies = (
            {"unranked"}
            if capabilities.ranking_policy == "unranked"
            else {capabilities.ranking_policy, "unranked"}
        )
        if response.ranking_policy not in allowed_policies:
            violations.append(
                f"{provider_id}: response ranking_policy={response.ranking_policy!r}, "
                f"declared {capabilities.ranking_policy!r}"
            )
        if not capabilities.relevance_scores and any(hit.score is not None for hit in response.hits):
            violations.append(f"{provider_id}: declared relevance_scores=false but returned numeric hit scores")
        if capabilities.max_top_k is not None and len(response.hits) > capabilities.max_top_k:
            violations.append(
                f"{provider_id}: returned {len(response.hits)} hits beyond declared max_top_k={capabilities.max_top_k}"
            )
    if observed == 0:
        return None
    unique = sorted(set(violations))
    return {
        "id": "observed_capability_contract",
        "title": "Persisted responses respect declared provider capabilities",
        "passed": not unique,
        "severity": "pass" if not unique else "warning",
        "impact": "blocks_ranking",
        "detail": (
            f"Observed {observed} completed responses against declared capability contracts (source unit, "
            "ranking policy, numeric-score and max-top-K semantics). "
            + ("All observed responses respect the declared contract." if not unique else "; ".join(unique[:20]))
        ),
        "remediation": (
            None
            if not unique
            else "Correct the adapter response or its declared capabilities, then rerun before treating the comparison as ranked."
        ),
    }


def _run_comparability(
    record: BenchmarkRunRecord,
    workspace: Workspace,
    bundle: Any,
    *,
    items: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    try:
        report = preflight_config(record.config, workspace=workspace, bundle=bundle)["comparability"]
        terminal_complete = record.status in {"completed", "completed_with_errors"}
        extra_checks: list[dict[str, Any]] = [
            {
                "id": "run_completeness",
                "title": "Run is terminal before ranking interpretation",
                "passed": terminal_complete,
                "severity": "pass" if terminal_complete else "warning",
                "impact": "blocks_ranking",
                "detail": (
                    f"Run status is {record.status}. "
                    + (
                        "Terminal results may be interpreted under the other comparability checks; "
                        "completed-with-errors runs use explicit failure penalties."
                        if terminal_complete
                        else "Interim, paused, cancelled, or failed runs are diagnostic snapshots only; "
                        "rankings and regression gates are withheld until a terminal run is available."
                    )
                ),
                "remediation": (
                    None
                    if terminal_complete
                    else "Wait for the run to finish or resume it, then re-open the completed snapshot."
                ),
            }
        ]
        observed = _observed_ranking_check(record, items)
        if observed is not None:
            extra_checks.append(observed)
        observed_contract = _observed_capability_contract_check(record, items)
        if observed_contract is not None:
            extra_checks.append(observed_contract)
        if extra_checks:
            report = {**report, "checks": [*report["checks"], *extra_checks]}
            failed = [check for check in report["checks"] if not check["passed"]]
            blockers = [check for check in failed if check["severity"] == "blocker"]
            warnings = [check for check in failed if check["severity"] == "warning"]
            rankings_allowed = not any(
                (not check["passed"]) and check.get("impact") == "blocks_ranking"
                for check in report["checks"]
            )
            status = "not_comparable" if blockers else "limited" if warnings else "comparable"
            report.update(
                {
                    "blockers": blockers,
                    "warnings": warnings,
                    "rankings_allowed": rankings_allowed,
                    "status": status,
                    "summary": (
                        report["summary"]
                        if rankings_allowed
                        else "Ranking interpretation is withheld by a run-level comparability check; "
                        "side-by-side values remain diagnostic only."
                    ),
                }
            )
        return report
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
        summary["config_public"] = public_provider_config(provider)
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
    include_threshold_sensitivity: bool = False,
) -> dict[str, Any]:
    record, bundle = get_run_context(store, workspace, run_id)
    items = store.items(run_id)
    comparability = _run_comparability(record, workspace, bundle, items=items)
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
        public_provider_config(provider) for provider in record.config.providers
    ]
    result = {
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
    if include_threshold_sensitivity:
        result["threshold_sensitivity"] = build_threshold_sensitivity(store, workspace, run_id)
    return result


def _metric_names(summary_metrics: dict[str, Any]) -> set[str]:
    return set(summary_metrics)


def build_threshold_sensitivity(
    store: RunStore,
    workspace: Workspace,
    run_id: str,
    *,
    thresholds: list[int] | None = None,
) -> dict[str, Any]:
    """Auxiliary completed-only threshold sensitivity for one run.

    Recomputes each completed response at the requested binary relevance
    thresholds. Failed calls are excluded, so this is not an intent-to-treat
    primary metric and never changes stored evaluations or rankings.
    """
    record, bundle = get_run_context(store, workspace, run_id)
    items = store.items(run_id)
    if thresholds is None:
        thresholds = sorted({judgment.grade for judgment in bundle.judgments if judgment.grade > 0})
        if not thresholds:
            thresholds = [record.config.relevance_threshold]
    thresholds = sorted(set(thresholds))
    if not thresholds or any(
        isinstance(value, bool) or not isinstance(value, int) or value < 1 for value in thresholds
    ):
        raise ValueError("thresholds must be non-empty integers of at least 1")
    rows = []
    for threshold in thresholds:
        provider_rows = []
        for provider in record.config.providers:
            evaluations = []
            for item in items:
                if item["provider_id"] != provider.id or item["status"] != "completed":
                    continue
                response = item.get("response")
                if response is None:
                    continue
                evaluation = threshold_sensitivity_evaluations(
                    query_id=item["query_id"],
                    provider_id=provider.id,
                    response=response,
                    judgments=bundle.judgments,
                    k=record.config.k,
                    thresholds=[threshold],
                )[threshold]
                evaluations.append(evaluation)
            summary = summarize_provider(
                evaluations,
                provider_id=provider.id,
                k=record.config.k,
                bootstrap_samples=record.config.bootstrap_samples,
                seed=record.config.seed,
            )
            provider_rows.append(
                {
                    "provider_id": provider.id,
                    "queries_completed": summary["queries_completed"],
                    "metrics": {
                        key: {
                            "mean": value.get("mean"),
                            "ci_low": value.get("ci_low"),
                            "ci_high": value.get("ci_high"),
                            "n": value.get("n"),
                            "missing": value.get("missing"),
                        }
                        for key, value in summary["metrics"].items()
                    },
                }
            )
        rows.append(
            {
                "threshold": threshold,
                "is_primary_threshold": threshold == record.config.relevance_threshold,
                "providers": provider_rows,
            }
        )
    return {
        "run_id": run_id,
        "primary_relevance_threshold": record.config.relevance_threshold,
        "k": record.config.k,
        "method": "completed-responses-only auxiliary recomputation",
        "caveat": (
            "Recomputed from persisted completed responses and judgments; failed calls are excluded. "
            "This is not an intent-to-treat primary metric, does not change stored evaluations and must not replace rankings."
        ),
        "thresholds": rows,
    }


def compare_runs(
    store: RunStore,
    workspace: Workspace,
    *,
    left_run_id: str,
    left_provider_id: str,
    right_run_id: str,
    right_provider_id: str,
    bootstrap_samples: int | None = None,
    power_simulation: bool = False,
    equivalence_margin: float | None = None,
    cluster_by: str | None = None,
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
    left_seed = left_record.config.seed
    right_seed = right_record.config.seed
    # Argument-order invariance: select draw count and seed symmetrically from
    # both runs and record every component in the comparison payload.
    samples = (
        bootstrap_samples
        if bootstrap_samples is not None
        else min(left_record.config.bootstrap_samples, right_record.config.bootstrap_samples)
    )
    seed = min(left_seed, right_seed)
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
    common_metric_keys = (
        sorted(
            key
            for key in (left_metric_keys & right_metric_keys)
            if key.split("@", 1)[0] != "coverage"
        )
        if same_k
        else []
    )
    left_provider = next(p for p in left_record.config.providers if p.id == left_provider_id)
    right_provider = next(p for p in right_record.config.providers if p.id == right_provider_id)
    left_comparability = _run_comparability(
        left_record, workspace, left_bundle, items=left_items
    )
    right_comparability = _run_comparability(
        right_record, workspace, right_bundle, items=right_items
    )
    cross_check_errors: list[str] = []

    def selected_capabilities(record: BenchmarkRunRecord, bundle: Any, provider_id: str) -> Any:
        provider_config = next(p for p in record.config.providers if p.id == provider_id)
        try:
            provider = create_provider(provider_config, workspace=workspace, bundle=bundle)
            try:
                return provider.capabilities
            finally:
                with contextlib.suppress(Exception):
                    provider.close()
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
                ("cross_run_index_snapshot", "Selected providers declare equivalent immutable index snapshot identity"),
            )
        ]
    cross_ok = all(check["passed"] for check in cross_checks)
    left_attempted_ids = {e.query_id for e in left_evals}
    right_attempted_ids = {e.query_id for e in right_evals}
    attempted_sets_match = left_attempted_ids == right_attempted_ids
    paired_query_ids = sorted(
        left_attempted_ids | right_attempted_ids
        if attempted_sets_match
        else left_attempted_ids & right_attempted_ids
    )
    overlap_passed = attempted_sets_match and len(paired_query_ids) >= 2
    left_failed_ids = {e.query_id for e in left_evals if e.status == "failed"}
    right_failed_ids = {e.query_id for e in right_evals if e.status == "failed"}
    failure_counts_match = len(left_failed_ids) == len(right_failed_ids)
    overlap_detail = (
        f"Attempted query ids: left={len(left_attempted_ids)}, right={len(right_attempted_ids)}; "
        f"paired ids={len(paired_query_ids)}; failed calls: "
        f"left={len(left_failed_ids)}, right={len(right_failed_ids)}. "
        "Paired intent-to-treat comparison requires identical attempted query sets with at least 2 ids."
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
            "severity": "pass" if same_k else "warning",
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
            "title": "Both sides attempted the same query set",
            "passed": overlap_passed,
            "severity": "pass" if overlap_passed else "warning",
            "impact": "blocks_ranking",
            "detail": overlap_detail
            + f" Left completed={left_summary['queries_completed']}, right completed={right_summary['queries_completed']}.",
            "remediation": None
            if overlap_passed
            else "Run both providers on the same query ids before comparing; partial or subset runs are not a paired benchmark.",
        },
        {
            "id": "paired_failure_parity",
            "title": "Failures are balanced or explicitly penalized",
            "passed": failure_counts_match,
            "severity": "pass" if failure_counts_match else "warning",
            "impact": "discloses_paired_failures",
            "detail": (
                f"Failed calls: left={len(left_failed_ids)}, right={len(right_failed_ids)}. "
                "Failed calls remain in the intent-to-treat paired series: 0.0 for higher-is-better "
                "metrics and 1.0 for lower-is-better rates. They are never silently dropped."
            ),
            "remediation": None
            if failure_counts_match
            else "Inspect failure causes; the comparison is limited, and failed calls are penalized in the gate series.",
        },
        *cross_checks,
        {
            "id": "left_run_comparability",
            "title": "Left run passed comparability checks",
            "passed": bool(left_comparability.get("rankings_allowed")),
            "severity": "pass" if left_comparability.get("rankings_allowed") else "warning",
            "impact": "blocks_ranking",
            "detail": left_comparability.get("summary", ""),
            "remediation": "Open the left run to inspect its comparability findings.",
        },
        {
            "id": "right_run_comparability",
            "title": "Right run passed comparability checks",
            "passed": bool(right_comparability.get("rankings_allowed")),
            "severity": "pass" if right_comparability.get("rankings_allowed") else "warning",
            "impact": "blocks_ranking",
            "detail": right_comparability.get("summary", ""),
            "remediation": "Open the right run to inspect its comparability findings.",
        },
    ]
    paired_id_set = set(paired_query_ids)
    left_series_all = {
        key: failure_penalized_metric_series(
            left_evals, provider_id=left_provider_id, metric_key=key
        )
        for key in common_metric_keys
    }
    right_series_all = {
        key: failure_penalized_metric_series(
            right_evals, provider_id=right_provider_id, metric_key=key
        )
        for key in common_metric_keys
    }
    cluster_labels: dict[str, str] | None = None
    if cluster_by is not None:
        if cluster_by != "category":
            raise ConfigError("cluster_by currently supports only 'category' (dataset query category).")
        cluster_labels = {query.id: (query.category or "uncategorized") for query in left_bundle.queries}
    metric_results: dict[str, Any] = {}
    for key in common_metric_keys:
        # Intent-to-treat alignment: every attempted query in the shared paired
        # set contributes a penalty when that side failed. Only absent ids from
        # a mismatched/partial run are excluded (and rankings are already blocked).
        left_series = {
            query_id: left_series_all[key][query_id]
            for query_id in paired_query_ids
            if query_id in left_series_all[key]
        }
        right_series = {
            query_id: right_series_all[key][query_id]
            for query_id in paired_query_ids
            if query_id in right_series_all[key]
        }
        metric_seed = seed + sum(ord(char) for char in f"{left_provider_id}:{right_provider_id}:{key}")
        paired = paired_bootstrap_difference(
            left_series,
            right_series,
            samples=samples,
            seed=metric_seed,
        )
        differences_for_sim = [
            right_series[query_id] - left_series[query_id]
            for query_id in paired_query_ids
            if left_series.get(query_id) is not None and right_series.get(query_id) is not None
        ]
        if power_simulation:
            paired["power_simulation"] = paired_power_simulation(
                differences_for_sim, seed=metric_seed + 7907
            )
        if equivalence_margin is not None:
            paired["equivalence"] = paired_tost_equivalence(
                differences_for_sim, margin=equivalence_margin
            )
        if cluster_labels is not None:
            paired["cluster_bootstrap"] = clustered_paired_bootstrap_difference(
                left_series, right_series, cluster_labels, samples=samples, seed=metric_seed
            )
        paired.update(
            {
                "metric_key": key,
                "definition": METRIC_DEFINITIONS.get(key.split("@", 1)[0], ""),
                "unit": "0–1",
                "direction": "right_minus_left",
                "failure_penalized": True,
                "failed_calls_penalized_left": sum(
                    1 for query_id in left_failed_ids & paired_id_set
                    if left_series.get(query_id) is not None
                ),
                "failed_calls_penalized_right": sum(
                    1 for query_id in right_failed_ids & paired_id_set
                    if right_series.get(query_id) is not None
                ),
                "left_summary": left_summary["metrics"].get(key, {}),
                "right_summary": right_summary["metrics"].get(key, {}),
            }
        )
        metric_results[key] = paired
    adjusted_p_values = holm_adjust_p_values(
        {key: value.get("p_value") for key, value in metric_results.items()}
    )
    for key, adjusted in adjusted_p_values.items():
        metric_results[key]["p_value_holm"] = adjusted
        metric_results[key]["multiple_comparison_correction"] = (
            "Holm-Bonferroni across all paired metric keys in this comparison"
        )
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
        "minimum_decision_bootstrap_samples": MIN_BOOTSTRAP_SAMPLES_FOR_DECISION,
        **({"cluster_by": cluster_by} if cluster_by is not None else {}),
        "seed_used": seed,
        "left_seed": left_seed,
        "right_seed": right_seed,
        "left_bootstrap_samples": left_record.config.bootstrap_samples,
        "right_bootstrap_samples": right_record.config.bootstrap_samples,
        "limitations": limitations_for_run(
            right_record,
            right_bundle,
            {
                "rankings_allowed": rankings_allowed,
            },
        ),
        "comparison_summary": (
            "Intent-to-treat paired comparison over the shared attempted query set: failed calls are "
            "penalized as 0.0 for higher-is-better metrics and 1.0 for lower-is-better rates, while "
            "structurally undefined completed metrics stay missing. Confidence intervals are seeded "
            "percentile bootstrap intervals over right minus left; two-sided paired sign-flip p-values "
            "are Holm-adjusted across the displayed metrics. These are not equivalence tests or proof "
            "of practical significance."
        ),
    }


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
    lower_is_better = metric_key.split("@", 1)[0] in LOWER_IS_BETTER_METRIC_BASES
    result["direction"] = "lower_is_better" if lower_is_better else "higher_is_better"
    difference = metric.get("difference")
    ci_low = metric.get("ci_low")
    ci_high = metric.get("ci_high")
    n = int(metric.get("n") or 0)
    effective_draws = comparison.get("samples", metric.get("bootstrap_samples"))
    result["effective_bootstrap_samples"] = effective_draws
    result["required_bootstrap_samples"] = MIN_BOOTSTRAP_SAMPLES_FOR_DECISION
    if (
        isinstance(effective_draws, bool)
        or not isinstance(effective_draws, (int, float))
        or effective_draws < MIN_BOOTSTRAP_SAMPLES_FOR_DECISION
    ):
        result["reason"] = (
            f"Effective bootstrap draws ({effective_draws!r}) are below the documented minimum "
            f"{MIN_BOOTSTRAP_SAMPLES_FOR_DECISION} for a release decision. "
            "This is not evidence of no regression."
        )
        result["decision"] = "insufficient_evidence"
        result["n"] = n
        return result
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
        non_inferior = ci_high <= abs(max_drop)
        worse_side_bound = ci_high
        rule = (
            "Regression is detected when the paired difference >= max_drop AND the 95% percentile "
            "bootstrap CI lower bound > 0. No-regression evidence requires the worse-side CI upper "
            "bound <= max_drop (non-inferiority within tolerance); otherwise the decision is inconclusive. "
            "A higher duplicate/missing-source rate is worse."
        )
    else:
        regressed = difference <= -abs(max_drop) and ci_high < 0
        non_inferior = ci_low >= -abs(max_drop)
        worse_side_bound = ci_low
        rule = (
            "Regression is detected when the paired difference <= -max_drop AND the 95% percentile "
            "bootstrap CI upper bound < 0. No-regression evidence requires the worse-side CI lower "
            "bound >= -max_drop (non-inferiority within tolerance); otherwise the decision is inconclusive."
        )
    if regressed:
        decision = "regression_detected"
    elif non_inferior:
        decision = "no_regression_detected"
    else:
        decision = "inconclusive"
    result.update(
        {
            "decision": decision,
            "regressed": regressed,
            "difference": difference,
            "ci_low": ci_low,
            "ci_high": ci_high,
            "worse_side_ci_bound": worse_side_bound,
            "non_inferiority_tolerance": abs(max_drop),
            "non_inferior": bool(non_inferior),
            "n": n,
            "rule": rule,
            "caveat": (
                "Gate uses paired query-level CI for one metric only; it does not model annotation error, "
                "non-stationarity, or multiplicity. Inconclusive is not a pass; non-inferiority is bounded "
                "by the declared tolerance, not proof of equivalence or superiority."
            ),
        }
    )
    return result
