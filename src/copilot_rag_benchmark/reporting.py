"""Accessible, self-contained Markdown/HTML/CSV/JSON benchmark reports.

Reports escape all dataset and provider strings; raw provider responses are not
embedded. The HTML report uses no scripts, remote assets, fonts, or trackers.
"""

from __future__ import annotations

import copy
import csv
import html
import io
import json
import math
from collections.abc import Iterator
from typing import Any

from . import __version__

REPORT_LIMITATIONS_FALLBACK = (
    "The report reflects only the frozen run and dataset snapshot. It is not evidence of live vendor performance when fixtures or synthetic data are involved."
)


def _format_metric(value: Any, digits: int = 3) -> str:
    if value is None:
        return "—"
    if isinstance(value, bool):
        return str(value)
    if isinstance(value, (int, float)):
        if math.isnan(float(value)) or math.isinf(float(value)):
            return "—"
        return f"{float(value):.{digits}f}"
    return str(value)


def _format_percent(value: Any) -> str:
    if value is None:
        return "—"
    return f"{float(value) * 100:.1f}%"


def _format_ms(value: Any) -> str:
    if value is None:
        return "—"
    if float(value) >= 1000:
        return f"{float(value) / 1000:.2f} s"
    return f"{float(value):.1f} ms"


def _format_window_seconds(value: Any) -> str:
    if value is None:
        return "—"
    return f"{float(value):.3f} s"


def _metric_label(key: str) -> str:
    base, _, suffix = key.partition("@")
    names = {
        "precision": "Precision",
        "recall": "Recall",
        "hit_rate": "Hit Rate",
        "mrr": "MRR",
        "map": "MAP",
        "ndcg": "nDCG",
        "coverage": "Document coverage (micro)",
        "duplicate_rate": "Duplicate rate",
        "missing_source_rate": "Missing-source rate",
    }
    label = names.get(base, base)
    return f"{label}@{suffix}" if suffix else label


def _ci(metric: dict[str, Any]) -> str:
    low, high = metric.get("ci_low"), metric.get("ci_high")
    if low is None or high is None:
        return "not estimated"
    return f"{_format_metric(low)}–{_format_metric(high)}"


def _report_headline(detail: dict[str, Any]) -> str:
    run = detail["run"]
    return f"{run['name']} · {run['id']}"


SUPPLEMENTARY_EVALUATIONS_NOTE = (
    "Stored answer-artifact and LLM-judge evaluations are supplementary records: they are not retrieval "
    "metrics, do not change provider rankings, and do not form a composite score. This report includes "
    "summary metadata only. Per-query evaluation details remain in the authenticated API and Evaluation Lab; raw "
    "judge outputs remain only in the authenticated API record, not in this export."
)


def _dict_or_empty(value: Any) -> dict[str, Any]:
    return value if isinstance(value, dict) else {}


def _evaluation_summary(item: dict[str, Any]) -> dict[str, Any]:
    return _dict_or_empty(item.get("summary"))


def _evaluation_coverage_label(coverage: Any) -> str:
    if not isinstance(coverage, dict):
        return "coverage not recorded"
    expected = coverage.get("expected_queries")
    evaluated = coverage.get("evaluated_queries")
    if (
        isinstance(expected, bool)
        or isinstance(evaluated, bool)
        or not isinstance(expected, int)
        or not isinstance(evaluated, int)
        or expected < 0
        or evaluated < 0
        or evaluated > expected
    ):
        return "coverage not recorded"
    missing = bool(coverage.get("missing_answer_ids") or coverage.get("missing_retrieval_ids"))
    partial = bool(coverage.get("partial")) or evaluated < expected or missing
    return f"{evaluated}/{expected} queries; {'partial' if partial else 'full'} coverage"


def _project_evaluation_record(item: dict[str, Any]) -> dict[str, Any]:
    """Project a list-shape evaluation to summary-only report fields (never producer or receipts)."""
    record: dict[str, Any] = {}
    for key in (
        "id",
        "run_id",
        "evaluation_id",
        "provider_id",
        "evaluator_id",
        "evaluator_version",
        "prompt_version",
        "judge_model",
        "answers_sha256",
        "created_at",
        "evaluated_at",
    ):
        value = item.get(key)
        if isinstance(value, (str, int, float, bool)):
            record[key] = copy.deepcopy(value)
    provider = _dict_or_empty(item.get("provider"))
    record["provider"] = {
        key: copy.deepcopy(provider[key])
        for key in ("id", "provider", "name")
        if key in provider and isinstance(provider[key], (str, int, float, bool))
    }
    evaluator = _dict_or_empty(item.get("evaluator"))
    record["evaluator"] = {
        key: copy.deepcopy(evaluator[key])
        for key in ("id", "name", "version", "kind", "prompt_version")
        if key in evaluator and isinstance(evaluator[key], (str, int, float, bool))
    }
    answer_artifact = _dict_or_empty(item.get("answer_artifact"))
    record["answer_artifact"] = {
        key: copy.deepcopy(answer_artifact[key])
        for key in ("schema_version", "answers_supplied", "answers_sha256")
        if key in answer_artifact and isinstance(answer_artifact[key], (str, int, float, bool))
    }
    record["summary"] = copy.deepcopy(_evaluation_summary(item))
    record["coverage"] = copy.deepcopy(_dict_or_empty(item.get("coverage")))
    return record


def attach_evaluation_supplement(
    detail: dict[str, Any],
    *,
    answer_evaluations: list[dict[str, Any]],
    judge_evaluations: list[dict[str, Any]],
) -> dict[str, Any]:
    """Attach stored evaluation list summaries for report export without full result bodies."""
    detail["supplementary_evaluations"] = {
        "kind": "supplementary-evaluations-v1",
        "note": SUPPLEMENTARY_EVALUATIONS_NOTE,
        "answer_evaluations": [
            _project_evaluation_record(item) for item in answer_evaluations if isinstance(item, dict)
        ],
        "judge_evaluations": [
            _project_evaluation_record(item) for item in judge_evaluations if isinstance(item, dict)
        ],
    }
    return detail


def _supplementary_records(detail: dict[str, Any]) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    section = detail.get("supplementary_evaluations")
    if not isinstance(section, dict):
        return [], []
    answer = section.get("answer_evaluations")
    judge = section.get("judge_evaluations")
    return (
        [item for item in answer if isinstance(item, dict)] if isinstance(answer, list) else [],
        [item for item in judge if isinstance(item, dict)] if isinstance(judge, list) else [],
    )


def _evaluation_identifier(item: dict[str, Any]) -> str:
    return str(item.get("evaluation_id") or item.get("id") or "unknown")


def _evaluation_record_facts(item: dict[str, Any], *, judge: bool) -> list[tuple[str, str]]:
    evaluator = item.get("evaluator") if isinstance(item.get("evaluator"), dict) else {}
    provider = item.get("provider") if isinstance(item.get("provider"), dict) else {}
    coverage = _dict_or_empty(item.get("coverage"))
    summary = _evaluation_summary(item)
    provider_name = provider.get("name") or item.get("provider_id") or "—"
    provider_id = item.get("provider_id") or "—"
    evaluator_id = evaluator.get("id") or item.get("evaluator_id") or "—"
    evaluator_version = evaluator.get("version") or item.get("evaluator_version") or "—"
    facts: list[tuple[str, str]] = [
        ("Provider", f"{provider_name} ({provider_id})"),
        ("Evaluator", f"{evaluator_id} v{evaluator_version}"),
        ("Evaluated at", str(item.get("evaluated_at") or item.get("created_at") or "—")),
        ("Artifact SHA-256", str(item.get("answers_sha256") or "—")),
        ("Coverage", _evaluation_coverage_label(coverage)),
        ("Answers evaluated", str(summary.get("answers_evaluated", "—"))),
    ]
    if judge:
        prompt_version = item.get("prompt_version") or evaluator.get("prompt_version") or "—"
        facts[4:4] = [
            ("Judge model", str(item.get("judge_model") or "—")),
            ("Prompt version", str(prompt_version)),
            (
                "Repeats valid / planned",
                f"{summary.get('repeats_valid', '—')} / {summary.get('repeats_planned', '—')}",
            ),
        ]
    return facts


def _evaluation_metric_facts(metrics: Any) -> list[tuple[str, str]]:
    if not isinstance(metrics, dict) or not metrics:
        return [("Metrics", "no metric values were recorded")]
    facts: list[tuple[str, str]] = []
    for key in sorted(metrics):
        metric = metrics[key]
        if not isinstance(metric, dict):
            continue
        label = str(metric.get("label") or _metric_label(str(key)))
        facts.append(
            (
                label,
                f"{_format_metric(metric.get('mean'))} (95% bootstrap CI {_ci(metric)}; "
                f"valid n={metric.get('n', '—')}; missing={metric.get('missing', '—')})",
            )
        )
    return facts or [("Metrics", "no metric values were recorded")]


def _markdown_supplementary(detail: dict[str, Any]) -> list[str]:
    answer_records, judge_records = _supplementary_records(detail)
    if not answer_records and not judge_records:
        return []
    lines = [
        "## Supplementary answer-artifact evaluations",
        "",
        SUPPLEMENTARY_EVALUATIONS_NOTE,
        "",
    ]
    groups: list[tuple[str, list[dict[str, Any]], str]] = [
        (
            "### Deterministic answer evaluations (separate from retrieval metrics)",
            answer_records,
            "Structural citation and lexical reference checks over caller-supplied answer artifacts. They are not semantic groundedness or a provider ranking.",
        ),
        (
            "### Uncalibrated LLM-judge estimates (separate from retrieval metrics)",
            judge_records,
            "Opt-in single-judge model estimates with repeats. They are not ground truth, are not human-calibrated and do not enter retrieval metrics or rankings.",
        ),
    ]
    for heading, records, intro in groups:
        if not records:
            continue
        lines.extend([heading, "", intro, ""])
        for item in records:
            lines.append(f"#### Evaluation {_evaluation_identifier(item)}")
            lines.append("")
            for label, value in _evaluation_record_facts(item, judge=heading.startswith("### Uncalibrated")):
                lines.append(f"- **{label}:** {value}")
            lines.append("")
            for label, value in _evaluation_metric_facts(_evaluation_summary(item).get("metrics")):
                lines.append(f"- {label}: {value}")
            lines.append("")
    return lines


def _html_supplementary(detail: dict[str, Any]) -> str:
    answer_records, judge_records = _supplementary_records(detail)
    if not answer_records and not judge_records:
        return ""
    e = html.escape
    parts = [
        '<section aria-labelledby="supplementary-heading">',
        '<h2 id="supplementary-heading">Supplementary answer-artifact evaluations</h2>',
        f"<p>{e(SUPPLEMENTARY_EVALUATIONS_NOTE)}</p>",
    ]
    groups: list[tuple[str, str, list[dict[str, Any]], str]] = [
        (
            "supp-answer-heading",
            "Deterministic answer evaluations",
            answer_records,
            "Structural citation and lexical reference checks over caller-supplied answer artifacts. They are not semantic groundedness or a provider ranking.",
        ),
        (
            "supp-judge-heading",
            "Uncalibrated LLM-judge estimates",
            judge_records,
            "Opt-in single-judge model estimates with repeats. They are not ground truth, are not human-calibrated and do not enter retrieval metrics or rankings.",
        ),
    ]
    for heading_id, title, records, intro in groups:
        if not records:
            continue
        parts.append(f'<h3 id="{heading_id}">{e(title)}</h3>')
        parts.append(f'<p class="muted">{e(intro)}</p>')
        for item in records:
            facts = "".join(
                f"<div><dt>{e(label)}</dt><dd>{e(value)}</dd></div>"
                for label, value in _evaluation_record_facts(item, judge=heading_id == "supp-judge-heading")
            )
            metrics = "".join(
                f"<li><strong>{e(label)}</strong>: {e(value)}</li>"
                for label, value in _evaluation_metric_facts(_evaluation_summary(item).get("metrics"))
            )
            parts.extend(
                [
                    '<article class="supp-record">',
                    f"<h4>Evaluation <code>{e(_evaluation_identifier(item))}</code></h4>",
                    f'<dl class="meta">{facts}</dl>',
                    f"<ul>{metrics}</ul>",
                    "</article>",
                ]
            )
    parts.append("</section>")
    return "\n".join(parts)


def _markdown_text(value: str) -> str:
    """Escape untrusted inline text for Markdown.

    Raw HTML must not become active when a Markdown report is rendered. Pipes
    and line breaks are neutralised so table structure cannot be injected.
    """

    return (
        value.replace("\\", "\\\\")
        .replace("`", "\\`")
        .replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
        .replace("|", "\\|")
        .replace("!", "\\!")
        .replace("[", "\\[")
        .replace("]", "\\]")
        .replace("(", "\\(")
        .replace(")", "\\)")
        .replace("\r\n", " ")
        .replace("\r", " ")
        .replace("\n", " ")
    )


def _markdown_safe(value: Any) -> Any:
    if isinstance(value, str):
        return _markdown_text(value)
    if isinstance(value, list):
        return [_markdown_safe(item) for item in value]
    if isinstance(value, tuple):
        return tuple(_markdown_safe(item) for item in value)
    if isinstance(value, dict):
        return {(_markdown_text(key) if isinstance(key, str) else key): _markdown_safe(item) for key, item in value.items()}
    return value


def _iter_markdown(detail: dict[str, Any]) -> Iterator[str]:
    # Work on a fully escaped deep copy. JSON/HTML/CSV exporters keep their
    # respective native escaping and must receive the unsanitised record.
    detail = _markdown_safe(copy.deepcopy(detail))
    run = detail["run"]
    config = run["config"]
    dataset = detail["dataset"]
    manifest = dataset["manifest"]
    stats = dataset["stats"]
    comparability = detail["comparability"]
    yield from (
        [
            f"# Benchmark report: {run['name']}",
            "",
            f"- **Run ID:** `{run['id']}`",
            f"- **Status:** {run['status']}",
            f"- **Created:** {run['created_at']}",
            f"- **Dataset:** `{manifest['id']}@{manifest['version']}` — {manifest['name']}",
            f"- **Top-K:** {config['k']}",
            f"- **Synthetic dataset:** {'yes — not enterprise evidence' if manifest.get('synthetic') else 'no'}",
            f"- **Report generated by:** Copilot RAG Benchmark {__version__}",
            "",
            "## Executive summary",
            "",
            f"Comparability status: **{comparability['status']}**; cross-provider rankings "
            f"{'allowed within the stated limitations' if comparability.get('rankings_allowed') else 'withheld'}.",
            "",
            comparability.get("summary", ""),
            "",
        ]
    )
    if manifest.get("synthetic"):
        yield from (
            [
                "> **Synthetic data warning.** This corpus is generated for validation and regression testing. "
                "It must not be presented as evidence of Microsoft 365, Copilot, Work IQ, Graph Search, or any real organization's performance.",
                "",
            ]
        )
    if any(provider.get("execution_mode") == "fixture" for provider in detail["providers"]):
        yield from (
            [
                "> **Fixture warning.** At least one provider ran from recorded raw responses. Adapter behavior can be validated; live API performance cannot.",
                "",
            ]
        )

    yield from (["## Provider results", ""])
    if detail["providers"]:
        providers = detail["providers"]
        metric_keys = _ordered_metric_keys(providers)
        header = "| Metric | " + " | ".join(provider["name"] for provider in providers) + " |"
        divider = "|---|" + "|".join("---:" for _ in providers) + "|"
        yield from ([header, divider])
        for key in metric_keys:
            cells = []
            for provider in providers:
                metric = provider["metrics"].get(key, {})
                value = metric.get("value")
                interval = _ci(metric)
                if value is None:
                    cells.append("—")
                elif interval == "not estimated":
                    cells.append(_format_metric(value))
                else:
                    cells.append(f"{_format_metric(value)} [{interval}] (n={metric.get('n', 0)})")
            yield (f"| {_metric_label(key)} | " + " | ".join(cells) + " |")
        yield ("")
        yield (
            "Metric values are macro means over completed queries unless labelled micro; brackets are seeded percentile bootstrap 95% intervals over queries. "
            "Coverage is micro document coverage and has no bootstrap interval."
        )
        yield ("")
        yield from (
            [
                "| Provider | Completed | Failed | Error rate | p50 latency | p95 latency | Observed window | Completed/s | Terminal/s | Retries | Throttled |",
                "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|",
            ]
        )
        for provider in providers:
            cost = provider.get("cost", {})
            throughput = provider.get("throughput", {})
            yield (
                f"| {provider['name']} | {provider['queries_completed']} | {provider['queries_failed']} | "
                f"{_format_percent(provider.get('error_rate'))} | {_format_ms(provider['latency'].get('p50_ms'))} | "
                f"{_format_ms(provider['latency'].get('p95_ms'))} | "
                f"{_format_window_seconds(throughput.get('window_seconds'))} | "
                f"{_format_metric(throughput.get('completed_calls_per_second'), 2)} | "
                f"{_format_metric(throughput.get('terminal_calls_per_second'), 2)} | "
                f"{cost.get('retry_count', 0)} | {cost.get('throttled_count', 0)} |"
            )
        yield ("")
        yield (
            "Throughput is observed completed or terminal (completed plus failed) calls per second over the provider's earliest recorded start to latest recorded finish among timestamped terminal calls. "
            "The window includes this run's concurrency, retries, pause gaps and scheduling overhead; it is not an intrinsic provider limit. Unknown timing remains —, not zero."
        )
        yield ("")
    else:
        yield from (["No provider results were recorded.", ""])

    yield from (["## Failure breakdown", ""])
    wrote_failure = False
    for provider in detail["providers"]:
        breakdown = provider.get("failure_breakdown", {})
        categories = breakdown.get("categories", []) if isinstance(breakdown, dict) else []
        if not categories:
            continue
        wrote_failure = True
        yield (f"### {_markdown_text(str(provider.get('name', 'Provider')))} failures")
        yield ("")
        for category in categories:
            code = _markdown_text(str(category.get("code", "UNKNOWN_ERROR")))
            error_class = _markdown_text(str(category.get("error_class", "UnknownError")))
            retryable = "retryable" if category.get("retryable") else "non-retryable"
            yield (f"- {code} × {category.get('count', 0)} — class {error_class}; {retryable}")
        yield ("")
    if not wrote_failure:
        yield from (["No failed calls were recorded for this run.", ""])

    yield from (["## Cost and usage observations", ""])
    for provider in detail["providers"]:
        cost = provider.get("cost", {})
        yield from (
            [
                f"### {provider['name']}",
                "",
                f"- Observed API calls: {cost.get('api_calls_observed') if cost.get('api_calls_observed') is not None else 'unknown'}"
                + (
                    f" (plus {cost['api_calls_unknown_queries']} completed queries with unobserved call counts)"
                    if cost.get("api_calls_unknown_queries")
                    else ""
                ),
                f"- Copilot Credits observed: {cost.get('copilot_credits_observed') if cost.get('copilot_credits_observed') is not None else 'not reported'}",
                f"- Estimated cost (USD): {_format_metric(cost.get('estimated_cost_usd'))}; measured: {_format_metric(cost.get('measured_cost_usd'))}; not billed: {_format_metric(cost.get('not_billed_usd'))}",
                f"- Completed queries with unknown cost: {cost.get('unknown_cost_queries', 0)}; retries: {cost.get('retry_count', 0)}; throttling events: {cost.get('throttled_count', 0)}",
                f"- Billing notes: {' '.join(cost.get('billing_notes') or []) or 'none'}",
                "",
            ]
        )

    yield from (
        [
            "## Dataset and reproducibility",
            "",
            f"- Dataset: `{manifest['id']}@{manifest['version']}` — {manifest['name']}",
            f"- Content SHA-256: `{config['dataset_sha256']}`",
            f"- Corpus: {stats['documents']} documents, {stats['corpus_words']} whitespace-delimited words; queries: {stats['queries']}; judgments: {stats['judgments']} ({stats['positive_judgments']} positive)",
            f"- Query languages: {json.dumps(stats['query_languages'], ensure_ascii=False)}; document languages: {json.dumps(stats['document_languages'], ensure_ascii=False)}",
            f"- Categories: {json.dumps(stats['categories'], ensure_ascii=False)}; difficulties: {json.dumps(stats['difficulties'], ensure_ascii=False)}",
            f"- Multi-hop queries (more than one positive qrel): {stats['multi_hop_queries']}; ACL-bearing documents present: {'yes' if stats['has_acl'] else 'no'}; filtered queries: {stats['has_filters']}",
            f"- Synthetic: {'yes' if manifest.get('synthetic') else 'no'}; dataset license: {manifest.get('license', 'unspecified')}",
            f"- Run seed: {config['seed']}; bootstrap samples: {config['bootstrap_samples']}; relevance threshold: {config['relevance_threshold']}; unjudged documents: non-relevant",
            f"- Application version: {run['environment'].get('app_version')}; Python: {run['environment'].get('python_version')}; platform: {run['environment'].get('platform')}",
            f"- Environment timestamp: {run['environment'].get('captured_at')}; git commit: {run['environment'].get('git_commit') or 'not recorded'}",
            "",
            "### Provider configurations (non-secret)",
            "",
        ]
    )
    for provider in detail["providers"]:
        public = provider.get("config_public", {})
        yield from (
            [
                f"#### {provider['name']} (`{provider['provider_id']}`)",
                "",
                f"- Provider key: `{provider.get('provider_key')}`; execution mode: `{provider.get('execution_mode')}`",
                f"- Corpus binding: `{public.get('corpus_binding')}`; indexing status: `{public.get('indexing_status')}`; freshness: `{public.get('index_freshness')}`; index snapshot: `{public.get('index_snapshot_id') or 'not declared'}` / `{public.get('index_snapshot_sha256') or 'no digest'}` " + ("(declared; shared-key HMAC supplied, not independently or provider-identity verified)" if public.get("index_snapshot_signature") else "(declared, not cryptographically verified)"),
                "- Settings:",
                "",
                "```json",
                json.dumps(public.get("settings", {}), ensure_ascii=False, indent=2, sort_keys=True),
                "```",
                "",
            ]
        )

    yield from (["## Comparability checks", "", "| Check | Result | Severity | Detail |", "|---|---|---|---|"])
    for check in comparability.get("checks", []):
        result = "pass" if check["passed"] else check["severity"]
        detail_text = str(check.get("detail", ""))
        yield (f"| {check['title']} | {result} | {check['impact']} | {detail_text} |")
    yield ("")

    yield from (["## Query-level results", ""])
    if detail.get("query_results"):
        providers = detail["providers"]
        primary_keys = [f"recall@{config['k']}", f"ndcg@{config['k']}", f"mrr@{config['k']}"]
        header = "| Query | Category | " + " | ".join(f"{provider['name']}: " + "/".join(short_label(key) for key in primary_keys) for provider in providers) + " |"
        yield from ([header, "|---|---|" + "|".join("---" for _ in providers) + "|"])
        for row in detail["query_results"]:
            if "query" not in row:
                continue
            query = row["query"]
            cells = []
            for provider_detail in row.get("providers", []):
                if provider_detail["status"] != "completed":
                    suffix = f" ({provider_detail.get('error', {}).get('code', 'failed')})" if provider_detail.get("error") else ""
                    cells.append("failed" + suffix)
                else:
                    values = [row_metric(provider_detail.get("metrics", {}), key) for key in primary_keys]
                    cells.append("/".join(_format_metric(value) for value in values))
            query_text = str(query.get("text", ""))
            if len(query_text) > 240:
                query_text = query_text[:237] + "…"
            yield (f"| `{query['id']}` — {query_text} | {query.get('category', '')} | " + " | ".join(cells) + " |")
        yield ("")
        yield ("Recall@K / nDCG@K / MRR@K per provider. Detailed hits, judgments, error records, and traces are available in the desktop/UI Query Inspector and JSON export.")
    else:
        yield ("No query-level results are present in this export.")
    yield ("")

    yield from (_markdown_supplementary(detail))
    sensitivity = detail.get("threshold_sensitivity")
    if isinstance(sensitivity, dict) and sensitivity.get("thresholds"):
        yield from (
            [
                "## Threshold sensitivity (auxiliary)",
                "",
                _markdown_text(str(sensitivity.get("caveat", ""))),
                "",
                f"Method: {_markdown_text(str(sensitivity.get('method', '')))}. Primary configured threshold: {sensitivity.get('primary_relevance_threshold')}; k: {sensitivity.get('k')}.",
                "",
                "| Threshold | Provider | Completed n | Metric means from completed responses only |",
                "|---|---|---|---|",
            ]
        )
        for row in sensitivity["thresholds"]:
            label = f"{row['threshold']}{' (primary)' if row.get('is_primary_threshold') else ''}"
            for provider_row in row.get("providers", []):
                means = "; ".join(
                    f"{_metric_label(key)} {_format_metric(value.get('mean'))} (n={value.get('n')})"
                    for key, value in sorted(provider_row.get("metrics", {}).items())
                )
                yield (
                    f"| {label} | {_markdown_text(str(provider_row.get('provider_id', '')))} | "
                    f"{provider_row.get('queries_completed', 0)} | {means or 'none'} |"
                )
        yield ("")
    yield from (["## Methodology and definitions", ""])
    for key, definition in sorted(detail.get("metric_definitions", {}).items()):
        yield (f"- **{key}**: {definition}")
    yield from (
        [
            "",
            "Ranking metrics are macro-averaged over completed queries with a defined value. Errors are isolated per query and excluded from metric means, while error rates and valid n are reported. "
            "A mapped duplicate hit stays in its own ranking slot with zero gain; the first occurrence keeps its slot and gain, and later hits are not promoted. Duplicate rate still counts repeats. Unjudged documents are treated as non-relevant. "
            "Exact query-level values and paired-comparison code are preserved in the JSON export and source repository.",
            "",
            "## Limitations",
            "",
        ]
    )
    for limitation in detail.get("limitations", []) or [REPORT_LIMITATIONS_FALLBACK]:
        yield (f"- {limitation}")
    yield from (["", "## Environment", "", "```json", json.dumps(run["environment"], ensure_ascii=False, indent=2), "```", ""])
    return

def render_markdown(detail: dict[str, Any]) -> str:
    return "".join(iter_markdown_report(detail))


def iter_markdown_report(detail: dict[str, Any], *, chunk_chars: int = 65_536) -> Iterator[str]:
    """Yield Markdown report text incrementally as the section generator produces lines."""
    if chunk_chars < 1:
        raise ValueError("chunk_chars must be at least 1")
    buffer: list[str] = []
    size = 0
    first = True
    for line in _iter_markdown(detail):
        piece = line if first else "\n" + line
        first = False
        while len(piece) > chunk_chars:
            if buffer:
                yield "".join(buffer)
                buffer.clear()
                size = 0
            yield piece[:chunk_chars]
            piece = piece[chunk_chars:]
        if buffer and size + len(piece) > chunk_chars:
            yield "".join(buffer)
            buffer.clear()
            size = 0
        buffer.append(piece)
        size += len(piece)
        if size >= chunk_chars:
            yield "".join(buffer)
            buffer.clear()
            size = 0
    if buffer:
        yield "".join(buffer)

def row_metric(metrics: dict[str, Any], key: str) -> Any:
    return metrics.get(key) if isinstance(metrics, dict) else None


def short_label(key: str) -> str:
    return {
        "recall": "Recall",
        "ndcg": "nDCG",
        "mrr": "MRR",
        "precision": "P",
        "hit_rate": "Hit",
        "map": "MAP",
    }.get(key.split("@")[0], key.split("@")[0])


def _ordered_metric_keys(providers: list[dict[str, Any]]) -> list[str]:
    preferred = [
        "precision",
        "recall",
        "capped_recall",
        "hit_rate",
        "mrr",
        "map",
        "ndcg",
        "r_precision",
        "duplicate_rate",
        "missing_source_rate",
        "coverage",
    ]
    keys = {key for provider in providers for key in provider.get("metrics", {})}

    def sort_key(key: str) -> tuple[int, str]:
        base = key.split("@", 1)[0]
        return (preferred.index(base) if base in preferred else len(preferred), key)

    return sorted(keys, key=sort_key)


def _html_chart_svg(detail: dict[str, Any], metric_key: str) -> str:
    providers = detail["providers"]
    rows = [
        (provider["name"], provider.get("metrics", {}).get(metric_key, {}).get("value"))
        for provider in providers
    ]
    width, row_height, left, right, top = 720, 34, 190, 70, 34
    chart_height = top + max(len(rows), 1) * row_height + 14
    max_value = max([1.0, *(value for _, value in rows if isinstance(value, (int, float)))])
    bar_width = width - left - right
    parts = [
        f'<svg viewBox="0 0 {width} {chart_height}" role="img" aria-labelledby="chart-title chart-desc" class="chart" xmlns="http://www.w3.org/2000/svg">',
        f'<title id="chart-title">{html.escape(_metric_label(metric_key))} by provider</title>',
        f'<desc id="chart-desc">Horizontal bars showing {html.escape(_metric_label(metric_key))}. Exact values with confidence intervals are in the table below. Bar lengths are not a provider ranking.</desc>',
        f'<line x1="{left}" y1="{top - 8}" x2="{left}" y2="{chart_height - 8}" class="axis"/>',
    ]
    for index, (name, value) in enumerate(rows):
        y = top + index * row_height
        label = html.escape(name)
        parts.append(f'<text x="{left - 12}" y="{y + 20}" text-anchor="end" class="label">{label}</text>')
        if value is None:
            parts.append(f'<text x="{left + 8}" y="{y + 20}" class="value">not available</text>')
            continue
        length = max(0.0, min(1.0, float(value))) / max_value * bar_width
        parts.append(f'<rect x="{left}" y="{y + 5}" width="{bar_width}" height="22" rx="3" class="track"/>')
        parts.append(f'<rect x="{left}" y="{y + 5}" width="{length:.2f}" height="22" rx="3" class="bar"/>')
        parts.append(f'<text x="{left + bar_width + 10}" y="{y + 21}" class="value">{_format_metric(value)}</text>')
    parts.append("</svg>")
    return "\n".join(parts)


def _html_threshold_sensitivity(detail: dict[str, Any]) -> str:
    sensitivity = detail.get("threshold_sensitivity")
    if not isinstance(sensitivity, dict) or not sensitivity.get("thresholds"):
        return ""
    e = html.escape
    rows = []
    for row in sensitivity["thresholds"]:
        label = f"{row['threshold']}{' (primary)' if row.get('is_primary_threshold') else ''}"
        for provider_row in row.get("providers", []):
            means = "; ".join(
                f"{e(_metric_label(key))} {e(_format_metric(value.get('mean')))} (n={e(str(value.get('n')))})"
                for key, value in sorted(provider_row.get("metrics", {}).items())
            )
            rows.append(
                f"<tr><th>{e(label)}</th><td><code>{e(str(provider_row.get('provider_id', '')))}</code></td>"
                f"<td>{int(provider_row.get('queries_completed', 0))}</td><td>{means or 'none'}</td></tr>"
            )
    return (
        '<section aria-labelledby="threshold-sensitivity-heading">'
        '<h2 id="threshold-sensitivity-heading">Threshold sensitivity (auxiliary)</h2>'
        f'<p class="muted">{e(str(sensitivity.get("caveat", "")))}</p>'
        f'<p class="muted">Method: {e(str(sensitivity.get("method", "")))}. '
        f'Primary configured threshold: {e(str(sensitivity.get("primary_relevance_threshold")))}; '
        f'k: {e(str(sensitivity.get("k")))}.</p>'
        '<div class="table-wrap"><table><caption>Completed responses only; auxiliary analysis, not primary ITT metrics or a ranking.</caption>'
        '<thead><tr><th scope="col">Threshold</th><th scope="col">Provider</th>'
        '<th scope="col" class="num">Completed n</th><th scope="col">Metric means (completed responses only)</th></tr></thead>'
        f"<tbody>{''.join(rows)}</tbody></table></div></section>"
    )


def _iter_html(detail: dict[str, Any]) -> Iterator[str]:
    run = detail["run"]
    config = run["config"]
    dataset = detail["dataset"]
    manifest = dataset["manifest"]
    stats = dataset["stats"]
    comparability = detail["comparability"]
    providers = detail["providers"]
    metric_keys = _ordered_metric_keys(providers)
    k = config["k"]
    e = html.escape

    banner = ""
    if manifest.get("synthetic"):
        banner += (
            '<div class="banner warn" role="note"><strong>Synthetic dataset.</strong> '
            "This report validates benchmark machinery and regression behavior only. It is not evidence of "
            "real Microsoft 365, Copilot, Work IQ, Graph Search, or enterprise performance.</div>"
        )
    if any(provider.get("execution_mode") == "fixture" for provider in providers):
        banner += (
            '<div class="banner warn" role="note"><strong>Fixture execution.</strong> '
            "Recorded raw responses validate adapter behavior; they are not live vendor measurements.</div>"
        )
    if not comparability.get("rankings_allowed"):
        banner += (
            '<div class="banner danger" role="note"><strong>Rankings withheld.</strong> '
            "Comparability checks found integrity limitations. Values are shown side by side for diagnosis only; "
            "do not present them as a provider leaderboard.</div>"
        )
    elif comparability.get("status") == "limited":
        banner += (
            '<div class="banner warn" role="note"><strong>Limited comparability.</strong> '
            f"{e(str(comparability.get('summary', '')))}</div>"
        )

    def ci_cell(metric: dict[str, Any]) -> str:
        if metric.get("value") is None:
            return '<td class="num">—</td>'
        if metric.get("ci_low") is None:
            return f'<td class="num">{_format_metric(metric["value"])}<small>n={metric.get("n", 0)}</small></td>'
        return (
            f'<td class="num">{_format_metric(metric["value"])}'
            f'<small>95% CI {_format_metric(metric["ci_low"])}–{_format_metric(metric["ci_high"])} · n={metric.get("n", 0)}</small></td>'
        )

    metric_head = "".join(f"<th scope='col'>{e(provider['name'])}</th>" for provider in providers)
    metric_rows = []
    for key in metric_keys:
        cells = "".join(ci_cell(provider.get("metrics", {}).get(key, {})) for provider in providers)
        metric_rows.append(
            f"<tr><th scope='row'>{e(_metric_label(key))}</th>{cells}</tr>"
        )
    metrics_table = (
        "<div class='table-wrap'><table><caption>Retrieval metrics (macro mean unless labelled micro; bootstrap 95% intervals over queries)</caption>"
        f"<thead><tr><th scope='col'>Metric</th>{metric_head}</tr></thead><tbody>{''.join(metric_rows)}</tbody></table></div>"
    )

    chart_keys = [key for key in (f"ndcg@{k}", f"recall@{k}", f"mrr@{k}") if any(key in provider["metrics"] for provider in providers)]
    charts = "".join(
        f"<figure>{_html_chart_svg(detail, key)}<figcaption>{e(_metric_label(key))} by provider. "
        "Bar lengths are descriptive, not a league-table assertion.</figcaption></figure>"
        for key in chart_keys
    )

    perf_rows = []
    for provider in providers:
        cost = provider.get("cost", {})
        throughput = provider.get("throughput", {})
        perf_rows.append(
            "<tr>"
            f"<th scope='row'>{e(provider['name'])}</th>"
            f"<td class='num'>{provider['queries_completed']}</td>"
            f"<td class='num'>{provider['queries_failed']}</td>"
            f"<td class='num'>{_format_percent(provider.get('error_rate'))}</td>"
            f"<td class='num'>{_format_ms(provider['latency'].get('p50_ms'))}</td>"
            f"<td class='num'>{_format_ms(provider['latency'].get('p95_ms'))}</td>"
            f"<td class='num'>{_format_window_seconds(throughput.get('window_seconds'))}</td>"
            f"<td class='num'>{_format_metric(throughput.get('completed_calls_per_second'), 2)}</td>"
            f"<td class='num'>{_format_metric(throughput.get('terminal_calls_per_second'), 2)}</td>"
            f"<td class='num'>{cost.get('retry_count', 0)}</td>"
            f"<td class='num'>{cost.get('throttled_count', 0)}</td>"
            "</tr>"
        )
    performance_table = (
        "<div class='table-wrap'><table><caption>Reliability, latency and observed throughput (client wall time, including adapter overhead and retries)</caption>"
        "<thead><tr><th scope='col'>Provider</th><th scope='col'>Completed</th><th scope='col'>Failed</th>"
        "<th scope='col'>Error rate</th><th scope='col'>p50 latency</th><th scope='col'>p95 latency</th>"
        "<th scope='col'>Observed window</th><th scope='col'>Completed/s</th><th scope='col'>Terminal/s</th>"
        "<th scope='col'>Retries</th><th scope='col'>Throttled</th></tr></thead>"
        f"<tbody>{''.join(perf_rows)}</tbody></table></div>"
        "<p><small>Throughput is observed completed or terminal (completed plus failed) calls per second over the provider's earliest recorded start to latest recorded finish among timestamped terminal calls. It includes this run's concurrency, retries, pause gaps and scheduling overhead; it is not an intrinsic provider limit. Unknown timing remains —, not zero.</small></p>"
    )

    failure_rows = []
    for provider in providers:
        breakdown = provider.get("failure_breakdown", {})
        categories = breakdown.get("categories", []) if isinstance(breakdown, dict) else []
        for category in categories:
            failure_rows.append(
                "<tr>"
                f"<th scope='row'>{e(str(provider.get('name', 'Provider')))}</th>"
                f"<td><code>{e(str(category.get('code', 'UNKNOWN_ERROR')))}</code></td>"
                f"<td>{e(str(category.get('error_class', 'UnknownError')))}</td>"
                f"<td>{'retryable' if category.get('retryable') else 'non-retryable'}</td>"
                f"<td class='num'>{category.get('count', 0)}</td>"
                "</tr>"
            )
    failure_table = (
        "<div class='table-wrap'><table><caption>Failure breakdown (failed calls grouped by safe diagnostic fields)</caption>"
        "<thead><tr><th scope='col'>Provider</th><th scope='col'>Error code</th><th scope='col'>Error class</th>"
        "<th scope='col'>Retryable</th><th scope='col'>Failed calls</th></tr></thead>"
        f"<tbody>{''.join(failure_rows)}</tbody></table></div>"
        if failure_rows
        else "<p>No failed calls were recorded for this run.</p>"
    )

    cost_rows = []
    for provider in providers:
        cost = provider.get("cost", {})
        calls = cost.get("api_calls_observed")
        cost_rows.append(
            "<tr>"
            f"<th scope='row'>{e(provider['name'])}</th>"
            f"<td class='num'>{calls if calls is not None else 'unknown'}</td>"
            f"<td class='num'>{cost.get('copilot_credits_observed') if cost.get('copilot_credits_observed') is not None else 'not reported'}</td>"
            f"<td class='num'>{_format_metric(cost.get('estimated_cost_usd'))}</td>"
            f"<td class='num'>{_format_metric(cost.get('measured_cost_usd'))}</td>"
            f"<td class='num'>{_format_metric(cost.get('not_billed_usd'))}</td>"
            f"<td class='num'>{cost.get('unknown_cost_queries', 0)}</td>"
            "</tr>"
        )
    cost_table = (
        "<div class='table-wrap'><table><caption>Usage and cost observations (unknown is never replaced with an invented estimate)</caption>"
        "<thead><tr><th scope='col'>Provider</th><th scope='col'>API calls observed</th><th scope='col'>Copilot Credits observed</th>"
        "<th scope='col'>Estimated USD</th><th scope='col'>Measured USD</th><th scope='col'>Not billed USD</th>"
        "<th scope='col'>Completed queries with unknown cost</th></tr></thead>"
        f"<tbody>{''.join(cost_rows)}</tbody></table></div>"
        "<p class='muted'>Provider-side charges for failed or retried calls may be unobserved. Billing notes and pricing sources are preserved in the JSON export and UI.</p>"
    )

    check_rows = []
    for check in comparability.get("checks", []):
        state = "Pass" if check["passed"] else check["severity"].capitalize()
        check_rows.append(
            f"<tr><th scope='row'>{e(check['title'])}</th><td><span class='status {e(state.lower())}'>{e(state)}</span></td>"
            f"<td>{e(str(check.get('detail', '')))}"
            + (f"<small>{e(str(check.get('remediation', '')))}</small>" if check.get("remediation") else "")
            + "</td></tr>"
        )
    checks_table = (
        "<div class='table-wrap'><table><caption>Explicit comparability checks</caption>"
        "<thead><tr><th scope='col'>Check</th><th scope='col'>Result</th><th scope='col'>Evidence and remedy</th></tr></thead>"
        f"<tbody>{''.join(check_rows)}</tbody></table></div>"
    )

    query_table = "<p>No query-level results are present in this export.</p>"
    if detail.get("query_results") and "query" in detail["query_results"][0]:
        qhead = "".join(
            f"<th scope='col'>{e(provider['name'])}<small>Recall / nDCG / MRR @{k}</small></th>"
            for provider in providers
        )
        qrows = []
        for row in detail["query_results"]:
            query = row["query"]
            cells = []
            for provider_detail in row.get("providers", []):
                if provider_detail["status"] != "completed":
                    error = provider_detail.get("error") or {}
                    cells.append(f"<td class='num warn'>failed<small>{e(str(error.get('code', '')))}</small></td>")
                else:
                    values = [
                        row_metric(provider_detail.get("metrics", {}), key)
                        for key in (f"recall@{k}", f"ndcg@{k}", f"mrr@{k}")
                    ]
                    cells.append("<td class='num'>" + " / ".join(_format_metric(value) for value in values) + "</td>")
            qrows.append(
                "<tr>"
                f"<th scope='row'><code>{e(query['id'])}</code><small>{e(str(query.get('category', '')))}</small>"
                f"<span class='query-text'>{e(str(query.get('text', '')))}</span></th>"
                + "".join(cells)
                + "</tr>"
            )
        query_table = (
            "<div class='table-wrap'><table class='queries'><caption>Per-query retrieval metrics. Full hits, judgments, errors, and traces are available in the app and JSON export.</caption>"
            f"<thead><tr><th scope='col'>Query</th>{qhead}</tr></thead><tbody>{''.join(qrows)}</tbody></table></div>"
        )

    definitions = "".join(
        f"<dt>{e(key)}</dt><dd>{e(definition)}</dd>"
        for key, definition in sorted(detail.get("metric_definitions", {}).items())
    )
    limitation_items = "".join(
        f"<li>{e(limitation)}</li>"
        for limitation in (detail.get("limitations") or [REPORT_LIMITATIONS_FALLBACK])
    )
    provider_details = ""
    for provider in providers:
        public = provider.get("config_public", {})
        provider_details += (
            "<details>"
            f"<summary>{e(provider['name'])} <code>{e(provider['provider_id'])}</code></summary>"
            "<dl>"
            f"<dt>Provider key</dt><dd>{e(str(provider.get('provider_key')))}</dd>"
            f"<dt>Execution mode</dt><dd>{e(str(provider.get('execution_mode')))}</dd>"
            f"<dt>Corpus binding</dt><dd>{e(str(public.get('corpus_binding') or 'not declared'))}</dd>"
            f"<dt>Indexing status</dt><dd>{e(str(public.get('indexing_status')))}</dd>"
            f"<dt>Index freshness</dt><dd>{e(str(public.get('index_freshness') or 'not declared'))}</dd>"
            f"<dt>Index snapshot (declared)</dt><dd>{e(str(public.get('index_snapshot_id') or 'not declared'))}"
            + (f" / {e(str(public.get('index_snapshot_sha256')))}" if public.get('index_snapshot_sha256') else "")
            + (" (shared-key HMAC supplied; not independently verified)" if public.get("index_snapshot_signature") else "")
            + "</dd>"
            + "</dl>"
            f"<pre>{e(json.dumps(public.get('settings', {}), ensure_ascii=False, indent=2, sort_keys=True))}</pre>"
            "</details>"
        )

    supplementary_evaluations = _html_supplementary(detail)
    threshold_sensitivity = _html_threshold_sensitivity(detail)

    yield '<!doctype html>\n<html lang="en">\n<head>\n<meta charset="utf-8">\n<meta name="viewport" content="width=device-width, initial-scale=1">\n<title>Benchmark report · '
    yield f"{e(run['name'])}"
    yield '</title>\n<style>\n:root { color-scheme: light dark; --bg: #f5f5f5; --surface: #ffffff; --text: #242424; --muted: #5c5c5c; --border: #d1d1d1; --accent: #0f6cbd; --accent-soft: #ebf3fc; --warn: #8a4b00; --warn-soft: #fff4ce; --danger: #a4262c; --danger-soft: #fde7e9; --ok: #0e6f3e; --ok-soft: #dff6dd; }\n@media (prefers-color-scheme: dark) { :root { --bg: #1b1a19; --surface: #252423; --text: #f5f5f5; --muted: #c8c6c4; --border: #484644; --accent: #479ef5; --accent-soft: #082338; --warn: #ffcf8f; --warn-soft: #4b3a00; --danger: #ff99a4; --danger-soft: #442726; --ok: #9fe6b2; --ok-soft: #123b24; } }\n* { box-sizing: border-box; }\nbody { margin: 0; background: var(--bg); color: var(--text); font-family: "Segoe UI Variable Text", "Segoe UI", system-ui, -apple-system, sans-serif; line-height: 1.5; }\na { color: var(--accent); }\n.skip { position: absolute; left: -999px; top: 8px; background: var(--accent); color: #fff; padding: 8px 12px; z-index: 2; }\n.skip:focus { left: 12px; }\n.page { max-width: 1180px; margin: 0 auto; padding: 28px 20px 64px; }\nheader.top { border-bottom: 1px solid var(--border); padding-bottom: 22px; margin-bottom: 24px; }\n.eyebrow { color: var(--accent); font-weight: 600; font-size: .84rem; letter-spacing: .02em; }\nh1 { font-size: clamp(1.75rem, 3vw, 2.4rem); line-height: 1.15; margin: 6px 0 12px; }\nh2 { font-size: 1.4rem; margin: 34px 0 12px; }\nh3 { font-size: 1.1rem; margin: 22px 0 8px; }\np { max-width: 92ch; }\n.meta { display: grid; grid-template-columns: repeat(auto-fit, minmax(220px, 1fr)); gap: 8px 22px; margin: 16px 0 0; }\n.meta div { font-size: .9rem; overflow-wrap: anywhere; }\n.meta dt { color: var(--muted); font-size: .78rem; font-weight: 600; text-transform: uppercase; letter-spacing: .03em; }\n.meta dd { margin: 2px 0 0; }\n.banner { padding: 11px 14px; border-radius: 6px; margin: 10px 0; border-left: 4px solid; font-size: .93rem; }\n.banner.warn { background: var(--warn-soft); border-color: var(--warn); }\n.banner.danger { background: var(--danger-soft); border-color: var(--danger); }\n.banner strong { margin-right: .25em; }\n.table-wrap { overflow-x: auto; border: 1px solid var(--border); border-radius: 8px; background: var(--surface); margin: 12px 0 20px; }\ntable { width: 100%; border-collapse: collapse; font-size: .9rem; }\ncaption { text-align: left; padding: 12px 14px; color: var(--muted); font-size: .84rem; border-bottom: 1px solid var(--border); }\nth, td { padding: 10px 12px; text-align: left; vertical-align: top; border-bottom: 1px solid var(--border); }\nthead th { background: var(--accent-soft); font-weight: 600; white-space: normal; }\ntbody th { font-weight: 600; }\ntr:last-child th, tr:last-child td { border-bottom: 0; }\ntd.num, th.num { text-align: right; font-variant-numeric: tabular-nums; white-space: nowrap; }\nsmall { display: block; color: var(--muted); font-weight: 400; font-size: .76rem; margin-top: 2px; }\ncode { font-family: "Cascadia Mono", Consolas, monospace; font-size: .86em; overflow-wrap: anywhere; }\n.chart { width: 100%; height: auto; background: var(--surface); border: 1px solid var(--border); border-radius: 8px; }\n.chart .track { fill: var(--border); opacity: .35; }\n.chart .bar { fill: var(--accent); }\n.chart .axis { stroke: var(--border); stroke-width: 1; }\n.chart .label { fill: var(--text); font-size: 12px; font-family: "Segoe UI", system-ui, sans-serif; }\n.chart .value { fill: var(--text); font-size: 12px; font-weight: 600; font-family: "Segoe UI", system-ui, sans-serif; }\nfigure { margin: 14px 0; }\nfigcaption { color: var(--muted); font-size: .84rem; padding-top: 6px; }\n.status { display: inline-block; border-radius: 999px; padding: 2px 9px; font-size: .78rem; font-weight: 600; white-space: nowrap; }\n.status.pass { background: var(--ok-soft); color: var(--ok); }\n.status.warning { background: var(--warn-soft); color: var(--warn); }\n.status.blocker { background: var(--danger-soft); color: var(--danger); }\ntd.warn { color: var(--danger); }\n.query-text { display: block; font-weight: 400; margin-top: 4px; max-width: 56ch; overflow-wrap: anywhere; }\ndetails { background: var(--surface); border: 1px solid var(--border); border-radius: 8px; padding: 10px 14px; margin: 8px 0; }\nsummary { cursor: pointer; font-weight: 600; }\ndetails pre { overflow-x: auto; font-size: .82rem; padding: 12px; border-radius: 6px; background: var(--bg); }\ndl { display: grid; grid-template-columns: max-content 1fr; gap: 4px 14px; } dt { font-weight: 600; } dd { margin: 0; overflow-wrap: anywhere; }\n.muted { color: var(--muted); font-size: .88rem; }\nli { margin-bottom: 6px; max-width: 100ch; }\nfooter { border-top: 1px solid var(--border); margin-top: 36px; padding-top: 16px; color: var(--muted); font-size: .84rem; }\n@media print { body { background: #fff; color: #000; } .table-wrap, .chart, details { break-inside: avoid; } a { color: inherit; } }\n@media (prefers-reduced-motion: reduce) { * { scroll-behavior: auto !important; transition: none !important; } }\n</style>\n</head>\n<body>\n<a class="skip" href="#main">Skip to report content</a>\n<div class="page">\n<header class="top">\n  <div class="eyebrow">Copilot RAG Benchmark · local benchmark report</div>\n  <h1>'
    yield f"{e(run['name'])}"
    yield '</h1>\n  <dl class="meta">\n    <div><dt>Run ID</dt><dd><code>'
    yield f"{e(run['id'])}"
    yield '</code></dd></div>\n    <div><dt>Status</dt><dd>'
    yield f"{e(run['status'])}"
    yield '</dd></div>\n    <div><dt>Created (UTC)</dt><dd>'
    yield f"{e(run['created_at'])}"
    yield '</dd></div>\n    <div><dt>Dataset</dt><dd>'
    yield f"{e(manifest['id'])}"
    yield '@'
    yield f"{e(manifest['version'])}"
    yield '</dd></div>\n    <div><dt>Top-K</dt><dd>'
    yield f'{k}'
    yield '</dd></div>\n    <div><dt>Comparability</dt><dd>'
    yield f"{e(comparability['status'])}"
    yield '</dd></div>\n    <div><dt>Report generator</dt><dd>Copilot RAG Benchmark '
    yield f'{e(__version__)}'
    yield '</dd></div>\n  </dl>\n</header>\n<main id="main">\n'
    yield f'{banner}'
    yield '\n<section aria-labelledby="summary-heading">\n  <h2 id="summary-heading">Executive summary</h2>\n  <p>'
    yield f"{e(str(comparability.get('summary', '')))}"
    yield '</p>\n  <p>'
    yield f"{e(str(detail.get('comparison_summary', 'This report describes one frozen benchmark run and does not assert a cross-run regression result.')))}"
    yield '</p>\n</section>\n<section aria-labelledby="metrics-heading">\n  <h2 id="metrics-heading">Retrieval metrics</h2>\n  '
    yield f'{charts}'
    yield '\n  '
    yield f'{metrics_table}'
    yield '\n  <p class="muted">Unit is 0–1 unless stated otherwise. Higher is better for precision, recall, hit rate, MRR, MAP, nDCG, and coverage; lower is better for duplicate and missing-source rates. Unjudged documents are non-relevant. Intervals are percentile bootstrap intervals over queries and cover sampling variability only.</p>\n</section>\n<section aria-labelledby="performance-heading">\n  <h2 id="performance-heading">Reliability, latency, and cost</h2>\n  '
    yield f'{performance_table}'
    yield '\n  '
    yield f'{failure_table}'
    yield '\n  '
    yield f'{cost_table}'
    yield '\n</section>\n<section aria-labelledby="comparability-heading">\n  <h2 id="comparability-heading">Comparability checks</h2>\n  '
    yield f'{checks_table}'
    yield '\n</section>\n<section aria-labelledby="queries-heading">\n  <h2 id="queries-heading">Query-level results</h2>\n  '
    yield f'{query_table}'
    yield '\n</section>\n'
    yield f'{threshold_sensitivity}'
    yield '\n'
    yield f'{supplementary_evaluations}'
    yield '\n<section aria-labelledby="repro-heading">\n  <h2 id="repro-heading">Dataset and reproducibility</h2>\n  <dl class="meta">\n    <div><dt>Dataset</dt><dd>'
    yield f"{e(manifest['name'])}"
    yield '</dd></div>\n    <div><dt>Dataset content SHA-256</dt><dd><code>'
    yield f"{e(config['dataset_sha256'])}"
    yield '</code></dd></div>\n    <div><dt>Corpus</dt><dd>'
    yield f"{stats['documents']}"
    yield ' documents · '
    yield f"{stats['corpus_words']}"
    yield ' words</dd></div>\n    <div><dt>Queries / judgments</dt><dd>'
    yield f"{stats['queries']}"
    yield ' / '
    yield f"{stats['judgments']}"
    yield ' ('
    yield f"{stats['positive_judgments']}"
    yield ' positive)</dd></div>\n    <div><dt>Languages (queries)</dt><dd>'
    yield f"{e(json.dumps(stats['query_languages'], ensure_ascii=False))}"
    yield '</dd></div>\n    <div><dt>Categories</dt><dd>'
    yield f"{e(json.dumps(stats['categories'], ensure_ascii=False))}"
    yield '</dd></div>\n    <div><dt>Seed / bootstrap samples</dt><dd>'
    yield f"{config['seed']}"
    yield ' / '
    yield f"{config['bootstrap_samples']}"
    yield '</dd></div>\n    <div><dt>Synthetic dataset</dt><dd>'
    yield f"{('yes' if manifest.get('synthetic') else 'no')}"
    yield '</dd></div>\n    <div><dt>Application / Python</dt><dd>'
    yield f"{e(str(run['environment'].get('app_version')))}"
    yield ' / '
    yield f"{e(str(run['environment'].get('python_version')))}"
    yield '</dd></div>\n    <div><dt>Platform</dt><dd>'
    yield f"{e(str(run['environment'].get('platform')))}"
    yield '</dd></div>\n    <div><dt>Git commit</dt><dd>'
    yield f"{e(str(run['environment'].get('git_commit') or 'not recorded'))}"
    yield '</dd></div>\n  </dl>\n  <h3>Provider configurations (non-secret)</h3>\n  '
    yield f'{provider_details}'
    yield '\n</section>\n<section aria-labelledby="method-heading">\n  <h2 id="method-heading">Methodology and definitions</h2>\n  <dl>'
    yield f'{definitions}'
    yield '</dl>\n  <p>Ranking metrics are macro-averaged over completed queries with a defined value. Errors are isolated per query and excluded from metric means; valid n and error rates are reported. A mapped duplicate hit stays in its own ranking slot with zero gain; the first occurrence keeps its slot and gain, and later hits are not promoted. Duplicate rate still counts repeats. Unjudged documents are non-relevant. Exact per-query values and comparison code are in the JSON export and source repository.</p>\n</section>\n<section aria-labelledby="limits-heading">\n  <h2 id="limits-heading">Limitations</h2>\n  <ul>'
    yield f'{limitation_items}'
    yield '</ul>\n</section>\n</main>\n<footer>Generated locally by Copilot RAG Benchmark '
    yield f'{e(__version__)}'
    yield '. No scripts, remote assets, or tracking are included in this report.</footer>\n</div>\n</body>\n</html>\n'



def render_html(detail: dict[str, Any]) -> str:
    return "".join(iter_html_report(detail))


def iter_html_report(detail: dict[str, Any], *, chunk_chars: int = 65_536) -> Iterator[str]:
    """Yield bounded HTML chunks as template pieces are evaluated."""
    if chunk_chars < 1:
        raise ValueError("chunk_chars must be at least 1")
    for piece in _iter_html(detail):
        while len(piece) > chunk_chars:
            yield piece[:chunk_chars]
            piece = piece[chunk_chars:]
        if piece:
            yield piece

def _csv_safe_cell(value: Any) -> Any:
    if not isinstance(value, str):
        return value
    stripped = value.lstrip(" \t\r\n")
    if value[:1] in {"\t", "\r", "\n"} or (stripped and stripped[0] in {"=", "+", "-", "@"}):
        return "'" + value
    return value


def iter_csv_report(detail: dict[str, Any], *, chunk_chars: int = 65_536) -> Iterator[str]:
    if chunk_chars < 1:
        raise ValueError("chunk_chars must be at least 1")
    buffer = io.StringIO(newline="")
    metric_keys = sorted(
        {
            key
            for row in detail.get("query_results", [])
            for provider in row.get("providers", [])
            for key in (provider.get("metrics") or {})
        }
    )
    fieldnames = [
        "run_id",
        "query_id",
        "query_category",
        "query_language",
        "provider_id",
        "provider_name",
        "provider_key",
        "status",
        "attempts",
        "latency_ms",
        "error_code",
        "error_message",
        "relevant_count",
        "retrieved_count",
        *metric_keys,
    ]
    writer = csv.DictWriter(buffer, fieldnames=fieldnames, lineterminator="\n")
    writer.writeheader()
    emitted = buffer.getvalue()
    buffer.seek(0)
    buffer.truncate(0)
    while len(emitted) > chunk_chars:
        yield emitted[:chunk_chars]
        emitted = emitted[chunk_chars:]
    if emitted:
        yield emitted
    for row in detail.get("query_results", []):
        query = row.get("query", {})
        for provider in row.get("providers", []):
            if not isinstance(provider, dict):
                continue
            error = provider.get("error") or {}
            record: dict[str, Any] = {
                "run_id": detail["run"]["id"],
                "query_id": query.get("id", ""),
                "query_category": query.get("category", ""),
                "query_language": query.get("language", ""),
                "provider_id": provider.get("provider_id", ""),
                "provider_name": provider.get("name", ""),
                "provider_key": provider.get("provider_key", ""),
                "status": provider.get("status", ""),
                "attempts": provider.get("attempts", ""),
                "latency_ms": provider.get("latency_ms", ""),
                "error_code": error.get("code", ""),
                "error_message": error.get("message", ""),
                "relevant_count": provider.get("relevant_count")
                if provider.get("relevant_count") is not None
                else "",
                "retrieved_count": provider.get("retrieved_count")
                if provider.get("retrieved_count") is not None
                else "",
            }
            for key in metric_keys:
                value = (provider.get("metrics") or {}).get(key)
                record[key] = "" if value is None else value
            # Treat dataset/provider text as untrusted spreadsheet input:
            # prefix formula-leading cells so Excel/Sheets do not evaluate
            # query ids, names, or error messages as formulas.
            writer.writerow({key: _csv_safe_cell(value) for key, value in record.items()})
            emitted = buffer.getvalue()
            buffer.seek(0)
            buffer.truncate(0)
            while len(emitted) > chunk_chars:
                yield emitted[:chunk_chars]
                emitted = emitted[chunk_chars:]
            if emitted:
                yield emitted


def render_csv(detail: dict[str, Any]) -> str:
    return "".join(iter_csv_report(detail))


def _json_report_export(detail: dict[str, Any]) -> dict[str, Any]:
    export = {
        "format": "copilot-rag-benchmark-report-json-v1",
        "generator": {"name": "copilot-rag-benchmark", "version": __version__},
        "run_id": detail["run"]["id"],
        "run": detail["run"],
        "dataset": detail["dataset"],
        "comparability": detail["comparability"],
        "providers": detail["providers"],
        "query_results": detail.get("query_results", []),
        "metric_definitions": detail.get("metric_definitions", {}),
        "limitations": detail.get("limitations", []),
        "events": detail.get("events", []),
    }
    if detail.get("threshold_sensitivity") is not None:
        export["threshold_sensitivity"] = detail["threshold_sensitivity"]
    answer_records, judge_records = _supplementary_records(detail)
    if answer_records or judge_records:
        export["supplementary_evaluations"] = detail["supplementary_evaluations"]
    return export


def iter_json_report(detail: dict[str, Any], *, chunk_chars: int = 65_536) -> Iterator[str]:
    """Yield the JSON report in bounded text chunks without materializing one output string."""
    if chunk_chars < 1:
        raise ValueError("chunk_chars must be at least 1")
    encoder = json.JSONEncoder(ensure_ascii=False, indent=2, allow_nan=False)
    parts: list[str] = []
    size = 0
    for part in encoder.iterencode(_json_report_export(detail)):
        while len(part) > chunk_chars:
            if parts:
                yield "".join(parts)
                parts.clear()
                size = 0
            yield part[:chunk_chars]
            part = part[chunk_chars:]
        if parts and size + len(part) > chunk_chars:
            yield "".join(parts)
            parts.clear()
            size = 0
        parts.append(part)
        size += len(part)
        if size >= chunk_chars:
            yield "".join(parts)
            parts.clear()
            size = 0
    if parts:
        yield "".join(parts)
    yield "\n"


def render_json(detail: dict[str, Any]) -> str:
    return "".join(iter_json_report(detail))


SUPPORTED_REPORT_FORMATS = ("html", "md", "markdown", "json", "csv")


def render_report(detail: dict[str, Any], format_name: str) -> str:
    normalized = format_name.lower()
    if normalized == "html":
        return render_html(detail)
    if normalized in {"md", "markdown"}:
        return render_markdown(detail)
    if normalized == "json":
        return render_json(detail)
    if normalized == "csv":
        return render_csv(detail)
    raise ValueError(f"Unsupported report format: {format_name}. Supported: {', '.join(SUPPORTED_REPORT_FORMATS)}")


def report_media_type(format_name: str) -> str:
    normalized = format_name.lower()
    if normalized == "html":
        return "text/html; charset=utf-8"
    if normalized in {"md", "markdown"}:
        return "text/markdown; charset=utf-8"
    if normalized == "json":
        return "application/json; charset=utf-8"
    if normalized == "csv":
        return "text/csv; charset=utf-8"
    return "application/octet-stream"
