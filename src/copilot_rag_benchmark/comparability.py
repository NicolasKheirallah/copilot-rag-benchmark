"""Explicit comparability checks for provider comparisons.

Cross-provider metrics are only meaningful when providers answer the same
queries against a comparable corpus, with equivalent filters, access context,
result units, and result limits. This module never hides a mismatch behind a
ranking: `rankings_allowed` becomes false for integrity failures.
"""

from __future__ import annotations

from collections import defaultdict
from typing import Any

from .errors import BenchmarkError
from .models import DatasetBundle, ProviderCapabilities, RunConfig


def _check(
    check_id: str,
    title: str,
    *,
    passed: bool,
    severity: str = "warning",
    impact: str = "blocks_ranking",
    detail: str,
    remediation: str | None = None,
) -> dict[str, Any]:
    return {
        "id": check_id,
        "title": title,
        "passed": passed,
        "severity": "pass" if passed else severity,
        "impact": impact,
        "detail": detail,
        "remediation": remediation,
    }


def collect_filter_errors(
    providers: list[Any],
    bundle: DatasetBundle,
    *,
    query_ids: set[str] | None = None,
) -> dict[str, list[str]]:
    """Dry-run canonical filter translation/validation for each provider."""

    errors: dict[str, list[str]] = {}
    for provider in providers:
        seen: set[str] = set()
        provider_errors: list[str] = []
        for query in bundle.queries:
            if query_ids is not None and query.id not in query_ids:
                continue
            if not query.filters:
                continue
            import json

            marker = json.dumps(query.filters, sort_keys=True, ensure_ascii=False)
            if marker in seen:
                continue
            seen.add(marker)
            try:
                provider.validate_query_filters(query)
            except BenchmarkError as exc:
                provider_errors.append(f"query {query.id}: [{exc.code}] {exc.message}")
            except Exception as exc:  # defensive: a filter bug must block, never vanish
                provider_errors.append(f"query {query.id}: {type(exc).__name__}: {exc}")
        if provider_errors:
            errors[provider.config.id] = provider_errors
    return errors


def _provider_needs_freshness(
    provider_config: Any,
    capabilities: ProviderCapabilities,
) -> bool:
    return not (
        capabilities.family == "custom-rag" and provider_config.execution_mode == "local"
    )


def _freshness_declaration(provider_config: Any) -> str:
    value = provider_config.index_freshness
    return value.strip() if isinstance(value, str) else ""


def evaluate_cross_run_checks(
    *,
    left_provider: Any,
    left_capabilities: ProviderCapabilities,
    right_provider: Any,
    right_capabilities: ProviderCapabilities,
) -> list[dict[str, Any]]:
    """Checks that only matter across two independently gated runs."""

    checks: list[dict[str, Any]] = []
    left_unit = left_capabilities.result_unit
    right_unit = right_capabilities.result_unit
    units_match = left_unit == right_unit
    if units_match:
        unit_detail = (
            "Both selected providers return document-level results."
            if left_unit == "document"
            else "Both selected providers return passage-level results; passage correctness still requires matching passage judgments."
        )
    else:
        unit_detail = (
            f"Selected provider result units differ: {left_provider.id}={left_unit}; "
            f"{right_provider.id}={right_unit}. "
            "Document-level qrels do not establish passage-level correctness."
        )
    checks.append(
        _check(
            "cross_run_result_unit",
            "Selected providers compare the same result unit",
            passed=units_match,
            severity="blocker",
            impact="blocks_ranking",
            detail=unit_detail,
            remediation="Compare document-level providers with document-level providers, or evaluate matching passage-level qrels separately.",
        )
    )

    freshness_values: list[str] = []
    freshness_labels: list[str] = []
    for provider_config, capabilities in (
        (left_provider, left_capabilities),
        (right_provider, right_capabilities),
    ):
        if not _provider_needs_freshness(provider_config, capabilities):
            continue
        value = _freshness_declaration(provider_config)
        freshness_values.append(value)
        freshness_labels.append(f"{provider_config.id}={value or 'unspecified'}")
    if not freshness_values:
        freshness_passed = True
        freshness_detail = "Both selected providers rebuild from the frozen benchmark corpus in process."
    else:
        freshness_passed = all(freshness_values) and len(set(freshness_values)) == 1
        freshness_detail = (
            "Selected provider index freshness: " + "; ".join(freshness_labels) + "."
            if freshness_passed
            else "Selected provider index freshness: "
            + "; ".join(freshness_labels)
            + ". Declared freshness windows must be present and equivalent across runs."
        )
    checks.append(
        _check(
            "cross_run_freshness",
            "Selected providers declare equivalent index freshness",
            passed=freshness_passed,
            severity="blocker",
            impact="blocks_ranking",
            detail=freshness_detail,
            remediation="Re-run the remote providers against the same declared index snapshot/freshness window before comparing rankings.",
        )
    )
    snapshot_entries: list[tuple[str, Any]] = []
    for side, provider_config in (("left", left_provider), ("right", right_provider)):
        if getattr(provider_config, "execution_mode", None) == "live":
            snapshot_entries.append((side, provider_config))
    snapshot_labels: list[str] = []
    snapshot_pairs: set[tuple[str, str]] = set()
    snapshot_complete = True
    any_snapshot_declared = False
    for side, provider_config in snapshot_entries:
        pair = getattr(provider_config, "index_snapshot_id", None)
        sha = getattr(provider_config, "index_snapshot_sha256", None)
        any_snapshot_declared = any_snapshot_declared or bool(pair) or bool(sha)
        if pair and sha:
            snapshot_pairs.add((pair, sha))
        else:
            snapshot_complete = False
        snapshot_labels.append(
            f"{side}:{provider_config.id}="
            + (f"{pair[:48]}…/{sha[:12]}" if pair and sha else "unspecified")
        )
    if not snapshot_entries:
        snapshot_passed = True
        snapshot_detail = "Both selected providers are non-live; no remote index snapshot comparison applies."
    elif not any_snapshot_declared:
        snapshot_passed = True
        snapshot_detail = (
            "No immutable index snapshot identity was declared for selected live providers; "
            "freshness remains self-attested."
        )
    else:
        snapshot_passed = snapshot_complete and len(snapshot_pairs) == 1
        snapshot_detail = (
            "Selected provider index snapshots (self-attested, not cryptographically verified): "
            + "; ".join(snapshot_labels)
            + (
                ". Declarations match."
                if snapshot_passed
                else ". Declared snapshots must be present and equivalent across runs."
            )
        )
    checks.append(
        _check(
            "cross_run_index_snapshot",
            "Selected providers declare equivalent immutable index snapshot identity",
            passed=snapshot_passed,
            severity="warning",
            impact="blocks_ranking",
            detail=snapshot_detail,
            remediation=(
                "Compare runs that declare the same index_snapshot_id/sha256 for their live selected "
                "providers, or treat snapshot differences as a disclosed limitation from the same verified index state."
            ),
        )
    )

    left_policy = left_capabilities.ranking_policy
    right_policy = right_capabilities.ranking_policy
    policies_match = left_policy == right_policy and left_policy != "unranked"
    checks.append(
        _check(
            "ranking_semantics",
            "Selected providers use equivalent ranking semantics",
            passed=policies_match,
            severity="warning",
            impact="blocks_ranking",
            detail=(
                f"Selected ranking policies: {left_provider.id}={left_policy}; "
                f"{right_provider.id}={right_policy}. "
                + (
                    "Rank-sensitive metrics are undefined for an unranked side."
                    if "unranked" in {left_policy, right_policy}
                    else (
                        "Mixed native-order and derived-score-order semantics limit cross-provider rank interpretation."
                        if not policies_match
                        else "Both sides declare the same ranking semantics."
                    )
                )
            ),
            remediation=(
                "Keep the comparison status limited when ranking policies differ, and never compute "
                "rank-sensitive metrics for unranked responses."
            ),
        )
    )
    return checks


def evaluate_comparability(
    *,
    config: RunConfig,
    bundle: DatasetBundle,
    capabilities: list[ProviderCapabilities],
    filter_errors: dict[str, list[str]] | None = None,
    query_ids: set[str] | None = None,
) -> dict[str, Any]:
    checks: list[dict[str, Any]] = []
    filter_errors = filter_errors or {}
    caps_by_id = {caps.provider_id: caps for caps in capabilities}
    provider_configs = {provider.id: provider for provider in config.providers}
    provider_ids = [caps.provider_id for caps in capabilities]
    k = config.k
    is_cross_provider = len(capabilities) > 1
    selected_queries = [
        query for query in bundle.queries if query_ids is None or query.id in query_ids
    ]

    # 1. One immutable dataset snapshot is used for every provider in this run.
    checks.append(
        _check(
            "shared_query_set",
            "Same queries and judged corpus",
            passed=True,
            impact="blocks_ranking",
            detail=(
                f"All {len(selected_queries)} selected queries are evaluated against dataset {bundle.manifest.id}@"
                f"{bundle.manifest.version} ({config.dataset_sha256[:12]}…), with the same qrels and k={k}."
            ),
        )
    )

    # 2. Per-provider result limits and missing metadata.
    insufficient = [
        f"{provider_id} supports at most top-{caps.max_top_k}"
        for provider_id, caps in caps_by_id.items()
        if caps.max_top_k is not None and k > caps.max_top_k
    ]
    checks.append(
        _check(
            "result_limit",
            "Every provider can return the requested top-K",
            passed=not insufficient,
            severity="blocker",
            impact="blocks_ranking",
            detail=(
                "All providers support the requested top-K."
                if not insufficient
                else "; ".join(insufficient) + f"; requested k={k}."
            ),
            remediation="Reduce k to the smallest documented provider limit, or remove the limited provider from this comparison.",
        )
    )

    # 3. Result unit (document vs passage) must be disclosed; mismatch blocks ranking.
    units = defaultdict(list)
    for provider_id, caps in caps_by_id.items():
        units[caps.result_unit].append(provider_id)
    unit_mismatch = len(units) > 1
    checks.append(
        _check(
            "result_unit",
            "Providers return the same result unit",
            passed=not unit_mismatch,
            impact="blocks_ranking",
            detail=(
                "All providers return document-level results."
                if not unit_mismatch and "document" in units
                else (
                    "Result units differ: "
                    + "; ".join(f"{unit}: {', '.join(ids)}" for unit, ids in sorted(units.items()))
                    + ". Document-level qrels do not establish passage-level correctness."
                    if unit_mismatch
                    else "All selected providers return passage-level results: " + ", ".join(provider_ids)
                )
            ),
            remediation="Compare like with like: build passage-level qrels and benchmark passage retrieval separately, or choose document-level providers.",
        )
    )

    # 3b. Ranking semantics are part of the measurement contract, not metadata.
    # Native provider order and a benchmark-derived score order answer related
    # but non-identical questions; unordered results cannot support rank metrics.
    ranking_policies = {provider_id: caps.ranking_policy for provider_id, caps in caps_by_id.items()}
    distinct_policies = sorted(set(ranking_policies.values()))
    any_unranked = "unranked" in ranking_policies.values()
    mixed_ranking_policies = len(distinct_policies) > 1
    policy_text = "; ".join(
        f"{provider_id}={ranking_policies[provider_id]}" for provider_id in sorted(ranking_policies)
    )
    if any_unranked:
        ranking_detail = (
            f"Declared ranking policies: {policy_text}. Rank-sensitive metrics (MRR, MAP, nDCG) "
            "are undefined for unranked responses; set metrics remain available."
        )
    elif mixed_ranking_policies:
        ranking_detail = (
            f"Declared ranking policies differ: {policy_text}. Cross-provider rank metrics use "
            "non-identical ordering semantics and are comparable only with this limitation."
        )
    else:
        ranking_detail = (
            f"All selected providers declare {distinct_policies[0]} ranking semantics. "
            "This is a declaration; raw provider score magnitudes are never compared."
        )
    checks.append(
        _check(
            "ranking_semantics",
            "Providers expose equivalent ranking semantics",
            passed=not mixed_ranking_policies and not any_unranked,
            severity="warning",
            impact="blocks_ranking",
            detail=ranking_detail,
            remediation=(
                "Use the same ranking policy on both sides, or report mixed-policy comparisons "
                "as limited and never interpret an unranked provider's rank metrics as measured."
            ),
        )
    )

    # 4. Filters: fail closed on any provider that cannot express any used filter.
    queries_with_filters = [query for query in selected_queries if query.filters]
    if not queries_with_filters:
        filter_detail = "No benchmark queries use canonical metadata filters."
    elif filter_errors:
        filter_detail = "; ".join(
            f"{provider_id}: {len(errors)} distinct filter error(s), e.g. {errors[0]}"
            for provider_id, errors in sorted(filter_errors.items())
        )
    else:
        filter_detail = (
            f"All {len(queries_with_filters)} filtered query filter sets were accepted by every provider's filter validator; "
            "the canonical filter is applied by each provider."
        )
    checks.append(
        _check(
            "filter_support",
            "Filters are applied identically or the comparison is blocked",
            passed=not filter_errors,
            severity="blocker",
            impact="blocks_ranking",
            detail=filter_detail,
            remediation="Use only filters every provider can translate, or run filtered queries in a separate single-provider benchmark.",
        )
    )
    filter_engines = {
        provider_id: (
            "local-engine"
            if caps.family == "custom-rag"
            and provider_configs.get(provider_id) is not None
            and provider_configs[provider_id].execution_mode == "local"
            else str(provider_configs[provider_id].provider)
            if provider_id in provider_configs
            else provider_id
        )
        for provider_id, caps in caps_by_id.items()
    }
    mixed_filter_engines = bool(queries_with_filters) and len(set(filter_engines.values())) > 1
    checks.append(
        _check(
            "filter_semantic_equivalence",
            "Cross-engine filter semantics are conformance-tested",
            passed=not mixed_filter_engines,
            severity="warning",
            impact="blocks_ranking",
            detail=(
                "Selected filtered queries span multiple filter engines ("
                + "; ".join(f"{pid}={engine}" for pid, engine in sorted(filter_engines.items()))
                + "). Syntax validators accepted the filters, but case folding, missing fields, types, and "
                "indexed-property behavior are not conformance-tested across these engines; filtered "
                "rankings are withheld until an equivalence corpus verifies them."
                if mixed_filter_engines
                else (
                    "No selected query uses filters."
                    if not queries_with_filters
                    else "Filtered queries use one filter engine; syntax and local semantics are shared."
                )
            ),
            remediation=(
                "Run filtered comparisons only within one provider engine, or publish and pass a "
                "cross-provider filter-conformance corpus before allowing filtered rankings."
            ),
        )
    )

    # 5. Access context and security trimming.
    has_selected_context = any(query.access_context is not None for query in selected_queries)
    has_document_acls = any(document.allowed_principals is not None for document in bundle.documents)
    has_acl_scope = has_selected_context or has_document_acls
    access_failures: list[str] = []
    if has_acl_scope:
        for provider_id, caps in caps_by_id.items():
            if caps.permission_trimming == "local":
                if has_document_acls:
                    missing_context = [
                        query.id for query in selected_queries if query.access_context is None
                    ]
                    if missing_context:
                        access_failures.append(
                            f"{provider_id}: corpus declares document ACLs but {len(missing_context)} "
                            "selected query(ies) have no access_context; the local provider would "
                            "evaluate an unrestricted view and cannot establish ACL-equivalent retrieval "
                            f"(examples: {', '.join(missing_context[:5])})."
                        )
                continue
            if caps.permission_trimming == "provider":
                if has_selected_context:
                    access_failures.append(
                        f"{provider_id}: service-side trimming applies to the signed-in identity, but this adapter cannot verify "
                        "that tenant identity matches the dataset query.access_context principals/groups. Effective permissions may differ."
                    )
                else:
                    access_failures.append(
                        f"{provider_id}: service-side trimming follows the signed-in identity, while selected queries omit "
                        "access_context and local providers evaluate the unrestricted corpus. Document ACLs in this corpus "
                        "are not proven equivalent to the remote permission scope."
                    )
            elif caps.permission_trimming == "none":
                access_failures.append(f"{provider_id}: reports no permission trimming for ACL-scoped queries.")
            else:
                access_failures.append(f"{provider_id}: permission-trimming behavior is unverified.")
    checks.append(
        _check(
            "access_context",
            "Providers see an equivalent permission scope",
            passed=not access_failures,
            impact="blocks_ranking",
            detail=(
                "No selected query carries an explicit access_context and the corpus declares no document ACLs; benchmark runs as an unrestricted local evaluation."
                if not has_acl_scope
                else (
                    "Local providers apply each selected query's access_context deterministically."
                    if not access_failures
                    else " ".join(access_failures)
                )
            ),
            remediation="Run remote providers only after attesting the signed-in principal/groups against the dataset ACL context; keep local ACL tests separate.",
        )
    )

    # 6. Corpus binding and indexing completeness for non-local providers.
    binding_failures: list[str] = []
    binding_notes: list[str] = []
    for provider_id, caps in caps_by_id.items():
        provider_config = provider_configs.get(provider_id)
        if provider_config is None:
            continue
        local_reference = caps.family == "custom-rag" and provider_config.execution_mode == "local"
        if local_reference:
            binding_notes.append(f"{provider_id}: indexes the exact frozen benchmark corpus in-process.")
            continue
        if provider_config.indexing_status != "complete":
            binding_failures.append(
                f"{provider_id}: indexing_status is '{provider_config.indexing_status}', not 'complete'."
            )
        if provider_config.corpus_binding != config.dataset_sha256:
            binding_failures.append(
                f"{provider_id}: corpus_binding is "
                + (f"'{provider_config.corpus_binding}'" if provider_config.corpus_binding else "not declared")
                + f", not the benchmark corpus digest {config.dataset_sha256[:12]}…."
            )
        else:
            binding_notes.append(
                f"{provider_id}: corpus_binding matches the benchmark content digest (self-attested; not independently verified)."
            )
    checks.append(
        _check(
            "corpus_binding",
            "Provider index is bound to the benchmark corpus",
            passed=not binding_failures,
            impact="blocks_ranking",
            detail=(
                " ".join(binding_notes)
                if not binding_failures
                else " ".join(binding_failures)
                + " Without a bound corpus and complete index, missing documents may be index gaps rather than retrieval failures."
            ),
            remediation=(
                "For remote providers, declare indexing_status='complete' and set corpus_binding to the dataset's "
                "content_sha256 only after attesting that the tenant index/corpus matches the judgments."
            ),
        )
    )

    # 7. Freshness differences matter only when declared by remote/unknown providers.
    remote_freshness_labels: list[str] = []
    remote_freshness_values: list[str] = []
    for provider_id, caps in caps_by_id.items():
        provider_config = provider_configs.get(provider_id)
        if provider_config is None or not _provider_needs_freshness(provider_config, caps):
            continue
        value = _freshness_declaration(provider_config)
        remote_freshness_values.append(value)
        remote_freshness_labels.append(f"{provider_id}={value or 'unspecified'}")
    remote_present = bool(remote_freshness_values)
    checks.append(
        _check(
            "index_freshness",
            "Index freshness windows are declared and equivalent",
            passed=(not remote_present)
            or (
                len(set(remote_freshness_values)) == 1
                and all(remote_freshness_values)
            ),
            impact="blocks_ranking",
            detail=(
                "Local reference providers rebuild from the frozen benchmark corpus for every run."
                if not remote_present
                else "Remote index freshness: "
                + "; ".join(remote_freshness_labels)
                + (
                    ". Declared values match."
                    if len(set(remote_freshness_values)) == 1 and all(remote_freshness_values)
                    else ". Declared values are missing or differ."
                )
            ),
            remediation="Declare equal index_freshness values and verify the provider index state; otherwise treat differences as a limitation, not a ranking.",
        )
    )

    # Declared immutable index snapshot identity. Absence is explicit but does
    # not fail legacy comparisons; a partial/mismatched declaration blocks ranks.
    remote_snapshots: list[tuple[str, str | None, str | None]] = []
    for provider_id, _caps in caps_by_id.items():
        provider_config = provider_configs.get(provider_id)
        if provider_config is None:
            continue
        if provider_config.execution_mode != "live":
            continue
        remote_snapshots.append(
            (provider_id, provider_config.index_snapshot_id, provider_config.index_snapshot_sha256)
        )
    any_snapshot = any(pair for _, pair, _ in remote_snapshots)
    declared_pairs = {(pair, sha) for _, pair, sha in remote_snapshots if pair and sha}
    snapshot_failures = [
        provider_id
        for provider_id, pair, sha in remote_snapshots
        if not pair or not sha
    ]
    snapshot_matches = (
        any_snapshot
        and not snapshot_failures
        and len(declared_pairs) == 1
    )
    snapshot_labels = [
        f"{provider_id}={pair[:48] + '…' if pair and len(pair) > 48 else pair or 'unspecified'}"
        + (f"/{sha[:12]}" if sha else "")
        for provider_id, pair, sha in remote_snapshots
    ]
    snapshot_check = _check(
        "index_snapshot",
        "Selected providers declare one equivalent immutable index snapshot",
        passed=(not any_snapshot) or snapshot_matches,
        severity="warning",
        impact="blocks_ranking",
        detail=(
            "No immutable index snapshot identity was declared; freshness declarations remain self-attested."
            if not any_snapshot
            else "Index snapshot declarations (self-attested, not cryptographically verified): "
            + "; ".join(snapshot_labels)
            + ("." if snapshot_matches else ". Declarations are missing, partial or differ.")
        ),
        remediation=(
            "Declare matching index_snapshot_id and index_snapshot_sha256 for every remote provider "
            "from the same verified index state, or keep snapshot identity as a disclosed limitation."
        ),
    )
    if remote_snapshots:
        checks.append(snapshot_check)

    # 8. Fixture execution is a test mode, never a live vendor comparison.
    fixtures = [
        provider_id
        for provider_id, provider_config in provider_configs.items()
        if provider_config.execution_mode == "fixture"
    ]
    checks.append(
        _check(
            "fixture_execution",
            "Results are live measurements, not recorded fixtures",
            passed=not fixtures,
            impact="blocks_ranking",
            detail=(
                "No fixture execution mode is used."
                if not fixtures
                else "Fixture-backed provider(s): "
                + ", ".join(sorted(fixtures))
                + ". Recorded responses validate adapter behavior but are not evidence of live vendor performance."
            ),
            remediation="Use fixtures for adapter tests only; run live benchmarks with verified credentials and tenant access for performance claims.",
        )
    )

    # 9. Scores are not compared across providers; rankings are derived from qrels.
    checks.append(
        _check(
            "score_semantics",
            "Differences in native relevance scores are not treated as comparable metrics",
            passed=True,
            impact="informational",
            detail=(
                "Retrieval metrics use relevance judgments and provider result order/rank, not raw score magnitudes. "
                "Native scores are preserved per response with their score_kind for diagnostics only."
            ),
        )
    )

    # 10. Synthetic-data disclosure is part of every report.
    checks.append(
        _check(
            "synthetic_data",
            "Synthetic benchmark limitation is disclosed",
            passed=True,
            impact="informational",
            detail=(
                "Dataset is marked synthetic; results validate machinery and regressions, not real enterprise or vendor performance."
                if bundle.manifest.synthetic
                else "Dataset is not marked synthetic by its manifest; provenance/licensing remains the user's responsibility."
            ),
        )
    )

    failed = [check for check in checks if not check["passed"]]
    blockers = [check for check in failed if check["severity"] == "blocker"]
    warnings = [check for check in failed if check["severity"] == "warning"]
    if blockers:
        status = "not_comparable"
    elif warnings:
        status = "limited"
    else:
        status = "comparable"
    rankings_allowed = not any(
        (not check["passed"] and check["impact"] == "blocks_ranking") for check in checks
    )
    if not is_cross_provider:
        summary = (
            "Single-provider run. Comparability checks still gate metric interpretation; no cross-provider ranking is implied."
        )
    elif status == "comparable":
        summary = "Providers share the benchmark queries, corpus binding, result unit, limits, filters, and access context. Cross-provider metrics are comparable within the synthetic-data limitation."
    else:
        summary = (
            "Do not present a provider league table for this run. "
            + ("At least one blocking integrity check failed. " if blockers else "One or more integrity limitations remain. ")
            + "Side-by-side values may be shown with their warnings for diagnosis."
        )
    return {
        "status": status,
        "rankings_allowed": rankings_allowed,
        "cross_provider": is_cross_provider,
        "summary": summary,
        "checks": checks,
        "blockers": blockers,
        "warnings": warnings,
        "provider_ids": provider_ids,
        "k": k,
        "ranking_policies": ranking_policies,
        "ranking_metrics_available": not any_unranked,
        "limit_interpretation": (
            "Provider-returned results are limited to top-K client-side unless the provider supports a server-side limit; "
            "metric rank conventions are described per model. Duplicate and unmapped hits occupy zero-gain rank slots; "
            "rank-sensitive metrics are undefined for unranked responses."
        ),
    }
