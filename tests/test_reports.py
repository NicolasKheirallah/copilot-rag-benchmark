"""Report contracts: self-contained, escaped, honest, and free of raw payloads."""

from __future__ import annotations

import csv
import io
import json
from typing import Any

import pytest

from copilot_rag_benchmark.analysis import build_query_detail, build_run_detail
from copilot_rag_benchmark.datasets import DatasetStore, content_sha256
from copilot_rag_benchmark.models import (
    DatasetBundle,
    DatasetManifest,
    Document,
    Query,
    RelevanceJudgment,
)
from copilot_rag_benchmark.providers import default_provider_config
from copilot_rag_benchmark.reporting import (
    attach_evaluation_supplement,
    iter_csv_report,
    iter_html_report,
    iter_json_report,
    iter_markdown_report,
    render_csv,
    render_html,
    render_json,
    render_markdown,
    render_report,
    report_media_type,
)
from copilot_rag_benchmark.runner import run_benchmark
from copilot_rag_benchmark.store import RunStore
from copilot_rag_benchmark.workspace import Workspace


def _completed_detail(
    workspace: Workspace,
    run_id: str,
    *,
    include_raw: bool = False,
    include_threshold_sensitivity: bool = False,
) -> dict[str, Any]:
    with RunStore(workspace) as store:
        return build_run_detail(
            store,
            workspace,
            run_id,
            include_queries=True,
            include_query_hits=True,
            include_raw=include_raw,
            include_threshold_sensitivity=include_threshold_sensitivity,
        )


def _contains_key(value: Any, wanted: str) -> bool:
    if isinstance(value, dict):
        return wanted in value or any(_contains_key(item, wanted) for item in value.values())
    if isinstance(value, list):
        return any(_contains_key(item, wanted) for item in value)
    return False


def _report_evaluation_results() -> tuple[dict[str, Any], dict[str, Any]]:
    answer = {
        "schema_version": "1.0",
        "kind": "grounded_answer_evaluation",
        "evaluated_at": "2026-12-19T10:00:00+00:00",
        "evaluator": {
            "id": "deterministic-citation-reference-v1",
            "name": "Deterministic citation and reference-overlap evaluator",
            "version": "1.0",
            "kind": "deterministic",
        },
        "provider": {"id": "local-bm25", "provider": "local-bm25", "name": "BM25 baseline"},
        "answer_artifact": {
            "schema_version": "1.0",
            "answers_supplied": 2,
            "answers_sha256": "report-answer-artifact-sha",
            "producer": {
                "kind": "llm_answer_generation",
                "config": {"endpoint": "https://report-secret-endpoint.invalid/v1/chat/completions"},
                "requests": [{"request_sha256": "report-request-sha"}],
            },
        },
        "coverage": {
            "expected_queries": 27,
            "evaluated_queries": 27,
            "missing_answer_ids": [],
            "missing_retrieval_ids": [],
            "partial": False,
        },
        "summary": {
            "answers_evaluated": 27,
            "status_counts": {"answered": 24, "abstained": 3},
            "metrics": {
                "citation_in_context_rate": {
                    "label": "Citation in-context rate",
                    "definition": "Share of citation occurrences present in recorded top-K context.",
                    "higher_is_better": True,
                    "range": "0–1",
                    "mean": 1.0,
                    "ci_low": 0.9,
                    "ci_high": 1.0,
                    "n": 27,
                    "missing": 0,
                }
            },
        },
        "results": [],
    }
    judge = {
        "schema_version": "1.0",
        "kind": "llm_judge_evaluation",
        "evaluated_at": "2026-12-19T10:01:00+00:00",
        "evaluator": {
            "id": "openai-compatible-llm-judge-v1",
            "name": "OpenAI-compatible claim-faithfulness and answer-relevance judge",
            "version": "1.0",
            "kind": "llm_judge",
            "prompt_version": "judge-rubric-v1",
        },
        "judge": {"model": "fixture-judge-report", "repeats": 2},
        "provider": {"id": "local-bm25", "provider": "local-bm25", "name": "BM25 baseline"},
        "answer_artifact": {
            "schema_version": "1.0",
            "answers_supplied": 2,
            "answers_sha256": "report-judge-artifact-sha",
        },
        "coverage": {
            "expected_queries": 27,
            "evaluated_queries": 27,
            "missing_answer_ids": [],
            "missing_retrieval_ids": [],
            "partial": False,
        },
        "summary": {
            "answers_evaluated": 27,
            "answers_with_valid_judgments": 27,
            "answers_with_no_valid_judgments": 0,
            "repeats_planned": 54,
            "repeats_valid": 54,
            "repeats_failed": 0,
            "status_counts": {"answered": 24, "abstained": 3},
            "metrics": {
                "faithfulness": {
                    "label": "Faithfulness (claim support)",
                    "definition": "Fraction of supplied claims judged supported; a model estimate, not ground truth.",
                    "higher_is_better": True,
                    "range": "0–1",
                    "mean": 0.75,
                    "ci_low": 0.5,
                    "ci_high": 1.0,
                    "n": 54,
                    "missing": 0,
                }
            },
        },
        "results": [],
    }
    return answer, judge


def _detail_with_evaluations(workspace: Workspace, run_id: str) -> dict[str, Any]:
    with RunStore(workspace) as store:
        detail = build_run_detail(
            store, workspace, run_id, include_queries=True, include_query_hits=True, include_raw=False
        )
        attach_evaluation_supplement(
            detail,
            answer_evaluations=store.list_answer_evaluations(run_id),
            judge_evaluations=store.list_judge_evaluations(run_id),
        )
    return detail


def test_reports_are_self_contained_and_share_required_evidence(
    workspace: Workspace, run_local
) -> None:
    result = run_local(keys=("local-bm25", "local-hybrid"), k=5, bootstrap_samples=20)
    detail = _completed_detail(workspace, result["run_id"])
    html = render_report(detail, "html")
    markdown = render_report(detail, "md")
    json_report = render_report(detail, "json")
    csv_report = render_report(detail, "csv")
    assert render_report(detail, "markdown") == markdown

    assert html.lower().startswith("<!doctype html>")
    assert 'lang="en"' in html
    assert '<meta charset="utf-8"' in html
    assert "<title" in html and "Benchmark report" in html
    assert "Synthetic" in html and "not evidence" in html.lower()
    assert "Comparability" in html and "nDCG@5" in html
    assert "<script" not in html.lower()
    assert "<link" not in html.lower()
    assert "@import" not in html.lower()
    assert "javascript:" not in html.lower()
    assert "<svg" in html and "role=\"img\"" in html
    assert "methodology and definitions" in html.lower()
    for report in (html, markdown):
        assert "zero gain" in report.lower()
        assert "later hits are not promoted" in report.lower()
        assert "duplicates are removed after first occurrence" not in report.lower()

    assert markdown.startswith("# Benchmark report:")
    assert "**Synthetic dataset:** yes — not enterprise evidence" in markdown
    assert "Comparability status: **comparable**" in markdown
    assert "## Executive summary" in markdown
    assert "Precision@5" in markdown and "nDCG@5" in markdown
    assert "Synthetic data warning" in markdown
    assert "No failed calls were recorded for this run." in markdown
    assert "No failed calls were recorded for this run." in html
    assert "| Observed window | Completed/s | Terminal/s | Retries | Throttled |" in markdown
    assert "not an intrinsic provider limit" in markdown
    assert "<th scope='col'>Observed window</th>" in html and "<th scope='col'>Completed/s</th>" in html
    assert "not an intrinsic provider limit" in html
    detail["providers"][0]["failure_breakdown"] = {
        "failed_calls": 2,
        "categories": [
            {"code": "AUTH_MISSING", "error_class": "ProviderAuthError", "retryable": False, "count": 2}
        ],
    }
    failure_markdown = render_report(detail, "md")
    failure_html = render_report(detail, "html")
    assert "## Failure breakdown" in failure_markdown
    assert "AUTH_MISSING × 2 — class ProviderAuthError; non-retryable" in failure_markdown
    assert "AUTH_MISSING" in failure_html and "ProviderAuthError" in failure_html
    assert "non-retryable" in failure_html
    # Markdown tables must not be broken by multi-line metric definitions.
    for line in markdown.splitlines():
        if line.startswith("|") and "nDCG@5" in line:
            break
    else:
        pytest.fail("Markdown report is missing the provider metrics table row for nDCG@5")

    parsed = json.loads(json_report)
    assert parsed["format"] == "copilot-rag-benchmark-report-json-v1"
    assert parsed["run_id"] == result["run_id"]
    assert parsed["run"]["name"] == "Test benchmark"
    assert parsed["dataset"]["manifest"]["synthetic"] is True
    assert parsed["comparability"]["rankings_allowed"] is True
    assert len(parsed["providers"]) == 2
    assert len(parsed["query_results"]) == 27
    assert "ndcg" in parsed["metric_definitions"]
    assert any("SYNTHETIC DATASET" in item for item in parsed["limitations"])
    assert parsed["query_results"][0]["providers"][0]["provider_id"] == "local-bm25"
    assert "response" in parsed["query_results"][0]["providers"][0]
    assert not _contains_key(parsed, "raw_response")

    reader = csv.DictReader(io.StringIO(csv_report))
    rows = list(reader)
    assert reader.fieldnames is not None
    assert len(rows) == 54
    assert {"run_id", "query_id", "provider_id", "provider_name", "status", "latency_ms", "ndcg@5", "recall@5"} <= set(
        reader.fieldnames
    )
    assert all(row["status"] == "completed" for row in rows)
    assert all(float(row["ndcg@5"]) >= 0.0 for row in rows)
    assert all(row["relevant_count"] != "" and row["retrieved_count"] != "" for row in rows)
    assert int(rows[0]["relevant_count"]) >= 1
    assert int(rows[0]["retrieved_count"]) >= 1
    assert "raw_response" not in csv_report
    assert report_media_type("html").startswith("text/html")
    assert report_media_type("md").startswith("text/markdown")
    assert report_media_type("json").startswith("application/json")
    assert report_media_type("csv").startswith("text/csv")
    with pytest.raises(ValueError, match="Unsupported report format"):
        render_report(detail, "pdf")


def _xss_bundle() -> DatasetBundle:
    return DatasetBundle(
        manifest=DatasetManifest(
            id="xss-test",
            version="1.0.0",
            name='<img src=x onerror=alert("d")> bench',
            description="<script>alert('desc')</script>",
        ),
        documents=[
            Document(
                id="doc-xss",
                title="<img src=x onerror=alert(1)>",
                text="<script>alert('document')</script> policy body should stay escaped.</p><svg onload=alert(1)>",
            ),
            Document(id="doc-other", title="Other", text="Unrelated content."),
        ],
        queries=[
            Query(
                id="=FORMULA('query-id')",
                text="<script>alert('query')</script> policy body",
                category="<b>category</b>",
                expected_answer="<iframe src=javascript:alert(1)></iframe>",
            )
        ],
        judgments=[RelevanceJudgment(query_id="=FORMULA('query-id')", document_id="doc-xss", grade=1)],
    )


def test_reports_escape_html_and_markdown_from_untrusted_dataset_fields(
    workspace: Workspace, config_factory
) -> None:
    bundle = _xss_bundle()
    DatasetStore(workspace).save(bundle)
    malicious_provider = default_provider_config("local-bm25").model_copy(
        update={"name": "=HYPERLINK(\"http://evil.invalid\",\"click\") <b>Provider</b>"}
    )
    config = config_factory(providers=[malicious_provider], k=5, bootstrap_samples=5).model_copy(
        update={
            "name": "<script>alert('run')</script> run",
            "dataset_id": bundle.manifest.id,
            "dataset_version": bundle.manifest.version,
            "dataset_sha256": content_sha256(bundle),
        }
    )
    with RunStore(workspace) as store:
        result = run_benchmark(store=store, workspace=workspace, bundle=bundle, config=config)
        detail = build_run_detail(
            store, workspace, result["run_id"], include_queries=True, include_query_hits=True, include_raw=False
        )
    html_report = render_report(detail, "html")
    md_report = render_report(detail, "md")
    csv_report = render_report(detail, "csv")
    for forbidden in (
        "<script>alert('run')</script>",
        "<script>alert('query')</script>",
        "<script>alert('document')</script>",
        '<img src=x onerror=alert("d")> ',
        "<img src=x onerror=alert(1)>",
        "<iframe src=javascript:alert(1)>",
        "<b>Provider</b>",
        "<svg onload=alert(1)>",
    ):
        assert forbidden not in html_report, f"unescaped HTML appeared: {forbidden}"
    assert "&lt;script&gt;alert(" in html_report
    assert "<img " not in html_report.lower()
    assert "&lt;b&gt;Provider&lt;/b&gt;" in html_report
    # Markdown must not emit raw active HTML from dataset/provider fields.
    assert "<script>" not in md_report.lower()
    assert "<img " not in md_report.lower()
    assert "<iframe " not in md_report.lower()
    assert "javascript:" not in md_report.lower()
    # CSV/Spreadsheet formula injection is neutralised for string cells.
    rows = list(csv.DictReader(io.StringIO(csv_report)))
    assert rows
    assert rows[0]["query_id"].startswith("'=FORMULA")
    assert rows[0]["provider_name"].startswith("'=HYPERLINK")
    assert all(not value.startswith(("=", "+", "-", "@")) for value in (rows[0]["query_id"], rows[0]["provider_name"]))


def test_markdown_report_neutralizes_untrusted_links_images_and_backticks(
    workspace: Workspace, config_factory
) -> None:
    bundle = DatasetBundle(
        manifest=DatasetManifest(id="md-links", version="1.0.0", name="Markdown links"),
        documents=[Document(id="doc", text="Policy text.")],
        queries=[
            Query(
                id="q-link",
                text="Open [click](javascript:alert(1)) and ![pixel](https://attacker.invalid/x.png) `code` \\ end",
            )
        ],
        judgments=[RelevanceJudgment(query_id="q-link", document_id="doc", grade=1)],
    )
    DatasetStore(workspace).save(bundle)
    config = config_factory(k=2, bootstrap_samples=5).model_copy(
        update={
            "name": "Markdown escaping",
            "dataset_id": bundle.manifest.id,
            "dataset_version": bundle.manifest.version,
            "dataset_sha256": content_sha256(bundle),
            "query_ids": ["q-link"],
        }
    )
    with RunStore(workspace) as store:
        result = run_benchmark(store=store, workspace=workspace, bundle=bundle, config=config)
        detail = build_run_detail(store, workspace, result["run_id"])
    markdown = render_report(detail, "md")
    assert r"\[click\]\(javascript:alert\(1\)\)" in markdown
    assert r"\!\[pixel\]\(https://attacker.invalid/x.png\)" in markdown
    assert r"\`code\`" in markdown
    assert "](javascript:" not in markdown
    assert "](https://attacker.invalid/x.png)" not in markdown
    assert "![pixel](" not in markdown


def _tiny_fixture_bundle() -> DatasetBundle:
    return DatasetBundle(
        manifest=DatasetManifest(
            id="tinyfixture",
            version="1.0.0",
            name="Tiny fixture dataset",
            synthetic=True,
        ),
        documents=[
            Document(
                id="expense-policy",
                title="Expense policy",
                text="Expense meal reimbursement policy for employees.",
                uri="https://contoso.sharepoint.com/sites/Policy/Expense.md",
            )
        ],
        queries=[Query(id="q", text="meal reimbursement policy")],
        judgments=[RelevanceJudgment(query_id="q", document_id="expense-policy", grade=1)],
    )


def test_reports_and_json_detail_omit_raw_fixture_payloads_by_default(
    workspace: Workspace, config_factory
) -> None:
    bundle = _tiny_fixture_bundle()
    DatasetStore(workspace).save(bundle)
    raw = {
        "retrievalHits": [
            {
                "webUrl": "https://contoso.sharepoint.com/sites/Policy/Expense.md",
                "resourceMetadata": {"title": "Expense policy"},
                "extracts": [{"text": "Expense meal policy passage", "relevanceScore": 0.9}],
            }
        ],
        "SECRET_FIXTURE_MARKER": "must-not-appear-in-reports",
    }
    fixture_file = (workspace.root / "report-fixture.json").resolve()
    fixture_file.write_text(json.dumps({"q": raw}), encoding="utf-8")
    copilot = default_provider_config("copilot-retrieval")
    copilot = copilot.model_copy(
        update={
            "execution_mode": "fixture",
            "settings": {**copilot.settings, "fixture_path": str(fixture_file)},
        }
    )
    config = config_factory(providers=[default_provider_config("local-bm25"), copilot], k=5, bootstrap_samples=5).model_copy(
        update={
            "name": "Fixture report safety",
            "dataset_id": bundle.manifest.id,
            "dataset_version": bundle.manifest.version,
            "dataset_sha256": content_sha256(bundle),
            "query_ids": ["q"],
        }
    )
    with RunStore(workspace) as store:
        result = run_benchmark(store=store, workspace=workspace, bundle=bundle, config=config)
        assert result["counts"]["completed"] == 2
        no_raw = build_run_detail(
            store,
            workspace,
            result["run_id"],
            include_queries=True,
            include_query_hits=True,
            include_raw=False,
        )
        html = render_report(no_raw, "html")
        md = render_report(no_raw, "md")
        js = render_report(no_raw, "json")
        csv_report = render_report(no_raw, "csv")
        for content in (html, md, js, csv_report):
            assert "SECRET_FIXTURE_MARKER" not in content
            assert "must-not-appear-in-reports" not in content
            assert str(fixture_file) not in content
            assert str(workspace.root) not in content
        assert "fixture" in (html + md + js).lower()
        assert "Fixture warning" in md
        assert "FIXTURE EXECUTION" in js
        parsed = json.loads(js)
        sanitized_config = next(
            provider
            for provider in parsed["run"]["config"]["providers"]
            if provider["provider"] == "copilot-retrieval"
        )
        assert sanitized_config["settings"]["fixture_path"] == "report-fixture.json"
        copilot_result = next(provider for provider in parsed["providers"] if provider["provider_id"] == "copilot-retrieval")
        assert copilot_result["execution_mode"] == "fixture"
        assert copilot_result["config_public"]["settings"]["fixture_path"] == "report-fixture.json"
        assert copilot_result["cost"]["api_calls_observed"] is None
        assert copilot_result["cost"]["unknown_cost_queries"] >= 1
        # The engine does not silently trust a fixture score as comparable:
        comparability = parsed["comparability"]
        assert comparability["rankings_allowed"] is False
        fixture_check = next(check for check in comparability["checks"] if check["id"] == "fixture_execution")
        assert fixture_check["passed"] is False
        from copilot_rag_benchmark.experiment_manifest import build_experiment_manifest

        manifest = build_experiment_manifest(store, workspace, [result["run_id"]])
        manifest_provider = next(
            provider for provider in manifest["runs"][0]["config"]["providers"]
            if provider["provider"] == "copilot-retrieval"
        )
        assert manifest_provider["settings"]["fixture_path"] == "report-fixture.json"
        manifest_text = json.dumps(manifest)
        assert str(fixture_file) not in manifest_text and str(workspace.root) not in manifest_text
        # Only the explicitly requested local inspector view contains raw data.
        record = store.require_run(result["run_id"])
        with_raw = build_query_detail(record, bundle, store.items(result["run_id"]), "q", include_raw=True)
        copilot_detail = next(provider for provider in with_raw["providers"] if provider["provider_id"] == "copilot-retrieval")
        assert copilot_detail["response"]["raw_response"]["SECRET_FIXTURE_MARKER"] == "must-not-appear-in-reports"
        without_raw = build_query_detail(record, bundle, store.items(result["run_id"]), "q", include_raw=False)
        copilot_no_raw = next(provider for provider in without_raw["providers"] if provider["provider_id"] == "copilot-retrieval")
        assert "raw_response" not in copilot_no_raw["response"]


def test_reports_are_empty_but_valid_for_a_run_without_query_hits(workspace: Workspace, run_local) -> None:
    # Pure construction guard: no committed run should ever lose its snapshot.
    result = run_local(keys=("local-bm25",), k=5, bootstrap_samples=5)
    detail = _completed_detail(workspace, result["run_id"])
    assert render_report(detail, "html").count("</html>") == 1
    markdown = render_report(detail, "md")
    assert "## Environment" in markdown and "## Limitations" in markdown
    assert isinstance(json.loads(render_report(detail, "json")), dict)


def test_reports_include_supplementary_evaluation_summaries_without_conflating_metrics(
    workspace: Workspace, run_local
) -> None:
    result = run_local(keys=("local-bm25",), k=5, bootstrap_samples=10)
    answer, judge = _report_evaluation_results()
    with RunStore(workspace) as store:
        saved_answer = store.save_answer_evaluation(
            run_id=result["run_id"], provider_id="local-bm25", result=answer
        )
        saved_judge = store.save_judge_evaluation(
            run_id=result["run_id"], provider_id="local-bm25", result=judge
        )
    detail = _detail_with_evaluations(workspace, result["run_id"])
    assert "supplementary_evaluations" in detail and not _contains_key(detail, "raw_content")
    html = render_report(detail, "html")
    markdown = render_report(detail, "md")
    parsed = json.loads(render_report(detail, "json"))

    assert "Supplementary answer-artifact evaluations" in html
    assert "Deterministic answer evaluations" in html and "Uncalibrated LLM-judge estimates" in html
    assert saved_answer["id"] in html and saved_judge["evaluation_id"] in html
    assert "Citation in-context rate" in html and "Faithfulness (claim support)" in html
    assert '<dl class="meta"><div><dt>Provider</dt><dd>' in html
    assert "do not change provider rankings" in html
    assert "## Supplementary answer-artifact evaluations" in markdown
    assert "### Deterministic answer evaluations (separate from retrieval metrics)" in markdown
    assert "### Uncalibrated LLM-judge estimates (separate from retrieval metrics)" in markdown
    assert "Citation in-context rate" in markdown and r"Faithfulness \(claim support\)" in markdown
    assert detail["supplementary_evaluations"]["answer_evaluations"][0]["evaluation_id"] == saved_answer["id"]
    assert detail["supplementary_evaluations"]["judge_evaluations"][0]["evaluation_id"] == saved_judge["evaluation_id"]
    supplement = parsed["supplementary_evaluations"]
    assert supplement["kind"] == "supplementary-evaluations-v1"
    assert len(supplement["answer_evaluations"]) == 1 and len(supplement["judge_evaluations"]) == 1
    assert not _contains_key(supplement, "result") and not _contains_key(supplement, "raw_content")
    assert "producer" not in supplement["answer_evaluations"][0]["answer_artifact"]
    supplement_text = json.dumps(supplement)
    assert "report-secret-endpoint.invalid" not in supplement_text
    assert "report-request-sha" not in supplement_text
    assert "requests" not in supplement["answer_evaluations"][0]["answer_artifact"]
    assert "supplementary_evaluations" not in csv.DictReader(io.StringIO(render_report(detail, "csv"))).fieldnames
    assert "supplementary answer-artifact evaluations" not in render_report(detail, "csv").lower()

    # Supplementary labels are untrusted report text and must be escaped in HTML/Markdown.
    detail["supplementary_evaluations"]["answer_evaluations"][0]["provider"]["name"] = "<script>alert('eval')</script>"
    detail["supplementary_evaluations"]["judge_evaluations"][0]["summary"]["metrics"]["faithfulness"]["label"] = (
        "<img src=x onerror=alert('metric')> Faithfulness"
    )
    escaped_html = render_report(detail, "html")
    escaped_markdown = render_report(detail, "md")
    assert "<script>alert('eval')</script>" not in escaped_html
    assert "&lt;script&gt;alert(&#x27;eval&#x27;)&lt;/script&gt;" in escaped_html
    assert "<img src=x onerror=alert('metric')>" not in escaped_html
    assert "&lt;img src=x onerror=alert" in escaped_html
    assert "<script>alert('eval')</script>" not in escaped_markdown
    assert "&lt;script&gt;alert" in escaped_markdown


def test_report_supplement_normalizes_malformed_metadata_and_uses_safe_markdown_identifier(
    workspace: Workspace, run_local
) -> None:
    result = run_local(keys=("local-bm25",), k=5, bootstrap_samples=10)
    answer, judge = _report_evaluation_results()
    with RunStore(workspace) as store:
        store.save_answer_evaluation(run_id=result["run_id"], provider_id="local-bm25", result=answer)
        store.save_judge_evaluation(run_id=result["run_id"], provider_id="local-bm25", result=judge)
    detail = _detail_with_evaluations(workspace, result["run_id"])
    answer_record = detail["supplementary_evaluations"]["answer_evaluations"][0]
    answer_record["coverage"] = {"expected_queries": 27, "evaluated_queries": 10}
    markdown = render_report(detail, "md")
    assert "10/27 queries; partial coverage" in markdown
    answer_record["coverage"] = {}
    assert "coverage not recorded" in render_report(detail, "md")
    answer_record["summary"] = "oops"
    markdown = render_report(detail, "md")
    html = render_report(detail, "html")
    assert "no metric values were recorded" in markdown
    assert "no metric values were recorded" in html
    answer_record["evaluation_id"] = "bad`id"
    markdown = render_report(detail, "md")
    assert r"#### Evaluation bad\`id" in markdown
    assert "#### `bad" not in markdown


def test_markdown_report_shows_auxiliary_threshold_sensitivity_only_when_requested(
    workspace: Workspace, run_local
) -> None:
    result = run_local(keys=("local-bm25",), k=5, bootstrap_samples=5)
    plain = render_report(_completed_detail(workspace, result["run_id"]), "md")
    assert "## Threshold sensitivity (auxiliary)" not in plain
    detail = _completed_detail(workspace, result["run_id"], include_threshold_sensitivity=True)
    markdown = render_report(detail, "md")
    assert "## Threshold sensitivity (auxiliary)" in markdown
    assert "Primary configured threshold: 1; k: 5." in markdown
    assert "| 1 (primary) | local-bm25 | 27 |" in markdown
    assert "completed-responses-only auxiliary recomputation" in markdown
    assert "failed calls are excluded" in markdown
    html_report = render_report(detail, "html")
    assert "Threshold sensitivity (auxiliary)" in html_report
    assert "completed-responses-only auxiliary recomputation" in html_report
    assert "Completed responses only; auxiliary analysis, not primary ITT metrics or a ranking." in html_report



def test_iter_json_report_streams_same_bytes_in_bounded_chunks(workspace: Workspace, run_local) -> None:
    run_id = run_local(name="streamed json report", bootstrap_samples=5)["run_id"]
    detail = _completed_detail(workspace, run_id)
    rendered = render_json(detail)
    assert "".join(iter_json_report(detail)) == rendered
    chunks = list(iter_json_report(detail, chunk_chars=256))
    assert len(chunks) > 1
    assert all(len(chunk) <= 256 for chunk in chunks[:-1])
    assert "".join(chunks) == rendered
    parsed = json.loads("".join(chunks))
    assert parsed["format"] == "copilot-rag-benchmark-report-json-v1"
    assert parsed["run_id"] == run_id
    with pytest.raises(ValueError, match="chunk_chars"):
        list(iter_json_report(detail, chunk_chars=0))



def test_iter_markdown_report_streams_same_text_in_bounded_chunks(workspace: Workspace, run_local) -> None:
    run_id = run_local(name="streamed markdown report", bootstrap_samples=5)["run_id"]
    detail = _completed_detail(workspace, run_id)
    rendered = render_markdown(detail)
    assert "".join(iter_markdown_report(detail)) == rendered
    chunks = list(iter_markdown_report(detail, chunk_chars=256))
    assert len(chunks) > 1
    assert all(len(chunk) <= 256 for chunk in chunks)
    assert "".join(chunks) == rendered
    assert "# Benchmark report:" in chunks[0]
    with pytest.raises(ValueError, match="chunk_chars"):
        list(iter_markdown_report(detail, chunk_chars=0))



def test_iter_csv_report_streams_rows_with_exact_rendering(workspace: Workspace, run_local) -> None:
    run_id = run_local(name="streamed csv report", bootstrap_samples=5)["run_id"]
    detail = _completed_detail(workspace, run_id)
    rendered = render_csv(detail)
    assert "".join(iter_csv_report(detail)) == rendered
    chunks = list(iter_csv_report(detail, chunk_chars=32))
    assert len(chunks) > 2 and all(len(chunk) <= 32 for chunk in chunks)
    assert "".join(chunks) == rendered
    assert chunks[0].startswith("run_id,query_id,query_category,")
    with pytest.raises(ValueError, match="chunk_chars"):
        list(iter_csv_report(detail, chunk_chars=0))



def test_iter_html_report_streams_bounded_chunks_with_exact_template(workspace: Workspace, run_local) -> None:
    run_id = run_local(name="streamed html report", bootstrap_samples=5)["run_id"]
    detail = _completed_detail(workspace, run_id)
    rendered = render_html(detail)
    assert rendered.startswith("<!doctype html>")
    assert rendered.rstrip().endswith("</html>")
    assert "".join(iter_html_report(detail)) == rendered
    chunks = list(iter_html_report(detail, chunk_chars=256))
    assert len(chunks) > 5 and all(len(chunk) <= 256 for chunk in chunks)
    assert "".join(chunks) == rendered
    assert chunks[0].startswith("<!doctype html>")
    with pytest.raises(ValueError, match="chunk_chars"):
        list(iter_html_report(detail, chunk_chars=0))
