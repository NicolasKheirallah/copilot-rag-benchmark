"""Append-only human confirmation/override audit history over stored judge estimates."""

from __future__ import annotations

import json

import pytest
from typer.testing import CliRunner

from copilot_rag_benchmark.cli import app
from copilot_rag_benchmark.errors import ConfigError, NotFoundError
from copilot_rag_benchmark.judge_overrides import judge_override_report, record_judge_override
from copilot_rag_benchmark.store import RunStore

runner = CliRunner()


def _save_eval(workspace, run_local, bundle):
    run_id = run_local(name="override judge run", bootstrap_samples=5)["run_id"]
    query = next(query for query in bundle.queries if not query.filters)
    with RunStore(workspace) as store:
        saved = store.save_judge_evaluation(
            run_id=run_id,
            provider_id="local-bm25",
            result={
                "evaluator": {"id": "llm-judge", "version": "1.0", "prompt_version": "p1"},
                "judge": {"model": "fake-judge"},
                "answer_artifact": {"answers_sha256": "answers-sha"},
                "results": [
                    {"query_id": query.id, "status": "answered", "metrics": {"faithfulness": 0.5, "answer_relevance": 0.75}, "repeats_valid": 1, "repeats_failed": 0}
                ],
            },
        )
    return run_id, query.id, saved["evaluation_id"]


def test_judge_override_append_only_does_not_mutate_original_and_latest_wins(workspace, run_local, bundle) -> None:
    _, query_id, evaluation_id = _save_eval(workspace, run_local, bundle)
    with RunStore(workspace) as store:
        before = store.get_judge_evaluation(evaluation_id)["result"]
        confirmed = record_judge_override(
            store, evaluation_id, query_id=query_id, reviewer="reviewer-a",
            decision="confirm", rationale="looks consistent",
        )
        first = record_judge_override(
            store, evaluation_id, query_id=query_id, reviewer="reviewer-b",
            decision="override", rationale="human review of claims", faithfulness=0.9,
        )
        second = record_judge_override(
            store, evaluation_id, query_id=query_id, reviewer="reviewer-c",
            decision="override", rationale="relevance too high", answer_relevance=0.25,
        )
        report = judge_override_report(store, evaluation_id)
        after = store.get_judge_evaluation(evaluation_id)["result"]
    assert after == before
    assert after["results"][0]["metrics"] == {"faithfulness": 0.5, "answer_relevance": 0.75}
    assert confirmed.decision == "confirm" and first.faithfulness == 0.9
    assert first.original_snapshot["metrics"] == {"faithfulness": 0.5, "answer_relevance": 0.75}
    row = report["queries"][0]
    assert row["original_metrics"] == {"faithfulness": 0.5, "answer_relevance": 0.75}
    assert row["effective_metrics"] == {"faithfulness": 0.5, "answer_relevance": 0.25}
    assert row["override_id"] == second.id and row["overridden_fields"] == ["answer_relevance"]
    # Later record replaced earlier override wholesale in the effective view.
    assert report["history"] and len(report["history"]) == 3
    assert [item["decision"] for item in report["history"]] == ["confirm", "override", "override"]
    assert report["counts"] == {"history_records": 3, "queries_confirmed": 0, "queries_overridden": 1}
    assert any("not consensus truth" in item for item in report["limitations"])


def test_judge_override_validation_fails_closed(workspace, run_local, bundle) -> None:
    _, query_id, evaluation_id = _save_eval(workspace, run_local, bundle)
    with RunStore(workspace) as store:
        with pytest.raises(ConfigError, match="rationale"):
            record_judge_override(store, evaluation_id, query_id=query_id, reviewer="r", decision="confirm", rationale=" ")
        with pytest.raises(ConfigError, match="must not supply"):
            record_judge_override(store, evaluation_id, query_id=query_id, reviewer="r", decision="confirm", rationale="ok", faithfulness=0.5)
        with pytest.raises(ConfigError, match="at least one"):
            record_judge_override(store, evaluation_id, query_id=query_id, reviewer="r", decision="override", rationale="ok")
        for bad in (-0.1, 1.1, float("nan"), float("inf"), True, "0.5"):
            with pytest.raises(ConfigError, match="finite number"):
                record_judge_override(store, evaluation_id, query_id=query_id, reviewer="r", decision="override", rationale="ok", faithfulness=bad)
        with pytest.raises(ConfigError, match="decision"):
            record_judge_override(store, evaluation_id, query_id=query_id, reviewer="r", decision="other", rationale="ok")
        with pytest.raises(NotFoundError, match="not present"):
            record_judge_override(store, evaluation_id, query_id="missing-query", reviewer="r", decision="confirm", rationale="ok")
        with pytest.raises(NotFoundError, match="Judge evaluation not found"):
            record_judge_override(store, "missing-eval", query_id=query_id, reviewer="r", decision="confirm", rationale="ok")
        assert store.list_judge_overrides(evaluation_id) == []


def test_judge_override_cli_record_and_report(workspace, run_local, bundle) -> None:
    _, query_id, evaluation_id = _save_eval(workspace, run_local, bundle)
    base = ["-w", str(workspace.root)]
    recorded = runner.invoke(
        app,
        [
            *base, "judge-override", evaluation_id, "--query-id", query_id, "--reviewer", "cli-reviewer",
            "--decision", "override", "--rationale", "manual score", "--faithfulness", "0.8", "--json",
        ],
    )
    assert recorded.exit_code == 0, recorded.output
    payload = json.loads(recorded.output)
    assert payload["ok"] is True and payload["override"]["decision"] == "override"
    assert payload["override"]["original_snapshot"]["metrics"]["faithfulness"] == 0.5
    report = runner.invoke(app, [*base, "judge-overrides", evaluation_id, "--json"])
    assert report.exit_code == 0, report.output
    parsed = json.loads(report.output)
    assert parsed["queries"][0]["effective_metrics"]["faithfulness"] == 0.8
    human = runner.invoke(app, [*base, "judge-overrides", evaluation_id])
    assert human.exit_code == 0 and "1 overridden" in human.output and "1 history records" in human.output
