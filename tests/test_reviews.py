"""Append-only human review queue for generated queries and relevance judgments."""

from __future__ import annotations

import pytest
from typer.testing import CliRunner

from copilot_rag_benchmark.cli import app
from copilot_rag_benchmark.datasets import DatasetStore, content_sha256
from copilot_rag_benchmark.errors import ConfigError, NotFoundError
from copilot_rag_benchmark.reviews import (
    build_review_queue,
    record_annotation_review,
    review_history,
)
from copilot_rag_benchmark.store import RunStore
from copilot_rag_benchmark.workspace import Workspace

runner = CliRunner()


def _bundle(workspace: Workspace):
    return DatasetStore(workspace).load("synthetic-enterprise", "1.0.0")


def test_review_queue_tracks_accept_edit_reject_with_append_only_history(workspace: Workspace) -> None:
    bundle = _bundle(workspace)
    query = bundle.queries[0]
    judgment = bundle.judgments[0]
    with RunStore(workspace) as store:
        initial = build_review_queue(store, bundle)
        assert initial["counts"]["pending"] == len(bundle.queries) + len(bundle.judgments)
        assert initial["counts"]["resolved"] == 0

        accepted = record_annotation_review(
            store,
            bundle,
            target_type="query",
            query_id=query.id,
            document_id=None,
            action="accept",
            reviewer="reviewer-a",
            note="clear and grounded",
        )
        edited = record_annotation_review(
            store,
            bundle,
            target_type="query",
            query_id=query.id,
            document_id=None,
            action="edit",
            reviewer="reviewer-b",
            note="clarify wording",
            after={"text": "Clarified synthetic question wording?"},
        )
        record_annotation_review(
            store,
            bundle,
            target_type="judgment",
            query_id=judgment.query_id,
            document_id=judgment.document_id,
            action="reject",
            reviewer="reviewer-a",
            note="grade is too generous",
        )
        queue = build_review_queue(store, bundle, include_resolved=True)
        resolved_query = next(
            item
            for item in queue["resolved"]
            if item["target_type"] == "query" and item["query_id"] == query.id
        )
        assert resolved_query["status"] == "edited"
        assert resolved_query["latest_review"]["id"] == edited.id
        assert resolved_query["latest_review"]["after"]["text"] == "Clarified synthetic question wording?"
        assert queue["counts"]["rejected"] == 1
        assert queue["counts"]["resolved"] == 2
        assert queue["counts"]["pending"] == initial["counts"]["pending"] - 2
        history = review_history(store, bundle)
        assert [item.action for item in history] == ["accept", "edit", "reject"]
        assert history[0].id == accepted.id and history[0].before == query.model_dump(mode="json")
        assert history[1].before == query.model_dump(mode="json")
        assert history[2].query_id == judgment.query_id
        assert history[2].action == "reject"


def test_changed_dataset_content_invalidates_old_decisions(workspace: Workspace) -> None:
    bundle = _bundle(workspace)
    with RunStore(workspace) as store:
        record_annotation_review(
            store,
            bundle,
            target_type="query",
            query_id=bundle.queries[0].id,
            document_id=None,
            action="accept",
            reviewer="reviewer",
        )
        changed = bundle.model_copy(
            update={
                "queries": [
                    bundle.queries[0].model_copy(update={"text": "Changed generated question?"}),
                    *bundle.queries[1:],
                ]
            }
        )
        queue = build_review_queue(store, changed, include_resolved=True)
        assert queue["counts"]["resolved"] == 0
        assert queue["dataset_sha256"] == content_sha256(changed)
        assert all(item["status"] == "pending" for item in queue["pending"])


def test_review_validation_is_fail_closed(workspace: Workspace) -> None:
    bundle = _bundle(workspace)
    query = bundle.queries[0]
    judgment = bundle.judgments[0]
    with RunStore(workspace) as store:
        with pytest.raises(ConfigError, match="rationale"):
            record_annotation_review(
                store, bundle, target_type="query", query_id=query.id, document_id=None,
                action="reject", reviewer="r", note="",
            )
        with pytest.raises(ConfigError, match="after"):
            record_annotation_review(
                store, bundle, target_type="query", query_id=query.id, document_id=None,
                action="edit", reviewer="r", note="fix", after=None,
            )
        with pytest.raises(ConfigError, match="identity"):
            record_annotation_review(
                store, bundle, target_type="query", query_id=query.id, document_id=None,
                action="edit", reviewer="r", note="rename", after={"id": "hijacked"},
            )
        with pytest.raises(ConfigError, match="does not implement|text"):
            record_annotation_review(
                store, bundle, target_type="query", query_id=query.id, document_id=None,
                action="edit", reviewer="r", note="bad", after={"text": " "},
            )
        with pytest.raises(NotFoundError, match="Review target"):
            record_annotation_review(
                store, bundle, target_type="judgment", query_id=judgment.query_id,
                document_id="not-a-document", action="accept", reviewer="r",
            )
        with pytest.raises(ConfigError, match="requires document_id"):
            record_annotation_review(
                store, bundle, target_type="judgment", query_id=judgment.query_id,
                document_id=None, action="accept", reviewer="r",
            )
        assert review_history(store, bundle) == []


def test_review_cli_queue_record_and_history(workspace: Workspace) -> None:
    bundle = _bundle(workspace)
    base = ["-w", str(workspace.root), "datasets"]
    initial = runner.invoke(app, [*base, "review-queue", "synthetic-enterprise", "--version", "1.0.0", "--json"])
    assert initial.exit_code == 0, initial.output
    assert '"pending": 126' in initial.output
    query = bundle.queries[0]
    recorded = runner.invoke(
        app,
        [
            *base, "review-record", "synthetic-enterprise", "--version", "1.0.0",
            "--type", "query", "--query-id", query.id, "--action", "edit",
            "--reviewer", "cli-reviewer", "--note", "clarified", "--after-json",
            '{"text":"CLI clarified question?"}', "--json",
        ],
    )
    assert recorded.exit_code == 0, recorded.output
    assert '"action": "edit"' in recorded.output
    assert "CLI clarified question?" in recorded.output
    history = runner.invoke(app, [*base, "review-history", "synthetic-enterprise", "--json"])
    assert history.exit_code == 0, history.output
    assert "cli-reviewer" in history.output
    human = runner.invoke(app, [*base, "review-queue", "synthetic-enterprise"])
    assert human.exit_code == 0
    assert "125 pending" in human.output
    bad_after = runner.invoke(
        app,
        [
            *base, "review-record", "synthetic-enterprise", "--type", "query",
            "--query-id", query.id, "--action", "edit", "--reviewer", "r", "--note", "x",
            "--after-json", "[]", "--json",
        ],
    )
    assert bad_after.exit_code == 2
    assert "JSON object" in bad_after.output


def test_accept_reject_with_after_is_rejected_without_recording(workspace: Workspace) -> None:
    bundle = _bundle(workspace)
    query = bundle.queries[0]
    with RunStore(workspace) as store:
        with pytest.raises(ConfigError, match="after is only allowed for edit actions"):
            record_annotation_review(
                store,
                bundle,
                target_type="query",
                query_id=query.id,
                document_id=None,
                action="accept",
                reviewer="reviewer-a",
                after={"text": "must not be silently dropped"},
            )
        assert review_history(store, bundle) == []
