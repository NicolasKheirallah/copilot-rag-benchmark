"""Read-only workflow joining retrieval, answer/citation and judge stages without blending scores."""

from __future__ import annotations

import json

import pytest
from typer.testing import CliRunner

from copilot_rag_benchmark.cli import app
from copilot_rag_benchmark.errors import ConfigError
from copilot_rag_benchmark.evaluation_workflow import EVALUATION_WORKFLOW_SCHEMA, build_evaluation_workflow
from copilot_rag_benchmark.judge_overrides import record_judge_override
from copilot_rag_benchmark.store import RunStore
from copilot_rag_benchmark.workspace import Workspace

runner = CliRunner()


def _save_artifacts(store: RunStore, run_id: str) -> tuple[str, str]:
    answer_a = store.save_answer_evaluation(
        run_id=run_id, provider_id="local-bm25",
        result={
            "schema_version": "2.0",
            "evaluator": {"id": "deterministic-citation-reference", "version": "1.0", "kind": "deterministic"},
            "answer_artifact": {"answers_sha256": "sha-A", "producer": {"generator": "extractive", "answers_supplied": 27}},
            "coverage": {"expected_queries": 27, "evaluated_queries": 27, "partial": False},
            "summary": {"answers_evaluated": 27, "metrics": {"citation_in_context_rate": {"mean": 1.0, "n": 27}, "reference_token_f1": {"mean": 0.4, "n": 27}}},
        },
    )["id"]
    store.save_answer_evaluation(
        run_id=run_id, provider_id="local-bm25",
        result={
            "schema_version": "2.0",
            "evaluator": {"id": "deterministic-citation-reference", "version": "1.0", "kind": "deterministic"},
            "answer_artifact": {"answers_sha256": "sha-B", "producer": {"generator": "llm"}},
            "coverage": {"expected_queries": 27, "evaluated_queries": 25, "partial": True},
            "summary": {"answers_evaluated": 25, "metrics": {}},
        },
    )
    judge = store.save_judge_evaluation(
        run_id=run_id, provider_id="local-bm25",
        result={
            "schema_version": "1.0",
            "evaluator": {"id": "llm-judge", "version": "1.0", "prompt_version": "p1", "calibration": {"status": "uncalibrated"}},
            "judge": {"model": "fake-model"},
            "answer_artifact": {"answers_sha256": "sha-A"},
            "coverage": {"expected_queries": 27, "evaluated_queries": 27},
            "summary": {"metrics": {"faithfulness": {"mean": 0.5}, "answer_relevance": {"mean": 0.75}}},
            "results": [
                {"query_id": "q1", "repeats": [{"status": "valid", "usage": {"prompt_tokens": 10, "completion_tokens": 5, "total_tokens": 15}}]},
                {"query_id": "q2", "repeats": [{"status": "call_error"}]},
            ],
        },
    )["id"]
    query = next(iter(store.list_judge_overrides(judge)), None)
    assert query is None
    record_judge_override(
        store, judge, query_id="q1", reviewer="reviewer-a",
        decision="override", rationale="disagrees with claim support", faithfulness=0.8,
    )
    return answer_a, judge


def test_evaluation_workflow_joins_stages_separately_and_requires_sha_selection(workspace: Workspace, run_local) -> None:
    run_id = run_local(name="workflow run", bootstrap_samples=5)["run_id"]
    with RunStore(workspace) as store:
        answer_id, judge_id = _save_artifacts(store, run_id)
        with pytest.raises(ConfigError, match="Multiple stored answer artifacts"):
            build_evaluation_workflow(store, workspace, run_id, provider_id="local-bm25")
        with pytest.raises(ConfigError, match="No stored answer or judge"):
            build_evaluation_workflow(store, workspace, run_id, provider_id="local-bm25", answers_sha256="unknown")
        with pytest.raises(ConfigError, match="not part of run"):
            build_evaluation_workflow(store, workspace, run_id, provider_id="other-provider")
        report = build_evaluation_workflow(
            store, workspace, run_id, provider_id="local-bm25", answers_sha256="sha-A"
        )
    assert report["schema"] == EVALUATION_WORKFLOW_SCHEMA and report["ok"] is True
    assert report["selected_answers_sha256"] == "sha-A"
    assert report["available_answers_sha256"] == ["sha-A", "sha-B"]
    stages = report["stages"]
    assert stages["retrieval"]["status"] == "available" and stages["retrieval"]["metrics"]
    assert stages["generation"]["status"] == "available"
    assert stages["generation"]["latest_answer_producer"]["generator"] == "extractive"
    deterministic = stages["deterministic_answer_and_citation"]
    assert deterministic["status"] == "available" and deterministic["evaluations"][0]["evaluation_id"] == answer_id
    assert deterministic["evaluations"][0]["summary"]["metrics"]["citation_in_context_rate"]["mean"] == 1.0
    judge = stages["uncalibrated_judge_estimates"]
    assert judge["status"] == "available"
    row = judge["evaluations"][0]
    assert row["evaluation_id"] == judge_id and row["human_override_records"] == 1
    assert row["human_confirmed_records"] == 0 and row["original_estimates_immutable"] is True
    # Single repeat has usage; missing usage on call_error contributes unknown count.
    usage = row["usage_tokens"]
    assert usage["calls_attempted"] == 2 and usage["repeats_without_usage"] == 1
    assert usage["total_tokens"] == 15 and usage["usage_complete"] is False
    assert usage["cost_amount"] is None
    assert report["latency_cost"]["retrieval"]["latency"] is not None
    assert report["latency_cost"]["generation"] == {"latency_ms": None, "cost": None, "status": "not_recorded"}
    assert "no combined quality score" in " ".join(report["limitations"]).lower()


def test_evaluation_workflow_missing_stages_and_cli(workspace: Workspace, run_local) -> None:
    run_id = run_local(name="bare workflow run", bootstrap_samples=5)["run_id"]
    with RunStore(workspace) as store:
        report = build_evaluation_workflow(store, workspace, run_id, provider_id="local-bm25")
    assert report["selected_answers_sha256"] is None
    assert report["stages"]["generation"]["status"] == "missing"
    assert report["stages"]["deterministic_answer_and_citation"]["status"] == "missing"
    assert report["stages"]["uncalibrated_judge_estimates"]["status"] == "missing"
    with RunStore(workspace) as store:
        _save_artifacts(store, run_id)
    result = runner.invoke(
        app,
        [
            "-w", str(workspace.root), "evaluation-workflow", run_id,
            "--provider", "local-bm25", "--answers-sha256", "sha-A", "--json",
        ],
    )
    assert result.exit_code == 0, result.output
    parsed = json.loads(result.output)
    assert parsed["selected_answers_sha256"] == "sha-A"
    human = runner.invoke(
        app,
        ["-w", str(workspace.root), "evaluation-workflow", run_id, "--provider", "local-bm25"],
    )
    assert human.exit_code == 2 and "Multiple stored answer artifacts" in human.output
