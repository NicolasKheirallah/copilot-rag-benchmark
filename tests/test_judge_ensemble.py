"""Descriptive multi-judge disagreement summaries over persisted result documents."""

from __future__ import annotations

import copy
import json

import pytest

from copilot_rag_benchmark.errors import ConfigError
from copilot_rag_benchmark.judge_ensemble import summarize_judge_ensemble
from copilot_rag_benchmark.store import RunStore


def _query_result(query_id: str, faithfulness, relevance, claim_verdict, status="valid") -> dict:
    if status == "valid":
        return {
            "query_id": query_id,
            "metrics": {"faithfulness": faithfulness, "answer_relevance": relevance},
            "repeats_valid": 1,
            "repeats_failed": 0,
            "repeats": [{"status": "valid", "claims": [{"claim_id": "c1", "verdict": claim_verdict}]}],
        }
    return {
        "query_id": query_id,
        "metrics": {"faithfulness": None, "answer_relevance": None},
        "repeats_valid": 0,
        "repeats_failed": 1,
        "repeats": [{"status": status}],
    }


def _evaluation(identifier: str, model: str, results: list[dict]) -> dict:
    return {
        "evaluation_id": identifier,
        "run": {"id": "run1"},
        "provider": {"id": "provider1"},
        "answer_artifact": {"answers_sha256": "answers-sha"},
        "evaluator": {"id": "judge-v1", "version": "1.0", "prompt_version": "judge-rubric-v1"},
        "judge": {"model": model},
        "results": results,
    }


def test_ensemble_reports_metric_and_claim_disagreement_without_consensus_score() -> None:
    first = _evaluation(
        "eval-a",
        "model-a",
        [
            _query_result("q1", 0.5, 0.75, "supported"),
            _query_result("q2", 0.8, 0.8, "supported"),
            _query_result("q4", 0.4, 0.2, "supported"),
        ],
    )
    second = _evaluation(
        "eval-b",
        "model-b",
        [
            _query_result("q1", 0.75, 0.5, "contradicted"),
            _query_result("q2", 0.8, 0.8, "supported"),
            _query_result("q3", None, None, None, status="invalid_output"),
        ],
    )
    first["results"][0]["repeats"][0]["claims"].append({"claim_id": "ignored-without-verdict"})
    first["evidence_order"] = "ranked"
    second["evidence_order"] = "reversed"
    summary = summarize_judge_ensemble([first, second])
    assert summary["schema"] == "copilot-rag-benchmark-judge-ensemble-v1"
    assert summary["evaluation_count"] == 2 and summary["distinct_judge_models"] == 2
    assert [item["evidence_order"] for item in summary["judge_identities"]] == ["ranked", "reversed"]
    by_query = {item["query_id"]: item for item in summary["queries"]}
    assert by_query["q1"]["metrics"]["faithfulness"]["spread"] == 0.25
    assert by_query["q1"]["metrics"]["faithfulness"]["disagreement"] is True
    assert by_query["q1"]["metrics"]["answer_relevance"]["disagreement"] is True
    assert by_query["q2"]["metrics"]["faithfulness"]["disagreement"] is False
    assert by_query["q1"]["disagreement_claim_ids"] == ["c1"]
    assert by_query["q2"]["disagreement_claim_ids"] == []
    assert summary["claim_disagreement"]["claims_with_modal_verdict_disagreement"] == 1
    assert sum(item["claims_compared"] for item in summary["queries"]) == summary["claim_disagreement"]["claims_compared"] == 2
    assert summary["queries_with_no_valid_judgment"] == 1
    assert summary["repeat_status_counts"] == {"invalid_output": 1, "valid": 5}
    assert "no majority ensemble score" in summary["limitations"][0]
    assert "no_consensus_score" not in summary and "majority_score" not in summary


def test_ensemble_requires_two_and_same_run_provider_answer_context() -> None:
    first = _evaluation("eval-a", "model-a", [_query_result("q1", 0.5, 0.75, "supported")])
    with pytest.raises(ConfigError, match="at least two"):
        summarize_judge_ensemble([first])
    other = _evaluation("eval-b", "model-b", [_query_result("q1", 0.75, 0.5, "contradicted")])
    other["provider"]["id"] = "provider2"
    with pytest.raises(ConfigError, match="same run, provider and answer artifact"):
        summarize_judge_ensemble([first, other])


def test_judge_ensemble_cli_reads_two_persisted_evaluations(workspace, run_local) -> None:
    from typer.testing import CliRunner

    from copilot_rag_benchmark.cli import app

    run_id = run_local(bootstrap_samples=5)["run_id"]
    first = _evaluation("placeholder-a", "model-a", [_query_result("q1", 0.5, 0.75, "supported")])
    second = _evaluation("placeholder-b", "model-b", [_query_result("q1", 0.75, 0.5, "contradicted")])
    first.pop("evaluation_id")
    second.pop("evaluation_id")
    with RunStore(workspace) as store:
        first_id = store.save_judge_evaluation(run_id=run_id, provider_id="provider1", result=first)["evaluation_id"]
        second_id = store.save_judge_evaluation(run_id=run_id, provider_id="provider1", result=second)["evaluation_id"]
    response = CliRunner().invoke(app, ["-w", str(workspace.root), "judge-ensemble", first_id, second_id, "--json"])
    assert response.exit_code == 0, response.output
    payload = json.loads(response.stdout)
    assert payload["evaluation_count"] == 2 and payload["distinct_judge_models"] == 2
    assert payload["claim_disagreement"]["claims_with_modal_verdict_disagreement"] == 1
    text_response = CliRunner().invoke(app, ["-w", str(workspace.root), "judge-ensemble", first_id, second_id])
    assert text_response.exit_code == 0, text_response.output
    assert "Descriptive only; no consensus score" in text_response.stdout


def test_ensemble_rejects_duplicate_ids_and_missing_string_query_id() -> None:
    first = _evaluation("eval-a", "model-a", [_query_result("q1", 0.5, 0.75, "supported")])
    duplicate = copy.deepcopy(first)
    with pytest.raises(ConfigError, match="duplicate evaluation_id"):
        summarize_judge_ensemble([first, duplicate])
    malformed = copy.deepcopy(first)
    malformed["evaluation_id"] = "eval-b"
    malformed["results"] = [{"query_id": 7}]
    with pytest.raises(ConfigError, match="without a string query_id"):
        summarize_judge_ensemble([first, malformed])


def test_ensemble_identifies_prompt_variant_and_system_prompt_digest() -> None:
    first = _evaluation("eval-standard", "m", [_query_result("q1", 0.5, 0.5, "supported")])
    second = _evaluation("eval-strict", "m", [_query_result("q1", 0.5, 0.5, "supported")])
    first["evaluator"]["prompt"] = {"prompt_variant": "standard", "prompt_sha256": "sha-standard"}
    second["evaluator"]["prompt"] = {"prompt_variant": "strict", "prompt_sha256": "sha-strict"}
    summary = summarize_judge_ensemble([first, second])
    assert summary["distinct_prompt_variants"] == 2 and summary["distinct_prompt_versions"] == 1
    by_id = {item["evaluation_id"]: item for item in summary["judge_identities"]}
    assert by_id["eval-strict"]["prompt_variant"] == "strict"
    assert by_id["eval-strict"]["prompt_sha256"] == "sha-strict"
    assert summary["judge_identities"][0]["prompt_variant"] == "standard"
