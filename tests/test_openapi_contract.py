"""Contract checks for the checked-in OpenAPI 3.1 local HTTP API snapshot."""

from __future__ import annotations

import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

EXPECTED_PATHS = {
    "/api/health", "/api/workspace/status", "/api/overview", "/api/providers", "/api/datasets",
    "/api/datasets/{dataset_id}", "/api/datasets/{dataset_id}/history", "/api/datasets/{dataset_id}/export",
    "/api/runs", "/api/runs/{run_id}", "/api/runs/{run_id}/queries/{query_id}",
    "/api/runs/{run_id}/threshold-sensitivity", "/api/runs/{run_id}/report",
    "/api/runs/{run_id}/answer-evaluations", "/api/runs/{run_id}/judge-evaluations",
    "/api/jobs/{job_id}", "/api/answer-evaluations/{evaluation_id}", "/api/judge-evaluations/{evaluation_id}",
    "/api/compare", "/api/workspace/initialize", "/api/workspace/demo-dataset", "/api/datasets/generate",
    "/api/datasets/import", "/api/benchmarks/preflight", "/api/benchmarks", "/api/runs/{run_id}/retry-failed",
    "/api/runs/{run_id}/pause", "/api/runs/{run_id}/cancel", "/api/runs/{run_id}/resume",
    "/api/runs/{run_id}/extractive-answers", "/api/runs/{run_id}/llm-answers",
}


def _operations(spec: dict) -> list[tuple[str, str, dict]]:
    return [(path, method, operation) for path, item in spec["paths"].items() for method, operation in item.items()]


def test_openapi_snapshot_has_unique_operations_path_parameters_security_and_compare_options() -> None:
    spec = json.loads((ROOT / "docs/api/openapi.json").read_text())
    assert spec["openapi"] == "3.1.0"
    assert spec["info"]["title"] == "Copilot RAG Benchmark local HTTP API"
    assert set(spec["paths"]) == EXPECTED_PATHS
    operations = _operations(spec)
    assert len(operations) == 33
    assert len({item[2]["operationId"] for item in operations}) == 33
    assert spec["security"] == [{"bearerAuth": []}]
    assert spec["components"]["securitySchemes"]["bearerAuth"]["scheme"] == "bearer"
    tags = {tag["name"] for tag in spec["tags"]}
    for path, method, op in operations:
        assert method in {"get", "post"}
        assert op["tags"][0] in tags
        assert "2XX" in op["responses"] and "default" in op["responses"]
        placeholders = set(re.findall(r"{([^}]+)}", path))
        declared = {p["name"] for p in op.get("parameters", []) if p["in"] == "path"}
        assert declared == placeholders and all(p["required"] for p in op.get("parameters", []) if p["in"] == "path")
        if method == "post":
            assert op["requestBody"]["content"]["application/json"]["schema"]["$ref"].endswith("/JsonObject")
    compare = spec["paths"]["/api/compare"]["get"]
    compare_params = {p["name"] for p in compare["parameters"] if p["in"] == "query"}
    assert {"left_run", "left_provider", "right_run", "right_provider", "gate_metric", "max_drop", "power_simulation", "equivalence_margin", "cluster_by"} <= compare_params
    report = spec["paths"]["/api/runs/{run_id}/report"]["get"]["responses"]["2XX"]["content"]
    assert {"text/html", "text/markdown", "application/json", "text/csv"} <= set(report)
    assert "metreics" not in json.dumps(spec)


def test_openapi_documents_idempotency_headers_only_where_supported() -> None:
    spec = json.loads((ROOT / "docs/api/openapi.json").read_text())
    header_paths = {}
    for path, item in spec["paths"].items():
        for method, op in item.items():
            headers = {p["name"] for p in op.get("parameters", []) if p["in"] == "header"}
            if "Idempotency-Key" in headers:
                header_paths[(method, path)] = op["operationId"]
    assert header_paths == {
        ("post", "/api/benchmarks"): "startBenchmark",
        ("post", "/api/runs/{run_id}/retry-failed"): "retryFailedRun",
    }
