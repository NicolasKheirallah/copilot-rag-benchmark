"""CLI workflows: init, datasets, run, inspect, resume, compare, report, control."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest
from typer.testing import CliRunner

from copilot_rag_benchmark.cli import _run_config_from_file, app
from copilot_rag_benchmark.datasets import DatasetStore, content_sha256
from copilot_rag_benchmark.errors import ConfigError
from copilot_rag_benchmark.models import RunConfig
from copilot_rag_benchmark.providers import default_provider_config
from copilot_rag_benchmark.runner import create_run
from copilot_rag_benchmark.store import RunStore
from copilot_rag_benchmark.workspace import Workspace

runner = CliRunner()


def invoke(*args: str, expect: int = 0):
    result = runner.invoke(app, list(args))
    assert result.exit_code == expect, f"exit {result.exit_code} for {args}\n{result.output[:4000]}"
    return result


def invoke_json(*args: str, expect: int = 0) -> dict[str, Any]:
    argv = list(args)
    if "--json" not in argv:
        argv.append("--json")
    result = invoke(*argv, expect=expect)
    try:
        return json.loads(result.stdout)
    except json.JSONDecodeError as exc:
        # Some non-JSON Typer errors can be present for invalid CLI syntax; make
        # the diagnosis visible rather than blowing up with an opaque error.
        raise AssertionError(
            f"Expected JSON output for {args}\n{result.stdout[:2000]}\n{result.stderr[:2000]}"
        ) from exc


def test_help_init_demo_idempotence_and_provider_commands(tmp_path: Path) -> None:
    help_result = invoke("--help")
    assert "Local-first, reproducible evaluation" in help_result.output
    for command in ("init", "run", "compare", "report", "serve", "doctor", "integrity", "datasets", "runs"):
        assert command in help_result.output
    ws = tmp_path / "cli-workspace"
    first = invoke_json("-w", str(ws), "init", "--demo", "--json")
    assert first["ok"] is True
    assert first["demo_created"] is True
    assert first["demo_synthetic"] is True
    assert first["demo_dataset"] == "synthetic-enterprise@1.0.0"
    second = invoke_json("-w", str(ws), "init", "--json")
    assert second["demo_created"] is False
    assert second["ok"] is True
    assert (ws / "config.toml").is_file()
    assert (ws / "benchmark.sqlite3").is_file()
    assert (ws / "datasets" / "synthetic-enterprise" / "1.0.0" / "manifest.json").is_file()
    providers = invoke_json("-w", str(ws), "providers", "list", "--json")
    assert len(providers["providers"]) == 14
    assert all(provider["live_verified"] is False for provider in providers["providers"] if provider["family"] == "microsoft-365")
    one = invoke_json("-w", str(ws), "providers", "show", "workiq-retrieval", "--json")
    # The exact envelope differs by minor release; it must carry the definition.
    assert "workiq-retrieval" in json.dumps(one)
    assert one["ok"] is True
    assert "structuredContent" in json.dumps(one)
    bad = invoke_json("-w", str(ws), "providers", "show", "does-not-exist", "--json", expect=2)
    assert bad["ok"] is False
    # No subcommand shows help and exits successfully.
    no_command = invoke("-w", str(ws))
    assert "Usage" in no_command.output
    # Uninitialized workspace errors clearly instead of silently writing data.
    uninitialized = invoke_json("-w", str(tmp_path / "missing"), "datasets", "list", "--json", expect=2)
    assert uninitialized["ok"] is False and "not initialized" in uninitialized["error"]["message"].lower()


def test_dataset_generate_validate_export_import_and_failures(tmp_path: Path) -> None:
    ws = tmp_path / "datasets-workspace"
    invoke("-w", str(ws), "init", "--no-demo", "--json")
    generated = invoke_json("-w", str(ws), "datasets", "generate", "--seed", "1234", "--json")
    assert generated["ok"] is True and generated["synthetic"] is True
    assert generated["documents"] == 52 and generated["queries"] == 27 and generated["judgments"] == 99
    assert generated["content_sha256"]
    assert "not evidence" in generated["warning"].lower()
    listing = invoke_json("-w", str(ws), "datasets", "list", "--json")
    assert len(listing["datasets"]) == 1
    assert listing["datasets"][0]["manifest"]["synthetic"] is True
    validation = invoke_json("-w", str(ws), "datasets", "validate", "synthetic-enterprise", "--json")
    assert validation["ok"] is True and validation["valid"] is True
    assert validation["reports"][0]["valid"] is True
    export_dir = tmp_path / "exported"
    exported = invoke_json(
        "-w", str(ws), "datasets", "export", "synthetic-enterprise", "--format", "json",
        "--output", str(export_dir), "--json",
    )
    assert exported["ok"] is True
    assert exported["files"] == ["dataset.json"]
    assert (export_dir / "dataset.json").is_file()
    # Re-import without --replace is refused; with --replace it succeeds and
    # retains the source manifest/checksum.
    import_args = [
        "-w", str(ws), "datasets", "import", str(export_dir / "dataset.json"), "--id", "synthetic-enterprise"
    ]
    conflict = invoke_json(*import_args, "--json", expect=2)
    assert conflict["ok"] is False and conflict["error"]["code"] == "CONFLICT"
    reimported = invoke_json(*import_args, "--replace", "--json")
    assert reimported["ok"] is True
    assert reimported["documents"] == 52 and reimported["queries"] == 27
    after = invoke_json("-w", str(ws), "datasets", "list", "--json")
    assert len(after["datasets"]) == 1
    assert after["datasets"][0]["manifest"]["content_sha256"] == generated["content_sha256"]
    # Invalid snapshot data is a data error, not a traceback.
    bad_file = tmp_path / "bad.json"
    bad_file.write_text('{"not": "a dataset"}', encoding="utf-8")
    bad = invoke_json("-w", str(ws), "datasets", "import", str(bad_file), "--json", expect=3)
    assert bad["ok"] is False and bad["error"]["code"] == "DATASET_INVALID"
    missing = invoke_json("-w", str(ws), "datasets", "validate", "not-a-dataset", "--json", expect=3)
    assert missing["ok"] is False
    # Generating an existing version requires an explicit replace flag.
    generate_conflict = invoke_json("-w", str(ws), "datasets", "generate", "--json", expect=2)
    assert generate_conflict["ok"] is False
    replaced = invoke_json(
        "-w", str(ws), "datasets", "generate", "--seed", "4321", "--replace", "--json"
    )
    assert replaced["ok"] is True and replaced["content_sha256"] != generated["content_sha256"]
    history = invoke_json(
        "-w", str(ws), "datasets", "history", "synthetic-enterprise", "--version", "1.0.0", "--json"
    )
    assert history["ok"] is True
    assert history["current_sha256"] == replaced["content_sha256"]
    assert [item["content_sha256"] for item in history["revisions"]] == [generated["content_sha256"]]
    human_history = invoke(
        "-w", str(ws), "datasets", "history", "synthetic-enterprise", "--version", "1.0.0"
    )
    assert generated["content_sha256"] in human_history.output
    missing_history = invoke_json(
        "-w", str(ws), "datasets", "history", "not-a-dataset", "--json", expect=2
    )
    assert missing_history["ok"] is False


def _report_evaluation_results() -> tuple[dict[str, Any], dict[str, Any]]:
    answer = {
        "evaluated_at": "2026-12-19T10:00:00+00:00",
        "evaluator": {"id": "deterministic-citation-reference-v1", "version": "1.0", "kind": "deterministic"},
        "provider": {"id": "local-bm25", "name": "BM25 baseline"},
        "answer_artifact": {"answers_sha256": "cli-report-answer-artifact-sha"},
        "coverage": {"expected_queries": 54, "evaluated_queries": 54, "partial": False},
        "summary": {
            "answers_evaluated": 54,
            "metrics": {
                "citation_in_context_rate": {
                    "label": "Citation in-context rate",
                    "mean": 1.0,
                    "ci_low": 0.9,
                    "ci_high": 1.0,
                    "n": 54,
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
        "judge": {"model": "fixture-judge-cli-report"},
        "provider": {"id": "local-bm25", "name": "BM25 baseline"},
        "answer_artifact": {"answers_sha256": "cli-report-judge-artifact-sha"},
        "coverage": {"expected_queries": 54, "evaluated_queries": 54, "partial": False},
        "summary": {
            "answers_evaluated": 54,
            "repeats_valid": 108,
            "repeats_planned": 108,
            "metrics": {
                "faithfulness": {
                    "label": "Faithfulness (claim support)",
                    "mean": 0.75,
                    "ci_low": 0.5,
                    "ci_high": 1.0,
                    "n": 108,
                    "missing": 0,
                }
            },
        },
        "results": [],
    }
    return answer, judge


def test_full_run_show_compare_report_and_control_commands(tmp_path: Path) -> None:
    ws = tmp_path / "workflow-workspace"
    invoke("-w", str(ws), "init", "--json")
    run_result = invoke_json(
        "-w", str(ws), "run", "--provider", "local-bm25", "--provider", "local-hybrid",
        "--k", "5", "--concurrency", "2", "--name", "CLI workflow run", "--json",
    )
    assert run_result["ok"] is True
    assert run_result["status"] == "completed"
    assert run_result["counts"]["completed"] == 54
    assert run_result["counts"]["failed"] == 0
    assert run_result["preflight"]["comparability"]["status"] == "comparable"
    run_id = run_result["run_id"]
    assert run_id.startswith("run_")

    listing = invoke_json("-w", str(ws), "runs", "list", "--json")
    assert listing["runs"][0]["id"] == run_id
    assert listing["runs"][0]["completed_items"] == 54
    shown = invoke_json("-w", str(ws), "runs", "show", run_id, "--json")
    assert shown["ok"] is True
    assert shown["run"]["id"] == run_id and shown["run"]["status"] == "completed"
    assert len(shown["providers"]) == 2
    assert all(provider["throughput"]["terminal_calls_in_window"] == 27 for provider in shown["providers"])
    assert all(provider["throughput"]["completed_calls_per_second"] is not None for provider in shown["providers"])
    shown_text = invoke("-w", str(ws), "runs", "show", run_id).stdout
    assert "throughput:" in shown_text and "completed calls/s" in shown_text and "observed window" in shown_text
    assert "concurrency, retries, pause gaps and scheduling" in shown_text
    assert "not an intrinsic provider limit" in shown_text
    assert "failures: none recorded" in shown_text
    assert all(provider["failure_breakdown"] == {"failed_calls": 0, "categories": []} for provider in shown["providers"])
    assert shown["comparability"]["rankings_allowed"] is True
    assert any("SYNTHETIC DATASET" in limitation for limitation in shown["limitations"])
    assert "query_results" in shown
    bad_show = invoke_json("-w", str(ws), "runs", "show", "run_missing", "--json", expect=2)
    assert bad_show["ok"] is False

    comparison = invoke_json(
        "-w", str(ws), "compare", run_id, "local-bm25", run_id, "local-hybrid",
        "--metric", "ndcg@5", "--gate-metric", "ndcg@5", "--json",
    )
    assert comparison["ok"] is True
    assert comparison["status"] == "comparable"
    assert comparison["rankings_allowed"] is True
    assert comparison["metrics"]["ndcg@5"]["n"] == 27
    assert "left_mean" in comparison["metrics"]["ndcg@5"]
    assert "power_simulation" not in comparison["metrics"]["ndcg@5"]
    simulated = invoke_json(
        "-w", str(ws), "compare", run_id, "local-bm25", run_id, "local-hybrid",
        "--metric", "ndcg@5", "--gate-metric", "ndcg@5", "--power-simulation", "--json",
    )
    simulation = simulated["metrics"]["ndcg@5"]["power_simulation"]
    assert simulation["available"] is True and simulation["effect_rows"]
    assert simulated["metrics"]["ndcg@5"]["difference"] == comparison["metrics"]["ndcg@5"]["difference"]
    assert "equivalence" not in comparison["metrics"]["ndcg@5"]
    equivalent = invoke_json(
        "-w", str(ws), "compare", run_id, "local-bm25", run_id, "local-hybrid",
        "--metric", "ndcg@5", "--gate-metric", "ndcg@5", "--equivalence-margin", "1", "--json",
    )
    tost = equivalent["metrics"]["ndcg@5"]["equivalence"]
    assert tost["available"] is True and tost["margin"] == 1.0
    assert equivalent["metrics"]["ndcg@5"]["difference"] == comparison["metrics"]["ndcg@5"]["difference"]
    invalid_margin = invoke_json(
        "-w", str(ws), "compare", run_id, "local-bm25", run_id, "local-hybrid",
        "--equivalence-margin", "0", "--json", expect=2,
    )
    assert invalid_margin["ok"] is False
    assert "cluster_bootstrap" not in comparison["metrics"]["ndcg@5"]
    clustered = invoke_json(
        "-w", str(ws), "compare", run_id, "local-bm25", run_id, "local-hybrid",
        "--metric", "ndcg@5", "--gate-metric", "ndcg@5", "--cluster-by", "category", "--json",
    )
    assert clustered["cluster_by"] == "category"
    assert clustered["metrics"]["ndcg@5"]["cluster_bootstrap"]["available"] is True
    assert clustered["metrics"]["ndcg@5"]["cluster_bootstrap"]["clusters"] > 1
    invalid_cluster = invoke_json(
        "-w", str(ws), "compare", run_id, "local-bm25", run_id, "local-hybrid",
        "--cluster-by", "document", "--json", expect=2,
    )
    assert invalid_cluster["ok"] is False
    assert comparison["regression_gate"]["metric"] == "ndcg@5"
    assert comparison["regression_gate"]["decision"] in {
        "no_regression_detected",
        "regression_detected",
        "inconclusive",
        "not_evaluated",
        "insufficient_evidence",
    }
    # Same provider on the same run as both sides has zero delta and must not regress.
    same = invoke_json(
        "-w", str(ws), "compare", run_id, "local-bm25", run_id, "local-bm25",
        "--metric", "ndcg@5", "--gate-metric", "ndcg@5", "--fail-on-regression", "--json",
    )
    assert same["metrics"]["ndcg@5"]["difference"] == 0.0
    assert same["regression_gate"]["regressed"] is False
    strict_ok = invoke_json(
        "-w", str(ws), "compare", run_id, "local-bm25", run_id, "local-bm25",
        "--gate-metric", "ndcg@5", "--require-gate-evidence", "--json",
    )
    assert strict_ok["regression_gate"]["decision"] == "no_regression_detected"
    unavailable_gate = invoke_json(
        "-w", str(ws), "compare", run_id, "local-bm25", run_id, "local-hybrid",
        "--gate-metric", "ndcg@10", "--json",
    )
    assert unavailable_gate["regression_gate"]["decision"] == "not_evaluated"
    assert unavailable_gate["ok"] is True
    strict_missing = invoke_json(
        "-w", str(ws), "compare", run_id, "local-bm25", run_id, "local-hybrid",
        "--gate-metric", "ndcg@10", "--require-gate-evidence", "--json", expect=5,
    )
    assert strict_missing["ok"] is False
    assert strict_missing["regression_gate"]["decision"] == "not_evaluated"

    from xml.etree import ElementTree as ET

    junit_path = tmp_path / "gate-junit.xml"
    sarif_path = tmp_path / "gate.sarif.json"
    formatted = invoke_json(
        "-w", str(ws), "compare", run_id, "local-bm25", run_id, "local-bm25",
        "--gate-metric", "ndcg@5", "--require-gate-evidence",
        "--junit-output", str(junit_path), "--sarif-output", str(sarif_path), "--json",
    )
    assert formatted["regression_gate"]["decision"] == "no_regression_detected"
    junit_root = ET.parse(junit_path).getroot()
    assert junit_root.attrib["tests"] == "1" and junit_root.attrib["failures"] == "0"
    assert junit_root.find("testcase").attrib["name"] == "ndcg@5 regression gate"
    sarif = json.loads(sarif_path.read_text(encoding="utf-8"))
    assert sarif["version"] == "2.1.0"
    sarif_result = sarif["runs"][0]["results"][0]
    assert sarif_result["ruleId"] == "RAG-REGRESSION-GATE" and sarif_result["level"] == "note"
    assert sarif_result["properties"]["decision"] == "no_regression_detected"

    report_dir = tmp_path / "cli-reports"
    report_dir.mkdir()
    answer_result, judge_result = _report_evaluation_results()
    with RunStore(Workspace(ws)) as store:
        report_answer = store.save_answer_evaluation(
            run_id=run_id, provider_id="local-bm25", result=answer_result
        )
        report_judge = store.save_judge_evaluation(
            run_id=run_id, provider_id="local-bm25", result=judge_result
        )
    for format_name in ("html", "md", "json", "csv"):
        target = report_dir / f"report.{format_name}"
        receipt = invoke_json(
            "-w", str(ws), "report", run_id, "--format", format_name, "--output", str(target), "--json"
        )
        assert receipt["ok"] is True and receipt["format"] == format_name
        assert receipt["run_id"] == run_id and receipt["bytes"] > 100
        assert target.is_file() and target.stat().st_size == receipt["bytes"]
    html = (report_dir / "report.html").read_text(encoding="utf-8")
    assert html.lower().startswith("<!doctype html>") and "<script" not in html.lower()
    assert "Synthetic" in html and "CLI workflow run" in html
    assert "Supplementary answer-artifact evaluations" in html
    assert report_answer["id"] in html and report_judge["evaluation_id"] in html
    md = (report_dir / "report.md").read_text(encoding="utf-8")
    assert md.startswith("# Benchmark report: CLI workflow run")
    assert "## Supplementary answer-artifact evaluations" in md
    parsed_json = json.loads((report_dir / "report.json").read_text(encoding="utf-8"))
    assert parsed_json["run_id"] == run_id
    assert "raw_response" not in parsed_json
    supplement = parsed_json["supplementary_evaluations"]
    assert supplement["answer_evaluations"][0]["evaluation_id"] == report_answer["id"]
    assert supplement["judge_evaluations"][0]["evaluation_id"] == report_judge["evaluation_id"]
    assert "result" not in supplement["answer_evaluations"][0]
    assert "result" not in supplement["judge_evaluations"][0]
    assert "supplementary" not in (report_dir / "report.csv").read_text(encoding="utf-8").lower()
    assert (report_dir / "report.csv").read_text(encoding="utf-8").startswith("run_id,query_id")
    bad_format = invoke_json("-w", str(ws), "report", run_id, "--format", "pdf", "--json", expect=2)
    assert bad_format["ok"] is False
    missing_report = invoke_json("-w", str(ws), "report", "run_missing", "--json", expect=2)
    assert missing_report["ok"] is False

    # Control commands on a terminal run fail cleanly and do not mutate evidence.
    for action in ("pause", "cancel"):
        terminal = invoke_json("-w", str(ws), "runs", action, run_id, "--json", expect=2)
        assert terminal["ok"] is False
    resume_terminal = invoke_json("-w", str(ws), "runs", "resume", run_id, "--json", expect=2)
    assert resume_terminal["ok"] is False and "terminal" in resume_terminal["error"]["message"]
    # Invalid provider fails before creating evidence.
    bad_provider = invoke_json(
        "-w", str(ws), "run", "--provider", "not-a-provider", "--json", expect=2
    )
    assert bad_provider["ok"] is False
    assert len(invoke_json("-w", str(ws), "runs", "list", "--json")["runs"]) == 1


def test_cli_resume_a_paused_run_executes_pending_work(tmp_path: Path) -> None:
    ws_path = tmp_path / "resume-workspace"
    invoke("-w", str(ws_path), "init", "--json")
    workspace = Workspace(ws_path)
    dataset_store = DatasetStore(workspace)
    bundle = dataset_store.load("synthetic-enterprise", "1.0.0")
    config = RunConfig(
        name="Paused CLI run",
        dataset_id=bundle.manifest.id,
        dataset_version=bundle.manifest.version,
        dataset_sha256=content_sha256(bundle),
        providers=[default_provider_config("local-bm25"), default_provider_config("local-hybrid")],
        k=5,
        query_ids=[bundle.queries[0].id, bundle.queries[1].id, bundle.queries[2].id],
        concurrency=1,
        max_retries=0,
        bootstrap_samples=10,
    )
    with RunStore(workspace) as store:
        record = create_run(store, workspace=workspace, bundle=bundle, config=config)
        # Simulate a run paused before work starts (as after an interrupted
        # session); no items are complete yet.
        store.set_run_status(record.id, "paused", allowed_from={"pending"}, event="test_paused")
        assert store.require_run(record.id).status == "paused"
    resumed = invoke_json("-w", str(ws_path), "runs", "resume", record.id, "--json")
    assert resumed["ok"] is True
    assert resumed["status"] == "completed"
    assert resumed["counts"]["completed"] == 6
    assert resumed["counts"]["pending"] == 0
    with RunStore(workspace) as store:
        assert store.require_run(record.id).status == "completed"
        assert all(item["status"] == "completed" for item in store.items(record.id))
        second_resume = store.require_run(record.id)
        assert second_resume.status == "completed"


def test_cli_cancel_a_pending_run(tmp_path: Path) -> None:
    ws_path = tmp_path / "cancel-workspace"
    invoke("-w", str(ws_path), "init", "--json")
    workspace = Workspace(ws_path)
    bundle = DatasetStore(workspace).load("synthetic-enterprise", "1.0.0")
    config = RunConfig(
        name="Cancelled CLI run",
        dataset_id=bundle.manifest.id,
        dataset_version=bundle.manifest.version,
        dataset_sha256=content_sha256(bundle),
        providers=[default_provider_config("local-bm25")],
        k=5,
        query_ids=[bundle.queries[0].id],
        bootstrap_samples=10,
    )
    with RunStore(workspace) as store:
        record = create_run(store, workspace=workspace, bundle=bundle, config=config)
    cancelled = invoke_json("-w", str(ws_path), "runs", "cancel", record.id, "--json")
    assert cancelled["ok"] is True and cancelled["status"] == "cancelled"
    with RunStore(workspace) as store:
        counts = store.counts(record.id)
        assert counts["cancelled"] == 1 and counts["pending"] == 0
    again = invoke_json("-w", str(ws_path), "runs", "resume", record.id, "--json", expect=2)
    assert again["ok"] is False


def test_cli_version_and_error_exit_codes(tmp_path: Path) -> None:
    version = invoke("--version")
    assert version.output.strip().startswith("copilot-rag-benchmark ")
    ws = tmp_path / "error-workspace"
    invoke("-w", str(ws), "init", "--json")
    invoke("-w", str(ws), "run", "--k", "0", "--json", expect=2)
    # Typer input validation is outside the JSON error envelope and still
    # exits non-zero rather than continuing.
    raw = runner.invoke(app, ["-w", str(ws), "run", "--k", "0", "--json"])
    assert raw.exit_code != 0
    assert (ws / "benchmark.sqlite3").is_file()


def test_run_config_file_invalid_shapes_are_structured_config_errors(tmp_path: Path) -> None:
    ws = tmp_path / "config-validation-workspace"
    invoke("-w", str(ws), "init", "--demo", "--json")
    bundle = DatasetStore(Workspace(ws)).load("synthetic-enterprise", "1.0.0")
    cases = (
        ({"providers": [{"provider": "local-bm25"}], "k": "many"}, "Invalid benchmark config at k"),
        ({"providers": [{"provider": "local-bm25", "execution_mode": "bogus"}]}, "Invalid provider configuration in [[providers]] at execution_mode"),
        ({"providers": [{"provider": "local-bm25", "unexpected": True}]}, "Invalid provider configuration in [[providers]] at unexpected"),
        ({"providers": [{"provider": "local-bm25"}], "mystery_key": 1}, "Unknown top-level config key(s): mystery_key"),
    )
    for raw, match in cases:
        with pytest.raises(ConfigError) as exc_info:
            _run_config_from_file(raw, bundle)
        assert match in exc_info.value.message
    bad_config = tmp_path / "invalid-run.toml"
    bad_config.write_text('name = "bad"\nk = "many"\n[[providers]]\nprovider = "local-bm25"\n', encoding="utf-8")
    result = invoke("-w", str(ws), "run", "--config", str(bad_config), "--json", expect=2)
    assert "Traceback" not in result.stdout + result.stderr
    payload = json.loads(result.stdout)
    assert payload["ok"] is False and payload["error"]["code"] == "CONFIG_ERROR"
    assert "Invalid benchmark config at k" in payload["error"]["message"]


def test_run_config_file_rejects_non_string_provider_key(bundle) -> None:
    for entry in ({"provider": ["local-bm25"]}, {"provider": {"local-bm25": "x"}}):
        with pytest.raises(ConfigError, match="Provider key in config must be a string"):
            _run_config_from_file({"providers": [entry]}, bundle)


def test_runs_retry_failed_creates_and_executes_a_new_subset_run(
    workspace, bundle, config_factory, run_local, monkeypatch
) -> None:
    from copilot_rag_benchmark.providers.local_rag import LocalRetrievalProvider

    query_a, query_b = bundle.queries[0].id, bundle.queries[1].id
    config = config_factory(
        keys=("local-bm25",),
        name="CLI partial failure source",
        query_ids=[query_a, query_b],
        max_retries=0,
        backoff_seconds=0.0,
        bootstrap_samples=5,
    )
    original = LocalRetrievalProvider.execute
    calls: list[str] = []

    def fail_first(self, query, *, limit: int, timeout_seconds: float):
        calls.append(query.id)
        if query.id == query_a:
            raise RuntimeError("transient adapter failure")
        return original(self, query, limit=limit, timeout_seconds=timeout_seconds)

    monkeypatch.setattr(LocalRetrievalProvider, "execute", fail_first)
    source_run = run_local(config=config)["run_id"]
    monkeypatch.setattr(LocalRetrievalProvider, "execute", original)
    before_calls = list(calls)

    retried = invoke_json(
        "-w",
        str(workspace.root),
        "runs",
        "retry-failed",
        source_run,
        "--name",
        "CLI retry of failed query",
        "--json",
    )
    assert retried["ok"] is True
    assert retried["run_id"] != source_run
    assert calls == before_calls  # the failed-source request never re-executed its source run
    with RunStore(workspace) as store:
        retry_record = store.require_run(retried["run_id"])
        source_record = store.require_run(source_run)
        assert retry_record.status == "completed"
        assert retry_record.config.query_ids == [query_a]
        assert retry_record.config.name == "CLI retry of failed query"
        assert f"Retry failed queries from run {source_run}." in (retry_record.config.notes or "")
        assert source_record.status == "completed_with_errors"
        assert source_record.config.query_ids == [query_a, query_b]
        assert store.counts(source_run)["failed"] == 1
        assert store.counts(retried["run_id"]) == {
            "pending": 0,
            "running": 0,
            "completed": 1,
            "failed": 0,
            "cancelled": 0,
            "total": 1,
        }


def test_workspace_integrity_reports_clean_workspace_and_restored_copy(tmp_path) -> None:
    import shutil

    workspace = tmp_path / "source"
    invoke_json("-w", str(workspace), "init", "--demo", "--json")
    report = invoke_json("-w", str(workspace), "integrity", "--json")
    assert report["ok"] is True
    assert report["schema_supported"] is True and report["integrity_check"] == ["ok"]
    assert report["foreign_key_violations"] == 0 and report["table_count"] > 0
    restored = tmp_path / "restored"
    shutil.copytree(workspace, restored)
    restored_report = invoke_json("-w", str(restored), "integrity", "--json")
    assert restored_report["ok"] is True
    assert restored_report["schema_version"] == report["schema_version"]
    restored_datasets = invoke_json("-w", str(restored), "datasets", "list", "--json")
    assert [item["manifest"]["id"] for item in restored_datasets["datasets"]] == ["synthetic-enterprise"]
    with (restored / "benchmark.sqlite3").open("r+b") as handle:
        handle.write(b"not-a-sqlite-database")
    corrupt = invoke_json("-w", str(restored), "integrity", "--json", expect=3)
    assert corrupt["ok"] is False and "SQLite audit failed" in corrupt["error"]


def test_experiment_export_writes_unsigned_lineage_manifest(tmp_path: Path) -> None:
    ws = tmp_path / "lineage-workspace"
    invoke("-w", str(ws), "init", "--json")
    run_result = invoke_json(
        "-w", str(ws), "run", "--provider", "local-bm25", "--k", "5",
        "--name", "CLI lineage run", "--json",
    )
    target = tmp_path / "lineage.json"
    receipt = invoke_json(
        "-w", str(ws), "experiment-export", run_result["run_id"], run_result["run_id"],
        "--output", str(target), "--json",
    )
    assert receipt["ok"] is True and receipt["signed"] is False
    assert receipt["run_ids"] == [run_result["run_id"]]
    manifest = json.loads(target.read_text(encoding="utf-8"))
    assert manifest["manifest_sha256"] == receipt["manifest_sha256"]
    assert manifest["runs"][0]["run_id"] == run_result["run_id"]
    assert manifest["signature"]["signed"] is False
    assert manifest["excluded"] and target.stat().st_size == receipt["bytes"]


def test_strict_gate_refuses_decision_with_one_bootstrap_draw(tmp_path: Path) -> None:
    ws = tmp_path / "one-draw-workspace"
    invoke("-w", str(ws), "init", "--json")
    config_path = ws / "config.toml"
    config_path.write_text(
        config_path.read_text(encoding="utf-8").replace("bootstrap_samples = 1000", "bootstrap_samples = 1"),
        encoding="utf-8",
    )
    run = invoke_json(
        "-w", str(ws), "run", "--provider", "local-bm25", "--k", "5", "--json"
    )
    run_id = run["run_id"]
    gated = invoke_json(
        "-w", str(ws), "compare", run_id, "local-bm25", run_id, "local-bm25",
        "--metric", "ndcg@5", "--gate-metric", "ndcg@5",
        "--require-gate-evidence", "--json", expect=5,
    )
    gate = gated["regression_gate"]
    assert gated["ok"] is False
    assert gate["decision"] == "insufficient_evidence"
    assert gate["regressed"] is False
    assert gate["effective_bootstrap_samples"] == 1
    assert gate["required_bootstrap_samples"] == 100
    # A strict no-evidence refusal is distinct from a measured regression.
    assert gated["ok"] is False


def test_boolean_flags_work_when_deprecation_warnings_are_errors(tmp_path: Path) -> None:
    import subprocess
    import sys

    script = '''
import json, tempfile
from typer.testing import CliRunner
from copilot_rag_benchmark.cli import app
runner = CliRunner()
version = runner.invoke(app, ["--version"])
assert version.exit_code == 0 and version.output.startswith("copilot-rag-benchmark ")
workspace = tempfile.mkdtemp()
demo = runner.invoke(app, ["-w", workspace, "init", "--demo", "--json"])
assert demo.exit_code == 0 and json.loads(demo.output)["demo_created"] is True
no_demo = runner.invoke(app, ["-w", workspace, "init", "--no-demo", "--json"])
assert no_demo.exit_code == 0 and json.loads(no_demo.output)["ok"] is True
'''
    completed = subprocess.run(
        [sys.executable, "-W", "error::DeprecationWarning", "-c", script],
        capture_output=True, text=True, timeout=30,
    )
    assert completed.returncode == 0, completed.stderr[-2000:]
