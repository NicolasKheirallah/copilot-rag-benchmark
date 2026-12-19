"""Deterministic extractive answer baseline: selection, provenance, coverage and CLI."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest
from typer.testing import CliRunner

from copilot_rag_benchmark.answer_evaluation import answer_tokens, evaluate_answers_for_run
from copilot_rag_benchmark.cli import app
from copilot_rag_benchmark.errors import ConfigError
from copilot_rag_benchmark.extractive_answers import (
    EXTRACTIVE_ANSWER_GENERATOR,
    EXTRACTIVE_ANSWER_LIMITATIONS,
    generate_extractive_answer,
    generate_extractive_answers_for_run,
)
from copilot_rag_benchmark.models import AnswerArtifactDocument, Query, RetrievedHit
from copilot_rag_benchmark.store import RunStore
from copilot_rag_benchmark.workspace import Workspace


def _direct_hits() -> list[RetrievedHit]:
    return [
        RetrievedHit(rank=77, document_id="d-parking", text="Parking memo mentions work."),
        RetrievedHit(
            rank=5,
            document_id="d-guidance",
            text="Remote work is allowed three days per week. This policy starts Monday.",
        ),
        RetrievedHit(
            rank=1,
            document_id="d-policy",
            text="Current policy requires manager approval for remote work. Remote work can be requested.",
        ),
    ]


def test_extractive_answer_ranks_sentences_by_query_terms_and_uses_context_positions() -> None:
    query = Query(id="q-remote", text="What is the current policy for remote work?")
    outcome = generate_extractive_answer(query, _direct_hits(), max_claims=2, max_quote_chars=400)
    artifact = outcome["artifact"]
    assert artifact.query_id == "q-remote" and artifact.status == "answered"
    assert len(artifact.claims) == 2
    # Ranking is by distinct query-term overlap, then quoted-token count and
    # context position. RetrievedHit.rank is not the citation rank.
    assert [claim.citations[0].hit_rank for claim in artifact.claims] == [3, 3]
    assert artifact.claims[0].text == "Current policy requires manager approval for remote work."
    assert artifact.claims[1].text == "Remote work can be requested."
    assert artifact.answer_text == " ".join(claim.text for claim in artifact.claims)
    for claim in artifact.claims:
        assert claim.text == claim.citations[0].quote
        assert answer_tokens(claim.text)
    assert outcome["diagnostics"]["status"] == "answered"
    assert outcome["diagnostics"]["selected_claims"][0]["matched_query_terms"] == [
        "current",
        "policy",
        "remote",
        "work",
    ]
    # Stable ordering and metadata-free output make repeated runs identical.
    again = generate_extractive_answer(query, _direct_hits(), max_claims=2, max_quote_chars=400)
    assert again == outcome


def test_extractive_answer_clips_on_token_boundary_deduplicates_and_abstains() -> None:
    query = Query(id="q-remote", text="What is the current policy for remote work?")
    clipped = generate_extractive_answer(query, _direct_hits(), max_claims=1, max_quote_chars=30)
    claim = clipped["artifact"].claims[0]
    assert claim.text == "current policy requires"
    assert answer_tokens(claim.text) == ["current", "policy", "requires"]
    assert claim.citations[0].hit_rank == 3

    duplicate_hits = [
        RetrievedHit(rank=1, document_id="a", text="Remote work is allowed. Remote work is allowed."),
        RetrievedHit(rank=2, document_id="b", text="Remote work is allowed."),
    ]
    deduped = generate_extractive_answer(query, duplicate_hits, max_claims=5, max_quote_chars=400)
    assert len(deduped["artifact"].claims) == 1

    abstained = generate_extractive_answer(
        Query(id="q-none", text="quantum subterranean xylophone"), _direct_hits()
    )
    assert abstained["artifact"].status == "abstained"
    assert abstained["artifact"].answer_text == "" and abstained["artifact"].claims == []
    assert abstained["diagnostics"]["candidate_sentence_count"] == 0
    empty = generate_extractive_answer(Query(id="q-empty", text="remote work"), [])
    assert empty["artifact"].status == "abstained"


@pytest.mark.parametrize("max_claims,max_quote_chars", [(0, 400), (6, 400), (2, 19), (2, 2001)])
def test_extractive_answer_rejects_out_of_range_parameters(max_claims: int, max_quote_chars: int) -> None:
    with pytest.raises(ConfigError, match="max_claims|max_quote_chars"):
        generate_extractive_answer(
            Query(id="q", text="remote work"), [], max_claims=max_claims, max_quote_chars=max_quote_chars
        )


def test_extractive_answers_for_run_produce_valid_document_that_evaluates(
    workspace: Workspace, bundle, run_local, config_factory
) -> None:
    run_id = run_local(config=config_factory(keys=("local-bm25",), k=5, bootstrap_samples=10))["run_id"]
    with RunStore(workspace) as store:
        generated = generate_extractive_answers_for_run(
            store=store, workspace=workspace, run_id=run_id, provider_id="local-bm25"
        )
        again = generate_extractive_answers_for_run(
            store=store, workspace=workspace, run_id=run_id, provider_id="local-bm25"
        )
    assert generated == again
    assert generated["kind"] == "extractive_answer_generation"
    assert generated["generator"]["id"] == EXTRACTIVE_ANSWER_GENERATOR["id"]
    assert generated["generator"]["parameters"] == {"max_claims": 2, "max_quote_chars": 400}
    assert generated["limitations"] == EXTRACTIVE_ANSWER_LIMITATIONS
    assert generated["coverage"]["partial"] is False
    assert generated["coverage"]["expected_queries"] == len(bundle.queries)
    assert generated["coverage"]["generated_answers"] == len(bundle.queries)

    document = generated["document"]
    assert document["schema_version"] == "1.0"
    assert document["producer"]["kind"] == "deterministic-extractive-answer-baseline"
    assert document["producer"]["generator"]["parameters"] == {"max_claims": 2, "max_quote_chars": 400}
    assert document["producer"]["run"]["id"] == run_id
    assert document["producer"]["provider"]["id"] == "local-bm25"
    assert document["producer"]["context"]["top_k"] == 5
    assert document["producer"]["limitations"] == EXTRACTIVE_ANSWER_LIMITATIONS
    assert "generated_at" not in document["producer"]
    parsed = AnswerArtifactDocument.model_validate(document)
    assert len(parsed.answers) == len(bundle.queries)
    for artifact in parsed.answers:
        if artifact.status == "answered":
            assert artifact.claims
            for claim in artifact.claims:
                assert claim.citations[0].hit_rank <= 5
                assert claim.text == claim.citations[0].quote
        else:
            assert artifact.claims == [] and artifact.answer_text == ""

    assert generated["summary"]["answers_generated"] == len(bundle.queries)
    assert generated["summary"]["answered"] + generated["summary"]["abstained"] == len(bundle.queries)
    assert generated["summary"]["claims_generated"] == sum(len(a.claims) for a in parsed.answers)

    with RunStore(workspace) as store:
        evaluated = evaluate_answers_for_run(
            store=store,
            workspace=workspace,
            run_id=run_id,
            provider_id="local-bm25",
            answer_document=parsed,
            bootstrap_samples=10,
        )
    assert evaluated["coverage"]["partial"] is False
    assert evaluated["coverage"]["evaluated_queries"] == len(bundle.queries)
    assert evaluated["answer_artifact"]["producer"]["generator"]["id"] == EXTRACTIVE_ANSWER_GENERATOR["id"]
    summary = evaluated["summary"]["metrics"]
    if generated["summary"]["claims_generated"]:
        assert summary["citation_in_context_rate"]["mean"] == 1.0
        assert summary["claim_citation_coverage"]["mean"] == 1.0
        assert summary["citation_quote_match_rate"]["mean"] == 1.0
        # Structural metric perfection is expected from copying quotes and
        # valid context ranks; the reference metric is not implied to be perfect.
        assert summary["reference_token_f1"]["mean"] is not None


def test_extractive_answers_unknown_provider_and_explicit_partial_coverage(
    workspace: Workspace, bundle, run_local, config_factory
) -> None:
    run_id = run_local(config=config_factory(keys=("local-bm25",), k=5, bootstrap_samples=10))["run_id"]
    missing_query_id = bundle.queries[0].id
    with RunStore(workspace) as store:
        with pytest.raises(ConfigError, match="not part of run"):
            generate_extractive_answers_for_run(
                store=store, workspace=workspace, run_id=run_id, provider_id="no-such-provider"
            )
        with store.transaction() as connection:
            connection.execute(
                "UPDATE run_items SET status = 'failed', response_json = NULL, evaluation_json = NULL "
                "WHERE run_id = ? AND query_id = ? AND provider_id = ?",
                (run_id, missing_query_id, "local-bm25"),
            )
        with pytest.raises(ConfigError, match="Extractive answer generation is incomplete"):
            generate_extractive_answers_for_run(
                store=store, workspace=workspace, run_id=run_id, provider_id="local-bm25"
            )
        partial = generate_extractive_answers_for_run(
            store=store,
            workspace=workspace,
            run_id=run_id,
            provider_id="local-bm25",
            allow_partial=True,
        )
    assert partial["coverage"]["partial"] is True
    assert partial["coverage"]["missing_retrieval_ids"] == [missing_query_id]
    assert partial["coverage"]["generated_answers"] == len(bundle.queries) - 1
    assert missing_query_id not in [answer["query_id"] for answer in partial["document"]["answers"]]
    # allow_partial with zero completed contexts must still fail closed, never
    # emit an empty answer document.
    with (
        pytest.raises(ConfigError, match="No selected query has a completed retrieval context"),
        RunStore(workspace) as store,
        store.transaction() as connection,
    ):
        connection.execute(
            "UPDATE run_items SET status = 'failed', response_json = NULL WHERE run_id = ?", (run_id,)
        )
        generate_extractive_answers_for_run(
            store=store, workspace=workspace, run_id=run_id, provider_id="local-bm25", allow_partial=True
        )


def test_answers_generate_cli_writes_artifact_and_evaluates_without_network(
    workspace: Workspace, bundle, run_local, config_factory, tmp_path: Path
) -> None:
    run_id = run_local(config=config_factory(keys=("local-bm25",), k=5, bootstrap_samples=10))["run_id"]
    target = tmp_path / "extractive-answers.json"
    runner = CliRunner()
    generated = runner.invoke(
        app,
        [
            "-w",
            str(workspace.root),
            "answers",
            "generate",
            "--run",
            run_id,
            "--provider",
            "local-bm25",
            "--output",
            str(target),
        ],
    )
    assert generated.exit_code == 0, generated.output
    assert "Deterministic extractive answer baseline (experimental)" in generated.stdout
    assert "no provider, LLM or judge was called" in generated.stdout
    assert "Wrote answer-artifact document to" in generated.stdout
    document: dict[str, Any] = json.loads(target.read_text(encoding="utf-8"))
    assert document["producer"]["generator"]["id"] == EXTRACTIVE_ANSWER_GENERATOR["id"]
    assert len(document["answers"]) == len(bundle.queries)
    AnswerArtifactDocument.model_validate(document)

    json_only = runner.invoke(
        app,
        [
            "-w",
            str(workspace.root),
            "answers",
            "generate",
            "--run",
            run_id,
            "--provider",
            "local-bm25",
            "--json",
        ],
    )
    assert json_only.exit_code == 0, json_only.output
    assert json.loads(json_only.stdout) == document

    evaluated = runner.invoke(
        app,
        [
            "-w",
            str(workspace.root),
            "answers",
            "evaluate",
            "--run",
            run_id,
            "--provider",
            "local-bm25",
            "--answers",
            str(target),
            "--json",
        ],
    )
    assert evaluated.exit_code == 0, evaluated.output
    payload = json.loads(evaluated.stdout)
    assert payload["ok"] is True
    assert payload["coverage"]["evaluated_queries"] == len(bundle.queries)
    assert payload["answer_artifact"]["producer"]["generator"]["id"] == EXTRACTIVE_ANSWER_GENERATOR["id"]
