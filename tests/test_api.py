"""Loopback API, static serving, auth boundaries, and end-to-end job flow."""

from __future__ import annotations

import http.client
import json
import threading
import time
from pathlib import Path
from typing import Any
from urllib.parse import urlencode

import pytest

from copilot_rag_benchmark.api import RAGBenchmarkHTTPServer
from copilot_rag_benchmark.errors import ConflictError, ProviderError, ProviderInputError
from copilot_rag_benchmark.models import AnswerArtifact, AnswerArtifactDocument, AnswerClaim
from copilot_rag_benchmark.store import RunStore
from copilot_rag_benchmark.workspace import Workspace


class APIClient:
    def __init__(self, port: int, token: str) -> None:
        self.port = port
        self.token = token

    def request(
        self,
        method: str,
        path: str,
        *,
        body: Any = None,
        data: bytes | None = None,
        headers: dict[str, str] | None = None,
        auth: bool = True,
        host: str | None = None,
        origin: str | None = None,
        content_type: str | None = "application/json",
        token: str | None = None,
    ) -> tuple[int, dict[str, str], bytes]:
        merged = dict(headers or {})
        if auth:
            merged.setdefault("Authorization", f"Bearer {token if token is not None else self.token}")
        if host is not None:
            merged["Host"] = host
        if origin is not None:
            merged["Origin"] = origin
        payload = data
        if payload is None and body is not None:
            payload = json.dumps(body).encode("utf-8")
        if payload is not None and content_type is not None:
            merged.setdefault("Content-Type", content_type)
        connection = http.client.HTTPConnection("127.0.0.1", self.port, timeout=10)
        try:
            connection.request(method, path, body=payload, headers=merged)
            response = connection.getresponse()
            raw = response.read()
            return response.status, {key.lower(): value for key, value in response.getheaders()}, raw
        finally:
            connection.close()

    def json(self, method: str, path: str, **kwargs: Any) -> tuple[int, dict[str, Any], bytes]:
        status, headers, raw = self.request(method, path, **kwargs)
        try:
            parsed = json.loads(raw.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError):
            pytest.fail(f"Expected JSON response for {method} {path}, got {raw[:200]!r} (status {status})")
        return status, parsed, raw


@pytest.fixture
def api(tmp_path: Path, workspace: Workspace):
    ui_dir = tmp_path / "ui"
    (ui_dir / "assets").mkdir(parents=True)
    (ui_dir / "index.html").write_text(
        "<!doctype html><html lang='en'><head><meta charset='utf-8'><title>Test UI</title></head>"
        "<body><div id='root'>Test UI shell</div><script type='module' src='/assets/app.js'></script></body></html>",
        encoding="utf-8",
    )
    (ui_dir / "assets" / "app.js").write_text("console.log('test bundle');", encoding="utf-8")
    (tmp_path / "secret.txt").write_text("TOP-SECRET-OUTSIDE-UI", encoding="utf-8")
    token = "test-session-token"
    server = RAGBenchmarkHTTPServer(("127.0.0.1", 0), workspace=workspace, token=token, ui_dir=ui_dir)
    thread = threading.Thread(
        target=server.serve_forever, kwargs={"poll_interval": 0.02}, daemon=True, name="test-rag-http"
    )
    thread.start()
    client = APIClient(int(server.server_address[1]), token)
    try:
        yield {"server": server, "client": client, "port": int(server.server_address[1]), "workspace": workspace}
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=5)


def _report_evaluation_results() -> tuple[dict[str, Any], dict[str, Any]]:
    answer = {
        "evaluated_at": "2026-12-19T10:00:00+00:00",
        "evaluator": {"id": "deterministic-citation-reference-v1", "version": "1.0", "kind": "deterministic"},
        "provider": {"id": "local-bm25", "name": "BM25 baseline"},
        "answer_artifact": {"answers_sha256": "report-answer-artifact-sha"},
        "coverage": {"expected_queries": 27, "evaluated_queries": 27, "partial": False},
        "summary": {
            "answers_evaluated": 27,
            "metrics": {
                "citation_in_context_rate": {
                    "label": "Citation in-context rate",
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
        "evaluated_at": "2026-12-19T10:01:00+00:00",
        "evaluator": {
            "id": "openai-compatible-llm-judge-v1",
            "version": "1.0",
            "kind": "llm_judge",
            "prompt_version": "judge-rubric-v1",
        },
        "judge": {"model": "fixture-judge-report"},
        "provider": {"id": "local-bm25", "name": "BM25 baseline"},
        "answer_artifact": {"answers_sha256": "report-judge-artifact-sha"},
        "coverage": {"expected_queries": 27, "evaluated_queries": 27, "partial": False},
        "summary": {
            "answers_evaluated": 27,
            "repeats_valid": 54,
            "repeats_planned": 54,
            "metrics": {
                "faithfulness": {
                    "label": "Faithfulness (claim support)",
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


def benchmark_payload() -> dict[str, Any]:
    return {
        "dataset_id": "synthetic-enterprise",
        "dataset_version": "1.0.0",
        "name": "API test benchmark",
        "k": 5,
        "concurrency": 2,
        "bootstrap_samples": 100,
        "store_raw_responses": True,
        "providers": [{"provider": "local-bm25"}, {"provider": "local-hybrid"}],
    }


def wait_for_job(client: APIClient, job_id: str, *, timeout: float = 15.0) -> dict[str, Any]:
    deadline = time.monotonic() + timeout
    last: dict[str, Any] | None = None
    while time.monotonic() < deadline:
        status, payload, _ = client.json("GET", f"/api/jobs/{job_id}")
        assert status == 200
        last = payload["job"]
        if last["status"] in {"settled", "failed"}:
            return last
        time.sleep(0.05)
    pytest.fail(f"Job {job_id} did not settle within {timeout}s; last state: {last}")


@pytest.fixture
def completed_run(api) -> str:
    client: APIClient = api["client"]
    status, preflight, _ = client.json("POST", "/api/benchmarks/preflight", body=benchmark_payload())
    assert status == 200 and preflight["preflight"]["can_run"] is True
    status, started, _ = client.json("POST", "/api/benchmarks", body=benchmark_payload())
    assert status == 202 and started["ok"] is True
    job = wait_for_job(client, started["job_id"])
    assert job["status"] == "settled", job
    assert job["error"] is None
    return started["run_id"]


def test_api_requires_a_bearer_token_and_never_accepts_cross_origin(api) -> None:
    client: APIClient = api["client"]
    port: int = api["port"]
    status, payload, raw = client.json("GET", "/api/health", auth=False)
    assert status == 401
    assert payload["ok"] is False and payload["error"]["code"] == "UNAUTHORIZED"
    status, headers, _ = client.request("GET", "/api/health", auth=False)
    assert status == 401 and "bearer" in headers.get("www-authenticate", "").lower()

    status, payload, _ = client.json("GET", "/api/health", token="wrong-token")
    assert status == 401 and payload["error"]["code"] == "UNAUTHORIZED"
    status, payload, _ = client.json("GET", "/api/health", auth=True)
    assert status == 200 and payload["status"] == "healthy"
    assert payload["service"] == "copilot-rag-benchmark"

    # Host-header validation (DNS-rebinding hardening) applies to API and static.
    status, payload, _ = client.json("GET", "/api/health", host="evil.example")
    assert status == 421 and payload["error"]["code"] == "INVALID_HOST"
    status, payload, _ = client.json("GET", "/api/health", host=f"127.0.0.1:{port + 1}")
    assert status == 421
    status, _, raw = client.request("GET", "/", host="evil.example")
    assert status == 421 and b"TOP-SECRET" not in raw

    # Cross-origin browser POST is rejected before reading or running the payload.
    status, payload, _ = client.json(
        "POST", "/api/benchmarks/preflight", body=benchmark_payload(), origin="http://evil.example"
    )
    assert status == 403 and payload["error"]["code"] == "INVALID_ORIGIN"
    status, payload, _ = client.json(
        "POST",
        "/api/benchmarks/preflight",
        body=benchmark_payload(),
        origin=f"http://127.0.0.1:{port}",
    )
    assert status == 200 and payload["ok"] is True

    # POST requires JSON content type and a JSON object body.
    status, payload, _ = client.json(
        "POST", "/api/benchmarks/preflight", data=b"{}", content_type="text/plain"
    )
    assert status == 415 and payload["error"]["code"] == "UNSUPPORTED_MEDIA_TYPE"
    status, payload, _ = client.json("POST", "/api/benchmarks/preflight", data=b"not-json")
    assert status == 400 and payload["error"]["code"] == "INVALID_JSON"
    status, payload, _ = client.json("POST", "/api/benchmarks/preflight", data=b"[]")
    assert status == 400 and payload["error"]["code"] == "INVALID_JSON"
    # Missing/unknown routes are JSON 404s once authenticated.
    status, payload, _ = client.json("GET", "/api/not-a-route")
    assert status == 404 and payload["error"]["code"] == "NOT_FOUND"
    status, _, _ = client.request("GET", "/api/not-a-route", auth=False)
    assert status == 401
    # No token or data leaks into headers/health output.
    status, headers, raw = client.request("GET", "/api/health")
    assert client.token.encode() not in raw
    assert headers.get("cache-control") == "no-store"
    assert headers.get("x-content-type-options") == "nosniff"
    assert headers.get("x-frame-options") == "DENY"
    assert headers.get("referrer-policy") == "no-referrer"


def test_static_serving_is_safe_and_spa_routes_fall_back(api) -> None:
    client: APIClient = api["client"]
    status, headers, body = client.request("GET", "/", auth=False)
    assert status == 200
    assert b"Test UI shell" in body
    assert headers["content-type"].startswith("text/html")
    assert headers["cache-control"] == "no-cache"
    csp = headers.get("content-security-policy", "")
    assert "default-src 'self'" in csp
    assert "script-src 'self'" in csp
    assert "object-src 'none'" in csp
    assert "frame-ancestors 'none'" in csp
    assert headers.get("x-frame-options") == "DENY"
    assert headers.get("referrer-policy") == "no-referrer"
    # SPA deep links resolve to index.html (no extension) and are readable.
    status, headers, body = client.request("GET", "/runs/run_example", auth=False)
    assert status == 200 and b"Test UI shell" in body
    assert headers["cache-control"] == "no-cache"
    # Hashed-style assets are cacheable; missing assets are a JSON 404, not index.
    status, headers, body = client.request("GET", "/assets/app.js", auth=False)
    assert status == 200 and body == b"console.log('test bundle');"
    assert headers["content-type"].startswith("text/javascript")
    assert "immutable" in headers["cache-control"]
    status, _, body = client.request("GET", "/assets/missing.js", auth=False)
    assert status == 404 and b"NOT_FOUND" in body
    status, _, body = client.request("GET", "/api", auth=False)
    assert status == 401

    # Path traversal, encoded separators, and absolute paths never leave ui_dir.
    for path in (
        "/../secret.txt",
        "/..%2Fsecret.txt",
        "/%2e%2e/secret.txt",
        "/assets/..%2F..%2Fsecret.txt",
        "/%2e%2e%2Fsecret.txt",
        "/..%5Csecret.txt",
    ):
        status, _, body = client.request("GET", path, auth=False)
        assert status == 404, f"{path} returned {status}"
        assert b"TOP-SECRET-OUTSIDE-UI" not in body
        assert b"Test UI shell" not in body


def test_compare_opt_in_equivalence_margin_is_additive_and_validated(api, completed_run: str) -> None:
    client: APIClient = api["client"]
    params = urlencode(
        {
            "left_run": completed_run,
            "left_provider": "local-bm25",
            "right_run": completed_run,
            "right_provider": "local-hybrid",
        }
    )
    status, baseline, _ = client.json("GET", f"/api/compare?{params}")
    assert status == 200 and "equivalence" not in baseline["metrics"]["ndcg@5"]
    status, gated, _ = client.json("GET", f"/api/compare?{params}&equivalence_margin=1")
    assert status == 200
    assert gated["metrics"]["ndcg@5"]["difference"] == baseline["metrics"]["ndcg@5"]["difference"]
    tost = gated["metrics"]["ndcg@5"]["equivalence"]
    assert tost["available"] is True and tost["margin"] == 1.0
    assert isinstance(tost["equivalent"], bool) and "ci_low" in tost
    for bad_margin in ("0", "-0.1", "not-a-number", "nan"):
        status, payload, _ = client.json(
            "GET", f"/api/compare?{params}&equivalence_margin={bad_margin}"
        )
        assert status == 400 and payload["error"]["code"] == "INVALID_PARAMETER"


def test_compare_opt_in_category_cluster_bootstrap_is_additive_and_validated(api, completed_run: str) -> None:
    client: APIClient = api["client"]
    params = urlencode(
        {
            "left_run": completed_run,
            "left_provider": "local-bm25",
            "right_run": completed_run,
            "right_provider": "local-hybrid",
        }
    )
    status, baseline, _ = client.json("GET", f"/api/compare?{params}")
    assert status == 200 and "cluster_bootstrap" not in baseline["metrics"]["ndcg@5"]
    assert "cluster_by" not in baseline
    status, clustered, _ = client.json("GET", f"/api/compare?{params}&cluster_by=category")
    assert status == 200 and clustered["cluster_by"] == "category"
    summary = clustered["metrics"]["ndcg@5"]["cluster_bootstrap"]
    categories = {item["category"] for item in clustered["query_meta"].values()}
    assert summary["clusters"] == len(categories) and summary["clusters"] > 1
    assert summary["available"] is True and "ci_low" in summary
    assert clustered["metrics"]["ndcg@5"]["difference"] == baseline["metrics"]["ndcg@5"]["difference"]
    status, payload, _ = client.json("GET", f"/api/compare?{params}&cluster_by=document")
    assert status == 400 and payload["error"]["code"] == "INVALID_PARAMETER"


def test_compare_opt_in_power_simulation_is_additive_and_seeded(api, completed_run: str) -> None:
    client: APIClient = api["client"]
    params = urlencode(
        {
            "left_run": completed_run,
            "left_provider": "local-bm25",
            "right_run": completed_run,
            "right_provider": "local-hybrid",
        }
    )
    status, baseline, _ = client.json("GET", f"/api/compare?{params}")
    assert status == 200
    assert "power_simulation" not in baseline["metrics"]["ndcg@5"]
    status, simulated, _ = client.json("GET", f"/api/compare?{params}&power_simulation=1")
    assert status == 200
    assert simulated["metrics"]["ndcg@5"]["difference"] == baseline["metrics"]["ndcg@5"]["difference"]
    summary = simulated["metrics"]["ndcg@5"]["power_simulation"]
    assert summary["available"] is True
    assert summary["simulations"] == 1000 and isinstance(summary["seed"], int)
    assert summary["effect_rows"] and summary["effect_rows"][0]["within_tolerance"] is True
    status, repeated, _ = client.json("GET", f"/api/compare?{params}&power_simulation=true")
    assert status == 200
    assert repeated["metrics"]["ndcg@5"]["power_simulation"] == summary


def test_run_threshold_sensitivity_reports_completed_only_recomputation(api, completed_run: str) -> None:
    client: APIClient = api["client"]
    path = f"/api/runs/{completed_run}/threshold-sensitivity?thresholds=1,2"
    status, _, _ = client.request("GET", path, auth=False)
    assert status == 401
    status, payload, _ = client.json("GET", path)
    assert status == 200 and payload["ok"] is True
    assert payload["method"] == "completed-responses-only auxiliary recomputation"
    assert "not an intent-to-treat" in payload["caveat"]
    assert [row["threshold"] for row in payload["thresholds"]] == [1, 2]
    assert sum(row["is_primary_threshold"] for row in payload["thresholds"]) == 1
    first = next(row for row in payload["thresholds"] if not row["is_primary_threshold"])
    primary = next(row for row in payload["thresholds"] if row["is_primary_threshold"])
    assert first["providers"] and primary["providers"]
    first_provider = first["providers"][0]
    primary_provider = next(row for row in primary["providers"] if row["provider_id"] == first_provider["provider_id"])
    ndcg_key = next(key for key in first_provider["metrics"] if key.startswith("ndcg@"))
    assert first_provider["metrics"][ndcg_key]["mean"] == primary_provider["metrics"][ndcg_key]["mean"]
    sensitivity = client.json("GET", f"/api/runs/{completed_run}/threshold-sensitivity?thresholds=0")[1]
    assert sensitivity["ok"] is False and sensitivity["error"]["code"] == "INVALID_PARAMETER"
    bad = client.json("GET", f"/api/runs/{completed_run}/threshold-sensitivity?thresholds=one")[1]
    assert bad["ok"] is False and bad["error"]["code"] == "INVALID_PARAMETER"


def test_completed_run_reads_query_detail_compare_and_reports(api, completed_run: str) -> None:
    client: APIClient = api["client"]
    run_id = completed_run
    status, detail, _ = client.json("GET", f"/api/runs/{run_id}")
    assert status == 200
    assert detail["run"]["name"] == "API test benchmark"
    assert detail["run"]["status"] == "completed"
    assert detail["totals"]["calls_completed"] == 54
    assert "threshold_sensitivity" not in detail
    assert detail["progress"]["completed_fraction"] == 1.0
    assert detail["comparability"]["status"] == "comparable"
    assert len(detail["query_results"]) == 27
    assert "query_id" in detail["query_results"][0] and "query" not in detail["query_results"][0]
    first_query_id = detail["query_results"][0]["query_id"]
    first_provider = detail["providers"][0]
    assert first_provider["config_public"]["corpus_binding"] == detail["run"]["config"]["dataset_sha256"]
    assert first_provider["config_public"]["indexing_status"] == "complete"
    assert detail["run"]["config"]["store_raw_responses"] is True

    status, query_detail, _ = client.json("GET", f"/api/runs/{run_id}/queries/{first_query_id}")
    assert status == 200
    assert query_detail["query"]["id"] == first_query_id
    assert query_detail["judgments"]
    assert len(query_detail["providers"]) == 2
    provider = query_detail["providers"][0]
    assert provider["status"] == "completed"
    assert len(provider["hits"]) == 5
    assert provider["hits"][0]["rank"] == 1
    assert "raw_response" in provider["response"]  # local responses are null, but the key is explicit
    assert provider["response"]["raw_response"] is None
    assert provider["attempts"] == 1
    assert provider["response"]["usage"]["api_calls"] == 0
    assert provider["response"]["cost"]["basis"] == "not_billed"
    status, missing, _ = client.json("GET", f"/api/runs/{run_id}/queries/does-not-exist")
    assert status == 404 and missing["error"]["code"] == "NOT_FOUND"

    params = urlencode(
        {
            "left_run": run_id,
            "left_provider": "local-bm25",
            "right_run": run_id,
            "right_provider": "local-hybrid",
        }
    )
    status, comparison, _ = client.json("GET", f"/api/compare?{params}")
    assert status == 200
    assert comparison["ok"] is True
    assert comparison["status"] == "comparable"
    assert comparison["rankings_allowed"] is True
    assert comparison["metrics"]["ndcg@5"]["n"] == 27
    assert comparison["query_meta"][first_query_id]["text"]
    assert "regression_gate" not in comparison
    gated_params = urlencode(
        {
            "left_run": run_id,
            "left_provider": "local-bm25",
            "right_run": run_id,
            "right_provider": "local-hybrid",
            "gate_metric": "ndcg@5",
            "max_drop": "0.02",
        }
    )
    status, gated, _ = client.json("GET", f"/api/compare?{gated_params}")
    assert status == 200
    gate = gated["regression_gate"]
    assert gate["metric"] == "ndcg@5" and gate["max_drop"] == 0.02
    assert gate["comparison_status"] == "comparable" and gate["rankings_allowed"] is True
    assert gate["direction"] == "higher_is_better"
    assert gate["decision"] in {
        "regression_detected",
        "no_regression_detected",
        "inconclusive",
    }
    assert gate["n"] == 27
    for key in ("difference", "ci_low", "ci_high"):
        assert isinstance(gate[key], (int, float))
    status, default_gate, _ = client.json(
        "GET", f"/api/compare?{gated_params.replace('&max_drop=0.02', '')}"
    )
    assert status == 200 and default_gate["regression_gate"]["max_drop"] == 0.02
    for invalid_gate_params in (
        {"gate_metric": "ndcg@5", "max_drop": "-0.01"},
        {"gate_metric": "ndcg@5", "max_drop": "not-a-number"},
        {"max_drop": "0.02"},
    ):
        invalid = {
            "left_run": run_id,
            "left_provider": "local-bm25",
            "right_run": run_id,
            "right_provider": "local-hybrid",
            **invalid_gate_params,
        }
        status, payload, _ = client.json("GET", f"/api/compare?{urlencode(invalid)}")
        assert status == 400 and payload["error"]["code"] == "INVALID_PARAMETER"
    status, payload, _ = client.json("GET", "/api/compare?left_run=x")
    assert status == 400 and payload["error"]["code"] == "MISSING_PARAMETER"
    status, payload, _ = client.json(
        "GET",
        f"/api/compare?{urlencode({'left_run': run_id, 'left_provider': 'nope', 'right_run': run_id, 'right_provider': 'local-hybrid'})}",
    )
    assert status == 400 and payload["error"]["code"] == "CONFIG_ERROR"

    answer_result, judge_result = _report_evaluation_results()
    with RunStore(api["workspace"]) as store:
        report_answer = store.save_answer_evaluation(
            run_id=run_id, provider_id="local-bm25", result=answer_result
        )
        report_judge = store.save_judge_evaluation(
            run_id=run_id, provider_id="local-bm25", result=judge_result
        )

    for format_name, media in (
        ("html", "text/html"),
        ("md", "text/markdown"),
        ("markdown", "text/markdown"),
        ("json", "application/json"),
        ("csv", "text/csv"),
    ):
        status, headers, body = client.request("GET", f"/api/runs/{run_id}/report?format={format_name}")
        assert status == 200
        assert headers["content-type"].startswith(media)
        assert "attachment" not in headers.get("content-disposition", "")
        extension = "md" if format_name in {"md", "markdown"} else format_name
        assert f'filename="{run_id}-report.{extension}"' in headers.get("content-disposition", "")
        assert headers.get("x-content-type-options") == "nosniff"
        text = body.decode("utf-8")
        if format_name == "json":
            parsed = json.loads(text)
            assert parsed["run_id"] == run_id
            supplement = parsed["supplementary_evaluations"]
            assert supplement["answer_evaluations"][0]["evaluation_id"] == report_answer["id"]
            assert supplement["judge_evaluations"][0]["evaluation_id"] == report_judge["evaluation_id"]
            assert "result" not in supplement["answer_evaluations"][0]
            assert "result" not in supplement["judge_evaluations"][0]
            assert parsed["threshold_sensitivity"]["method"] == "completed-responses-only auxiliary recomputation"
            assert parsed["threshold_sensitivity"]["thresholds"]
        elif format_name == "html":
            assert "<script" not in text.lower()
            assert "Synthetic" in text
            assert "Supplementary answer-artifact evaluations" in text
            assert report_answer["id"] in text and report_judge["evaluation_id"] in text
        elif format_name == "csv":
            assert "query_id,query_category" in text
            assert "supplementary" not in text.lower()
        else:
            assert "Benchmark report" in text
            assert "## Supplementary answer-artifact evaluations" in text
    status, payload, _ = client.json("GET", f"/api/runs/{run_id}/report?format=pdf")
    assert status == 400 and payload["error"]["code"] == "UNSUPPORTED_REPORT_FORMAT"
    status, payload, _ = client.json("GET", "/api/runs/run_missing")
    assert status == 404
    status, payload, _ = client.json("GET", "/api/runs/run_missing/report?format=json")
    assert status == 404


def test_utf8_report_chunking_preserves_multibyte_text_and_counts_bytes() -> None:
    from copilot_rag_benchmark.api import _utf8_chunks, _utf8_length

    text = "a😀éß" * 1000
    chunks = list(_utf8_chunks(text, chunk_chars=7))
    assert b"".join(chunks) == text.encode("utf-8")
    assert _utf8_length(text, chunk_chars=7) == len(text.encode("utf-8"))
    assert all(chunk for chunk in chunks)


def test_http_report_download_is_bounded_before_sending_an_oversized_body(api, completed_run: str, monkeypatch) -> None:
    client: APIClient = api["client"]
    monkeypatch.setattr("copilot_rag_benchmark.api.MAX_REPORT_BYTES", 16)
    status, payload, _ = client.json("GET", f"/api/runs/{completed_run}/report?format=json")
    assert status == 413
    assert payload["error"]["code"] == "REPORT_TOO_LARGE"
    assert "16 bytes" in payload["error"]["message"]
    monkeypatch.setattr("copilot_rag_benchmark.api.MAX_REPORT_BYTES", 64 * 1024 * 1024)
    status, headers, body = client.request("GET", f"/api/runs/{completed_run}/report?format=json")
    assert status == 200 and int(headers["content-length"]) == len(body)


def test_synthetic_dataset_generation_api_validates_types_and_requires_explicit_replace(api) -> None:
    client: APIClient = api["client"]
    path = "/api/datasets/generate"
    body = {"dataset_id": "synthetic-api-test", "version": "1.0.0", "seed": 1234}
    status, unauthorized, _ = client.json("POST", path, body=body, auth=False)
    assert status == 401 and unauthorized["ok"] is False

    for invalid in (
        {"unknown": True},
        {"seed": "1234"},
        {"seed": True},
        {"dataset_id": 12},
        {"dataset_id": "bad id"},
        {"version": "bad/version"},
        {"replace": "yes"},
    ):
        status, rejected, _ = client.json("POST", path, body={**body, **invalid})
        assert status == 400 and rejected["ok"] is False
        assert rejected["error"]["code"] == "CONFIG_ERROR"

    status, listing_before, _ = client.json("GET", "/api/datasets")
    assert status == 200
    assert not any(item["manifest"]["id"] == "synthetic-api-test" for item in listing_before["datasets"])

    status, created, _ = client.json("POST", path, body=body)
    assert status == 201 and created["ok"] is True
    assert created["dataset"] == "synthetic-api-test@1.0.0"
    assert created["synthetic"] is True and created["seed"] == 1234 and created["replaced"] is False
    assert created["documents"] == 52 and created["queries"] == 27 and created["judgments"] == 99
    assert len(created["content_sha256"]) == 64
    assert "not evidence" in created["warning"]

    status, listing_after, _ = client.json("GET", "/api/datasets")
    assert status == 200
    matched = [item for item in listing_after["datasets"] if item["manifest"]["id"] == "synthetic-api-test"]
    assert len(matched) == 1 and matched[0]["manifest"]["version"] == "1.0.0"
    assert matched[0]["manifest"]["synthetic"] is True and matched[0]["stats"]["queries"] == 27

    status, conflict, _ = client.json("POST", path, body=body)
    assert status == 409 and conflict["ok"] is False
    assert "synthetic-api-test@1.0.0" in conflict["error"]["message"]

    replaced = {**body, "replace": True, "seed": 4321}
    status, replacement, _ = client.json("POST", path, body=replaced)
    assert status == 201 and replacement["ok"] is True and replacement["replaced"] is True
    assert replacement["seed"] == 4321
    assert replacement["content_sha256"] != created["content_sha256"]
    status, listing_final, _ = client.json("GET", "/api/datasets")
    assert sum(1 for item in listing_final["datasets"] if item["manifest"]["id"] == "synthetic-api-test") == 1
    status, detail, _ = client.json("GET", "/api/datasets/synthetic-api-test?version=1.0.0")
    assert status == 200 and detail["manifest"]["metadata"]["seed"] == 4321

    history_path = "/api/datasets/synthetic-api-test/history?version=1.0.0"
    status, _, _ = client.request("GET", history_path, auth=False)
    assert status == 401
    status, history, _ = client.json("GET", history_path)
    assert status == 200 and history["ok"] is True
    assert history["dataset_id"] == "synthetic-api-test" and history["version"] == "1.0.0"
    assert history["current_sha256"] == replacement["content_sha256"]
    assert [revision["content_sha256"] for revision in history["revisions"]] == [created["content_sha256"]]
    assert history["revisions"][0]["metadata"]["seed"] == 1234
    status, archived_detail, _ = client.json(
        "GET",
        "/api/datasets/synthetic-api-test?version=1.0.0&revision=" + created["content_sha256"],
    )
    assert status == 200 and archived_detail["manifest"]["metadata"]["seed"] == 1234
    assert archived_detail["manifest"]["content_sha256"] == created["content_sha256"]
    status, missing_revision, _ = client.json(
        "GET", "/api/datasets/synthetic-api-test?version=1.0.0&revision=" + "0" * 64
    )
    assert status == 404 and missing_revision["ok"] is False
    status, export_headers, export_body = client.request(
        "GET",
        "/api/datasets/synthetic-api-test/export?version=1.0.0&revision=" + created["content_sha256"],
    )
    assert status == 200
    assert export_headers["content-disposition"] == (
        f'attachment; filename="synthetic-api-test-1.0.0-{created["content_sha256"][:12]}.dataset.json"'
    )
    archived_export = json.loads(export_body.decode("utf-8"))
    assert archived_export["manifest"]["metadata"]["seed"] == 1234
    status, missing_history, _ = client.json("GET", "/api/datasets/synthetic-api-test/history?version=9.9.9")
    assert status == 404 and missing_history["ok"] is False


def test_dataset_export_api_returns_canonical_attachment_and_refuses_other_formats(api) -> None:
    from copilot_rag_benchmark.datasets import DatasetStore

    client: APIClient = api["client"]
    path = "/api/datasets/synthetic-enterprise/export?version=1.0.0"
    status, _, _ = client.request("GET", path, auth=False)
    assert status == 401
    status, headers, body = client.request("GET", path)
    assert status == 200
    assert headers["content-type"].startswith("application/json")
    assert headers["x-content-type-options"] == "nosniff"
    assert headers["content-disposition"] == 'attachment; filename="synthetic-enterprise-1.0.0.dataset.json"'
    parsed = json.loads(body.decode("utf-8"))
    bundle = DatasetStore(api["workspace"]).load("synthetic-enterprise", "1.0.0")
    assert parsed == bundle.model_dump(mode="json")
    assert len(parsed["documents"]) == 52 and len(parsed["queries"]) == 27 and len(parsed["judgments"]) == 99
    assert parsed["manifest"]["content_sha256"] == bundle.manifest.content_sha256

    status, error, _ = client.json("GET", "/api/datasets/synthetic-enterprise/export?format=jsonl")
    assert status == 400 and error["error"]["code"] == "UNSUPPORTED_DATASET_EXPORT_FORMAT"
    assert "CLI" in error["error"]["message"]
    status, missing, _ = client.json("GET", "/api/datasets/synthetic-enterprise/export?version=9.9.9")
    assert status == 404 and missing["ok"] is False
    status, missing_dataset, _ = client.json("GET", "/api/datasets/no-such-dataset/export")
    assert status == 404 and missing_dataset["ok"] is False


def test_dataset_import_api_requires_full_bundle_and_explicit_replace(api) -> None:
    from copilot_rag_benchmark.datasets import DatasetStore

    client: APIClient = api["client"]
    path = "/api/datasets/import"
    source = DatasetStore(api["workspace"]).load("synthetic-enterprise", "1.0.0").model_dump(mode="json")
    source["manifest"]["id"] = "imported-api-test"
    source["manifest"]["version"] = "2.0.0"

    status, unauthorized, _ = client.json("POST", path, body={"dataset": source}, auth=False)
    assert status == 401 and unauthorized["ok"] is False
    for invalid in ({}, {"dataset": []}, {"dataset": source, "replace": "yes"}, {"dataset": source, "extra": 1}):
        status, rejected, _ = client.json("POST", path, body=invalid)
        assert status == 400 and rejected["error"]["code"] == "CONFIG_ERROR"
    incomplete = json.loads(json.dumps(source))
    incomplete.pop("queries")
    status, rejected, _ = client.json("POST", path, body={"dataset": incomplete})
    assert status == 400 and rejected["error"]["code"] == "CONFIG_ERROR"
    assert "queries" in rejected["error"]["message"]
    duplicate = json.loads(json.dumps(source))
    duplicate["documents"].append(duplicate["documents"][0])
    status, rejected, _ = client.json("POST", path, body={"dataset": duplicate})
    assert status == 400 and rejected["error"]["code"] == "DATASET_INVALID"
    status, listing_before, _ = client.json("GET", "/api/datasets")
    assert status == 200
    assert not any(item["manifest"]["id"] == "imported-api-test" for item in listing_before["datasets"])

    status, imported, _ = client.json("POST", path, body={"dataset": source})
    assert status == 201 and imported["ok"] is True
    assert imported["dataset"] == "imported-api-test@2.0.0"
    assert imported["synthetic"] is True and imported["replaced"] is False
    assert imported["documents"] == 52 and imported["queries"] == 27 and imported["judgments"] == 99
    assert len(imported["content_sha256"]) == 64
    stored = DatasetStore(api["workspace"]).load("imported-api-test", "2.0.0")
    assert stored.manifest.content_sha256 == imported["content_sha256"]
    assert stored.documents[0].id == source["documents"][0]["id"]

    status, conflict, _ = client.json("POST", path, body={"dataset": source})
    assert status == 409 and conflict["ok"] is False
    status, replacement, _ = client.json("POST", path, body={"dataset": source, "replace": True})
    assert status == 201 and replacement["replaced"] is True


def test_overview_regression_baseline_skips_a_replaced_dataset_snapshot(
    api, workspace, bundle, config_factory, run_local, monkeypatch
) -> None:
    from copilot_rag_benchmark import api as api_module
    from copilot_rag_benchmark.datasets import DatasetStore, content_sha256
    from copilot_rag_benchmark.synthetic import generate_synthetic_dataset

    datasets = DatasetStore(workspace)
    original = bundle
    replaced = generate_synthetic_dataset(seed=4321)
    assert content_sha256(replaced) != content_sha256(original)
    run_local(config=config_factory(keys=("local-bm25",), name="older valid baseline"))
    assert datasets.save(replaced, replace=True).content_sha256 == content_sha256(replaced)
    from copilot_rag_benchmark.runner import run_benchmark

    superseded_config = config_factory(keys=("local-bm25",), name="replaced snapshot run").model_copy(
        update={"dataset_sha256": content_sha256(replaced)}
    )
    with RunStore(workspace) as store:
        superseded = run_benchmark(
            store=store, workspace=workspace, bundle=replaced, config=superseded_config
        )["run_id"]
    assert datasets.save(original, replace=True).content_sha256 == content_sha256(original)
    latest = run_local(config=config_factory(keys=("local-bm25",), name="latest snapshot run"))["run_id"]
    calls: list[str] = []
    real_compare = api_module.compare_runs

    def spy(*args: Any, **kwargs: Any) -> dict[str, Any]:
        calls.append(kwargs["left_run_id"])
        return real_compare(*args, **kwargs)

    monkeypatch.setattr(api_module, "compare_runs", spy)
    status, overview, _ = api["client"].json("GET", "/api/overview")
    assert status == 200
    assert overview["latest_run"]["id"] == latest
    # Both snapshot-matched comparable runs have the same metric value: the
    # cheap threshold pre-screen correctly avoids a full compare (and therefore
    # avoids decoding raw payloads) when no alert is possible.
    assert calls == []
    assert overview["regression_alerts"] == []
    assert superseded != latest


def test_benchmark_creation_cleans_up_when_job_submission_is_rejected(api, monkeypatch) -> None:
    client: APIClient = api["client"]
    before = client.json("GET", "/api/runs")[1]["runs"]
    original_submit = api["server"].jobs.submit

    def reject_submit(_run_id: str) -> dict[str, Any]:
        raise ConflictError("local job queue is full")

    idempotency = {"Idempotency-Key": "queue-full-release-001"}
    monkeypatch.setattr(api["server"].jobs, "submit", reject_submit)
    status, payload, _ = client.json(
        "POST", "/api/benchmarks", body=benchmark_payload(), headers=idempotency
    )
    assert status == 409 and payload["ok"] is False
    assert client.json("GET", "/api/runs")[1]["runs"] == before
    # A failed dispatch must release its pending Idempotency-Key claim so the
    # client's retry is not permanently stuck as in-progress.
    monkeypatch.setattr(api["server"].jobs, "submit", original_submit)
    status, retried, _ = client.json(
        "POST", "/api/benchmarks", body=benchmark_payload(), headers=idempotency
    )
    assert status == 202 and retried["ok"] is True
    job = wait_for_job(client, retried["job_id"])
    assert job["status"] == "settled"


def test_retry_failed_creates_a_new_subset_run_and_keeps_the_source(
    api, workspace, bundle, config_factory, run_local, monkeypatch
) -> None:
    from copilot_rag_benchmark.providers.local_rag import LocalRetrievalProvider

    query_a, query_b = bundle.queries[0].id, bundle.queries[1].id
    config = config_factory(
        keys=("local-bm25",),
        name="Partial failure source",
        query_ids=[query_a, query_b],
        max_retries=0,
        backoff_seconds=0.0,
        bootstrap_samples=10,
        notes="original note",
    )
    original_execute = LocalRetrievalProvider.execute

    def fail_one_query(self, query, *, limit: int, timeout_seconds: float):
        if query.id == query_a:
            raise ProviderInputError("bad request", code="PROVIDER_REQUEST_REJECTED")
        return original_execute(self, query, limit=limit, timeout_seconds=timeout_seconds)

    monkeypatch.setattr(LocalRetrievalProvider, "execute", fail_one_query)
    source_run = run_local(config=config)["run_id"]
    monkeypatch.setattr(LocalRetrievalProvider, "execute", original_execute)
    client: APIClient = api["client"]
    status, before, _ = client.json("GET", f"/api/runs/{source_run}")
    assert status == 200
    assert before["run"]["status"] == "completed_with_errors"
    assert before["totals"]["calls_failed"] == 1 and before["totals"]["calls_completed"] == 1

    path = f"/api/runs/{source_run}/retry-failed"
    status, denied, _ = client.json("POST", path, body={}, auth=False)
    assert status == 401
    status, unknown, _ = client.json("POST", path, body={"unexpected": True})
    assert status == 400 and unknown["ok"] is False
    status, invalid_name, _ = client.json("POST", path, body={"name": 4})
    assert status == 400 and invalid_name["ok"] is False

    retry_body = {"name": "Retry only the failed query"}
    retry_key = {"Idempotency-Key": "retry-failed-key-001"}
    status, retried, _ = client.json("POST", path, body=retry_body, headers=retry_key)
    assert status == 202 and retried["ok"] is True
    assert retried["source_run_id"] == source_run and retried["run_id"] != source_run
    assert retried["query_ids"] == [query_a]
    assert retried["query_count"] == 1 and retried["provider_calls"] == 1
    job = wait_for_job(client, retried["job_id"])
    assert job["status"] == "settled" and job["error"] is None

    status, after, _ = client.json("GET", f"/api/runs/{retried['run_id']}")
    assert status == 200 and after["run"]["status"] == "completed"
    assert after["totals"]["queries"] == 1 and after["totals"]["provider_calls_total"] == 1
    assert after["totals"]["calls_completed"] == 1 and after["totals"]["calls_failed"] == 0
    assert after["run"]["config"]["query_ids"] == [query_a]
    assert after["run"]["name"] == "Retry only the failed query"
    assert "original note" in after["run"]["config"]["notes"]
    assert f"Retry failed queries from run {source_run}." in after["run"]["config"]["notes"]
    status, replayed, _ = client.json("POST", path, body=retry_body, headers=retry_key)
    assert status == 202 and replayed == retried
    status, conflict, _ = client.json(
        "POST", path, body={"name": "A different retry name"}, headers=retry_key
    )
    assert status == 409 and conflict["error"]["code"] == "CONFLICT"
    assert [row["query_id"] for row in after["query_results"]] == [query_a]

    status, still, _ = client.json("GET", f"/api/runs/{source_run}")
    assert status == 200 and still["run"]["status"] == "completed_with_errors"
    assert still["totals"]["calls_failed"] == 1 and still["totals"]["calls_completed"] == 1
    assert still["run"]["config"]["query_ids"] == [query_a, query_b]
    assert still["run"]["name"] == "Partial failure source"
    assert still["run"]["config"]["notes"] == "original note"

    before_ids = {run["id"] for run in client.json("GET", "/api/runs")[1]["runs"]}
    original_submit = api["server"].jobs.submit

    def reject_submit(_run_id: str) -> dict[str, Any]:
        raise ConflictError("local job queue is full")

    monkeypatch.setattr(api["server"].jobs, "submit", reject_submit)
    status, rejected_queue, _ = client.json("POST", path, body={})
    assert status == 409 and rejected_queue["ok"] is False
    assert {run["id"] for run in client.json("GET", "/api/runs")[1]["runs"]} == before_ids
    monkeypatch.setattr(api["server"].jobs, "submit", original_submit)

    status, default_named, _ = client.json("POST", path, body={})
    assert status == 202 and default_named["ok"] is True
    assert wait_for_job(client, default_named["job_id"])["status"] == "settled"
    status, default_detail, _ = client.json("GET", f"/api/runs/{default_named['run_id']}")
    assert status == 200
    assert default_detail["run"]["name"] == "Retry failed: Partial failure source"
    assert default_detail["run"]["config"]["query_ids"] == [query_a]
    assert f"Retry failed queries from run {source_run}." in default_detail["run"]["config"]["notes"]
    summaries = {run["id"]: run for run in client.json("GET", "/api/runs")[1]["runs"]}
    assert summaries[default_named["run_id"]]["selected_query_count"] == 1
    assert summaries[source_run]["selected_query_count"] == 2
    assert "query_ids" not in summaries[default_named["run_id"]]

    no_failures = run_local(config=config_factory(keys=("local-bm25",), bootstrap_samples=5))["run_id"]
    status, rejected, _ = client.json("POST", f"/api/runs/{no_failures}/retry-failed", body={})
    assert status == 409 and rejected["ok"] is False
    assert "no failed provider calls" in rejected["error"]["message"].lower()


def test_overview_regression_alert_falls_back_past_an_unusable_newer_baseline(
    api, config_factory, run_local, monkeypatch
) -> None:
    from copilot_rag_benchmark import api as api_module

    older = run_local(config=config_factory(keys=("local-bm25",), name="Older usable baseline"))["run_id"]
    time.sleep(0.01)
    run_local(
        config=config_factory(
            keys=("local-bm25",), relevance_threshold=2, name="Different threshold must be skipped"
        )
    )
    time.sleep(0.01)
    unusable = run_local(config=config_factory(keys=("local-bm25",), name="Newer unusable baseline"))["run_id"]
    time.sleep(0.01)
    latest = run_local(config=config_factory(keys=("local-bm25",), name="Latest benchmark"))["run_id"]
    # Give both candidate baselines a genuinely lower summary nDCG so the
    # overview threshold pre-screen permits the paired compare calls this test
    # replaces. Without a possible alert the overview intentionally skips them.
    with RunStore(api["workspace"]) as store:
        for baseline_id in (older, unusable):
            for item in store.items(baseline_id):
                evaluation = item.get("evaluation")
                if evaluation is not None and "ndcg@5" in evaluation.metrics:
                    evaluation.metrics["ndcg@5"] = 0.0
                    with store.transaction() as connection:
                        connection.execute(
                            "UPDATE run_items SET evaluation_json = ? "
                            "WHERE run_id = ? AND query_id = ? AND provider_id = ?",
                            (evaluation.model_dump_json(), baseline_id, item["query_id"], item["provider_id"]),
                        )
    calls: list[str] = []

    def fake_compare(*args: Any, **kwargs: Any) -> dict[str, Any]:
        calls.append(kwargs["left_run_id"])
        assert kwargs["right_run_id"] == latest
        if kwargs["left_run_id"] == unusable:
            return {"rankings_allowed": False, "metrics": {}}
        assert kwargs["left_run_id"] == older
        return {
            "rankings_allowed": True,
            "metrics": {
                "ndcg@5": {
                    "difference": -0.1,
                    "ci_low": -0.2,
                    "ci_high": -0.02,
                    "n": 20,
                }
            },
        }

    monkeypatch.setattr(api_module, "compare_runs", fake_compare)
    status, overview, _ = api["client"].json("GET", "/api/overview")
    assert status == 200
    assert calls == [unusable, older]
    assert len(overview["regression_alerts"]) == 1
    alert = overview["regression_alerts"][0]
    assert alert["baseline_run_id"] == older
    assert alert["run_id"] == latest
    assert alert["provider_id"] == "local-bm25"


def test_dataset_overview_provider_and_job_listing_routes(api, completed_run: str) -> None:
    client: APIClient = api["client"]
    status, payload, _ = client.json("GET", "/api/health")
    assert status == 200 and payload["service"] == "copilot-rag-benchmark"
    status, overview, _ = client.json("GET", "/api/overview")
    assert status == 200
    assert overview["datasets"]["count"] == 1
    assert overview["runs"]["completed"] == 1
    assert overview["latest_run"]["id"] == completed_run
    assert overview["latest_run"]["selected_query_count"] == 0
    assert overview["latest_run"]["relevance_threshold"] == 1
    assert overview["latest_run"]["dataset_query_count"] == 27
    assert "query_ids" not in overview["latest_run"]
    assert overview["latest_providers"]
    assert overview["providers"]["built_in"] == 14
    assert overview["providers"]["live_verified"] == 0
    assert overview["defaults"]["k"] == 10
    # The shared test workspace opts in for consent-gated outbound tests; the
    # production default is verified in the dedicated workspace-policy test.
    assert overview["privacy"]["allow_external_content_upload"] is True
    assert overview["quality_trend"]
    assert overview["performance_trend"]
    trend = overview["performance_trend"][0]
    assert "completed_calls_per_second" in trend and "terminal_calls_per_second" in trend
    assert "window_seconds" in trend
    assert trend["completed_calls_per_second"] is not None
    assert overview["latest_providers"][0]["throughput"]["terminal_calls_in_window"] > 0
    status, providers, _ = client.json("GET", "/api/providers")
    assert status == 200 and len(providers["providers"]) == 14
    assert all(
        provider["live_verified"] is False
        for provider in providers["providers"]
        if provider["family"] == "microsoft-365"
    )
    status, datasets, _ = client.json("GET", "/api/datasets")
    assert status == 200 and len(datasets["datasets"]) == 1
    summary = datasets["datasets"][0]
    assert summary["manifest"]["synthetic"] is True
    assert summary["stats"]["documents"] == 52
    status, dataset, _ = client.json("GET", "/api/datasets/synthetic-enterprise?version=1.0.0")
    assert status == 200
    assert len(dataset["queries"]) == 27
    assert len(dataset["documents"]) == 52
    assert len(dataset["judgments"]) == 99
    assert dataset["validation"]["valid"] is True
    assert dataset["stats"]["documents"] == 52
    status, payload, _ = client.json("GET", "/api/datasets/synthetic-enterprise?version=9.9.9")
    assert status == 404
    status, payload, _ = client.json("GET", "/api/datasets/..%2F..%2Fetc?version=1.0.0")
    assert status == 404
    status, runs, _ = client.json("GET", "/api/runs")
    assert status == 200 and runs["runs"][0]["id"] == completed_run
    assert runs["runs"][0]["synthetic"] is True
    assert runs["runs"][0]["completed_items"] == 54
    status, payload, _ = client.json("GET", "/api/jobs/job_missing")
    assert status == 404
    # Terminal runs reject control requests instead of silently changing state.
    for action in ("pause", "resume"):
        status, payload, _ = client.json("POST", f"/api/runs/{completed_run}/{action}", body={})
        assert status == 409
    status, payload, _ = client.json("POST", f"/api/runs/{completed_run}/cancel", body={})
    assert status == 409


def test_preflight_blocks_bad_configuration_and_reports_advisories(api, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("COPILOT_RAG_GRAPH_TOKEN", raising=False)
    client: APIClient = api["client"]
    payload = benchmark_payload()
    payload["k"] = 26
    payload["providers"] = [{"provider": "local-bm25"}, {"provider": "copilot-retrieval"}]
    status, preflight, _ = client.json("POST", "/api/benchmarks/preflight", body=payload)
    assert status == 200
    assert preflight["ok"] is True
    assert preflight["preflight"]["can_run"] is False
    assert any("top-25" in reason for reason in preflight["preflight"]["blocking_reasons"])
    assert preflight["preflight"]["comparability"]["rankings_allowed"] is False
    assert preflight["advisories"]
    assert any("COPILOT_RAG_GRAPH_TOKEN" in advisory for advisory in preflight["advisories"])
    # Creating a blocked run is refused, not queued and failed later.
    status, payload, _ = client.json("POST", "/api/benchmarks", body=payload)
    assert status == 400 and payload["ok"] is False
    assert payload["error"]["code"] == "CONFIG_ERROR"
    bad = benchmark_payload()
    bad["providers"] = [{"provider": "unknown-provider"}]
    status, payload, _ = client.json("POST", "/api/benchmarks/preflight", body=bad)
    assert status == 400 and payload["ok"] is False
    status, payload, _ = client.json("POST", "/api/benchmarks/preflight", body={"dataset_id": "..%2F..%2Fetc"})
    assert status in {400, 404}
    # k / bootstrap bounds and missing provider list are validated at the boundary.
    invalid = benchmark_payload()
    invalid["k"] = 0
    invalid["providers"] = []
    status, payload, _ = client.json("POST", "/api/benchmarks/preflight", body=invalid)
    assert status == 400 and payload["ok"] is False
    typo = benchmark_payload()
    typo["unknown_top_level_field"] = True
    status, payload, _ = client.json("POST", "/api/benchmarks/preflight", body=typo)
    assert status == 400 and payload["ok"] is False
    assert payload["error"]["code"] == "CONFIG_ERROR"
    assert "Unknown benchmark payload field(s): unknown_top_level_field" in payload["error"]["message"]
    provider_typo = benchmark_payload()
    provider_typo["providers"] = [{"provider": "local-bm25", "execution_mod": "local"}]
    status, payload, _ = client.json("POST", "/api/benchmarks/preflight", body=provider_typo)
    assert status == 400 and payload["ok"] is False
    assert payload["error"]["code"] == "CONFIG_ERROR"
    assert "Unknown provider selection field(s): execution_mod" in payload["error"]["message"]


@pytest.mark.parametrize(
    "selection",
    [
        {"provider": ["local-bm25"]},
        {"provider": {"local-bm25": "x"}},
        {"key": ["local-bm25"]},
    ],
)
def test_preflight_rejects_non_string_provider_keys_as_config_errors(api, selection: dict[str, Any]) -> None:
    payload = benchmark_payload()
    payload["providers"] = [selection]
    status, response, _ = api["client"].json("POST", "/api/benchmarks/preflight", body=payload)
    assert status == 400
    assert response["ok"] is False
    assert response["error"]["code"] == "CONFIG_ERROR"
    assert "Provider key must be a string" in response["error"]["message"]


def test_control_of_a_running_job_and_cancel_flow(api) -> None:
    client: APIClient = api["client"]
    payload = benchmark_payload()
    status, started, _ = client.json("POST", "/api/benchmarks", body=payload)
    assert status == 202
    run_id = started["run_id"]
    # Local benchmarks finish quickly; this exercises the real control endpoint
    # whether it lands while queued/running (2xx) or after completion (409).
    status, control, _ = client.json("POST", f"/api/runs/{run_id}/cancel", body={})
    assert status in {200, 202, 409}
    if status == 409:
        assert control["error"]["code"] in {"RUN_STATE_INVALID", "CONFLICT"}
    job = wait_for_job(client, started["job_id"])
    assert job["status"] == "settled"
    status, detail, _ = client.json("GET", f"/api/runs/{run_id}")
    assert detail["run"]["status"] in {"completed", "completed_with_errors", "cancelled"}
    if detail["run"]["status"] == "cancelled":
        assert detail["totals"]["calls_completed"] + detail["totals"]["calls_cancelled"] + detail["totals"]["calls_failed"] == 54


def test_answer_evaluation_api_persists_lists_reads_and_validates(api, completed_run: str) -> None:
    client: APIClient = api["client"]
    run_id = completed_run
    status, detail, _ = client.json("GET", f"/api/runs/{run_id}")
    assert status == 200
    query_ids = [row["query_id"] for row in detail["query_results"]]
    assert len(query_ids) == 27

    answers = {
        "schema_version": "1.0",
        "producer": {"kind": "api-test-answerer"},
        "answers": [
            {
                "query_id": query_id,
                "status": "answered",
                "answer_text": "Synthetic answer used only for the answer-evaluation API test.",
                "claims": [
                    {
                        "id": "claim-1",
                        "text": "Synthetic claim.",
                        "citations": [{"hit_rank": 1}],
                    }
                ],
            }
            for query_id in query_ids
        ],
    }
    body = {"provider_id": "local-bm25", "answers": answers, "allow_partial": False}
    status, created, _ = client.json("POST", f"/api/runs/{run_id}/answer-evaluations", body=body)
    assert status == 201
    evaluation = created["evaluation"]
    evaluation_id = evaluation["id"]
    assert evaluation_id.startswith("answer_")
    assert evaluation["run_id"] == run_id and evaluation["provider_id"] == "local-bm25"
    result = evaluation["result"]
    assert result["kind"] == "grounded_answer_evaluation"
    assert result["evaluation_id"] == evaluation_id
    assert result["evaluated_at"] == evaluation["created_at"]
    assert result["coverage"]["evaluated_queries"] == 27
    assert result["coverage"]["partial"] is False
    assert result["summary"]["metrics"]["citation_in_context_rate"]["mean"] == 1.0
    assert result["summary"]["metrics"]["citation_in_context_rate"]["n"] == 27
    assert result["limitations"]
    assert result["answer_artifact"]["producer"] == {"kind": "api-test-answerer"}
    assert evaluation["answers_sha256"] == result["answer_artifact"]["answers_sha256"]

    # The list is metadata + summary only; the detail endpoint returns the full result.
    status, listed, _ = client.json("GET", f"/api/runs/{run_id}/answer-evaluations")
    assert status == 200 and listed["ok"] is True
    assert len(listed["evaluations"]) == 1
    row = listed["evaluations"][0]
    assert row["id"] == evaluation_id
    assert row["summary"]["answers_evaluated"] == 27
    assert row["coverage"]["partial"] is False
    assert "result" not in row
    assert row["evaluator"]["id"] == "deterministic-citation-reference-v1"
    status, stored, _ = client.json("GET", f"/api/answer-evaluations/{evaluation_id}")
    assert status == 200
    assert stored["evaluation"] == evaluation
    status, missing, _ = client.json("GET", "/api/answer-evaluations/answer_missing")
    assert status == 404 and missing["ok"] is False
    status, unknown_run, _ = client.json("GET", "/api/runs/run_missing/answer-evaluations")
    assert status == 404 and unknown_run["ok"] is False

    # Auth is enforced before route-specific validation.
    status, unauthorized, _ = client.json(
        "POST", f"/api/runs/{run_id}/answer-evaluations", body=body, auth=False
    )
    assert status == 401 and unauthorized["ok"] is False

    # Only the first query is supplied: rejected unless allow_partial is explicit.
    partial_answers = {**answers, "answers": answers["answers"][:1]}
    partial_body = {"provider_id": "local-bm25", "answers": partial_answers}
    status, rejected, _ = client.json(
        "POST", f"/api/runs/{run_id}/answer-evaluations", body=partial_body
    )
    assert status == 400 and rejected["ok"] is False
    assert rejected["error"]["code"] == "CONFIG_ERROR"
    assert "incomplete" in rejected["error"]["message"].lower()
    status, partial_too, _ = client.json(
        "POST",
        f"/api/runs/{run_id}/answer-evaluations",
        body={**partial_body, "allow_partial": "yes"},
    )
    assert status == 400 and partial_too["ok"] is False
    status, missing_provider, _ = client.json(
        "POST", f"/api/runs/{run_id}/answer-evaluations", body={"answers": answers}
    )
    assert status == 400 and missing_provider["ok"] is False
    status, bad_provider, _ = client.json(
        "POST",
        f"/api/runs/{run_id}/answer-evaluations",
        body={**body, "provider_id": "not-a-provider"},
    )
    assert status == 400 and bad_provider["ok"] is False
    status, bad_document, _ = client.json(
        "POST",
        f"/api/runs/{run_id}/answer-evaluations",
        body={**body, "answers": {"schema_version": "2.0", "answers": []}},
    )
    assert status == 400 and bad_document["ok"] is False
    assert "Invalid answer artifact document" in bad_document["error"]["message"]

    # Rejections above did not persist anything.
    status, after_rejections, _ = client.json("GET", f"/api/runs/{run_id}/answer-evaluations")
    assert len(after_rejections["evaluations"]) == 1
    status, partial_created, _ = client.json(
        "POST",
        f"/api/runs/{run_id}/answer-evaluations",
        body={**partial_body, "allow_partial": True},
    )
    assert status == 201
    partial_result = partial_created["evaluation"]["result"]
    assert partial_result["coverage"]["partial"] is True
    assert partial_result["coverage"]["evaluated_queries"] == 1
    assert partial_result["coverage"]["missing_answer_ids"] == query_ids[1:]
    assert partial_result["evaluation_id"] != evaluation_id
    status, listed_two, _ = client.json("GET", f"/api/runs/{run_id}/answer-evaluations")
    assert len(listed_two["evaluations"]) == 2
    assert {item["id"] for item in listed_two["evaluations"]} == {
        evaluation_id,
        partial_created["evaluation"]["id"],
    }


def test_judge_evaluation_read_api_is_authenticated_and_returns_summary_then_detail(
    api, completed_run: str
) -> None:
    client: APIClient = api["client"]
    run_id = completed_run
    status, empty, _ = client.json("GET", f"/api/runs/{run_id}/judge-evaluations")
    assert status == 200 and empty["evaluations"] == []

    result = {
        "schema_version": "1.0",
        "kind": "llm_judge_evaluation",
        "evaluator": {
            "id": "openai-compatible-llm-judge-v1",
            "name": "Judge estimate fixture",
            "version": "1.0",
            "kind": "llm_judge",
            "prompt_version": "judge-rubric-v1",
            "calibration": {"status": "uncalibrated"},
        },
        "judge": {"model": "api-judge-model", "repeats": 2},
        "consent": {"content_upload_confirmed": True},
        "provider": {"id": "local-bm25", "provider": "local-bm25", "name": "BM25 baseline"},
        "answer_artifact": {"schema_version": "1.0", "producer": {}, "answers_supplied": 1, "answers_sha256": "b" * 64},
        "coverage": {
            "expected_queries": 1,
            "evaluated_queries": 1,
            "missing_answer_ids": [],
            "missing_retrieval_ids": [],
            "partial": False,
        },
        "results": [{"query_id": "q-1", "metrics": {"faithfulness": 0.5, "answer_relevance": 0.75}}],
        "summary": {
            "answers_evaluated": 1,
            "repeats_planned": 2,
            "repeats_valid": 2,
            "metrics": {"faithfulness": {"mean": 0.5, "n": 1, "missing": 0}},
        },
        "limitations": ["Uncalibrated estimate; not ground truth."],
    }
    with RunStore(api["workspace"]) as store:
        saved = store.save_judge_evaluation(run_id=run_id, provider_id="local-bm25", result=result)
    status, listed, _ = client.json("GET", f"/api/runs/{run_id}/judge-evaluations")
    assert status == 200 and listed["ok"] is True
    assert len(listed["evaluations"]) == 1
    row = listed["evaluations"][0]
    assert row["id"] == saved["id"] and row["evaluation_id"] == saved["evaluation_id"]
    assert row["judge_model"] == "api-judge-model" and row["prompt_version"] == "judge-rubric-v1"
    assert row["evaluator"]["kind"] == "llm_judge"
    assert row["summary"]["answers_evaluated"] == 1
    assert row["coverage"]["partial"] is False
    assert "result" not in row
    status, detail, _ = client.json("GET", f"/api/judge-evaluations/{saved['id']}")
    assert status == 200 and detail["evaluation"]["result"] == saved["result"]
    status, missing, _ = client.json("GET", "/api/judge-evaluations/judge_missing")
    assert status == 404 and missing["ok"] is False
    status, missing_run, _ = client.json("GET", "/api/runs/run_missing/judge-evaluations")
    assert status == 404 and missing_run["ok"] is False
    status, unauthorized, _ = client.json(
        "GET", f"/api/runs/{run_id}/judge-evaluations", auth=False
    )
    assert status == 401 and unauthorized["ok"] is False


def test_extractive_answer_generation_api_is_authenticated_stateless_and_evaluable(
    api, completed_run: str
) -> None:
    client: APIClient = api["client"]
    run_id = completed_run
    path = f"/api/runs/{run_id}/extractive-answers"
    status, before, _ = client.json("GET", f"/api/runs/{run_id}/answer-evaluations")
    assert status == 200 and before["evaluations"] == []

    body = {"provider_id": "local-bm25", "max_claims": 2, "max_quote_chars": 400, "allow_partial": False}
    status, generated, _ = client.json("POST", path, body=body)
    assert status == 200 and generated["ok"] is True
    assert generated["kind"] == "extractive_answer_generation"
    assert generated["generator"]["id"] == "deterministic-extractive-answer-v1"
    assert generated["generator"]["parameters"] == {"max_claims": 2, "max_quote_chars": 400}
    assert generated["coverage"]["partial"] is False
    assert generated["coverage"]["expected_queries"] == len(generated["document"]["answers"])
    assert generated["coverage"]["missing_retrieval_ids"] == []
    assert generated["summary"]["answers_generated"] == len(generated["document"]["answers"])
    assert generated["summary"]["claims_generated"] > 0
    document = generated["document"]
    parsed = AnswerArtifactDocument.model_validate(document)
    assert len(parsed.answers) == generated["coverage"]["expected_queries"]
    assert document["producer"]["generator"]["id"] == "deterministic-extractive-answer-v1"
    assert document["producer"]["run"]["id"] == run_id
    assert document["producer"]["provider"]["id"] == "local-bm25"
    for artifact in parsed.answers:
        for claim in artifact.claims:
            assert claim.text == claim.citations[0].quote
            assert 1 <= claim.citations[0].hit_rank <= 5

    # Generation is stateless: it did not create a stored answer evaluation.
    status, after_generation, _ = client.json("GET", f"/api/runs/{run_id}/answer-evaluations")
    assert status == 200 and after_generation["evaluations"] == []

    status, created, _ = client.json(
        "POST",
        f"/api/runs/{run_id}/answer-evaluations",
        body={"provider_id": "local-bm25", "answers": document, "allow_partial": False},
    )
    assert status == 201 and created["ok"] is True
    result = created["evaluation"]["result"]
    assert result["answer_artifact"]["producer"]["generator"]["id"] == "deterministic-extractive-answer-v1"
    assert result["coverage"]["evaluated_queries"] == generated["coverage"]["expected_queries"]
    assert result["summary"]["metrics"]["citation_in_context_rate"]["mean"] == 1.0
    assert result["summary"]["metrics"]["citation_quote_match_rate"]["mean"] == 1.0
    status, after_evaluation, _ = client.json("GET", f"/api/runs/{run_id}/answer-evaluations")
    assert status == 200 and len(after_evaluation["evaluations"]) == 1

    for invalid in (
        {},
        {"provider_id": ""},
        {"provider_id": "no-such-provider"},
        {"provider_id": "local-bm25", "max_claims": 0},
        {"provider_id": "local-bm25", "max_claims": 6},
        {"provider_id": "local-bm25", "max_claims": True},
        {"provider_id": "local-bm25", "max_claims": "2"},
        {"provider_id": "local-bm25", "max_quote_chars": 19},
        {"provider_id": "local-bm25", "max_quote_chars": 2001},
        {"provider_id": "local-bm25", "allow_partial": "yes"},
    ):
        status, rejected, _ = client.json("POST", path, body=invalid)
        assert status == 400 and rejected["ok"] is False
    status, unknown_run, _ = client.json(
        "POST", "/api/runs/run_missing/extractive-answers", body={"provider_id": "local-bm25"}
    )
    assert status == 404 and unknown_run["ok"] is False
    status, unauthorized, _ = client.json("POST", path, body=body, auth=False)
    assert status == 401 and unauthorized["ok"] is False


@pytest.fixture
def uninitialized_api(tmp_path: Path):
    workspace = Workspace(tmp_path / "uninitialized-onboarding")
    token = "onboarding-session-token"
    server = RAGBenchmarkHTTPServer(("127.0.0.1", 0), workspace=workspace, token=token, ui_dir=None)
    thread = threading.Thread(
        target=server.serve_forever, kwargs={"poll_interval": 0.02}, daemon=True, name="test-rag-onboarding"
    )
    thread.start()
    try:
        yield {"server": server, "client": APIClient(int(server.server_address[1]), token), "workspace": workspace}
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=5)


def test_uninitialized_workspace_onboarding_is_authenticated_gated_and_idempotent(uninitialized_api) -> None:
    client = uninitialized_api["client"]
    workspace: Workspace = uninitialized_api["workspace"]
    assert not workspace.database_path.exists()
    status, payload, _ = client.json("GET", "/api/workspace/status")
    assert status == 200 and payload["ok"] is True and payload["initialized"] is False
    assert payload["workspace"] == str(workspace.root)

    status, payload, _ = client.json("GET", "/api/overview")
    assert status == 409 and payload["error"]["code"] == "WORKSPACE_NOT_INITIALIZED"
    assert not workspace.database_path.exists()  # a read does not implicitly initialize
    status, payload, _ = client.json("POST", "/api/benchmarks", body={})
    assert status == 409 and payload["error"]["code"] == "WORKSPACE_NOT_INITIALIZED"
    assert not workspace.database_path.exists()

    status, payload, _ = client.json("POST", "/api/workspace/initialize", body={"seed_demo": "yes"})
    assert status == 400 and payload["error"]["code"] == "INVALID_WORKSPACE_REQUEST"
    status, payload, _ = client.json("POST", "/api/workspace/initialize", body={"unknown": 1})
    assert status == 400 and payload["error"]["code"] == "INVALID_WORKSPACE_REQUEST"
    assert not workspace.database_path.exists()

    status, payload, _ = client.json("POST", "/api/workspace/initialize", body={"seed_demo": True, "seed": 4242})
    assert status == 200 and payload["ok"] is True
    assert payload["already_initialized"] is False and payload["was_existing"] is False
    assert payload["demo_created"] is True and payload["demo_seed"] == 4242
    assert payload["demo_dataset"] == "synthetic-enterprise@1.0.0"
    assert workspace.database_path.exists()

    status, payload, _ = client.json("GET", "/api/workspace/status")
    assert status == 200 and payload["initialized"] is True
    status, payload, _ = client.json("GET", "/api/overview")
    assert status == 200 and "datasets" in payload

    status, payload, _ = client.json("POST", "/api/workspace/initialize", body={"seed_demo": True})
    assert status == 200 and payload["already_initialized"] is True
    from copilot_rag_benchmark.datasets import DatasetStore

    assert len(DatasetStore(workspace).list_summaries()) == 1


def test_uninitialized_workspace_onboarding_can_create_empty_workspace(uninitialized_api) -> None:
    client = uninitialized_api["client"]
    workspace: Workspace = uninitialized_api["workspace"]
    status, payload, _ = client.json("POST", "/api/workspace/demo-dataset", body={"seed": 1})
    assert status == 409 and payload["error"]["code"] == "WORKSPACE_NOT_INITIALIZED"
    status, payload, _ = client.json("POST", "/api/workspace/initialize", body={"seed_demo": False})
    assert status == 200 and payload["ok"] is True and "demo_created" not in payload
    assert workspace.database_path.exists()
    status, payload, _ = client.json("GET", "/api/datasets")
    assert status == 200 and payload["datasets"] == []
    status, payload, _ = client.json("POST", "/api/workspace/demo-dataset", body={"seed": True})
    assert status == 400 and payload["error"]["code"] == "INVALID_WORKSPACE_REQUEST"
    status, payload, _ = client.json("POST", "/api/workspace/demo-dataset", body={"unknown": 1})
    assert status == 400 and payload["error"]["code"] == "INVALID_WORKSPACE_REQUEST"
    status, payload, _ = client.json("POST", "/api/workspace/demo-dataset", body={"seed": 777})
    assert status == 200 and payload["ok"] is True and payload["demo_created"] is True
    assert payload["demo_seed"] == 777 and payload["demo_dataset"] == "synthetic-enterprise@1.0.0"
    status, payload, _ = client.json("POST", "/api/workspace/demo-dataset", body={"seed": 999})
    assert status == 200 and payload["demo_created"] is False and payload["demo_seed"] == 999
    status, payload, _ = client.json("GET", "/api/datasets")
    assert status == 200 and len(payload["datasets"]) == 1


class _LLMAnswerAPITransport:
    def __init__(self, *, invalid: bool = False, status: int = 200) -> None:
        self.calls = 0
        self.invalid = invalid
        self.status = status

    def request(self, method: str, url: str, *, headers=None, json_body=None, form_body=None, timeout=30.0):
        from copilot_rag_benchmark.providers.http import HttpResponse

        self.calls += 1
        if self.status != 200:
            return HttpResponse(status=self.status, headers={"content-type": "application/json"}, body=b'{"error":"rate"}')
        if self.invalid:
            content = "not json"
        else:
            payload = json.loads(json_body["messages"][1]["content"])
            evidence = payload["evidence"]
            content = json.dumps(
                {
                    "status": "answered",
                    "answer_text": f"API fixture answer for {payload['question']}.",
                    "claims": [
                        {
                            "text": "API fixture claim from the first evidence item.",
                            "citations": [{"hit_rank": 1, "quote": evidence[0]["text"][:80]}],
                        }
                    ],
                }
            )
        body = {
            "id": "resp-api-generation",
            "choices": [{"index": 0, "message": {"role": "assistant", "content": content}}],
            "usage": {"prompt_tokens": 20, "completion_tokens": 8, "total_tokens": 28},
        }
        return HttpResponse(status=200, headers={"content-type": "application/json"}, body=json.dumps(body).encode())


def test_llm_answer_generation_api_is_authenticated_consented_stateless_and_evaluable(
    api, completed_run: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    import copilot_rag_benchmark.llm_answer_generation as generation_module

    client: APIClient = api["client"]
    run_id = completed_run
    path = f"/api/runs/{run_id}/llm-answers"
    body = {
        "provider_id": "local-bm25",
        "endpoint": "http://127.0.0.1:11434/v1/chat/completions",
        "model": "fixture-answer-1",
        "allow_content_upload": True,
    }
    transport = _LLMAnswerAPITransport()
    monkeypatch.setattr(generation_module, "UrllibTransport", lambda: transport)
    status, before, _ = client.json("GET", f"/api/runs/{run_id}/answer-evaluations")
    assert status == 200 and before["evaluations"] == []

    status, unauthorized, _ = client.json("POST", path, body=body, auth=False)
    assert status == 401 and unauthorized["ok"] is False
    for invalid in (
        {},
        {"provider_id": "local-bm25", "endpoint": body["endpoint"], "model": "fixture-answer-1"},
        {**body, "allow_content_upload": "yes"},
        {**body, "unknown": 1},
        {**body, "api_key_env": "HOME"},
        {**body, "temperature": True},
        {**body, "endpoint": "http://remote.example/v1/chat/completions"},
        {**body, "endpoint": "https://user:pass@example.com/v1/chat/completions"},
    ):
        status, rejected, _ = client.json("POST", path, body=invalid)
        assert status == 400 and rejected["ok"] is False
    assert transport.calls == 0
    monkeypatch.delenv("COPILOT_RAG_GENERATION_API_KEY", raising=False)
    status, no_key, _ = client.json(
        "POST",
        path,
        body={**body, "endpoint": "https://llm.example/v1/chat/completions"},
    )
    assert status == 400 and no_key["error"]["code"] == "CONFIG_ERROR"
    assert "API key" in no_key["error"]["message"] and transport.calls == 0

    status, generated, _ = client.json("POST", path, body=body)
    assert status == 200 and generated["ok"] is True
    assert generated["api_key_used"] is False
    assert generated["kind"] == "llm_answer_generation"
    assert generated["generator"]["id"] == "openai-compatible-llm-answer-generator-v1"
    assert generated["coverage"]["generated_answers"] == 27
    assert len(generated["document"]["answers"]) == 27
    assert len(generated["details"]) == 27 and transport.calls == 27
    document = AnswerArtifactDocument.model_validate(generated["document"])
    assert document.producer["generator"]["id"] == "openai-compatible-llm-answer-generator-v1"
    assert document.producer["run"]["id"] == run_id
    assert document.producer["provider"]["id"] == "local-bm25"
    assert all(artifact.claims[0].citations[0].hit_rank == 1 for artifact in document.answers)
    assert all(1 <= artifact.claims[0].citations[0].hit_rank <= 5 for artifact in document.answers)
    assert "allow_content_upload" not in generated["document"]["producer"]["config"]

    # Generation did not persist an evaluation or generation record.
    status, after_generation, _ = client.json("GET", f"/api/runs/{run_id}/answer-evaluations")
    assert status == 200 and after_generation["evaluations"] == []

    # The emitted document is an ordinary answer artifact accepted by the existing evaluator.
    status, created, _ = client.json(
        "POST",
        f"/api/runs/{run_id}/answer-evaluations",
        body={"provider_id": "local-bm25", "answers": generated["document"], "allow_partial": False},
    )
    assert status == 201 and created["ok"] is True
    assert created["evaluation"]["result"]["answer_artifact"]["producer"]["generator"]["id"] == (
        "openai-compatible-llm-answer-generator-v1"
    )
    assert created["evaluation"]["result"]["coverage"]["evaluated_queries"] == 27
    status, after_evaluation, _ = client.json("GET", f"/api/runs/{run_id}/answer-evaluations")
    assert status == 200 and len(after_evaluation["evaluations"]) == 1

    monkeypatch.setattr(generation_module, "UrllibTransport", lambda: _LLMAnswerAPITransport(invalid=True))
    status, invalid_output, _ = client.json("POST", path, body=body)
    assert status == 502 and invalid_output["ok"] is False
    assert invalid_output["error"]["code"] == "INVALID_LLM_GENERATION_OUTPUT"
    monkeypatch.setattr(generation_module, "UrllibTransport", lambda: _LLMAnswerAPITransport(status=429))
    status, upstream_http, _ = client.json("POST", path, body=body)
    assert status == 502 and upstream_http["ok"] is False
    assert upstream_http["error"]["code"] == "LLM_GENERATION_HTTP_ERROR"

    class _NetworkFailureTransport:
        def request(self, *args: Any, **kwargs: Any) -> Any:
            raise ProviderError("offline before a response", code="NETWORK_ERROR", retryable=True)

    monkeypatch.setattr(generation_module, "UrllibTransport", lambda: _NetworkFailureTransport())
    status, network_failure, _ = client.json("POST", path, body=body)
    assert status == 502 and network_failure["ok"] is False
    assert network_failure["error"]["code"] == "LLM_GENERATION_CALL_FAILED"
    status, missing_provider, _ = client.json("POST", path, body={**body, "provider_id": "no-such-provider"})
    assert status == 400 and missing_provider["ok"] is False
    status, after_failures, _ = client.json("GET", f"/api/runs/{run_id}/answer-evaluations")
    assert status == 200 and len(after_failures["evaluations"]) == 1


class _JudgeAPITransport:
    def __init__(self) -> None:
        self.calls: list[dict[str, Any]] = []

    def request(self, method: str, url: str, *, headers=None, json_body=None, form_body=None, timeout=30.0):
        from copilot_rag_benchmark.providers.http import HttpResponse

        self.calls.append({"url": url, "headers": headers or {}, "json_body": json_body or {}})
        payload = json.loads(json_body["messages"][1]["content"])
        evidence_ids = [item["evidence_id"] for item in payload["evidence"]]
        content = json.dumps(
            {
                "claims": [
                    {
                        "claim_id": claim["claim_id"],
                        "verdict": "supported" if evidence_ids else "unsupported",
                        "evidence_ids": [evidence_ids[0]] if evidence_ids else [],
                        "reason": "API fixture judge reason.",
                    }
                    for claim in payload["claims"]
                ],
                "answer_relevance": {"ordinal": 3, "reason": "API fixture relevance reason."},
            }
        )
        body = {
            "id": f"resp-judge-api-{len(self.calls)}",
            "choices": [{"index": 0, "message": {"role": "assistant", "content": content}}],
            "usage": {"prompt_tokens": 20, "completion_tokens": 8, "total_tokens": 28},
        }
        return HttpResponse(status=200, headers={"content-type": "application/json"}, body=json.dumps(body).encode())


def _api_judge_answer_document(client: APIClient, run_id: str) -> dict[str, Any]:
    status, detail, _ = client.json("GET", f"/api/runs/{run_id}")
    assert status == 200
    query_ids = list(dict.fromkeys(row["query_id"] for row in detail["query_results"]))
    document = AnswerArtifactDocument(
        producer={"kind": "api-judge-test-fixture"},
        answers=[
            AnswerArtifact(
                query_id=query_id,
                answer_text="Synthetic API judge fixture answer.",
                claims=[
                    AnswerClaim(
                        id="claim-1",
                        text="Synthetic API judge claim.",
                        citations=[],
                    )
                ],
            )
            for query_id in query_ids
        ],
    )
    return document.model_dump(mode="json")


def test_judge_evaluation_api_is_consented_typed_persisted_and_readable(
    api, completed_run: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    import copilot_rag_benchmark.llm_judge as judge_module

    client: APIClient = api["client"]
    run_id = completed_run
    path = f"/api/runs/{run_id}/judge-evaluations"
    answers = _api_judge_answer_document(client, run_id)
    assert len(answers["answers"]) == 27
    body = {
        "provider_id": "local-bm25",
        "answers": answers,
        "endpoint": "http://127.0.0.1:11434/v1/chat/completions",
        "model": "fixture-judge-api",
        "repeats": 2,
        "max_tokens": 300,
        "allow_content_upload": True,
        "bootstrap_samples": 20,
    }
    transport = _JudgeAPITransport()
    monkeypatch.setattr(judge_module, "UrllibTransport", lambda: transport)

    status, unauthorized, _ = client.json("POST", path, body=body, auth=False)
    assert status == 401 and unauthorized["ok"] is False
    for invalid in (
        {},
        {**body, "allow_content_upload": False},
        {**body, "allow_content_upload": "yes"},
        {**body, "unknown": 1},
        {**body, "api_key_env": "HOME"},
        {**body, "repeats": 0},
        {**body, "repeats": 11},
        {**body, "temperature": True},
        {**body, "endpoint": "http://remote.example/v1/chat/completions"},
        {**body, "endpoint": "https://user:pass@example.com/v1/chat/completions"},
        {**body, "bootstrap_samples": -1},
        {**body, "bootstrap_samples": True},
        {**body, "answers": {"schema_version": "1.0", "answers": "not-a-list"}},
    ):
        status, rejected, _ = client.json("POST", path, body=invalid)
        assert status == 400 and rejected["ok"] is False
    assert transport.calls == []
    monkeypatch.delenv("COPILOT_RAG_JUDGE_API_KEY", raising=False)
    status, no_key, _ = client.json(
        "POST", path, body={**body, "endpoint": "https://judge.example/v1/chat/completions"}
    )
    assert status == 400 and no_key["error"]["code"] == "CONFIG_ERROR"
    assert "API key" in no_key["error"]["message"] and transport.calls == []

    status, created, _ = client.json("POST", path, body=body)
    assert status == 201 and created["ok"] is True
    evaluation = created["evaluation"]
    assert evaluation["evaluation_id"].startswith("judge_")
    assert evaluation["summary"]["answers_evaluated"] == 27
    assert evaluation["coverage"]["evaluated_queries"] == 27
    assert evaluation["provider"]["id"] == "local-bm25"
    assert evaluation["answer_artifact"]["answers_sha256"]
    assert evaluation["evaluator"]["prompt_version"] == "judge-rubric-v1"
    result = evaluation["result"]
    assert result["coverage"]["evaluated_queries"] == 27
    assert result["summary"]["repeats_valid"] == 54
    assert result["summary"]["metrics"]["faithfulness"]["mean"] == 1.0
    assert result["summary"]["metrics"]["answer_relevance"]["mean"] == 0.75
    assert result["evaluator"]["calibration"]["status"] == "uncalibrated"
    assert len(transport.calls) == 54

    status, listed, _ = client.json("GET", path)
    assert status == 200 and len(listed["evaluations"]) == 1
    assert listed["evaluations"][0]["evaluation_id"] == evaluation["evaluation_id"]
    assert "result" not in listed["evaluations"][0]
    status, detail, _ = client.json("GET", f"/api/judge-evaluations/{evaluation['evaluation_id']}")
    assert status == 200 and detail["evaluation"]["result"]["evaluation_id"] == evaluation["evaluation_id"]

    partial = {**answers, "answers": answers["answers"][:1]}
    before_calls = len(transport.calls)
    status, incomplete, _ = client.json("POST", path, body={**body, "answers": partial})
    assert status == 400 and incomplete["ok"] is False
    assert "full selected-query coverage" in incomplete["error"]["message"]
    assert len(transport.calls) == before_calls
    status, listed_after, _ = client.json("GET", path)
    assert len(listed_after["evaluations"]) == 1
    status, missing_run, _ = client.json("POST", "/api/runs/run_missing/judge-evaluations", body=body)
    assert status == 404 and missing_run["ok"] is False


def test_benchmark_idempotency_key_replays_same_run_and_rejects_payload_reuse(api) -> None:
    client: APIClient = api["client"]
    payload = benchmark_payload()
    key_headers = {"Idempotency-Key": "submit-retry-001"}
    status, response_headers, raw = client.request(
        "POST", "/api/benchmarks", body=payload, headers=key_headers
    )
    assert status == 202
    first = json.loads(raw)
    assert first["ok"] is True

    status, replay_headers, replay_raw = client.request(
        "POST", "/api/benchmarks", body=payload, headers=key_headers
    )
    assert status == 202
    assert json.loads(replay_raw) == first
    assert replay_headers.get("idempotency-replayed") == "true"
    with RunStore(api["workspace"]) as reopened_store:
        persisted = reopened_store.get_idempotency_response("benchmarks", "submit-retry-001")
    assert persisted is not None and persisted[1:] == (202, first)

    import hashlib

    canonical = json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    pending_digest = hashlib.sha256(canonical.encode("utf-8")).hexdigest()
    with RunStore(api["workspace"]) as pending_store:
        assert pending_store.claim_idempotency_request("benchmarks", "in-flight-key-001", pending_digest)[0] == "claimed"
    status, in_progress, _ = client.json(
        "POST",
        "/api/benchmarks",
        body=payload,
        headers={"Idempotency-Key": "in-flight-key-001"},
    )
    assert status == 409 and in_progress["error"]["code"] == "IDEMPOTENCY_IN_PROGRESS"

    changed = benchmark_payload()
    changed["k"] = 6
    status, payload_object, _ = client.json(
        "POST", "/api/benchmarks", body=changed, headers=key_headers
    )
    assert status == 409 and payload_object["ok"] is False
    assert payload_object["error"]["code"] == "CONFLICT"
    assert "different request payload" in payload_object["error"]["message"]

    status, payload_object, _ = client.json(
        "POST", "/api/benchmarks", body=benchmark_payload(), headers={"Idempotency-Key": "   "}
    )
    assert status == 400 and payload_object["error"]["code"] == "CONFIG_ERROR"
    assert "Idempotency-Key" in payload_object["error"]["message"]

    job = wait_for_job(client, first["job_id"])
    assert job["status"] == "settled"


def test_dataset_review_queue_api_appends_human_decisions(api) -> None:
    client = api["client"]
    status, initial, _ = client.json(
        "GET", "/api/datasets/synthetic-enterprise/review-queue?version=1.0.0"
    )
    assert status == 200 and initial["counts"]["pending"] == 126
    target = next(item for item in initial["pending"] if item["target_type"] == "query")
    body = {
        "version": "1.0.0",
        "target_type": "query",
        "query_id": target["query_id"],
        "action": "edit",
        "reviewer": "api-reviewer",
        "note": "clarify wording",
        "after": {"text": "API-reviewed synthetic question?"},
    }
    status, created, _ = client.json(
        "POST", "/api/datasets/synthetic-enterprise/reviews", body=body
    )
    assert status == 201
    assert created["review"]["reviewer"] == "api-reviewer"
    assert created["review"]["after"]["text"] == "API-reviewed synthetic question?"
    assert created["counts"]["pending"] == 125

    status, history, _ = client.json(
        "GET", "/api/datasets/synthetic-enterprise/review-history?version=1.0.0"
    )
    assert status == 200 and len(history["reviews"]) == 1
    assert history["reviews"][0]["before"]["text"] == target["current"]["text"]

    status, queue, _ = client.json(
        "GET", "/api/datasets/synthetic-enterprise/review-queue?version=1.0.0&include_resolved=true"
    )
    resolved = next(
        item
        for item in queue["resolved"]
        if item["target_type"] == "query" and item["query_id"] == target["query_id"]
    )
    assert resolved["status"] == "edited"

    status, error, _ = client.json(
        "POST",
        "/api/datasets/synthetic-enterprise/reviews",
        body={**body, "action": "reject", "after": None, "note": ""},
    )
    assert status == 400 and error["error"]["code"] == "CONFIG_ERROR"
    assert "rationale" in error["error"]["message"]

    status, error, _ = client.json(
        "GET", "/api/datasets/synthetic-enterprise/review-queue?include_resolved=maybe"
    )
    assert status == 400


def test_dataset_review_post_idempotency_key_replays_without_duplicate(api) -> None:
    client = api["client"]
    status, initial, _ = client.json(
        "GET", "/api/datasets/synthetic-enterprise/review-queue?version=1.0.0"
    )
    assert status == 200
    target = next(item for item in initial["pending"] if item["target_type"] == "query")
    body = {
        "version": "1.0.0",
        "target_type": "query",
        "query_id": target["query_id"],
        "action": "accept",
        "reviewer": "idempotent-reviewer",
    }
    headers = {"Idempotency-Key": "review-retry-001"}
    status, first, _ = client.json(
        "POST", "/api/datasets/synthetic-enterprise/reviews", body=body, headers=headers
    )
    assert status == 201 and first["ok"] is True
    status, replay_headers, replay_raw = client.request(
        "POST", "/api/datasets/synthetic-enterprise/reviews", body=body, headers=headers
    )
    assert status == 201 and json.loads(replay_raw) == first
    assert replay_headers.get("idempotency-replayed") == "true"
    status, history, _ = client.json(
        "GET", "/api/datasets/synthetic-enterprise/review-history?version=1.0.0"
    )
    assert status == 200 and len(history["reviews"]) == 1

    changed = {**body, "reviewer": "changed-reviewer"}
    status, conflict, _ = client.json(
        "POST", "/api/datasets/synthetic-enterprise/reviews", body=changed, headers=headers
    )
    assert status == 409 and conflict["error"]["code"] == "CONFLICT"


def test_judge_override_api_records_append_only_history_with_idempotency(api, run_local, bundle) -> None:
    run_id = run_local(name="api override run", bootstrap_samples=5)["run_id"]
    query = next(query for query in bundle.queries if not query.filters)
    with RunStore(api["workspace"]) as store:
        saved = store.save_judge_evaluation(
            run_id=run_id,
            provider_id="local-bm25",
            result={
                "evaluator": {"id": "llm-judge", "version": "1.0", "prompt_version": "p1"},
                "judge": {"model": "fake-judge"},
                "answer_artifact": {"answers_sha256": "answers-sha"},
                "results": [{"query_id": query.id, "metrics": {"faithfulness": 0.5, "answer_relevance": 0.75}, "repeats_valid": 1, "repeats_failed": 0}],
            },
        )
    evaluation_id = saved["evaluation_id"]
    client = api["client"]
    body = {
        "query_id": query.id,
        "reviewer": "api-human",
        "decision": "override",
        "rationale": "manual claim review",
        "faithfulness": 0.9,
    }
    headers = {"Idempotency-Key": "override-api-1"}
    status, created, _ = client.json("POST", f"/api/judge-evaluations/{evaluation_id}/overrides", body=body, headers=headers)
    assert status == 201 and created["ok"] is True
    assert created["override"]["decision"] == "override"
    assert created["override"]["original_snapshot"]["metrics"]["faithfulness"] == 0.5
    assert created["effective"]["effective_metrics"]["faithfulness"] == 0.9
    status, _, replay_raw = client.request("POST", f"/api/judge-evaluations/{evaluation_id}/overrides", body=body, headers=headers)
    assert status == 201 and json.loads(replay_raw) == created
    status, report, _ = client.json("GET", f"/api/judge-evaluations/{evaluation_id}/overrides")
    assert status == 200
    assert report["counts"]["history_records"] == 1 and report["counts"]["queries_overridden"] == 1
    assert report["queries"][0]["original_metrics"]["faithfulness"] == 0.5
    status, error, _ = client.json(
        "POST",
        f"/api/judge-evaluations/{evaluation_id}/overrides",
        body={**body, "decision": "confirm", "faithfulness": 0.8},
    )
    assert status == 400 and error["error"]["code"] == "CONFIG_ERROR"
    status, missing, _ = client.json("GET", "/api/judge-evaluations/missing-eval/overrides")
    assert status == 404
    with RunStore(api["workspace"]) as store:
        assert store.get_judge_evaluation(evaluation_id)["result"]["results"][0]["metrics"] == {"faithfulness": 0.5, "answer_relevance": 0.75}


def test_evaluation_workflow_api_returns_stages_without_composite(api, run_local) -> None:
    run_id = run_local(name="api workflow run", bootstrap_samples=5)["run_id"]
    with RunStore(api["workspace"]) as store:
        store.save_answer_evaluation(
            run_id=run_id, provider_id="local-bm25",
            result={
                "schema_version": "2.0",
                "evaluator": {"id": "deterministic-citation-reference", "version": "1.0", "kind": "deterministic"},
                "answer_artifact": {"answers_sha256": "api-sha-A", "producer": {"generator": "extractive"}},
                "coverage": {"expected_queries": 27, "evaluated_queries": 27, "partial": False},
                "summary": {"answers_evaluated": 27, "metrics": {}},
            },
        )
    status, payload, _ = api["client"].json(
        "GET", f"/api/runs/{run_id}/evaluation-workflow?provider_id=local-bm25&answers_sha256=api-sha-A"
    )
    assert status == 200 and payload["ok"] is True
    assert payload["selected_answers_sha256"] == "api-sha-A"
    assert payload["stages"]["retrieval"]["status"] == "available"
    assert payload["stages"]["deterministic_answer_and_citation"]["status"] == "available"
    assert payload["stages"]["uncalibrated_judge_estimates"]["status"] == "missing"
    assert payload["latency_cost"]["generation"]["cost"] is None
    status, error, _ = api["client"].json("GET", f"/api/runs/{run_id}/evaluation-workflow")
    assert status == 400 and error["error"]["code"] == "CONFIG_ERROR"


def test_judge_ensemble_api_inspects_disagreement_without_consensus(api, run_local) -> None:
    run_id = run_local(name="api ensemble run", bootstrap_samples=5)["run_id"]
    ids = []
    with RunStore(api["workspace"]) as store:
        for model, faithful in (("judge-a", 0.5), ("judge-b", 1.0)):
            saved = store.save_judge_evaluation(
                run_id=run_id, provider_id="local-bm25",
                result={
                    "evaluator": {"id": "llm-judge", "version": "1.0", "prompt_version": "p1"},
                    "judge": {"model": model},
                    "answer_artifact": {"answers_sha256": "ensemble-sha"},
                    "results": [
                        {"query_id": "q1", "metrics": {"faithfulness": faithful, "answer_relevance": 0.5}, "repeats_valid": 1, "repeats_failed": 0, "repeats": []},
                        {"query_id": "q2", "metrics": {"faithfulness": 0.5, "answer_relevance": 0.5}, "repeats_valid": 1, "repeats_failed": 0, "repeats": []},
                    ],
                },
            )
            ids.append(saved["evaluation_id"])
    status, payload, _ = api["client"].json(
        "GET", f"/api/runs/{run_id}/judge-ensemble?evaluation_ids={ids[0]},{ids[1]}"
    )
    assert status == 200 and payload["ok"] is True and payload["evaluation_count"] == 2
    assert payload["distinct_judge_models"] == 2
    q1 = next(row for row in payload["queries"] if row["query_id"] == "q1")
    assert q1["metrics"]["faithfulness"]["disagreement"] is True
    assert q1["metrics"]["faithfulness"]["spread"] == pytest.approx(0.5)
    assert payload["metrics"]["faithfulness"]["queries_with_disagreement"] == 1
    assert any("no majority" in item for item in payload["limitations"])
    status, error, _ = api["client"].json(
        "GET", f"/api/runs/{run_id}/judge-ensemble?evaluation_ids={ids[0]}"
    )
    assert status == 400
    status, error, _ = api["client"].json(
        "GET", f"/api/runs/missing-run/judge-ensemble?evaluation_ids={ids[0]},{ids[1]}"
    )
    assert status == 404


def test_llm_request_cancel_endpoint_cooperatively_cancels_active_generation(api, run_local, monkeypatch) -> None:
    import copilot_rag_benchmark.api as api_module
    from copilot_rag_benchmark.cancellation import current_cancellation
    from copilot_rag_benchmark.llm_answer_generation import LLMGenerationCallError

    run_id = run_local(name="cancel request run", bootstrap_samples=5)["run_id"]
    started = threading.Event()

    def fake_generate(**kwargs):
        token = current_cancellation()
        assert token is not None
        started.set()
        assert token.wait(3.0)
        raise LLMGenerationCallError("cancelled by local request", code="REQUEST_CANCELLED")

    monkeypatch.setattr(api_module, "generate_llm_answers_for_run", fake_generate)
    outcome = {}

    def worker():
        outcome["value"] = api["client"].json(
            "POST", f"/api/runs/{run_id}/llm-answers",
            body={
                "provider_id": "local-bm25",
                "endpoint": "http://127.0.0.1:18080/v1/chat/completions",
                "model": "fixture",
                "allow_content_upload": True,
                "request_id": "request-cancel-01",
            },
        )

    thread = threading.Thread(target=worker)
    thread.start()
    assert started.wait(2.0)
    status, cancel, _ = api["client"].json("POST", "/api/llm-requests/request-cancel-01/cancel", body={})
    assert status == 200 and cancel["cancel_requested"] is True
    thread.join(timeout=3.0)
    assert not thread.is_alive()
    status, error, _ = outcome["value"]
    assert status == 409 and error["error"]["code"] == "LLM_REQUEST_CANCELLED"
    status, missing, _ = api["client"].json("POST", "/api/llm-requests/request-missing-01/cancel", body={})
    assert status == 404 and missing["error"]["code"] == "NOT_FOUND"
    assert api["server"].llm_requests.active_ids() == []


def test_report_export_renders_once_into_bounded_file(api, completed_run: str, monkeypatch) -> None:
    from copilot_rag_benchmark import api as api_module

    client: APIClient = api["client"]
    original = api_module.iter_json_report
    calls: list[int] = []

    def counted(detail, *args, **kwargs):
        calls.append(1)
        return original(detail, *args, **kwargs)

    monkeypatch.setattr(api_module, "iter_json_report", counted)
    status, headers, body = client.request(
        "GET", f"/api/runs/{completed_run}/report?format=json"
    )
    assert status == 200
    assert calls == [1]
    assert int(headers["content-length"]) == len(body)
    assert json.loads(body)["format"] == "copilot-rag-benchmark-report-json-v1"


def test_overview_strips_raw_payloads_before_decoding_and_reuses_summaries(
    api, completed_run: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    from copilot_rag_benchmark.models import RetrievalResponse

    with RunStore(api["workspace"]) as store, store.transaction() as connection:
        row = connection.execute(
            "SELECT query_id, provider_id, response_json FROM run_items "
            "WHERE run_id = ? AND response_json IS NOT NULL ORDER BY ordinal LIMIT 1",
            (completed_run,),
        ).fetchone()
        payload = json.loads(row["response_json"])
        payload["raw_response"] = {"pad": "F09_RAW_PAYLOAD_SENTINEL" * 5000}
        connection.execute(
            "UPDATE run_items SET response_json = ? "
            "WHERE run_id = ? AND query_id = ? AND provider_id = ?",
            (json.dumps(payload, ensure_ascii=False), completed_run, row["query_id"], row["provider_id"]),
        )
    decoded: list[str] = []
    original = RetrievalResponse.model_validate_json

    def spy(cls, data: str, *args: Any, **kwargs: Any):
        decoded.append(data)
        return original(data, *args, **kwargs)

    monkeypatch.setattr(RetrievalResponse, "model_validate_json", classmethod(spy))
    status, overview, _ = api["client"].json("GET", "/api/overview")
    assert status == 200 and overview["latest_run"]["id"] == completed_run
    assert decoded
    assert all("F09_RAW_PAYLOAD_SENTINEL" not in text for text in decoded)
    # The latest run appears both in the 15-run trend and as latest; its
    # summaries were reused, so only one decode per completed item occurred.
    assert len(decoded) == 54


def test_job_history_is_bounded_and_active_jobs_are_never_evicted(workspace, monkeypatch) -> None:
    from copilot_rag_benchmark import api as api_module

    manager = api_module.JobManager(workspace, max_workers=1)
    try:
        originally = manager.get("job_0")
        assert originally is None
        base = api_module.time.monotonic()
        with manager._lock:
            for index in range(api_module.JOB_HISTORY_LIMIT + 5):
                job_id = f"job_{index}"
                manager._jobs[job_id] = {
                    "job_id": job_id, "run_id": f"run_{index}", "status": "settled",
                    "created_at": "2026-12-19T00:00:00+00:00", "started_at": None,
                    "finished_at": "2026-12-19T00:00:00+00:00", "error": None,
                }
                manager._terminal_at[job_id] = base + float(index)
        # Keep the oldest terminal job alive by pretending it is active.
        with manager._lock:
            active_id = "job_0"
            active_run = manager._jobs[active_id]["run_id"]
            manager._active_runs[active_run] = active_id
        manager._prune_jobs()
        assert manager.get(active_id) is not None
        assert manager.get("job_4") is None  # oldest non-active terminal records expired
        assert manager.get(f"job_{api_module.JOB_HISTORY_LIMIT + 4}") is not None
        # Explicit terminal retention expiry applies even below the cap.
        monkeypatch.setattr(api_module, "JOB_TERMINAL_RETENTION_SECONDS", 0.0)
        with manager._lock:
            manager._terminal_at["job_5"] = base - 1.0
        assert manager.get("job_5") is None
    finally:
        manager.shutdown()


def test_run_history_cursor_pagination_and_server_search(api, workspace, bundle, config_factory) -> None:
    from urllib.parse import urlencode

    from copilot_rag_benchmark.runner import create_run

    config = config_factory(keys=("local-bm25",), query_ids=[bundle.queries[0].id], k=5)
    created_ids: list[str] = []
    with RunStore(workspace) as store:
        for index in range(5):
            record = create_run(
                store, workspace=workspace, bundle=bundle,
                config=config.model_copy(update={"name": f"Paged history {index}"}),
            )
            created_ids.append(record.id)
    status, first, _ = api["client"].json("GET", "/api/runs?limit=2")
    assert status == 200 and len(first["runs"]) == 2 and first["limit"] == 2
    assert first["next_cursor"]
    status, second, _ = api["client"].json(
        "GET", "/api/runs?" + urlencode({"limit": 2, "cursor": first["next_cursor"]})
    )
    assert status == 200 and len(second["runs"]) == 2
    assert not ({run["id"] for run in first["runs"]} & {run["id"] for run in second["runs"]})
    status, older, _ = api["client"].json(
        "GET", "/api/runs?" + urlencode({"limit": 2, "q": "Paged history 0"})
    )
    assert status == 200 and [run["name"] for run in older["runs"]] == ["Paged history 0"]
    status, invalid, _ = api["client"].json("GET", "/api/runs?limit=0")
    assert status == 400 and invalid["ok"] is False
    status, invalid_cursor, _ = api["client"].json("GET", "/api/runs?cursor=not-a-cursor")
    assert status == 400 and invalid_cursor["ok"] is False
