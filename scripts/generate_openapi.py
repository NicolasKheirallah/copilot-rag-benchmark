#!/usr/bin/env python3
"""Build docs/api/openapi.json for the loopback-only local HTTP API (not Microsoft Graph)."""

from __future__ import annotations

import argparse
import json
import re
from pathlib import Path
from typing import Any


def query(name: str, *, required: bool = False, description: str = "", schema: dict[str, Any] | None = None) -> dict[str, Any]:
    return {
        "name": name,
        "in": "query",
        "required": required,
        "description": description,
        "schema": schema or {"type": "string"},
    }


def header(name: str, description: str) -> dict[str, Any]:
    return {"name": name, "in": "header", "required": False, "description": description, "schema": {"type": "string"}}


def operation(operation_id: str, summary: str, tag: str, *, params: list[dict[str, Any]] | None = None, post: bool = False) -> dict[str, Any]:
    op: dict[str, Any] = {
        "operationId": operation_id,
        "summary": summary,
        "tags": [tag],
        "responses": {
            "2XX": {
                "description": "Successful JSON response; endpoint-specific fields are in the response body. See API_CAPABILITIES.md and tests for exact shapes.",
                "content": {"application/json": {"schema": {"$ref": "#/components/schemas/JsonObject"}}},
            },
            "default": {"$ref": "#/components/responses/ErrorEnvelope"},
        },
    }
    if post:
        op["requestBody"] = {
            "required": True,
            "description": "JSON object payload validated by the endpoint; unknown fields are rejected where documented.",
            "content": {"application/json": {"schema": {"$ref": "#/components/schemas/JsonObject"}}},
        }
    if params:
        op["parameters"] = params
    return op


def add(paths: dict[str, Any], path: str, method: str, op: dict[str, Any]) -> None:
    # Path parameters are derived from the template so they cannot drift from the path text.
    existing = list(op.get("parameters", []))
    for name in re.findall(r"{([a-zA-Z_][a-zA-Z0-9_]*)}", path):
        existing.insert(0, {"name": name, "in": "path", "required": True, "schema": {"type": "string"}})
    if existing:
        op["parameters"] = existing
    paths.setdefault(path, {})[method] = op


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", default="docs/api/openapi.json")
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[1]
    paths: dict[str, Any] = {}

    def get(path: str, op_id: str, summary: str, tag: str, params: list[dict[str, Any]] | None = None) -> None:
        add(paths, path, "get", operation(op_id, summary, tag, params=params))

    def post(path: str, op_id: str, summary: str, tag: str, params: list[dict[str, Any]] | None = None) -> None:
        add(paths, path, "post", operation(op_id, summary, tag, params=params, post=True))

    get("/api/health", "getHealth", "Health and workspace-initialized status", "system")
    get("/api/workspace/status", "getWorkspaceStatus", "Read workspace/auth/readiness status", "workspace")
    get("/api/overview", "getOverview", "Dashboard overview counts and recent run summaries", "runs")
    get("/api/providers", "listProviders", "List provider capability declarations and readiness", "providers")
    get("/api/datasets", "listDatasets", "List local dataset summaries", "datasets")
    get("/api/datasets/{dataset_id}", "getDataset", "Read a dataset, judgments and validation summary", "datasets", [
        query("version", description="Dataset version; defaults to the current version."),
        query("revision", description="Archived revision id for dataset history lookup."),
    ])
    get("/api/datasets/{dataset_id}/history", "getDatasetHistory", "List archived revisions for a dataset version", "datasets", [
        query("version", description="Dataset version; defaults to the current version."),
    ])
    get("/api/datasets/{dataset_id}/export", "exportDataset", "Download a dataset JSON export", "datasets", [
        query("version", description="Dataset version; defaults to the current version."),
    ])
    get("/api/runs", "listRuns", "List benchmark run summaries", "runs")
    get("/api/runs/{run_id}", "getRun", "Read run detail, provider summaries and query matrix", "runs")
    get("/api/runs/{run_id}/queries/{query_id}", "getRunQuery", "Read one query's provider evidence and raw payloads", "runs")
    get("/api/runs/{run_id}/threshold-sensitivity", "getRunThresholdSensitivity", "Recompute completed-only auxiliary metrics across thresholds", "runs", [
        query("thresholds", description="Comma-separated positive integers; defaults to an auxiliary threshold sweep."),
    ])
    get("/api/runs/{run_id}/report", "getRunReport", "Download a rendered report in the selected format", "runs", [
        query("format", description="One of html, md, json or csv (default html).", schema={"type": "string", "enum": ["html", "md", "json", "csv"]}),
    ])
    get("/api/runs/{run_id}/answer-evaluations", "listRunAnswerEvaluations", "List persisted deterministic answer evaluations for the run", "evaluations")
    get("/api/runs/{run_id}/judge-evaluations", "listRunJudgeEvaluations", "List persisted uncalibrated judge evaluations for the run", "evaluations")
    get("/api/jobs/{job_id}", "getJob", "Read background benchmark job status", "jobs")
    get("/api/answer-evaluations/{evaluation_id}", "getAnswerEvaluation", "Read one deterministic answer evaluation", "evaluations")
    get("/api/judge-evaluations/{evaluation_id}", "getJudgeEvaluation", "Read one judge evaluation", "evaluations")
    get("/api/compare", "compareRuns", "Compare paired run/provider metrics on a shared frozen dataset", "comparisons", [
        query("left_run", required=True), query("left_provider", required=True),
        query("right_run", required=True), query("right_provider", required=True),
        query("gate_metric", description="Optional paired metric key for an engine-side regression gate."),
        query("max_drop", description="Optional tolerance in [0,1]; requires gate_metric; default 0.02 when gated.", schema={"type": "number"}),
        query("power_simulation", description="1/true/yes adds simulation-based power diagnostics.", schema={"type": "string"}),
        query("equivalence_margin", description="Positive finite pre-registered margin; adds per-metric paired TOST results.", schema={"type": "number"}),
        query("cluster_by", description="Only category is supported; adds category-clustered paired bootstrap results.", schema={"type": "string", "enum": ["category"]}),
    ])

    post("/api/workspace/initialize", "initializeWorkspace", "Initialize an empty local workspace (optional demo seed)", "workspace")
    post("/api/workspace/demo-dataset", "createDemoDataset", "Seed the deterministic synthetic demo dataset", "workspace")
    post("/api/datasets/generate", "generateSyntheticDataset", "Generate and store a deterministic synthetic dataset", "datasets")
    post("/api/datasets/import", "importDatasetBundle", "Import a validated dataset bundle", "datasets")
    post("/api/benchmarks/preflight", "preflightBenchmark", "Validate a benchmark plan without starting provider calls", "runs")
    post("/api/benchmarks", "startBenchmark", "Create and queue a benchmark run", "runs", [header("Idempotency-Key", "Optional 1-200 visible ASCII idempotency key for the scope benchmarks.") ])
    post("/api/runs/{run_id}/retry-failed", "retryFailedRun", "Create a new run for failed queries", "runs", [header("Idempotency-Key", "Optional 1-200 visible ASCII idempotency key for this run's retry scope.") ])
    post("/api/runs/{run_id}/pause", "pauseRun", "Request a running run to pause", "runs")
    post("/api/runs/{run_id}/cancel", "cancelRun", "Request a running run to cancel", "runs")
    post("/api/runs/{run_id}/resume", "resumeRun", "Resume a paused run from durable checkpoints", "runs")
    post("/api/runs/{run_id}/answer-evaluations", "createAnswerEvaluation", "Persist a deterministic answer evaluation", "evaluations")
    post("/api/runs/{run_id}/extractive-answers", "createExtractiveAnswers", "Generate and persist the extractive answer baseline", "evaluations")
    post("/api/runs/{run_id}/llm-answers", "createLlmAnswers", "Opt-in LLM answer generation from bounded recorded evidence", "evaluations")
    post("/api/runs/{run_id}/judge-evaluations", "createJudgeEvaluation", "Opt-in uncalibrated LLM judge evaluation of answer artifacts", "evaluations")

    doc: dict[str, Any] = {
        "openapi": "3.1.0",
        "info": {
            "title": "Copilot RAG Benchmark local HTTP API",
            "version": "0.1.0",
            "description": (
                "Loopback-only bearer-authenticated API for the local Copilot RAG Benchmark workspace. "
                "This is not the Microsoft Graph, Copilot Retrieval or Work IQ upstream API. Start via "
                "'copilot-rag-benchmark serve', use the loopback origin shown by the launcher, and send "
                "'Authorization: Bearer <session-token>'. Requires matching loopback Host; POST also validates Origin. "
                "Default error response has {ok:false,error:{code,message}}. Health is also authenticated. "
                "This is a hand-maintained contract snapshot validated against tests, not a generated JSON Schema of every response field."
            ),
        },
        "servers": [{"url": "http://127.0.0.1:<port>", "description": "Loopback server with a per-process session token; port is chosen by the running server."}],
        "security": [{"bearerAuth": []}],
        "tags": [
            {"name": "system"}, {"name": "workspace"}, {"name": "providers"}, {"name": "datasets"},
            {"name": "runs"}, {"name": "comparisons"}, {"name": "evaluations"}, {"name": "jobs"},
        ],
        "paths": paths,
        "components": {
            "securitySchemes": {
                "bearerAuth": {"type": "http", "scheme": "bearer", "description": "Random per-process session token printed by the local server; never a Microsoft Graph token."}
            },
            "schemas": {
                "JsonObject": {"type": "object", "additionalProperties": True, "description": "Endpoint-specific JSON response body."},
                "ErrorEnvelope": {
                    "type": "object", "required": ["ok", "error"],
                    "properties": {
                        "ok": {"const": False},
                        "error": {"type": "object", "required": ["code", "message"], "properties": {"code": {"type": "string"}, "message": {"type": "string"}}},
                    },
                },
            },
            "responses": {
                "ErrorEnvelope": {
                    "description": "Typed HTTP error envelope with non-2xx status; see error.code for the stable machine-readable reason.",
                    "content": {"application/json": {"schema": {"$ref": "#/components/schemas/ErrorEnvelope"}}},
                }
            },
        },
    }
    # The report endpoint is a multi-format download rather than a JSON object.
    report = paths["/api/runs/{run_id}/report"]["get"]
    report["responses"]["2XX"] = {
        "description": "Rendered report download; raw provider responses are excluded from standard reports.",
        "content": {
            "text/html": {"schema": {"type": "string"}},
            "text/markdown": {"schema": {"type": "string"}},
            "application/json": {"schema": {"$ref": "#/components/schemas/JsonObject"}},
            "text/csv": {"schema": {"type": "string"}},
        },
    }
    destination = root / args.output
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text(json.dumps(doc, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"Wrote {args.output}: {len(paths)} paths, {sum(len(v) for v in paths.values())} operations")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
