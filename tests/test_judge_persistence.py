from __future__ import annotations

from typing import Any

import pytest

from copilot_rag_benchmark.errors import NotFoundError
from copilot_rag_benchmark.store import RunStore
from copilot_rag_benchmark.workspace import Workspace


def judge_result(*, model: str = "fixture-judge-1") -> dict[str, Any]:
    return {
        "schema_version": "1.0",
        "kind": "llm_judge_evaluation",
        "evaluator": {
            "id": "openai-compatible-llm-judge-v1",
            "name": "OpenAI-compatible claim-faithfulness and answer-relevance judge",
            "version": "1.0",
            "kind": "llm_judge",
            "prompt_version": "judge-rubric-v1",
            "calibration": {"status": "uncalibrated", "human_calibration_performed": False},
        },
        "judge": {"model": model, "repeats": 2, "temperature": 0.0, "endpoint": "https://judge.example/v1/chat/completions"},
        "consent": {"content_upload_confirmed": True},
        "run": {"id": "run_fixture", "k": 5},
        "provider": {"id": "local-bm25", "provider": "local-bm25", "name": "BM25 baseline"},
        "answer_artifact": {
            "schema_version": "1.0",
            "producer": {"name": "fixture"},
            "answers_supplied": 1,
            "answers_sha256": "a" * 64,
        },
        "coverage": {
            "expected_queries": 1,
            "evaluated_queries": 1,
            "missing_answer_ids": [],
            "missing_retrieval_ids": [],
            "partial": False,
        },
        "started_at": "2026-12-19T10:00:00+00:00",
        "finished_at": "2026-12-19T10:00:01+00:00",
        "results": [{"query_id": "q-1", "metrics": {"faithfulness": 1.0, "answer_relevance": 1.0}}],
        "summary": {
            "answers_evaluated": 1,
            "answers_with_valid_judgments": 1,
            "answers_with_no_valid_judgments": 0,
            "repeats_planned": 2,
            "repeats_valid": 2,
            "repeats_failed": 0,
            "status_counts": {"answered": 1, "abstained": 0},
            "metrics": {"faithfulness": {"mean": 1.0, "n": 1, "missing": 0}},
            "agreement": {"n_answers": 1, "claim_verdict_agreement_mean": 1.0},
        },
        "limitations": ["Uncalibrated estimate; not ground truth."],
    }


def test_judge_evaluation_store_is_append_only_lists_metadata_and_cascades_with_run(
    workspace: Workspace, config_factory, run_local
) -> None:
    run_id = run_local(config=config_factory(keys=("local-bm25",), k=5, bootstrap_samples=10))["run_id"]
    caller_result = judge_result()
    with RunStore(workspace) as store:
        first = store.save_judge_evaluation(run_id=run_id, provider_id="local-bm25", result=caller_result)
        second = store.save_judge_evaluation(run_id=run_id, provider_id="local-bm25", result=judge_result(model="second"))
        assert first["id"].startswith("judge_") and first["id"] != second["id"]
        assert "evaluation_id" not in caller_result  # caller dict is not mutated
        assert first["evaluation_id"] == first["id"]
        assert first["evaluated_at"] == first["created_at"]
        assert first["judge_model"] == "fixture-judge-1"
        assert first["prompt_version"] == "judge-rubric-v1"
        assert first["result"]["evaluation_id"] == first["id"]
        assert first["result"]["evaluation_id"] != second["id"]

        listing = store.list_judge_evaluations(run_id)
        assert {item["id"] for item in listing} == {first["id"], second["id"]}
        assert listing[0]["summary"]["answers_evaluated"] == 1
        assert listing[0]["provider"]["name"] == "BM25 baseline"
        assert listing[0]["evaluator"]["prompt_version"] == "judge-rubric-v1"
        assert "results" not in listing[0]
        assert store.list_judge_evaluations()  # global list also includes these

        detail = store.get_judge_evaluation(first["id"])
        assert detail is not None
        assert detail["result"]["kind"] == "llm_judge_evaluation"
        assert detail["result"]["evaluation_id"] == first["id"]
        assert detail["result"]["limitations"]
        assert store.get_judge_evaluation("judge_does_not_exist") is None

        store.delete_run(run_id)
        assert store.get_judge_evaluation(first["id"]) is None
        with pytest.raises(NotFoundError):
            store.list_judge_evaluations(run_id)
