"""Headless CLI for CI and local workflows.

Commands never print credential values. JSON output is available for automation;
structured errors carry stable codes and non-zero exit statuses.
"""

from __future__ import annotations

import json
import math
import os
import platform
import sys
import time
from collections.abc import Iterator
from contextlib import contextmanager
from importlib.util import find_spec
from pathlib import Path
from typing import Any

import typer
from pydantic import ValidationError

from . import __version__
from .analysis import build_run_detail, compare_runs, get_run_context, regression_gate
from .answer_evaluation import evaluate_answers_for_run, load_answer_artifact_document
from .auth import login_with_pkce, save_tokens_to_keyring, scopes_for
from .ci_formats import gate_sarif_text, render_gate_junit
from .config import default_workspace, load_toml
from .datasets import (
    DatasetStore,
    ValidationReport,
    content_sha256,
    validate_bundle,
)
from .errors import (
    BenchmarkError,
    ConfigError,
    DatasetValidationError,
    NotFoundError,
    RunStateError,
)
from .evaluation_workflow import build_evaluation_workflow
from .experiment_manifest import (
    build_experiment_manifest,
    verify_experiment_manifest,
)
from .extractive_answers import generate_extractive_answers_for_run
from .index_attestation import sign_index_snapshot, verify_index_snapshot_signature
from .judge_calibration import (
    build_calibration_template,
    score_annotator_agreement,
    score_calibration,
)
from .judge_ensemble import summarize_judge_ensemble
from .judge_overrides import judge_override_report, record_judge_override
from .llm_answer_generation import LLMGenerationConfig, generate_llm_answers_for_run
from .llm_judge import JudgeModelConfig, judge_answers_for_run
from .models import DatasetBundle, ProviderConfig, RunConfig
from .providers import (
    default_provider_config,
    load_provider_plugins,
    provider_definitions,
)
from .providers.registry import _DEFINITIONS
from .reporting import (
    SUPPORTED_REPORT_FORMATS,
    attach_evaluation_supplement,
    iter_csv_report,
    iter_html_report,
    iter_json_report,
    iter_markdown_report,
    render_report,
)
from .reviews import (
    build_review_queue,
    record_annotation_review,
    review_history,
)
from .runner import (
    cancel_run,
    create_retry_failed_run,
    create_run,
    execute_run,
    pause_run,
    preflight_config,
)
from .store import RunStore
from .util import atomic_write_text, atomic_write_text_chunks
from .workspace import Workspace, bootstrap_workspace
from .workspace_backup import backup_workspace, restore_workspace
from .workspace_encryption import decrypt_workspace_backup, encrypt_workspace_backup

EXIT_OK = 0
EXIT_ERROR = 1
EXIT_USAGE_OR_CONFIG = 2
EXIT_INVALID_DATA = 3
EXIT_BENCHMARK_FAILURES = 4
EXIT_REGRESSION = 5

app = typer.Typer(
    name="copilot-rag-benchmark",
    help="Local-first, reproducible evaluation for Microsoft 365 retrieval and custom RAG.",
    no_args_is_help=False,
    invoke_without_command=True,
    pretty_exceptions_enable=False,
    add_completion=False,
)
providers_app = typer.Typer(help="Inspect built-in retrieval providers.")
datasets_app = typer.Typer(help="Create, validate, import, and export benchmark datasets.")
runs_app = typer.Typer(help="Inspect and control checkpointed benchmark runs.")
auth_app = typer.Typer(help="Delegated Microsoft sign-in helpers.")
answers_app = typer.Typer(
    help="Evaluate imported grounded-answer artifacts (experimental deterministic checks)."
)
app.add_typer(providers_app, name="providers")
app.add_typer(datasets_app, name="datasets")
app.add_typer(runs_app, name="runs")
app.add_typer(auth_app, name="auth")
app.add_typer(answers_app, name="answers")


def _json_out(payload: Any) -> None:
    typer.echo(json.dumps(payload, ensure_ascii=False, indent=2, default=str))


@contextmanager
def _errors(json_output: bool = False, *, exit_code: int = EXIT_USAGE_OR_CONFIG) -> Iterator[None]:
    try:
        yield
    except typer.Exit:
        raise
    except DatasetValidationError as exc:
        if json_output:
            _json_out({"ok": False, "error": exc.to_dict(), "issues": getattr(exc, "issues", [])})
        else:
            typer.secho(f"Error [{exc.code}]: {exc.message}", fg=typer.colors.RED, err=True)
            for issue in getattr(exc, "issues", [])[:12]:
                if isinstance(issue, dict):
                    typer.echo(
                        f"  - {issue.get('severity', 'error')} {issue.get('code', '')}: {issue.get('message', '')}",
                        err=True,
                    )
        raise typer.Exit(code=EXIT_INVALID_DATA) from exc
    except BenchmarkError as exc:
        if json_output:
            _json_out({"ok": False, "error": exc.to_dict()})
        else:
            typer.secho(f"Error [{exc.code}]: {exc.message}", fg=typer.colors.RED, err=True)
        raise typer.Exit(code=exit_code) from exc


@app.callback()
def root_callback(
    ctx: typer.Context,
    workspace: Path | None = typer.Option(
        None,
        "--workspace",
        "-w",
        envvar="COPILOT_RAG_BENCHMARK_HOME",
        help="Workspace directory. Defaults to ./.copilot-rag-benchmark.",
    ),
    version: bool = typer.Option(
        False, "--version", is_flag=True, help="Print version and exit.", is_eager=True
    ),
) -> None:
    if version:
        typer.echo(f"copilot-rag-benchmark {__version__}")
        raise typer.Exit(code=EXIT_OK)
    if ctx.invoked_subcommand is None:
        typer.echo(ctx.get_help())
        raise typer.Exit(code=EXIT_OK)
    ctx.obj = {"workspace": default_workspace(workspace), "explicit_workspace": workspace}


def _ctx_workspace(ctx: typer.Context) -> Path:
    return Path(ctx.obj["workspace"])


def _open_workspace(ctx: typer.Context) -> Workspace:
    workspace = Workspace(_ctx_workspace(ctx))
    return workspace.require_initialized()


def _namespace(ctx: typer.Context) -> str:
    return (ctx.invoked_subcommand or "command").replace("-", "_")


@app.command("init")
def init_command(
    ctx: typer.Context,
    demo: bool = typer.Option(
        True, "--demo/--no-demo", is_flag=True, help="Seed the deterministic synthetic enterprise dataset."
    ),
    seed: int = typer.Option(20260717, "--seed", help="Seed for the synthetic demo dataset."),
    json_output: bool = typer.Option(False, "--json", is_flag=True, help="Emit machine-readable JSON."),
) -> None:
    """Create a local workspace and optionally seed the synthetic dataset."""

    with _errors(json_output):
        workspace = Workspace(_ctx_workspace(ctx))
        payload = bootstrap_workspace(workspace, seed_demo=demo, seed=seed)
        if json_output:
            _json_out(payload)
        else:
            typer.echo(f"Workspace ready: {workspace.root}")
            if demo:
                typer.echo(f"Synthetic dataset ready: {payload['demo_dataset']} (not enterprise evidence)")
            typer.echo("Next: copilot-rag-benchmark run --dataset synthetic-enterprise --k 5")


@providers_app.command("list")
def providers_list(
    json_output: bool = typer.Option(False, "--json", is_flag=True, help="Emit machine-readable JSON."),
) -> None:
    """List available providers, capabilities, requirements, and verification status."""

    with _errors(json_output):
        definitions = provider_definitions()
        if json_output:
            _json_out({"ok": True, "providers": definitions})
            return
        typer.echo(f"{'KEY':24} {'MODE':24} {'RUNNABLE':10} {'LIVE VERIFIED':14} NAME")
        for item in definitions:
            mode = "/".join(item["execution_modes"])
            runnable = "local" if item["runnable_now"] else "needs setup"
            live = "yes" if item["live_verified"] else "no"
            typer.echo(f"{item['key']:24} {mode:24} {runnable:10} {live:14} {item['name']}")
        typer.echo("")
        typer.echo(
            "Microsoft live adapters are not live-tenant verified. Fixtures validate normalization; they are not vendor performance evidence."
        )


@providers_app.command("show")
def providers_show(
    key: str = typer.Argument(..., help="Provider key."),
    json_output: bool = typer.Option(False, "--json", is_flag=True, help="Emit machine-readable JSON."),
) -> None:
    """Show one provider's capabilities, limits, auth, and cost notes."""

    with _errors(json_output):
        definitions = provider_definitions()
        definition = next((item for item in definitions if item["key"] == key), None)
        if definition is None:
            raise ConfigError(
                f"Unknown provider '{key}'. Available: {', '.join(item['key'] for item in definitions)}"
            )
        if json_output:
            _json_out({"ok": True, "provider": definition})
            return
        typer.echo(f"{definition['name']} ({key})")
        typer.echo(definition["short_description"])
        typer.echo(f"Execution modes: {', '.join(definition['execution_modes'])}")
        typer.echo(f"Live tenant verified: {'yes' if definition['live_verified'] else 'no'}")
        typer.echo(f"Requires: {definition['requires']}")
        typer.echo(f"Cost: {definition['cost_summary']}")
        typer.echo("Limits:")
        for limit in definition["limits"]:
            typer.echo(f"  - {limit}")
        typer.echo(f"Docs: {definition['docs_url']}")


def _print_validation(report: ValidationReport) -> None:
    typer.echo(
        f"Validation: {'PASS' if report.valid else 'FAIL'} "
        f"({report.issue_counts.get('error', 0)} errors, {report.issue_counts.get('warning', 0)} warnings, "
        f"{report.issue_counts.get('info', 0)} info)"
    )
    for issue in report.issues:
        prefix = f"[{issue.record_id}] " if issue.record_id else ""
        typer.echo(f"  {issue.severity.upper():7} {issue.code:32} {prefix}{issue.message}")


@datasets_app.command("list")
def datasets_list(
    ctx: typer.Context,
    json_output: bool = typer.Option(False, "--json", is_flag=True, help="Emit machine-readable JSON."),
) -> None:
    """List locally stored datasets and basic statistics."""

    with _errors(json_output):
        workspace = _open_workspace(ctx)
        summaries = DatasetStore(workspace).list_summaries()
        if json_output:
            _json_out({"ok": True, "datasets": summaries})
            return
        if not summaries:
            typer.echo("No datasets. Run 'init --demo' or 'datasets generate'.")
            return
        for summary in summaries:
            manifest, stats = summary["manifest"], summary["stats"]
            label = "SYNTHETIC" if manifest["synthetic"] else "dataset"
            typer.echo(
                f"{manifest['id']}@{manifest['version']}  [{label}]  {manifest['name']} — "
                f"{stats['documents']} docs, {stats['queries']} queries, {stats['judgments']} judgments"
            )


@datasets_app.command("history")
def datasets_history(
    ctx: typer.Context,
    dataset_id: str = typer.Argument(..., help="Dataset identifier."),
    version: str | None = typer.Option(None, "--version", help="Dataset version (defaults to current)."),
    json_output: bool = typer.Option(False, "--json", is_flag=True, help="Emit machine-readable JSON."),
) -> None:
    """List archived prior revisions for a dataset version."""

    with _errors(json_output):
        workspace = _open_workspace(ctx)
        store = DatasetStore(workspace)
        current = store.resolve_manifest(dataset_id, version)
        revisions = store.list_history(dataset_id, current.version)
        payload = {
            "ok": True,
            "dataset_id": current.id,
            "version": current.version,
            "current_sha256": current.content_sha256,
            "revisions": [item.model_dump(mode="json") for item in revisions],
        }
        if json_output:
            _json_out(payload)
            return
        if not revisions:
            typer.echo(
                f"No archived revisions for {current.id}@{current.version}. "
                f"Current content: {current.content_sha256 or 'unknown'}"
            )
            return
        typer.echo(f"Archived revisions for {current.id}@{current.version} (oldest first):")
        for revision in revisions:
            typer.echo(f"  {revision.content_sha256}  created {revision.created_at}")


def _load_review_bundle(ctx: typer.Context, dataset_id: str, version: str | None) -> tuple[Workspace, DatasetBundle]:
    workspace = _open_workspace(ctx)
    bundle = DatasetStore(workspace).load(dataset_id, version)
    return workspace, bundle


@datasets_app.command("review-queue")
def datasets_review_queue(
    ctx: typer.Context,
    dataset_id: str = typer.Argument(..., help="Dataset identifier."),
    version: str | None = typer.Option(None, "--version", help="Dataset version (defaults to current)."),
    include_resolved: bool = typer.Option(False, "--include-resolved", help="Include accepted/edited/rejected targets."),
    json_output: bool = typer.Option(False, "--json", is_flag=True, help="Emit machine-readable JSON."),
) -> None:
    """List synthetic/generated targets awaiting human acceptance, edit or rejection."""

    with _errors(json_output):
        workspace, bundle = _load_review_bundle(ctx, dataset_id, version)
        with RunStore(workspace) as store:
            payload = build_review_queue(store, bundle, include_resolved=include_resolved)
        if json_output:
            _json_out(payload)
            return
        typer.echo(
            f"Review queue {payload['dataset_id']}@{payload['version']}: "
            f"{payload['counts']['pending']} pending, {payload['counts']['resolved']} resolved, "
            f"{payload['counts']['rejected']} rejected"
        )
        for item in payload["pending"]:
            target = item["query_id"] + (f" / {item['document_id']}" if item["document_id"] else "")
            typer.echo(f"  PENDING {item['target_type']:8} {target}")
        for item in payload["resolved"]:
            target = item["query_id"] + (f" / {item['document_id']}" if item["document_id"] else "")
            typer.echo(f"  {item['status'].upper():8} {item['target_type']:8} {target}")


@datasets_app.command("review-record")
def datasets_review_record(
    ctx: typer.Context,
    dataset_id: str = typer.Argument(..., help="Dataset identifier."),
    version: str | None = typer.Option(None, "--version", help="Dataset version (defaults to current)."),
    target_type: str = typer.Option(..., "--type", help="query or judgment."),
    query_id: str = typer.Option(..., "--query-id", help="Target query identifier."),
    document_id: str | None = typer.Option(None, "--document-id", help="Target document for a judgment."),
    action: str = typer.Option(..., "--action", help="accept, edit or reject."),
    reviewer: str = typer.Option(..., "--reviewer", help="Reviewer identifier."),
    note: str = typer.Option("", "--note", help="Review rationale (required for edit/reject)."),
    after_json: str | None = typer.Option(None, "--after-json", help="JSON patch of corrected fields for edit."),
    json_output: bool = typer.Option(False, "--json", is_flag=True, help="Emit machine-readable JSON."),
) -> None:
    """Append an immutable human decision over a frozen dataset target."""

    with _errors(json_output):
        workspace, bundle = _load_review_bundle(ctx, dataset_id, version)
        after: dict[str, Any] | None = None
        if after_json is not None:
            try:
                decoded = json.loads(after_json)
            except json.JSONDecodeError as exc:
                raise ConfigError(f"--after-json is not valid JSON: {exc.msg}") from exc
            if not isinstance(decoded, dict):
                raise ConfigError("--after-json must decode to a JSON object.")
            after = decoded
        with RunStore(workspace) as store:
            review = record_annotation_review(
                store,
                bundle,
                target_type=target_type,
                query_id=query_id,
                document_id=document_id,
                action=action,
                reviewer=reviewer,
                note=note,
                after=after,
            )
        payload = {"ok": True, "review": review.model_dump(mode="json")}
        if json_output:
            _json_out(payload)
            return
        typer.echo(
            f"Recorded {review.action} for {review.target_type} {review.query_id}"
            + (f" / {review.document_id}" if review.document_id else "")
            + f" by {review.reviewer} ({review.id})"
        )


@datasets_app.command("review-history")
def datasets_review_history(
    ctx: typer.Context,
    dataset_id: str = typer.Argument(..., help="Dataset identifier."),
    version: str | None = typer.Option(None, "--version", help="Dataset version (defaults to current)."),
    json_output: bool = typer.Option(False, "--json", is_flag=True, help="Emit machine-readable JSON."),
) -> None:
    """List the append-only human review ledger for a dataset version."""

    with _errors(json_output):
        workspace, bundle = _load_review_bundle(ctx, dataset_id, version)
        with RunStore(workspace) as store:
            reviews = review_history(store, bundle)
        payload = {
            "ok": True,
            "dataset_id": bundle.manifest.id,
            "version": bundle.manifest.version,
            "reviews": [review.model_dump(mode="json") for review in reviews],
        }
        if json_output:
            _json_out(payload)
            return
        if not reviews:
            typer.echo(f"No human review records for {bundle.manifest.id}@{bundle.manifest.version}.")
            return
        for review in reviews:
            target = review.query_id + (f" / {review.document_id}" if review.document_id else "")
            typer.echo(f"{review.created_at.isoformat()} {review.action:7} {review.target_type:8} {target} — {review.reviewer}")


@datasets_app.command("generate")
def datasets_generate(
    ctx: typer.Context,
    seed: int = typer.Option(
        20260717, "--seed", help="Generator seed (fixed seeds give identical datasets)."
    ),
    dataset_id: str = typer.Option("synthetic-enterprise", "--id", help="Dataset identifier."),
    version: str = typer.Option("1.0.0", "--version", help="Dataset version."),
    replace: bool = typer.Option(
        False, "--replace", is_flag=True, help="Replace an existing version (explicit)."
    ),
    include_advanced: bool = typer.Option(
        False,
        "--advanced",
        help="Include adversarial-injection, effective-date, unanswerable and counterfactual-pair scenarios.",
    ),
    json_output: bool = typer.Option(False, "--json", is_flag=True, help="Emit machine-readable JSON."),
) -> None:
    """Generate the deterministic synthetic enterprise retrieval suite."""

    with _errors(json_output):
        workspace = _open_workspace(ctx)
        from .synthetic import generate_synthetic_dataset

        bundle = generate_synthetic_dataset(
            seed=seed,
            dataset_id=dataset_id,
            version=version,
            include_advanced=include_advanced,
        )
        report = validate_bundle(bundle)
        if not report.valid:
            raise DatasetValidationError(
                "Generated dataset failed validation.", issues=[i.model_dump() for i in report.issues]
            )
        manifest = DatasetStore(workspace).save(bundle, replace=replace)
        payload = {
            "ok": True,
            "dataset": f"{manifest.id}@{manifest.version}",
            "synthetic": True,
            "seed": seed,
            "documents": len(bundle.documents),
            "queries": len(bundle.queries),
            "judgments": len(bundle.judgments),
            "content_sha256": manifest.content_sha256,
            "warning": "Synthetic data is not evidence of real enterprise or vendor performance.",
        }
        if json_output:
            _json_out(payload)
        else:
            typer.echo(
                f"Generated synthetic dataset {manifest.id}@{manifest.version}: {len(bundle.documents)} docs, {len(bundle.queries)} queries."
            )
            typer.echo("Synthetic data validates machinery; it is not enterprise performance evidence.")


@datasets_app.command("import")
def datasets_import(
    ctx: typer.Context,
    source: str = typer.Argument(
        ..., help="Canonical dir, BEIR dir, combined JSON/JSONL, CSV dir, or Parquet dir."
    ),
    dataset_id: str | None = typer.Option(None, "--id", help="Dataset identifier (defaults to file stem)."),
    version: str = typer.Option("1.0.0", "--version", help="Dataset version."),
    name: str | None = typer.Option(None, "--name", help="Display name."),
    replace: bool = typer.Option(
        False, "--replace", is_flag=True, help="Replace an existing version (explicit)."
    ),
    json_output: bool = typer.Option(False, "--json", is_flag=True, help="Emit machine-readable JSON."),
) -> None:
    """Import JSON, JSONL, CSV, Parquet, BEIR, or TREC-style qrels qrels."""

    with _errors(json_output):
        workspace = _open_workspace(ctx)
        guessed_id = dataset_id or Path(source).stem or "imported"
        from .datasets import load_any_dataset

        bundle = load_any_dataset(source, dataset_id=guessed_id, version=version, name=name)
        report = validate_bundle(bundle)
        if not report.valid:
            raise DatasetValidationError(
                "Imported dataset failed validation.", issues=[issue.model_dump() for issue in report.issues]
            )
        manifest = DatasetStore(workspace).save(bundle, replace=replace)
        payload = {
            "ok": True,
            "dataset": f"{manifest.id}@{manifest.version}",
            "documents": len(bundle.documents),
            "queries": len(bundle.queries),
            "judgments": len(bundle.judgments),
            "synthetic": manifest.synthetic,
        }
        if json_output:
            _json_out(payload)
        else:
            typer.echo(
                f"Imported {manifest.id}@{manifest.version}: {len(bundle.documents)} docs, {len(bundle.queries)} queries, {len(bundle.judgments)} judgments."
            )


@datasets_app.command("validate")
def datasets_validate(
    ctx: typer.Context,
    dataset_id: str | None = typer.Argument(None, help="Dataset id. Omit to validate all stored datasets."),
    version: str | None = typer.Option(None, "--version", help="Dataset version."),
    json_output: bool = typer.Option(False, "--json", is_flag=True, help="Emit machine-readable JSON."),
) -> None:
    """Validate dataset integrity, qrels, checksums, and ACL consistency."""

    with _errors(json_output, exit_code=EXIT_INVALID_DATA):
        workspace = _open_workspace(ctx)
        store = DatasetStore(workspace)
        reports: list[tuple[str, ValidationReport]] = []
        if dataset_id:
            manifest = store.resolve_manifest(dataset_id, version)
            reports.append(
                (f"{manifest.id}@{manifest.version}", store.validate(dataset_id, manifest.version))
            )
        else:
            for summary in store.list_summaries():
                manifest = summary["manifest"]
                reports.append(
                    (
                        f"{manifest['id']}@{manifest['version']}",
                        store.validate(manifest["id"], manifest["version"]),
                    )
                )
            if not reports:
                typer.echo("No datasets to validate.")
                return
        valid = all(report.valid for _, report in reports)
        if json_output:
            _json_out(
                {
                    "ok": valid,
                    "valid": valid,
                    "reports": [
                        {"dataset": label, **report.model_dump(mode="json")} for label, report in reports
                    ],
                }
            )
        else:
            for label, report in reports:
                typer.echo(f"\n{label}")
                _print_validation(report)
        if not valid:
            raise typer.Exit(code=EXIT_INVALID_DATA)


@datasets_app.command("export")
def datasets_export(
    ctx: typer.Context,
    dataset_id: str = typer.Argument(...),
    format_name: str = typer.Option("beir", "--format", help="json, jsonl, beir, csv, or parquet."),
    output: Path = typer.Option(..., "--output", "-o", help="Output directory."),
    version: str | None = typer.Option(None, "--version", help="Dataset version."),
    json_output: bool = typer.Option(False, "--json", is_flag=True, help="Emit machine-readable JSON."),
) -> None:
    """Export a dataset in a portable format."""

    with _errors(json_output):
        workspace = _open_workspace(ctx)
        normalized = format_name.lower()
        if normalized not in {"json", "jsonl", "beir", "csv", "parquet"}:
            raise ConfigError("format_name must be json, jsonl, beir, csv, or parquet")
        result = DatasetStore(workspace).export(dataset_id, version, normalized, output)  # type: ignore[arg-type]
        payload = {"ok": True, **result}
        if json_output:
            _json_out(payload)
        else:
            typer.echo(
                f"Exported {result['dataset_id']}@{result['version']} as {result['format']} to {result['output']}"
            )
            for file in result["files"]:
                typer.echo(f"  {file}")


def _default_run_providers(provider_keys: list[str], digest: str) -> list[ProviderConfig]:
    configs: list[ProviderConfig] = []
    for key in provider_keys:
        config = default_provider_config(key)
        if config.execution_mode == "local":
            config = config.model_copy(update={"corpus_binding": digest, "indexing_status": "complete"})
        else:
            config = config.model_copy(update={"indexing_status": "unknown"})
        configs.append(config)
    return configs


_RUN_CONFIG_TOP_LEVEL_KEYS = frozenset(
    {
        "dataset", "dataset_id", "dataset_version", "providers", "name", "k", "metrics",
        "query_ids", "relevance_threshold", "unjudged_relevance", "concurrency", "max_retries",
        "backoff_seconds", "timeout_seconds", "seed", "bootstrap_samples",
        "store_raw_responses", "notes",
    }
)


def _config_validation_message(prefix: str, exc: ValidationError) -> str:
    first = exc.errors()[0]
    location = ".".join(str(part) for part in first.get("loc", ())) or "<root>"
    return f"{prefix} at {location}: {first.get('msg', 'invalid')}"


def _run_config_from_file(raw: dict[str, Any], bundle: DatasetBundle) -> RunConfig:
    load_provider_plugins()
    dataset_sha = content_sha256(bundle)
    unknown_top_level = sorted(set(raw) - _RUN_CONFIG_TOP_LEVEL_KEYS)
    if unknown_top_level:
        raise ConfigError(
            "Unknown top-level config key(s): " + ", ".join(unknown_top_level)
        )
    provider_entries = raw.get("providers")
    if not isinstance(provider_entries, list) or not provider_entries:
        raise ConfigError("Config file must contain at least one [[providers]] entry.")
    providers: list[ProviderConfig] = []
    for entry in provider_entries:
        if not isinstance(entry, dict):
            raise ConfigError("Each [[providers]] entry must be a table.")
        key = entry.get("provider")
        if not isinstance(key, str):
            raise ConfigError("Provider key in config must be a string.")
        if key not in _DEFINITIONS:
            raise ConfigError(f"Unknown provider key in config: {key!r}")
        data = dict(entry)
        data.setdefault("id", key)
        data.setdefault("name", _DEFINITIONS[key]["name"])
        if "execution_mode" not in data:
            definition = _DEFINITIONS[key]
            data["execution_mode"] = definition.get(
                "default_execution_mode", "local" if definition["execution_modes"] == ["local"] else "live"
            )
        if data["execution_mode"] == "local":
            data.setdefault("indexing_status", "complete")
            data.setdefault("corpus_binding", dataset_sha)
        try:
            providers.append(ProviderConfig.model_validate(data))
        except ValidationError as exc:
            raise ConfigError(
                _config_validation_message("Invalid provider configuration in [[providers]]", exc)
            ) from exc
    dataset_id = str(raw.get("dataset") or raw.get("dataset_id") or bundle.manifest.id)
    dataset_version = str(raw.get("dataset_version") or bundle.manifest.version)
    if dataset_id != bundle.manifest.id or dataset_version != bundle.manifest.version:
        raise ConfigError("Config dataset identifiers do not match the dataset being run.")
    payload: dict[str, Any] = {
        "name": raw.get("name", f"{bundle.manifest.name} benchmark"),
        "dataset_id": bundle.manifest.id,
        "dataset_version": bundle.manifest.version,
        "dataset_sha256": dataset_sha,
        "providers": [provider.model_dump(mode="json") for provider in providers],
    }
    for field in (
        "k",
        "metrics",
        "query_ids",
        "relevance_threshold",
        "unjudged_relevance",
        "concurrency",
        "max_retries",
        "backoff_seconds",
        "timeout_seconds",
        "seed",
        "bootstrap_samples",
        "store_raw_responses",
        "notes",
    ):
        if field in raw:
            payload[field] = raw[field]
    try:
        return RunConfig.model_validate(payload)
    except ValidationError as exc:
        raise ConfigError(_config_validation_message("Invalid benchmark config", exc)) from exc


def _progress_printer(json_output: bool):
    last = [0.0]

    def callback(progress: dict[str, Any]) -> None:
        if json_output or not sys.stdout.isatty():
            return
        now = time.monotonic()
        if now - last[0] < 0.25 and progress.get("status") == "running":
            return
        last[0] = now
        counts = progress["counts"]
        typer.echo(
            f"\rProgress: {counts['completed'] + counts['failed']}/{counts['total']} · "
            f"running {counts['running']} · failed {counts['failed']} · {progress['status']}",
            nl=False,
        )

    return callback


def _execute_and_report(
    ctx: typer.Context,
    *,
    record_id: str,
    preflight: dict[str, Any] | None,
    json_output: bool,
    allow_partial: bool,
) -> None:
    workspace = _open_workspace(ctx)
    with RunStore(workspace) as store:
        result = execute_run(
            store=store,
            workspace=workspace,
            run_id=record_id,
            on_progress=_progress_printer(json_output),
            interrupt_pauses=True,
        )
        detail = build_run_detail(store, workspace, record_id, include_queries=False)
    if not json_output and sys.stdout.isatty():
        typer.echo("")
    if json_output:
        _json_out({"ok": result["status"] not in {"failed"}, **result, "preflight": preflight})
    else:
        typer.echo(f"Run {result['run_id']} finished with status: {result['status']}")
        for provider in detail["providers"]:
            metric = provider["metrics"].get(f"ndcg@{detail['run']['config']['k']}", {})
            value = metric.get("value")
            typer.echo(
                f"  {provider['name']}: completed {provider['queries_completed']}/{provider['queries_attempted']}, "
                f"nDCG@{detail['run']['config']['k']} {value:.3f}"
                if value is not None
                else f"  {provider['name']}: completed {provider['queries_completed']}/{provider['queries_attempted']}, nDCG unavailable"
            )
        typer.echo(f"Next: copilot-rag-benchmark runs show {result['run_id']}")
    if result["status"] == "failed" or (result["status"] == "completed_with_errors" and not allow_partial):
        raise typer.Exit(code=EXIT_BENCHMARK_FAILURES)


@app.command("run")
def run_command(
    ctx: typer.Context,
    dataset: str | None = typer.Option(
        None, "--dataset", help="Dataset id (defaults to synthetic-enterprise)."
    ),
    version: str | None = typer.Option(None, "--version", help="Dataset version."),
    provider: list[str] | None = typer.Option(
        None, "--provider", help="Built-in provider key; repeat to choose multiple."
    ),
    name: str | None = typer.Option(None, "--name", help="Run name."),
    k: int | None = typer.Option(None, "--k", min=1, max=1000, help="Top-K."),
    concurrency: int | None = typer.Option(None, "--concurrency", min=1, max=32),
    config_file: Path | None = typer.Option(None, "--config", help="TOML benchmark configuration."),
    allow_partial: bool = typer.Option(
        False,
        "--allow-partial",
        is_flag=True,
        help="Exit 0 when some queries fail but results were checkpointed.",
    ),
    json_output: bool = typer.Option(False, "--json", is_flag=True, help="Emit machine-readable JSON."),
) -> None:
    """Create and execute a local benchmark with checkpointed results."""

    with _errors(json_output, exit_code=EXIT_USAGE_OR_CONFIG):
        workspace = _open_workspace(ctx)
        dataset_store = DatasetStore(workspace)
        if config_file is not None:
            raw = load_toml(config_file)
            dataset_id = str(raw.get("dataset") or raw.get("dataset_id") or dataset or "synthetic-enterprise")
            dataset_version = raw.get("dataset_version") or version
            bundle = dataset_store.load(dataset_id, dataset_version)
            config = _run_config_from_file(raw, bundle)
            if name:
                config = config.model_copy(update={"name": name})
            if k is not None:
                config = config.model_copy(update={"k": k})
            if concurrency is not None:
                config = config.model_copy(update={"concurrency": concurrency})
        else:
            dataset_id = dataset or "synthetic-enterprise"
            bundle = dataset_store.load(dataset_id, version)
            dataset_sha = content_sha256(bundle)
            keys = provider or ["local-bm25", "local-hybrid", "local-hybrid-rerank"]
            workspace_config = workspace.config()
            providers = _default_run_providers(keys, dataset_sha)
            config = RunConfig(
                name=name or f"{bundle.manifest.name} · {time.strftime('%Y-%m-%d %H:%M')}",
                dataset_id=bundle.manifest.id,
                dataset_version=bundle.manifest.version,
                dataset_sha256=dataset_sha,
                providers=providers,
                k=k if k is not None else workspace_config.defaults.k,
                concurrency=concurrency if concurrency is not None else workspace_config.defaults.concurrency,
                max_retries=workspace_config.defaults.max_retries,
                bootstrap_samples=workspace_config.defaults.bootstrap_samples,
                store_raw_responses=workspace_config.privacy.store_raw_responses,
            )
        preflight = preflight_config(config, workspace=workspace, bundle=bundle)
        if not preflight["can_run"]:
            if json_output:
                _json_out(
                    {
                        "ok": False,
                        "error": {"code": "CONFIG_ERROR", "message": " ".join(preflight["blocking_reasons"])},
                        "preflight": preflight,
                    }
                )
            else:
                typer.secho("Benchmark cannot run as configured:", fg=typer.colors.RED, err=True)
                for reason in preflight["blocking_reasons"]:
                    typer.echo(f"  - {reason}", err=True)
            raise typer.Exit(code=EXIT_USAGE_OR_CONFIG)
        with RunStore(workspace) as store:
            record = create_run(store, workspace=workspace, bundle=bundle, config=config)
        if not json_output:
            typer.echo(f"Created {record.id}: {record.config.name}")
            typer.echo(
                f"Dataset {bundle.manifest.id}@{bundle.manifest.version} · {preflight['query_count']} queries × "
                f"{preflight['provider_count']} providers · k={config.k} · comparability {preflight['comparability']['status']}"
            )
            if preflight["comparability"]["status"] != "comparable":
                typer.secho(
                    "Comparability limitation — provider rankings will be withheld. See the report's comparability checks.",
                    fg=typer.colors.YELLOW,
                )
        _execute_and_report(
            ctx,
            record_id=record.id,
            preflight=preflight,
            json_output=json_output,
            allow_partial=allow_partial,
        )


@runs_app.command("list")
def runs_list(
    ctx: typer.Context,
    json_output: bool = typer.Option(False, "--json", is_flag=True, help="Emit machine-readable JSON."),
) -> None:
    """List benchmark runs from newest to oldest."""

    with _errors(json_output):
        workspace = _open_workspace(ctx)
        with RunStore(workspace) as store:
            runs = store.list_runs()
            for run in runs:
                manifest = DatasetStore(workspace).resolve_manifest(run["dataset_id"], run["dataset_version"])
                run["synthetic"] = manifest.synthetic
        if json_output:
            _json_out({"ok": True, "runs": runs})
            return
        if not runs:
            typer.echo("No runs yet.")
            return
        for run in runs:
            typer.echo(
                f"{run['id']}  {run['status']:21} {run['completed_items']}/{run['total_items']} calls  "
                f"k={run['k']}  {run['name']}"
            )


@runs_app.command("show")
def runs_show(
    ctx: typer.Context,
    run_id: str = typer.Argument(...),
    json_output: bool = typer.Option(False, "--json", is_flag=True, help="Emit machine-readable JSON."),
) -> None:
    """Show comparability, metrics, latency, throughput, and cost for a run."""

    with _errors(json_output):
        workspace = _open_workspace(ctx)
        with RunStore(workspace) as store:
            detail = build_run_detail(store, workspace, run_id, include_queries=False)
        if json_output:
            _json_out({"ok": True, **detail})
            return
        run = detail["run"]
        typer.echo(f"{run['name']} ({run['id']}) — {run['status']}")
        typer.echo(
            f"Dataset {detail['dataset']['manifest']['id']}@{detail['dataset']['manifest']['version']} · k={run['config']['k']} · "
            f"comparability {detail['comparability']['status']} · rankings {'allowed' if detail['comparability']['rankings_allowed'] else 'withheld'}"
        )
        for provider in detail["providers"]:
            typer.echo(
                f"\n{provider['name']} [{provider['execution_mode']}]: "
                f"{provider['queries_completed']} completed, {provider['queries_failed']} failed, "
                f"p50 {provider['latency'].get('p50_ms')} ms"
            )
            for key in sorted(provider["metrics"]):
                metric = provider["metrics"][key]
                value = metric.get("value")
                if value is None:
                    typer.echo(f"  {key:28} —")
                elif metric.get("ci_low") is not None:
                    typer.echo(
                        f"  {key:28} {value:.4f}  95% CI [{metric['ci_low']:.4f}, {metric['ci_high']:.4f}]  n={metric['n']}"
                    )
                else:
                    typer.echo(f"  {key:28} {value:.4f}  n={metric['n']}")
            throughput = provider.get("throughput", {})
            window = throughput.get("window_seconds")
            completed_rate = throughput.get("completed_calls_per_second")
            terminal_rate = throughput.get("terminal_calls_per_second")
            if window is None or completed_rate is None or terminal_rate is None:
                reason = (
                    "no complete timestamp window for terminal calls"
                    if window is None
                    else f"observed window {window:.3f} s is not positive or rates were not computed"
                )
                typer.echo(f"  throughput: unknown — {reason}")
            else:
                typer.echo(
                    f"  throughput: {completed_rate:.3f} completed calls/s · "
                    f"{terminal_rate:.3f} terminal calls/s · observed window {window:.3f} s "
                    f"({throughput.get('completed_calls_in_window', 0)} completed, "
                    f"{throughput.get('terminal_calls_in_window', 0)} terminal calls)"
                )
                typer.echo(
                    "    observed window includes this run's concurrency, retries, pause gaps and scheduling; "
                    "not an intrinsic provider limit"
                )
            breakdown = provider.get("failure_breakdown", {})
            categories = breakdown.get("categories", []) if isinstance(breakdown, dict) else []
            if categories:
                typer.echo("  failures:")
                for category in categories:
                    retryable = "retryable" if category.get("retryable") else "non-retryable"
                    typer.echo(
                        f"    {category.get('code', 'UNKNOWN_ERROR')} × {category.get('count', 0)} — "
                        f"{category.get('error_class', 'UnknownError')} ({retryable})"
                    )
            else:
                typer.echo("  failures: none recorded")
            cost = provider.get("cost", {})
            typer.echo(
                f"  cost: estimated USD {cost.get('estimated_cost_usd')} · measured {cost.get('measured_cost_usd')} · "
                f"not billed {cost.get('not_billed_usd')} · unknown queries {cost.get('unknown_cost_queries')}"
            )
        typer.echo("\nLimitations:")
        for limitation in detail["limitations"]:
            typer.echo(f"  - {limitation}")


@runs_app.command("resume")
def runs_resume(
    ctx: typer.Context,
    run_id: str = typer.Argument(...),
    allow_partial: bool = typer.Option(
        False,
        "--allow-partial",
        is_flag=True,
        help="Exit 0 when some queries fail but results were checkpointed.",
    ),
    json_output: bool = typer.Option(False, "--json", is_flag=True, help="Emit machine-readable JSON."),
) -> None:
    """Resume pending/paused work; an interrupted running item is safely requeued."""

    with _errors(json_output):
        workspace = _open_workspace(ctx)
        with RunStore(workspace) as store:
            record = store.require_run(run_id)
            if record.status in {"completed", "completed_with_errors", "cancelled"}:
                raise RunStateError(f"Run {run_id} is terminal ({record.status}); nothing to resume.")
            if record.status == "failed":
                raise RunStateError(
                    "Run status is failed; create a new run rather than resuming a fully failed snapshot."
                )
        _execute_and_report(
            ctx, record_id=run_id, preflight=None, json_output=json_output, allow_partial=allow_partial
        )


@runs_app.command("retry-failed")
def runs_retry_failed(
    ctx: typer.Context,
    run_id: str = typer.Argument(...),
    name: str | None = typer.Option(None, "--name", help="New run name."),
    allow_partial: bool = typer.Option(
        False,
        "--allow-partial",
        is_flag=True,
        help="Exit 0 when some queries fail but results were checkpointed.",
    ),
    json_output: bool = typer.Option(False, "--json", is_flag=True, help="Emit machine-readable JSON."),
) -> None:
    """Create and execute a new run for queries with at least one failed provider call.

    The source run is untouched. Every provider is retried for each selected query.
    """

    with _errors(json_output, exit_code=EXIT_USAGE_OR_CONFIG):
        workspace = _open_workspace(ctx)
        with RunStore(workspace) as store:
            record, failed_query_ids = create_retry_failed_run(
                store, workspace=workspace, run_id=run_id, name=name
            )
        if not json_output:
            typer.echo(f"Created retry run {record.id}: {record.config.name}")
            typer.echo(
                f"Retrying {len(failed_query_ids)} quer{'y' if len(failed_query_ids) == 1 else 'ies'} "
                f"across {len(record.config.providers)} provider(s); source run {run_id} is unchanged."
            )
            typer.echo("The new run repeats all providers for these queries, including previously successful calls.")
        _execute_and_report(
            ctx, record_id=record.id, preflight=None, json_output=json_output, allow_partial=allow_partial
        )


@runs_app.command("pause")
def runs_pause(
    ctx: typer.Context,
    run_id: str = typer.Argument(...),
    json_output: bool = typer.Option(False, "--json", is_flag=True, help="Emit machine-readable JSON."),
) -> None:
    """Request a paused state; active queries finish and pending work is retained."""

    with _errors(json_output):
        workspace = _open_workspace(ctx)
        with RunStore(workspace) as store:
            record = pause_run(store, run_id)
        payload = {"ok": True, "run_id": run_id, "status": record.status}
        if json_output:
            _json_out(payload)
        else:
            typer.echo(f"Pause requested for {run_id}; current status is {record.status}.")


@runs_app.command("cancel")
def runs_cancel(
    ctx: typer.Context,
    run_id: str = typer.Argument(...),
    json_output: bool = typer.Option(False, "--json", is_flag=True, help="Emit machine-readable JSON."),
) -> None:
    """Cancel pending work; completed and failed evidence is retained."""

    with _errors(json_output):
        workspace = _open_workspace(ctx)
        with RunStore(workspace) as store:
            record = cancel_run(store, run_id)
        payload = {"ok": True, "run_id": run_id, "status": record.status}
        if json_output:
            _json_out(payload)
        else:
            typer.echo(f"Cancel requested for {run_id}; current status is {record.status}.")


@app.command("compare")
def compare_command(
    ctx: typer.Context,
    left_run: str = typer.Argument(..., help="Left/baseline run id."),
    left_provider: str = typer.Argument(..., help="Provider id within the left run."),
    right_run: str = typer.Argument(..., help="Right/candidate run id."),
    right_provider: str = typer.Argument(..., help="Provider id within the right run."),
    metric: list[str] | None = typer.Option(
        None, "--metric", help="Metric key to show (default: all common)."
    ),
    gate_metric: str = typer.Option(
        "ndcg@10", "--gate-metric", help="Metric for optional regression gating."
    ),
    max_drop: float = typer.Option(
        0.02, "--max-drop", min=0.0, max=1.0, help="Allowed drop for regression gate."
    ),
    fail_on_regression: bool = typer.Option(
        False,
        "--fail-on-regression",
        is_flag=True,
        help="Exit 5 when the 95% paired bootstrap CI shows a drop larger than max-drop.",
    ),
    require_gate_evidence: bool = typer.Option(
        False,
        "--require-gate-evidence",
        is_flag=True,
        help="Exit 5 unless the gate decision is no_regression_detected (not-evaluated and insufficient evidence fail closed).",
    ),
    power_simulation: bool = typer.Option(
        False,
        "--power-simulation",
        is_flag=True,
        help="Add an opt-in deterministic Monte Carlo power summary per paired metric.",
    ),
    equivalence_margin: float | None = typer.Option(
        None,
        "--equivalence-margin",
        help="Pre-registered positive equivalence margin in metric units; adds per-metric paired TOST results.",
    ),
    cluster_by: str | None = typer.Option(
        None,
        "--cluster-by",
        help="Opt-in cluster bootstrap label source; currently only 'category' (dataset query category).",
    ),
    junit_output: Path | None = typer.Option(
        None, "--junit-output", help="Write the one-case regression gate as JUnit XML for CI consumers."
    ),
    sarif_output: Path | None = typer.Option(
        None, "--sarif-output", help="Write the regression gate as SARIF 2.1.0 JSON for CI code scanning."
    ),
    json_output: bool = typer.Option(False, "--json", is_flag=True, help="Emit machine-readable JSON."),
) -> None:
    """Paired provider comparison on the same frozen dataset; exits 5 on gated regression."""

    with _errors(json_output):
        if equivalence_margin is not None and (
            not math.isfinite(equivalence_margin) or equivalence_margin <= 0
        ):
            raise ConfigError("--equivalence-margin must be a positive finite number in metric units.")
        if cluster_by is not None and cluster_by != "category":
            raise ConfigError("--cluster-by currently supports only 'category' (dataset query category).")
        workspace = _open_workspace(ctx)
        with RunStore(workspace) as store:
            comparison = compare_runs(
                store,
                workspace,
                left_run_id=left_run,
                left_provider_id=left_provider,
                right_run_id=right_run,
                right_provider_id=right_provider,
                power_simulation=power_simulation,
                equivalence_margin=equivalence_margin,
                cluster_by=cluster_by,
            )
        regression = regression_gate(comparison, gate_metric, max_drop)
        comparison["regression_gate"] = regression
        gate_failed = bool(
            (fail_on_regression and regression["regressed"])
            or (require_gate_evidence and regression["decision"] != "no_regression_detected")
        )
        if junit_output is not None:
            atomic_write_text(junit_output, render_gate_junit(regression))
        if sarif_output is not None:
            atomic_write_text(sarif_output, gate_sarif_text(regression))
        if json_output:
            if metric:
                wanted = set(metric)
                comparison["metrics"] = {
                    key: value for key, value in comparison["metrics"].items() if key in wanted
                }
            _json_out({"ok": not gate_failed, **comparison})
        else:
            typer.echo(
                f"Comparison status: {comparison['status']} · rankings {'allowed' if comparison['rankings_allowed'] else 'withheld'}"
            )
            typer.echo(f"Left:  {left_run} / {left_provider} / k={comparison['left']['k']}")
            typer.echo(f"Right: {right_run} / {right_provider} / k={comparison['right']['k']}")
            for check in comparison["checks"]:
                if not check["passed"]:
                    typer.secho(f"  ! {check['title']}: {check['detail']}", fg=typer.colors.YELLOW)
            typer.echo("\nMetric differences (right − left; paired bootstrap 95% CI):")
            for key, item in comparison["metrics"].items():
                if metric and key not in metric:
                    continue
                if item.get("difference") is None:
                    typer.echo(f"  {key:28} insufficient paired observations")
                    continue
                ci = (
                    f"[{item['ci_low']:.4f}, {item['ci_high']:.4f}]"
                    if item.get("ci_low") is not None
                    else "not estimated"
                )
                typer.echo(
                    f"  {key:28} Δ {item['difference']:+.4f}  CI {ci}  n={item['n']}  "
                    f"(L {item['left_mean']:.4f} → R {item['right_mean']:.4f})"
                )
            typer.echo(f"\nRegression gate on {gate_metric} (max drop {max_drop}): {regression['decision']}")
            if require_gate_evidence and regression["decision"] != "no_regression_detected":
                typer.secho(
                    "Gate requires conclusive no-regression evidence; the exit status is 5.",
                    fg=typer.colors.YELLOW,
                )
        if gate_failed:
            raise typer.Exit(code=EXIT_REGRESSION)


@app.command("report")
def report_command(
    ctx: typer.Context,
    run_id: str = typer.Argument(...),
    format_name: str = typer.Option("html", "--format", help="html, md, json, or csv."),
    output: Path | None = typer.Option(
        None, "--output", "-o", help="Output file; omit for workspace exports/<run>.<ext>."
    ),
    json_output: bool = typer.Option(
        False, "--json", is_flag=True, help="Emit a machine-readable receipt (not the report)."
    ),
) -> None:
    """Export a run as an accessible HTML/Markdown report, JSON, or CSV."""

    with _errors(json_output):
        workspace = _open_workspace(ctx)
        normalized = format_name.lower()
        if normalized not in SUPPORTED_REPORT_FORMATS:
            raise ConfigError(
                f"Unsupported report format '{format_name}'. Choose from: {', '.join(SUPPORTED_REPORT_FORMATS)}"
            )
        extension = "md" if normalized == "markdown" else normalized
        target = output or (workspace.exports_dir / f"{run_id}.{extension}")
        target = target.expanduser().resolve()
        with RunStore(workspace) as store:
            detail = build_run_detail(
                store,
                workspace,
                run_id,
                include_queries=True,
                include_query_hits=True,
                include_raw=False,
                include_threshold_sensitivity=True,
            )
            attach_evaluation_supplement(
                detail,
                answer_evaluations=store.list_answer_evaluations(run_id),
                judge_evaluations=store.list_judge_evaluations(run_id),
            )
        stream_factory = {
            "html": iter_html_report,
            "json": iter_json_report,
            "md": iter_markdown_report,
            "markdown": iter_markdown_report,
            "csv": iter_csv_report,
        }.get(normalized)
        if stream_factory is not None:
            written_bytes = atomic_write_text_chunks(target, stream_factory(detail))
            receipt = {"ok": True, "run_id": run_id, "format": normalized,
                       "output": str(target), "bytes": written_bytes}
        else:
            content = render_report(detail, normalized)
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(content, encoding="utf-8")
            receipt = {
                "ok": True,
                "run_id": run_id,
                "format": normalized,
                "output": str(target),
                "bytes": len(content.encode("utf-8")),
            }
        if json_output:
            _json_out(receipt)
        else:
            typer.echo(
                f"Wrote {receipt['format']} report for {run_id} to {receipt['output']} ({receipt['bytes']} bytes)."
            )


@app.command("integrity")
def integrity_command(
    ctx: typer.Context,
    json_output: bool = typer.Option(False, "--json", is_flag=True, help="Emit machine-readable JSON."),
) -> None:
    """Read-only SQLite integrity/schema audit. Does not migrate, repair or write data."""

    with _errors(json_output):
        report = Workspace(_ctx_workspace(ctx)).integrity_report()
    if json_output:
        _json_out(report)
    elif report.get("ok"):
        typer.echo(
            "Workspace integrity: OK "
            f"(schema {report.get('schema_version')}, tables {report.get('table_count')}, "
            f"foreign_key_violations {report.get('foreign_key_violations')})"
        )
    else:
        typer.secho(
            "Workspace integrity: FAILED — " + str(report.get("error") or "see JSON audit details"),
            fg=typer.colors.RED,
            err=True,
        )
    if not report.get("ok"):
        raise typer.Exit(code=EXIT_INVALID_DATA)


@app.command("judge-ensemble")
def judge_ensemble_command(
    ctx: typer.Context,
    evaluation_ids: list[str] = typer.Argument(..., help="At least two persisted judge evaluation ids."),
    json_output: bool = typer.Option(False, "--json", is_flag=True, help="Emit the descriptive disagreement summary as JSON."),
) -> None:
    """Inspect disagreement across stored judge evaluations; never averages a consensus truth score."""

    with _errors(json_output):
        workspace = _open_workspace(ctx)
        results = []
        with RunStore(workspace) as store:
            for evaluation_id in evaluation_ids:
                record = store.get_judge_evaluation(evaluation_id)
                if record is None:
                    raise NotFoundError(f"Judge evaluation not found: {evaluation_id}")
                results.append(record["result"])
        summary = summarize_judge_ensemble(results)
    if json_output:
        _json_out(summary)
    else:
        typer.echo(
            f"Judge ensemble: {summary['evaluation_count']} evaluations · "
            f"{summary['claim_disagreement']['claims_with_modal_verdict_disagreement']} claim disagreements"
        )
        typer.echo("Descriptive only; no consensus score or majority-as-truth verdict.")


@app.command("judge-override")
def judge_override_command(
    ctx: typer.Context,
    evaluation_id: str = typer.Argument(..., help="Stored judge evaluation id."),
    query_id: str = typer.Option(..., "--query-id", help="Query to confirm or override."),
    reviewer: str = typer.Option(..., "--reviewer", help="Reviewer identifier."),
    decision: str = typer.Option(..., "--decision", help="confirm or override."),
    rationale: str = typer.Option(..., "--rationale", help="Reason for the human annotation."),
    faithfulness: float | None = typer.Option(None, "--faithfulness", help="Human faithfulness score from 0 to 1 (override only)."),
    answer_relevance: float | None = typer.Option(None, "--answer-relevance", help="Human answer relevance score from 0 to 1 (override only)."),
    json_output: bool = typer.Option(False, "--json", is_flag=True, help="Emit the appended annotation as JSON."),
) -> None:
    """Append a human confirmation or override without changing the stored judge estimate."""

    with _errors(json_output):
        workspace = _open_workspace(ctx)
        with RunStore(workspace) as store:
            override = record_judge_override(
                store,
                evaluation_id,
                query_id=query_id,
                reviewer=reviewer,
                decision=decision,
                rationale=rationale,
                faithfulness=faithfulness,
                answer_relevance=answer_relevance,
            )
        payload = {"ok": True, "override": override.model_dump(mode="json")}
        if json_output:
            _json_out(payload)
        else:
            typer.echo(f"Recorded {override.decision} for {override.query_id} by {override.reviewer} ({override.id})")


@app.command("judge-overrides")
def judge_overrides_command(
    ctx: typer.Context,
    evaluation_id: str = typer.Argument(..., help="Stored judge evaluation id."),
    json_output: bool = typer.Option(False, "--json", is_flag=True, help="Emit annotated view and append-only history as JSON."),
) -> None:
    """Show original judge estimates, effective human annotations and append-only history."""

    with _errors(json_output):
        workspace = _open_workspace(ctx)
        with RunStore(workspace) as store:
            report = judge_override_report(store, evaluation_id)
        if json_output:
            _json_out(report)
        else:
            typer.echo(
                f"Judge annotations for {report['judge_evaluation_id']}: "
                f"{report['counts']['queries_confirmed']} confirmed, {report['counts']['queries_overridden']} overridden, "
                f"{report['counts']['history_records']} history records"
            )


@app.command("evaluation-workflow")
def evaluation_workflow_command(
    ctx: typer.Context,
    run_id: str = typer.Argument(..., help="Stored benchmark run id."),
    provider_id: str = typer.Option(..., "--provider", help="Provider id within the run."),
    answers_sha256: str | None = typer.Option(
        None, "--answers-sha256", help="Select one stored answer artifact when multiple hashes exist."
    ),
    json_output: bool = typer.Option(False, "--json", is_flag=True, help="Emit the structured workflow report."),
) -> None:
    """Join persisted retrieval, answer/citation checks and judge estimates without a composite score."""

    with _errors(json_output):
        workspace = _open_workspace(ctx)
        with RunStore(workspace) as store:
            report = build_evaluation_workflow(
                store, workspace, run_id, provider_id=provider_id, answers_sha256=answers_sha256
            )
        if json_output:
            _json_out(report)
        else:
            stages = report["stages"]
            typer.echo(
                f"Evaluation workflow for {run_id}/{provider_id}: retrieval=available, "
                f"generation={stages['generation']['status']}, "
                f"answer_citation={stages['deterministic_answer_and_citation']['status']}, "
                f"judge_estimates={stages['uncalibrated_judge_estimates']['status']}"
            )
            typer.echo("Stages remain separate; no combined quality score is computed.")


@app.command("snapshot-sign")
def snapshot_sign_command(
    provider_id: str = typer.Option(..., "--provider-id"),
    snapshot_id: str = typer.Option(..., "--snapshot-id"),
    snapshot_sha256: str = typer.Option(..., "--sha256"),
    key_env: str = typer.Option("COPILOT_RAG_INDEX_SNAPSHOT_KEY", "--key-env"),
    json_output: bool = typer.Option(False, "--json", is_flag=True),
) -> None:
    """Create an optional shared-key HMAC signature for declared snapshot metadata."""

    with _errors(json_output):
        key = os.environ.get(key_env)
        if not key:
            raise ConfigError(f"Environment variable {key_env} is not set; no signing key was provided.")
        signature = sign_index_snapshot(provider_id, snapshot_id, snapshot_sha256, key)
        payload = {
            "ok": True,
            "index_snapshot_id": snapshot_id,
            "index_snapshot_sha256": snapshot_sha256,
            "index_snapshot_signature": signature,
            "algorithm": "HMAC-SHA256",
            "notice": "Shared-key attestation only; not public-key or provider identity attestation.",
        }
        if json_output:
            _json_out(payload)
        else:
            typer.echo(signature)


@app.command("snapshot-verify")
def snapshot_verify_command(
    provider_id: str = typer.Option(..., "--provider-id"),
    snapshot_id: str = typer.Option(..., "--snapshot-id"),
    snapshot_sha256: str = typer.Option(..., "--sha256"),
    signature: str = typer.Option(..., "--signature", help="hmac-sha256:<64 hex> value from snapshot-sign."),
    key_env: str = typer.Option("COPILOT_RAG_INDEX_SNAPSHOT_KEY", "--key-env"),
    json_output: bool = typer.Option(False, "--json", is_flag=True),
) -> None:
    """Verify an optional shared-key snapshot HMAC; never prints the key."""

    with _errors(json_output):
        key = os.environ.get(key_env)
        if not key:
            raise ConfigError(f"Environment variable {key_env} is not set; no verification key was provided.")
        ok = verify_index_snapshot_signature(provider_id, snapshot_id, snapshot_sha256, signature, key)
        if not ok:
            raise ConfigError("Index snapshot signature mismatch or malformed; metadata not authenticated.")
        payload = {
            "ok": True,
            "verified": True,
            "algorithm": "HMAC-SHA256",
            "notice": "Shared-key HMAC verified; not provider identity, timestamp or public-key attestation.",
        }
        if json_output:
            _json_out(payload)
        else:
            typer.echo("Snapshot HMAC verified (shared-key only).")


@app.command("backup-encrypt")
def backup_encrypt_command(
    source: Path = typer.Argument(..., help="Stopped workspace directory to encrypt."),
    destination: Path = typer.Argument(..., help="Fresh output archive path outside the workspace."),
    key_env: str = typer.Option("COPILOT_RAG_BACKUP_KEY", "--key-env"),
    json_output: bool = typer.Option(False, "--json", is_flag=True),
) -> None:
    """Write an AES-256-GCM encrypted stopped-workspace archive (passphrase from env)."""
    with _errors(json_output):
        passphrase = os.environ.get(key_env)
        if not passphrase:
            raise ConfigError(f"Environment variable {key_env} is not set; no backup passphrase was provided.")
        result = encrypt_workspace_backup(source, destination, passphrase)
        if json_output:
            _json_out(result)
        else:
            typer.echo(f"Encrypted backup written: {result['destination']} ({result['bytes']} bytes; passphrase not printed)")


@app.command("restore-decrypt")
def restore_decrypt_command(
    archive: Path = typer.Argument(..., help="Encrypted workspace archive."),
    destination: Path = typer.Argument(..., help="Fresh destination directory."),
    key_env: str = typer.Option("COPILOT_RAG_BACKUP_KEY", "--key-env"),
    json_output: bool = typer.Option(False, "--json", is_flag=True),
) -> None:
    """Authenticate and restore an encrypted workspace archive into a fresh directory."""
    with _errors(json_output):
        passphrase = os.environ.get(key_env)
        if not passphrase:
            raise ConfigError(f"Environment variable {key_env} is not set; no backup passphrase was provided.")
        result = decrypt_workspace_backup(archive, destination, passphrase)
        if json_output:
            _json_out(result)
        else:
            typer.echo(f"Encrypted backup restored: {result['destination']} ({result['chunks']} authenticated chunks)")


@app.command("backup")
def backup_command(
    ctx: typer.Context,
    destination: Path = typer.Argument(..., help="Fresh destination path; must not exist and must be outside the workspace."),
    json_output: bool = typer.Option(False, "--json", is_flag=True, help="Emit a machine-readable receipt."),
) -> None:
    """Copy an initialized stopped workspace to a fresh path, verify integrity, then atomically rename."""

    with _errors(json_output):
        result = backup_workspace(_open_workspace(ctx), destination)
    if json_output:
        _json_out(result)
    else:
        typer.echo(f"Backup written: {result['destination']} (integrity OK, schema {result['integrity'].get('schema_version')})")


@app.command("restore")
def restore_command(
    backup: Path = typer.Argument(..., help="Verified backup directory to restore."),
    destination: Path = typer.Argument(..., help="Fresh destination path for the restored workspace."),
    json_output: bool = typer.Option(False, "--json", is_flag=True, help="Emit a machine-readable receipt."),
) -> None:
    """Copy a verified backup into a fresh workspace path, verify integrity, then rename."""

    with _errors(json_output):
        source = Workspace(backup)
        if not source.database_path.exists():
            raise ConfigError("Backup workspace database not found; restore needs a complete backup directory.")
        result = restore_workspace(source, destination)
    if json_output:
        _json_out(result)
    else:
        typer.echo(f"Workspace restored: {result['destination']} (integrity OK, schema {result['integrity'].get('schema_version')})")


@app.command("experiment-export")
def experiment_export_command(
    ctx: typer.Context,
    run_ids: list[str] = typer.Argument(..., help="One or more run ids to link in the experiment manifest."),
    output: Path = typer.Option(..., "--output", "-o", help="Destination JSON path for the unsigned lineage manifest."),
    sign: bool = typer.Option(False, "--sign", help="Attach an HMAC-SHA256 signature using a key from the environment."),
    signing_key_env: str = typer.Option(
        "COPILOT_RAG_MANIFEST_SIGNING_KEY",
        "--signing-key-env",
        help="Environment variable holding an at-least-32-byte signing key (never written to output).",
    ),
    json_output: bool = typer.Option(False, "--json", is_flag=True, help="Emit a machine-readable receipt."),
) -> None:
    """Export a portable lineage manifest; optional HMAC signing uses an environment key."""

    with _errors(json_output):
        workspace = _open_workspace(ctx)
        signing_key: str | None = None
        if sign:
            signing_key = os.environ.get(signing_key_env, "").strip()
            if len(signing_key.encode("utf-8")) < 32:
                raise ConfigError(
                    f"--sign requires environment variable {signing_key_env} to contain at least 32 UTF-8 bytes; "
                    "key values are never printed."
                )
        with RunStore(workspace) as store:
            manifest = build_experiment_manifest(
                store,
                workspace,
                run_ids,
                signing_key=signing_key,
                signing_key_source=f"environment:{signing_key_env}",
            )
        destination = output.expanduser().resolve()
        text = json.dumps(manifest, indent=2, ensure_ascii=False) + "\n"
        atomic_write_text(destination, text)
        receipt = {
            "ok": True,
            "output": str(destination),
            "run_ids": [run["run_id"] for run in manifest["runs"]],
            "manifest_sha256": manifest["manifest_sha256"],
            "bytes": len(text.encode("utf-8")),
            "signed": manifest["signature"]["signed"],
            "signature_kind": manifest["signature"]["kind"],
        }
        if json_output:
            _json_out(receipt)
        else:
            typer.echo(
                f"Wrote {'HMAC-signed' if receipt['signed'] else 'unsigned'} experiment manifest: {destination}"
            )
            typer.echo(f"Runs: {', '.join(receipt['run_ids'])}")
            typer.echo(f"Manifest digest: {receipt['manifest_sha256']}")


@app.command("experiment-verify")
def experiment_verify_command(
    manifest_path: Path = typer.Argument(..., help="Experiment manifest JSON file to verify."),
    signing_key_env: str = typer.Option(
        "COPILOT_RAG_MANIFEST_SIGNING_KEY",
        "--signing-key-env",
        help="Environment variable holding the shared HMAC signing key.",
    ),
    require_signed: bool = typer.Option(False, "--require-signed", help="Reject a valid but unsigned manifest."),
    json_output: bool = typer.Option(False, "--json", is_flag=True, help="Emit a machine-readable verification report."),
) -> None:
    """Verify manifest content digest and, when present, HMAC-SHA256 signature."""

    with _errors(json_output):
        path = manifest_path.expanduser().resolve()
        if path.is_symlink() or not path.is_file():
            raise ConfigError(f"Experiment manifest must be a regular file: {path}")
        if path.stat().st_size > 16 * 1024 * 1024:
            raise ConfigError("Experiment manifest exceeds the 16 MiB verification limit.")
        try:
            raw = json.loads(path.read_text(encoding="utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise ConfigError(f"Experiment manifest is not valid UTF-8 JSON: {exc}") from exc
        key = os.environ.get(signing_key_env)
        report = verify_experiment_manifest(
            raw, signing_key=key.strip() if key else None, require_signed=require_signed
        )
        receipt = {"ok": report["ok"], "path": str(path), **report}
        if not report["ok"]:
            raise ConfigError(f"Experiment manifest verification failed: {report['reason']}")
        if json_output:
            _json_out(receipt)
        else:
            typer.echo(f"Manifest {report['signature_status']}: {path}")
            typer.echo(f"Manifest digest: {report['manifest_sha256']}")


@app.command("doctor")
def doctor_command(
    ctx: typer.Context,
    json_output: bool = typer.Option(False, "--json", is_flag=True, help="Emit machine-readable JSON."),
) -> None:
    """Check local dependencies, workspace, storage, and credential presence (never values)."""

    with _errors(json_output):
        workspace_path = _ctx_workspace(ctx)
        workspace = Workspace(workspace_path)
        checks: list[dict[str, Any]] = []

        def add(name: str, ok: bool, detail: str, *, required: bool = True) -> None:
            checks.append({"name": name, "ok": ok, "required": required, "detail": detail})

        python_ok = sys.version_info >= (3, 11)
        add("python", python_ok, f"Python {platform.python_version()} (requires >=3.11)")
        for module, label in (
            ("pydantic", "pydantic v2"),
            ("typer", "typer"),
            ("pyarrow", "parquet support"),
        ):
            add(
                f"dependency:{label}",
                find_spec(module) is not None,
                "installed" if find_spec(module) else "missing",
            )
        diagnostics = workspace.diagnostics()
        add("workspace:writable", bool(diagnostics["writable"]), str(workspace.root))
        add(
            "workspace:initialized",
            bool(diagnostics["initialized"]),
            "benchmark.sqlite3 present" if diagnostics["initialized"] else "run 'copilot-rag-benchmark init'",
        )
        if diagnostics["initialized"]:
            try:
                with RunStore(workspace) as store:
                    store.counts("__doctor_nonexistent__")
                add("workspace:sqlite", True, f"SQLite {diagnostics['sqlite_version']} opened and queried")
            except Exception as exc:
                add("workspace:sqlite", False, f"{type(exc).__name__}: {str(exc)[:200]}")
            try:
                workspace.config()
                add("workspace:config", True, "config.toml parses (or defaults are used)")
            except Exception as exc:
                add("workspace:config", False, str(exc)[:300])
            try:
                count = len(DatasetStore(workspace).list_summaries())
                add("workspace:datasets", True, f"{count} readable dataset(s)", required=False)
            except Exception as exc:
                add("workspace:datasets", False, f"{type(exc).__name__}: {str(exc)[:200]}", required=False)
        for env_name, purpose in (
            ("COPILOT_RAG_GRAPH_TOKEN", "Graph/Copilot Retrieval delegated token"),
            ("COPILOT_RAG_WORKIQ_TOKEN", "Work IQ delegated token"),
        ):
            present = bool(os.environ.get(env_name))
            add(
                f"credential:{env_name}",
                True,
                (
                    "present (value not shown)"
                    if present
                    else "not set — live Microsoft calls unavailable; local benchmarks work"
                )
                + f" [{purpose}]",
                required=False,
            )
        for module, label in (
            ("mcp", "Work IQ live adapter"),
            ("keyring", "OS keychain token storage"),
            ("sentence_transformers", "optional local embedding models"),
        ):
            present = find_spec(module) is not None
            add(
                f"optional:{label}",
                True,
                "installed" if present else "not installed (optional)",
                required=False,
            )
        required_ok = all(check["ok"] for check in checks if check["required"])
        payload = {"ok": required_ok, "version": __version__, "checks": checks}
        if json_output:
            _json_out(payload)
        else:
            typer.echo(f"Copilot RAG Benchmark {__version__} doctor")
            for check in checks:
                state = "OK" if check["ok"] else ("FAIL" if check["required"] else "WARN")
                typer.echo(f"[{state:4}] {check['name']}: {check['detail']}")
            typer.echo("Healthy" if required_ok else "Required checks failed")
            typer.echo("No network calls were made and no credential values were read into output.")
        if not required_ok:
            raise typer.Exit(code=EXIT_ERROR)


@auth_app.command("login")
def auth_login(
    provider: str = typer.Option("graph", "--provider", help="'graph' or 'workiq'."),
    tenant_id: str = typer.Option(..., "--tenant-id", prompt="Microsoft Entra tenant id"),
    client_id: str = typer.Option(..., "--client-id", prompt="Public client application id"),
    data_source: str = typer.Option(
        "sharepoint",
        "--data-source",
        help="Graph data source for scope selection: sharepoint, onedrive, externalitem.",
    ),
    save: bool = typer.Option(
        False,
        "--save",
        is_flag=True,
        help="Save tokens to the OS keychain via optional keyring (never plaintext).",
    ),
    no_browser: bool = typer.Option(
        False, "--no-browser", is_flag=True, help="Print the authorization URL instead of opening a browser."
    ),
    redirect_port: int = typer.Option(
        0,
        "--redirect-port",
        min=0,
        max=65535,
        help="Fixed loopback callback port matching an app-registration redirect URI; 0 chooses an ephemeral port.",
    ),
    json_output: bool = typer.Option(
        False, "--json", is_flag=True, help="Emit machine-readable JSON without token material."
    ),
) -> None:
    """Delegated authorization-code + PKCE sign-in. Tokens are never printed."""

    with _errors(json_output):
        if provider not in {"graph", "workiq"}:
            raise ConfigError("provider must be 'graph' or 'workiq'")
        scopes = scopes_for(provider, data_source)
        tokens = login_with_pkce(
            tenant_id=tenant_id,
            client_id=client_id,
            scopes=scopes,
            open_browser=not no_browser,
            redirect_port=redirect_port,
        )
        saved = False
        if save:
            save_tokens_to_keyring(provider, tokens)
            saved = True
        payload = {
            "ok": True,
            "provider": provider,
            "scopes": scopes,
            "saved_to_os_keychain": saved,
            "message": "Delegated sign-in completed; token material is not printed.",
        }
        if json_output:
            _json_out(payload)
        else:
            typer.echo("Delegated sign-in completed.")
            typer.echo("Scopes requested: " + " ".join(scopes))
            typer.echo(
                "Tokens saved to OS keychain."
                if saved
                else "Tokens were not persisted; only this process held them briefly."
            )


@app.command("serve")
def serve_command(
    ctx: typer.Context,
    host: str = typer.Option("127.0.0.1", "--host", help="Loopback interface only."),
    port: int = typer.Option(8791, "--port", min=1, max=65535),
    ui_dir: Path | None = typer.Option(None, "--ui-dir", help="Built React app directory."),
    open_browser: bool = typer.Option(
        False, "--open/--no-open", is_flag=True, help="Open the authenticated local URL in a browser."
    ),
    token: str | None = typer.Option(
        None, "--token", hidden=True, help="Explicit local API token for automated tests."
    ),
) -> None:
    """Serve the built Fluent UI and authenticated loopback API from this machine."""

    with _errors(False):
        workspace = Workspace(_ctx_workspace(ctx))
        from .api import serve

        serve(
            workspace=workspace, host=host, port=port, ui_dir=ui_dir, open_browser=open_browser, token=token
        )


@answers_app.command("evaluate")
def answers_evaluate_command(
    ctx: typer.Context,
    run_id: str = typer.Option(..., "--run", help="Benchmark run id whose retrieval context is used."),
    provider: str = typer.Option(..., "--provider", help="Provider id within that run."),
    answers: Path = typer.Option(
        ...,
        "--answers",
        exists=True,
        dir_okay=False,
        readable=True,
        help="JSON answer artifact document (schema_version, answers).",
    ),
    output: Path | None = typer.Option(
        None, "--output", "-o", help="Write the evaluation JSON to this file."
    ),
    allow_partial: bool = typer.Option(
        False,
        "--allow-partial",
        is_flag=True,
        help="Evaluate the intersection of supplied answers and completed retrieval; record missing ids explicitly.",
    ),
    json_output: bool = typer.Option(
        False, "--json", is_flag=True, help="Emit the full evaluation JSON to stdout."
    ),
) -> None:
    """Evaluate imported answer claims/citations against one run's recorded top-K context.

    This experimental deterministic evaluator checks citation resolution, qrel-based
    citation relevance, optional normalized quote containment and lexical reference
    overlap. It does not generate answers, call an LLM, or measure semantic
    entailment/faithfulness/answer relevance.
    """

    with _errors(json_output):
        workspace = _open_workspace(ctx)
        document = load_answer_artifact_document(answers)
        with RunStore(workspace) as store:
            evaluated = evaluate_answers_for_run(
                store=store,
                workspace=workspace,
                run_id=run_id,
                provider_id=provider,
                answer_document=document,
                allow_partial=allow_partial,
            )
            saved = store.save_answer_evaluation(run_id=run_id, provider_id=provider, result=evaluated)
            result = saved["result"]
        target: Path | None = None
        if output is not None:
            target = output.expanduser().resolve()
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        if json_output:
            _json_out({"ok": True, **result})
            return
        coverage = result["coverage"]
        summary = result["summary"]
        typer.echo(
            f"Deterministic grounded-answer evaluation (experimental) · {run_id} · provider {provider}"
        )
        typer.echo(f"Stored evaluation {result['evaluation_id']} at {result['evaluated_at']}")
        suffix = " (partial)" if coverage["partial"] else ""
        typer.echo(
            f"Evaluated {coverage['evaluated_queries']}/{coverage['expected_queries']} selected queries{suffix}"
        )
        for metric in summary["metrics"].values():
            value = "undefined" if metric["mean"] is None else f"{metric['mean']:.4f}"
            interval = (
                ""
                if metric["ci_low"] is None
                else f"; 95% bootstrap CI [{metric['ci_low']:.4f}, {metric['ci_high']:.4f}]"
            )
            typer.echo(
                f"  {metric['label']}: {value} (n={metric['n']}, missing={metric['missing']}){interval}"
            )
        typer.echo(
            "Structural citation and lexical reference overlap only; no semantic entailment, "
            "faithfulness, answer relevance, or LLM-judge score is computed."
        )
        if target is not None:
            typer.echo(f"Wrote {target}")


@answers_app.command("generate")
def answers_generate_command(
    ctx: typer.Context,
    run_id: str = typer.Option(..., "--run", help="Benchmark run id whose recorded context is used."),
    provider: str = typer.Option(..., "--provider", help="Provider id within that run."),
    max_claims: int = typer.Option(
        2,
        "--max-claims",
        min=1,
        max=5,
        help="Maximum number of extracted sentences/claims per answer.",
    ),
    max_quote_chars: int = typer.Option(
        400,
        "--max-quote-chars",
        min=20,
        max=2000,
        help="Maximum token-boundary length of each copied sentence quote.",
    ),
    allow_partial: bool = typer.Option(
        False,
        "--allow-partial",
        is_flag=True,
        help="Generate the intersection of selected queries and completed retrieval; record missing ids.",
    ),
    output: Path | None = typer.Option(
        None,
        "--output",
        "-o",
        help="Write the answer-artifact document JSON to this file (input for answers evaluate/judge).",
    ),
    json_output: bool = typer.Option(
        False,
        "--json",
        is_flag=True,
        help="Emit the answer-artifact document JSON (schema_version, producer, answers) to stdout.",
    ),
) -> None:
    """Create a deterministic extractive answer-artifact document from recorded context.

    This offline baseline copies query-overlapping sentences from the selected
    run/provider's recorded top-K hits, cites their exact in-context ranks and
    emits the standard answer-artifact contract for ``answers evaluate`` or
    ``answers judge``. It is not an LLM, makes no network call, and does not
    measure semantic quality. Structural citation/quote scores are mechanically
    satisfied by construction when claims are emitted.
    """

    with _errors(json_output):
        workspace = _open_workspace(ctx)
        with RunStore(workspace) as store:
            generated = generate_extractive_answers_for_run(
                store=store,
                workspace=workspace,
                run_id=run_id,
                provider_id=provider,
                max_claims=max_claims,
                max_quote_chars=max_quote_chars,
                allow_partial=allow_partial,
            )
        document = generated["document"]
        target: Path | None = None
        if output is not None:
            target = output.expanduser().resolve()
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(json.dumps(document, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        if json_output:
            _json_out(document)
            return
        coverage = generated["coverage"]
        summary = generated["summary"]
        typer.echo(
            f"Deterministic extractive answer baseline (experimental) · {run_id} · provider {provider}"
        )
        suffix = " (partial)" if coverage["partial"] else ""
        typer.echo(
            f"Generated {coverage['generated_answers']}/{coverage['expected_queries']} answers{suffix}: "
            f"{summary['answered']} answered, {summary['abstained']} abstained, "
            f"{summary['claims_generated']} copied sentence claim(s)."
        )
        typer.echo(
            "Lexical sentence extraction from recorded top-K evidence only; no provider, LLM or judge was called. "
            "Each claim is a verbatim quote with an in-context hit_rank. This is not answer correctness: structural "
            "citation and quote metrics are satisfied by construction; reference F1 is lexical."
        )
        if target is not None:
            typer.echo(f"Wrote answer-artifact document to {target}")
        elif not json_output:
            typer.echo(
                "No artifact written; pass --output to save the answer-artifact document for evaluation."
            )


@answers_app.command("generate-llm")
def answers_generate_llm_command(
    ctx: typer.Context,
    run_id: str = typer.Option(..., "--run", help="Benchmark run id whose recorded context is used."),
    provider: str = typer.Option(..., "--provider", help="Provider id within that run."),
    endpoint: str = typer.Option(
        ..., "--endpoint", help="OpenAI-compatible chat-completions URL. HTTPS, or HTTP only for loopback."
    ),
    model: str = typer.Option(
        ..., "--model", help="Model identifier sent to the answer-generation endpoint."
    ),
    api_key_env: str = typer.Option(
        "COPILOT_RAG_GENERATION_API_KEY",
        "--api-key-env",
        help="Environment variable holding the bearer key. The value is never printed or stored.",
    ),
    temperature: float = typer.Option(0.0, "--temperature", min=0.0, max=2.0),
    top_p: float | None = typer.Option(None, "--top-p", min=0.0, max=1.0),
    max_tokens: int = typer.Option(900, "--max-tokens", min=16, max=4096),
    seed: int | None = typer.Option(None, "--seed", min=0, max=2_147_483_647),
    timeout_seconds: float = typer.Option(60.0, "--timeout", min=1.0, max=600.0),
    max_context_chars: int = typer.Option(24000, "--max-context-chars", min=500, max=200000),
    max_chars_per_evidence: int = typer.Option(4000, "--max-chars-per-evidence", min=100, max=50000),
    allow_content_upload: bool = typer.Option(
        False,
        "--allow-content-upload",
        is_flag=True,
        help="EXPLICIT CONSENT: allow the question and bounded recorded evidence to be sent to the generator endpoint.",
    ),
    output: Path | None = typer.Option(
        None, "--output", "-o", help="Write the generated answer-artifact document to this file."
    ),
    report_output: Path | None = typer.Option(
        None,
        "--report-output",
        help="Write the full generation report (config, request hashes, usage, raw outputs, coverage) to this file.",
    ),
    json_output: bool = typer.Option(
        False, "--json", is_flag=True, help="Emit the answer-artifact document JSON to stdout."
    ),
) -> None:
    """Generate a grounded answer-artifact document with an optional OpenAI-compatible model.

    This is a single-call, opt-in CLI generator. No request is sent without
    --allow-content-upload. Generated answers are not persisted, not auto-evaluated
    and not exposed through the API/browser. Output is an ordinary
    AnswerArtifactDocument for answers evaluate/judge; it is producer output,
    not ground truth or a quality guarantee.
    """

    with _errors(json_output):
        if not allow_content_upload:
            raise ConfigError(
                "Explicit consent is required before question/evidence content can be sent to an answer generator. "
                "Re-run with --allow-content-upload only after reviewing the endpoint's data policies."
            )
        try:
            config = LLMGenerationConfig(
                endpoint=endpoint,
                model=model,
                temperature=temperature,
                top_p=top_p,
                max_tokens=max_tokens,
                seed=seed,
                timeout_seconds=timeout_seconds,
                max_context_chars=max_context_chars,
                max_chars_per_evidence=max_chars_per_evidence,
            )
        except ValidationError as exc:
            first = exc.errors()[0]
            location = ".".join(str(part) for part in first.get("loc", ())) or "<root>"
            raise ConfigError(
                f"Invalid answer-generation configuration at {location}: {first.get('msg', 'invalid')}"
            ) from exc
        targets = [path.expanduser().resolve() for path in (output, report_output) if path is not None]
        if len(targets) == 2 and targets[0] == targets[1]:
            raise ConfigError("--output and --report-output must be different files.")
        workspace = _open_workspace(ctx)
        api_key = os.environ.get(api_key_env) or None
        with RunStore(workspace) as store:
            generated = generate_llm_answers_for_run(
                store=store,
                workspace=workspace,
                run_id=run_id,
                provider_id=provider,
                config=config,
                consent_to_send_content=allow_content_upload,
                api_key=api_key,
            )
        document_target = targets[0] if output is not None else None
        report_target = targets[-1] if report_output is not None else None
        document = generated["document"]
        if document_target is not None:
            document_target.parent.mkdir(parents=True, exist_ok=True)
            document_target.write_text(
                json.dumps(document, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
            )
        if report_target is not None:
            report_target.parent.mkdir(parents=True, exist_ok=True)
            report_target.write_text(
                json.dumps(generated, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
            )
        if json_output:
            _json_out(document)
            return
        coverage = generated["coverage"]
        typer.echo(f"Experimental OpenAI-compatible LLM answer generation · {run_id} · provider {provider}")
        typer.echo(f"Model {config.model} · endpoint {config.endpoint}")
        typer.echo(
            f"Generated {coverage['generated_answers']}/{coverage['expected_queries']} answers; "
            f"{sum(1 for detail in generated['details'] if detail['answered'])} answered, "
            f"{sum(1 for detail in generated['details'] if not detail['answered'])} abstained."
        )
        typer.echo(
            "Single-call generated producer output only; no persistence, auto-evaluation, repetition variance estimate "
            "or calibrated judge exists. Validate the artifact with answers evaluate/judge."
        )
        if document_target is not None:
            typer.echo(f"Wrote answer-artifact document to {document_target}")
        if report_target is not None:
            typer.echo(f"Wrote generation report to {report_target}")
        if document_target is None and not json_output:
            typer.echo(
                "No artifact written; pass --output to save the answer-artifact document for evaluation."
            )


@answers_app.command("judge")
def answers_judge_command(
    ctx: typer.Context,
    run_id: str = typer.Option(..., "--run", help="Benchmark run id whose recorded context is judged."),
    provider: str = typer.Option(..., "--provider", help="Provider id within that run."),
    answers: Path = typer.Option(
        ..., "--answers", exists=True, dir_okay=False, readable=True, help="JSON answer artifact document."
    ),
    endpoint: str = typer.Option(
        ..., "--endpoint", help="OpenAI-compatible chat-completions URL. HTTPS, or HTTP only for loopback."
    ),
    model: str = typer.Option(..., "--model", help="Judge model identifier sent to the endpoint."),
    api_key_env: str = typer.Option(
        "COPILOT_RAG_JUDGE_API_KEY",
        "--api-key-env",
        help="Environment variable holding the bearer key. The value is never printed or stored.",
    ),
    repeats: int = typer.Option(
        1, "--repeats", min=1, max=10, help="Independent judgment repeats per answer."
    ),
    temperature: float = typer.Option(0.0, "--temperature", min=0.0, max=2.0),
    top_p: float | None = typer.Option(None, "--top-p", min=0.0, max=1.0),
    max_tokens: int = typer.Option(900, "--max-tokens", min=16, max=4096),
    seed: int | None = typer.Option(None, "--seed", min=0, max=2_147_483_647),
    timeout_seconds: float = typer.Option(60.0, "--timeout", min=1.0, max=600.0),
    max_context_chars: int = typer.Option(24000, "--max-context-chars", min=500, max=200000),
    max_chars_per_evidence: int = typer.Option(4000, "--max-chars-per-evidence", min=100, max=50000),
    allow_content_upload: bool = typer.Option(
        False,
        "--allow-content-upload",
        is_flag=True,
        help="EXPLICIT CONSENT: allow the question, answer, claims and evidence text to be sent to the judge endpoint.",
    ),
    reverse_evidence_order: bool = typer.Option(
        False,
        "--reverse-evidence-order",
        help="Perturbation: prepare bounded ranked-order excerpts once, send that exact set reversed, and record evidence_order=reversed.",
    ),
    prompt_variant: str = typer.Option(
        "standard",
        "--prompt-variant",
        help="Prompt-sensitivity perturbation: standard or strict system instructions (stable output schema).",
    ),
    reverse_answer_order: bool = typer.Option(
        False,
        "--reverse-answer-order",
        help="Position perturbation: send supplied claims in reverse order (same ids/content); records answer_order=reversed.",
    ),
    output: Path | None = typer.Option(
        None, "--output", "-o", help="Write the judge evaluation JSON to this file."
    ),
    json_output: bool = typer.Option(
        False, "--json", is_flag=True, help="Emit the judge evaluation JSON to stdout."
    ),
) -> None:
    """Send an imported answer to an optional LLM judge (experimental, uncalibrated).

    No request is sent without --allow-content-upload. The judge is a model
    estimate, not ground truth; results record prompt/rubric identity, raw
    outputs, valid repeats and raw agreement. Successful results are stored
    as immutable run-scoped records and can be read through the authenticated
    API/Evaluation Lab; no browser-triggered judge call is offered.
    """

    with _errors(json_output):
        if not allow_content_upload:
            raise ConfigError(
                "Explicit consent is required before answer content can be sent to a judge endpoint. "
                "Re-run with --allow-content-upload only after reviewing the endpoint's data policies."
            )
        try:
            config = JudgeModelConfig(
                endpoint=endpoint,
                model=model,
                temperature=temperature,
                top_p=top_p,
                max_tokens=max_tokens,
                seed=seed,
                repeats=repeats,
                timeout_seconds=timeout_seconds,
                max_context_chars=max_context_chars,
                max_chars_per_evidence=max_chars_per_evidence,
                prompt_variant=prompt_variant,
            )
        except ValidationError as exc:
            first = exc.errors()[0]
            location = ".".join(str(part) for part in first.get("loc", ())) or "<root>"
            raise ConfigError(
                f"Invalid judge configuration at {location}: {first.get('msg', 'invalid')}"
            ) from exc
        workspace = _open_workspace(ctx)
        document = load_answer_artifact_document(answers)
        api_key = os.environ.get(api_key_env) or None
        with RunStore(workspace) as store:
            evaluated = judge_answers_for_run(
                store=store,
                workspace=workspace,
                run_id=run_id,
                provider_id=provider,
                answer_document=document,
                config=config,
                answer_order="reversed" if reverse_answer_order else "original",
                consent_to_send_content=allow_content_upload,
                api_key=api_key,
                evidence_order="reversed" if reverse_evidence_order else "ranked",
            )
            saved = store.save_judge_evaluation(run_id=run_id, provider_id=provider, result=evaluated)
            result = saved["result"]
        target: Path | None = None
        if output is not None:
            target = output.expanduser().resolve()
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        if json_output:
            _json_out({"ok": True, **result})
            return
        coverage = result["coverage"]
        summary = result["summary"]
        typer.echo(
            f"Experimental LLM judge evaluation (uncalibrated, single judge) · {run_id} · provider {provider}"
        )
        typer.echo(f"Stored judge evaluation {result['evaluation_id']} at {result['evaluated_at']}")
        typer.echo(f"Model {config.model} · repeats {config.repeats} · endpoint {config.endpoint}")
        typer.echo(
            f"Evaluated {coverage['evaluated_queries']}/{coverage['expected_queries']} selected queries; "
            f"valid repeats {summary['repeats_valid']}/{summary['repeats_planned']}"
        )
        for metric in summary["metrics"].values():
            value = "undefined" if metric["mean"] is None else f"{metric['mean']:.4f}"
            interval = (
                ""
                if metric["ci_low"] is None
                else f"; 95% bootstrap CI [{metric['ci_low']:.4f}, {metric['ci_high']:.4f}]"
            )
            typer.echo(
                f"  {metric['label']}: {value} (n={metric['n']}, missing={metric['missing']}){interval}"
            )
        agreement = summary["agreement"]
        kappa_value = agreement.get("claim_verdict_fleiss_kappa_mean")
        kappa_text = "undefined" if kappa_value is None else f"{kappa_value:.4f}"
        typer.echo(
            f"  Raw modal agreement: claim verdict {agreement['claim_verdict_agreement_mean']}, "
            f"answer-relevance ordinal {agreement['answer_relevance_ordinal_agreement_mean']}; "
            f"claim-verdict Fleiss kappa mean: {kappa_text} "
            f"(n={agreement.get('claim_verdict_fleiss_kappa_n', 0)} answers with defined kappa)"
        )
        typer.echo(
            "LLM judgments are uncalibrated estimates, not ground truth; raw modal repeat agreement and "
            "claim-verdict Fleiss kappa when defined are reported, not human calibration. "
            "No answer generation or composite leaderboard is produced."
        )
        if target is not None:
            typer.echo(f"Wrote {target}")


@answers_app.command("calibration-template")
def answers_calibration_template_command(
    ctx: typer.Context,
    evaluation_id: str = typer.Argument(..., help="Stored judge evaluation id to calibrate against."),
    answers: Path = typer.Option(
        ...,
        "--answers",
        exists=True,
        dir_okay=False,
        readable=True,
        help="Exact JSON answer artifact document used for the judge evaluation.",
    ),
    output: Path | None = typer.Option(
        None, "--output", "-o", help="Write the editable calibration template JSON to this path."
    ),
    json_output: bool = typer.Option(
        False, "--json", is_flag=True, help="Emit the complete calibration template JSON to stdout."
    ),
) -> None:
    """Export a blind human-review worksheet from a stored LLM-judge evaluation.

    The worksheet contains question/answer/claim text and bounded recorded
    evidence excerpts, with item labels left null and no judge verdicts or
    reasons. It is a review aid, not a source of human labels.
    """

    with _errors(json_output):
        if output is None and not json_output:
            raise ConfigError(
                "Pass --output PATH to write an editable calibration template, or --json to print it."
            )
        workspace = _open_workspace(ctx)
        answer_document = load_answer_artifact_document(answers)
        with RunStore(workspace) as store:
            record = store.get_judge_evaluation(evaluation_id)
            if record is None:
                raise NotFoundError(f"Judge evaluation not found: {evaluation_id}")
            result = record.get("result") or {}
            run_id = str((result.get("run") or {}).get("id") or record.get("run_id") or "")
            provider_id = str((result.get("provider") or {}).get("id") or record.get("provider_id") or "")
            if not run_id or not provider_id:
                raise ConfigError("Stored judge evaluation is missing its run or provider identity.")
            run_record, bundle = get_run_context(store, workspace, run_id)
            items = store.items(run_id)
        contexts = {
            str(item["query_id"]): list(item["response"].hits[: run_record.config.k])
            for item in items
            if item["provider_id"] == provider_id
            and item["status"] == "completed"
            and item.get("response") is not None
        }
        template = build_calibration_template(
            evaluation=result,
            answer_document=answer_document,
            query_texts={query.id: query.text for query in bundle.queries},
            contexts=contexts,
        )
        target: Path | None = None
        if output is not None:
            target = output.expanduser().resolve()
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(json.dumps(template, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        if json_output:
            _json_out({"ok": True, **template})
            return
        counts = template["counts"]
        typer.echo(
            f"Wrote blind calibration template for {evaluation_id}: {counts['claim_items']} claim items, "
            f"{counts['answer_relevance_items']} answer-relevance items, "
            f"{counts['skipped_queries_without_valid_repeats']} skipped queries."
        )
        if target is not None:
            typer.echo(f"File: {target}")
        typer.echo(
            "Fill each item's null label using the shown evidence/rubric, then run `answers calibration-score`. "
            "A judge verdict and reason are not included; this is a descriptive review workflow, not ground truth."
        )


@answers_app.command("calibration-score")
def answers_calibration_score_command(
    ctx: typer.Context,
    evaluation_id: str = typer.Argument(..., help="Stored judge evaluation id the worksheet belongs to."),
    labels_file: Path = typer.Option(
        ...,
        "--labels-file",
        exists=True,
        dir_okay=False,
        readable=True,
        help="A copy of the calibration template with item labels filled (null values are treated as missing).",
    ),
    output: Path | None = typer.Option(
        None, "--output", "-o", help="Write the calibration score JSON to this path."
    ),
    bootstrap_samples: int = typer.Option(
        1000,
        "--bootstrap-samples",
        min=0,
        max=20000,
        help="Paired-item bootstrap resamples for coefficient intervals; 0 disables them.",
    ),
    json_output: bool = typer.Option(
        False, "--json", is_flag=True, help="Emit the calibration score JSON to stdout."
    ),
) -> None:
    """Score a filled review worksheet against the stored judge's repeat modes.

    Reports descriptive coverage, raw agreement, Cohen's kappa for claim
    verdicts, and exact/within-one/quadratic-weighted kappa for answer
    relevance. No score is stored and no human-calibration claim is made.
    """

    with _errors(json_output):
        workspace = _open_workspace(ctx)
        with RunStore(workspace) as store:
            record = store.get_judge_evaluation(evaluation_id)
            if record is None:
                raise NotFoundError(f"Judge evaluation not found: {evaluation_id}")
        try:
            annotated = json.loads(labels_file.read_text(encoding="utf-8"))
        except (OSError, UnicodeError, json.JSONDecodeError) as exc:
            raise ConfigError(f"Calibration labels file is not readable JSON: {exc}") from exc
        if not isinstance(annotated, dict):
            raise ConfigError("Calibration labels file must be a JSON object.")
        score = score_calibration(record.get("result") or {}, annotated, bootstrap_samples=bootstrap_samples)
        target: Path | None = None
        if output is not None:
            target = output.expanduser().resolve()
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(json.dumps(score, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        if json_output:
            _json_out({"ok": True, **score})
            return
        coverage = score["coverage"]
        claim = score["claim_verdict"]
        relevance = score["answer_relevance"]
        typer.echo(
            f"Human-review score for {evaluation_id} (descriptive; annotator {score['annotator_id'] or 'unspecified'})"
        )
        typer.echo(
            f"Coverage: {coverage['claim_labeled']}/{coverage['claim_items']} claim items, "
            f"{coverage['answer_relevance_labeled']}/{coverage['answer_relevance_items']} relevance items"
        )

        def ci_text(interval: dict[str, Any]) -> str:
            if interval["low"] is None or interval["high"] is None:
                return f"CI undefined ({interval['defined_samples']}/{interval['samples']} defined resamples)"
            return f"95% bootstrap CI [{interval['low']:.4f}, {interval['high']:.4f}]"

        typer.echo(
            f"Claim verdict agreement: n={claim['n']}, raw agreement={claim['raw_agreement']}, "
            f"Cohen's kappa={claim['cohen_kappa']} ({ci_text(claim['cohen_kappa_ci'])})"
        )
        typer.echo(
            f"Answer-relevance agreement: n={relevance['n']}, exact={relevance['exact_agreement']}, "
            f"within-one={relevance['within_one_agreement']}, "
            f"quadratic-weighted kappa={relevance['quadratic_weighted_kappa']} "
            f"({ci_text(relevance['quadratic_weighted_kappa_ci'])})"
        )
        typer.echo(
            f"Disagreements: {score['disagreement_count']} labeled items; "
            "this is one-reviewer descriptive agreement, not inter-annotator reliability or ground truth."
        )
        if target is not None:
            typer.echo(f"Wrote {target}")


@answers_app.command("calibration-agreement")
def answers_calibration_agreement_command(
    ctx: typer.Context,
    evaluation_id: str = typer.Argument(..., help="Stored judge evaluation id the worksheets belong to."),
    labels_files: list[Path] = typer.Option(
        ...,
        "--labels-file",
        exists=True,
        dir_okay=False,
        readable=True,
        help="Filled calibration worksheet for one annotator; repeat for each additional annotator.",
    ),
    output: Path | None = typer.Option(
        None, "--output", "-o", help="Write the annotator-agreement JSON to this path."
    ),
    bootstrap_samples: int = typer.Option(
        1000,
        "--bootstrap-samples",
        min=0,
        max=20000,
        help="Paired-item bootstrap resamples for pairwise coefficient intervals; 0 disables them.",
    ),
    json_output: bool = typer.Option(
        False, "--json", is_flag=True, help="Emit annotator-agreement JSON to stdout."
    ),
) -> None:
    """Report pairwise agreement among multiple labelled copies of one worksheet.

    Uses the same provenance/item/label validation as calibration-score. Each
    pair reports only items both annotators labelled; coefficients are null
    when undefined. This is not adjudicated consensus, correctness or proof
    that the judge is calibrated.
    """

    with _errors(json_output):
        if len(labels_files) < 2:
            raise ConfigError("Repeat --labels-file at least twice to calculate annotator agreement.")
        workspace = _open_workspace(ctx)
        with RunStore(workspace) as store:
            record = store.get_judge_evaluation(evaluation_id)
            if record is None:
                raise NotFoundError(f"Judge evaluation not found: {evaluation_id}")
        packets: list[dict[str, Any]] = []
        for path in labels_files:
            try:
                packet = json.loads(path.read_text(encoding="utf-8"))
            except (OSError, UnicodeError, json.JSONDecodeError) as exc:
                raise ConfigError(f"Calibration labels file is not readable JSON ({path}): {exc}") from exc
            if not isinstance(packet, dict):
                raise ConfigError(f"Calibration labels file must be a JSON object ({path}).")
            packets.append(packet)
        agreement = score_annotator_agreement(
            record.get("result") or {}, packets, bootstrap_samples=bootstrap_samples
        )
        target: Path | None = None
        if output is not None:
            target = output.expanduser().resolve()
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(json.dumps(agreement, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        if json_output:
            _json_out({"ok": True, **agreement})
            return

        def show(value: float | None) -> str:
            return "undefined" if value is None else f"{value:.4f}"

        def ci_text(interval: dict[str, Any]) -> str:
            if interval["low"] is None or interval["high"] is None:
                return f"CI undefined ({interval['defined_samples']}/{interval['samples']} defined resamples)"
            return f"95% bootstrap CI [{interval['low']:.4f}, {interval['high']:.4f}]"

        summary = agreement["summary"]
        typer.echo(
            f"Annotator agreement for {evaluation_id} (descriptive; {summary['annotator_count']} annotators, "
            f"{summary['pair_count']} pairs)"
        )
        for annotator in agreement["annotators"]:
            typer.echo(
                f"  {annotator['id']}: {annotator['claim_labeled']} claim labels, "
                f"{annotator['answer_relevance_labeled']} relevance labels"
            )
        typer.echo(
            f"Claim verdict — mean pairwise raw agreement {show(summary['claim_mean_pairwise_raw_agreement'])}, "
            f"mean pairwise Cohen's kappa {show(summary['claim_mean_pairwise_cohen_kappa'])} "
            f"(defined pairs {summary['claim_pairs_with_defined_kappa']}/{summary['pair_count']})"
        )
        typer.echo(
            f"Answer relevance — mean pairwise exact {show(summary['answer_relevance_mean_pairwise_exact_agreement'])}, "
            f"within-one {show(summary['answer_relevance_mean_pairwise_within_one_agreement'])}, "
            f"quadratic-weighted kappa {show(summary['answer_relevance_mean_pairwise_quadratic_weighted_kappa'])} "
            f"(defined pairs {summary['answer_relevance_pairs_with_defined_kappa']}/{summary['pair_count']})"
        )
        for pair in agreement["pairwise"]:
            pair_claim = pair["claim_verdict"]
            pair_relevance = pair["answer_relevance"]
            typer.echo(
                f"  {pair['left']} vs {pair['right']}: claim kappa {show(pair_claim['cohen_kappa'])} "
                f"(n={pair_claim['n']}, {ci_text(pair_claim['cohen_kappa_ci'])}); "
                f"relevance QWK {show(pair_relevance['quadratic_weighted_kappa'])} "
                f"(n={pair_relevance['n']}, {ci_text(pair_relevance['quadratic_weighted_kappa_ci'])})"
            )
        typer.echo(
            "Per-pair agreement and confidence details are in JSON; no consensus label is created and this is not a validity claim."
        )
        if target is not None:
            typer.echo(f"Wrote {target}")


def main() -> None:
    app()


if __name__ == "__main__":
    main()
