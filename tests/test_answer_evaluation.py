"""Deterministic grounded-answer artifact evaluation: worked examples and workflow."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest
from pydantic import ValidationError
from typer.testing import CliRunner

from copilot_rag_benchmark.answer_evaluation import (
    ANSWER_EVALUATOR,
    ANSWER_LIMITATIONS,
    ANSWER_METRIC_DEFINITIONS,
    answer_tokens,
    evaluate_answer_artifact,
    evaluate_answers_for_run,
    load_answer_artifact_document,
    summarize_answer_evaluations,
)
from copilot_rag_benchmark.cli import app
from copilot_rag_benchmark.errors import ConfigError, NotFoundError
from copilot_rag_benchmark.models import (
    AnswerArtifact,
    AnswerArtifactDocument,
    AnswerCitation,
    AnswerClaim,
    Query,
    RetrievedHit,
)
from copilot_rag_benchmark.store import RunStore
from copilot_rag_benchmark.workspace import Workspace


def test_answer_artifact_contract_rejects_ambiguous_or_empty_structures() -> None:
    valid = AnswerArtifact(
        query_id="q1",
        answer_text="Policy answer.",
        claims=[AnswerClaim(id="c1", text="Policy answer.", citations=[AnswerCitation(hit_rank=1)])],
    )
    assert valid.status == "answered"
    assert AnswerArtifactDocument(answers=[valid]).schema_version == "1.0"
    with pytest.raises(ValidationError, match="non-empty answer_text"):
        AnswerArtifact(query_id="q1", status="answered", answer_text="   ")
    with pytest.raises(ValidationError, match="claim ids must be unique"):
        AnswerArtifact(
            query_id="q1",
            answer_text="Answer",
            claims=[AnswerClaim(id="c1", text="a"), AnswerClaim(id="c1", text="b")],
        )
    with pytest.raises(ValidationError, match="hit ranks must be unique"):
        AnswerClaim(
            id="c1", text="claim", citations=[AnswerCitation(hit_rank=1), AnswerCitation(hit_rank=1)]
        )
    with pytest.raises(ValidationError):
        AnswerCitation(hit_rank=0)
    with pytest.raises(ValidationError, match="at most one artifact"):
        AnswerArtifactDocument(
            answers=[
                AnswerArtifact(query_id="q1", answer_text="a"),
                AnswerArtifact(query_id="q1", answer_text="b"),
            ]
        )
    with pytest.raises(ValidationError, match="unsupported answer artifact schema"):
        AnswerArtifactDocument(schema_version="2.0", answers=[])
    abstained = AnswerArtifact(query_id="q-unanswerable", status="abstained", answer_text="", claims=[])
    assert abstained.answer_text == ""


def test_answer_artifact_loader_reports_readable_errors(tmp_path: Path) -> None:
    missing = tmp_path / "missing.json"
    with pytest.raises(ConfigError, match="Could not read"):
        load_answer_artifact_document(missing)
    bad_json = tmp_path / "bad.json"
    bad_json.write_text("{not json", encoding="utf-8")
    with pytest.raises(ConfigError, match="not valid JSON"):
        load_answer_artifact_document(bad_json)
    wrong_shape = tmp_path / "wrong.json"
    wrong_shape.write_text(json.dumps([{"query_id": "q1"}]), encoding="utf-8")
    with pytest.raises(ConfigError, match="JSON object"):
        load_answer_artifact_document(wrong_shape)
    invalid = tmp_path / "invalid.json"
    invalid.write_text(json.dumps({"answers": [{"query_id": "q1"}]}), encoding="utf-8")
    with pytest.raises(ConfigError, match="Invalid answer artifact document"):
        load_answer_artifact_document(invalid)


def _hand_example() -> tuple[Query, list[RetrievedHit], AnswerArtifact]:
    query = Query(
        id="q-policy",
        text="What does the purchase policy require?",
        expected_answer="The policy requires manager approval before purchase.",
    )
    hits = [
        RetrievedHit(
            rank=1,
            document_id="d1",
            text="Policy: all purchases above 10000 dollars require manager approval before purchase.",
        ),
        RetrievedHit(rank=2, document_id="d2", text="An unrelated memo about parking."),
        RetrievedHit(rank=3, document_id="d3", text="A below-threshold policy note."),
        RetrievedHit(rank=4, document_id=None, text="An unmapped relevant-looking note."),
        RetrievedHit(rank=5, document_id="d5", text="An unjudged result."),
    ]
    artifact = AnswerArtifact(
        query_id="q-policy",
        answer_text="The policy requires manager approval before purchase.",
        claims=[
            AnswerClaim(
                id="c1",
                text="Purchases require manager approval.",
                citations=[
                    AnswerCitation(hit_rank=1, quote="MANAGER approval, before purchase."),
                ],
            ),
            AnswerClaim(
                id="c2", text="Parking is relevant.", citations=[AnswerCitation(hit_rank=2)]
            ),
            AnswerClaim(
                id="c3",
                text="Multiple citations.",
                citations=[AnswerCitation(hit_rank=3), AnswerCitation(hit_rank=4)],
            ),
            AnswerClaim(
                id="c4",
                text="One invalid and one unjudged citation.",
                citations=[
                    AnswerCitation(hit_rank=99, quote="not in any hit"),
                    AnswerCitation(hit_rank=5),
                ],
            ),
            AnswerClaim(id="c5", text="No citation is supplied."),
        ],
    )
    return query, hits, artifact


def test_deterministic_citation_and_reference_metrics_match_worked_example() -> None:
    query, hits, artifact = _hand_example()
    result = evaluate_answer_artifact(
        artifact,
        query=query,
        hits=hits,
        judgments={"d1": 2, "d2": 0, "d3": 1},
        relevance_threshold=2,
    )
    metrics = result["metrics"]
    diag = result["diagnostics"]
    # Six citation occurrences across five claims: ranks [1], [2], [3,4], [99,5], [].
    assert diag["claims_total"] == 5
    assert diag["citation_occurrences"] == 6
    assert diag["citations_in_context"] == 5
    assert diag["citations_out_of_range"] == 1
    assert diag["citations_relevant"] == 1  # only d1 (grade 2 >= threshold 2)
    assert diag["citations_below_threshold"] == 2  # d2 grade 0 and d3 grade 1 < threshold 2
    assert diag["citations_unmapped"] == 1  # rank 4 has no corpus id
    assert diag["citations_unjudged"] == 1  # d5 has no qrel
    assert diag["claims_with_valid_citation"] == 4  # c1,c2,c3,c4; c5 has none
    assert diag["claims_with_relevant_citation"] == 1
    assert diag["citations_with_quote"] == 2
    assert diag["citation_quotes_matched"] == 1
    assert metrics["citation_in_context_rate"] == pytest.approx(5 / 6)
    assert metrics["citation_relevant_rate"] == pytest.approx(1 / 6)
    assert metrics["claim_citation_coverage"] == pytest.approx(4 / 5)
    assert metrics["claim_relevant_citation_rate"] == pytest.approx(1 / 5)
    assert metrics["citation_quote_match_rate"] == pytest.approx(1 / 2)
    assert metrics["reference_token_f1"] == 1.0
    assert metrics["reference_exact_match"] == 1.0
    assert result["cited_ranks"] == [1, 2, 3, 4, 5, 99]
    by_claim = {claim["claim_id"]: claim for claim in result["claims"]}
    assert by_claim["c2"]["citations"][0]["judged_relevant"] is False
    assert by_claim["c1"]["citations"][0]["quote_matched"] is True
    assert by_claim["c4"]["citations"][0]["quote_matched"] is None
    assert by_claim["c4"]["has_valid_citation"] is True  # rank 5 resolved, even though unjudged


def test_undefined_metrics_are_none_not_zero_and_abstention_scores_zero_reference() -> None:
    query = Query(id="q", text="Question", expected_answer="The expected answer.")
    no_claims = AnswerArtifact(query_id="q", answer_text="The expected answer.", claims=[])
    result = evaluate_answer_artifact(no_claims, query=query, hits=[])
    metrics = result["metrics"]
    assert metrics["claim_citation_coverage"] is None
    assert metrics["claim_relevant_citation_rate"] is None
    assert metrics["citation_in_context_rate"] is None
    assert metrics["citation_relevant_rate"] is None
    assert metrics["citation_quote_match_rate"] is None
    assert metrics["reference_token_f1"] == 1.0
    assert metrics["reference_exact_match"] == 1.0

    abstained = AnswerArtifact(query_id="q", status="abstained", answer_text="", claims=[])
    abstained_result = evaluate_answer_artifact(abstained, query=query, hits=[])
    assert abstained_result["metrics"]["reference_token_f1"] == 0.0
    assert abstained_result["metrics"]["reference_exact_match"] == 0.0
    assert abstained_result["metrics"]["claim_citation_coverage"] is None
    assert abstained_result["status"] == "abstained"

    no_reference = Query(id="q2", text="Question with no reference", expected_answer=None)
    no_reference_result = evaluate_answer_artifact(
        AnswerArtifact(query_id="q2", answer_text="Some answer"), query=no_reference, hits=[]
    )
    assert no_reference_result["metrics"]["reference_token_f1"] is None
    assert no_reference_result["metrics"]["reference_exact_match"] is None


def test_reference_overlap_is_lexical_token_f1_not_semantic() -> None:
    query = Query(
        id="q2",
        text="Question",
        expected_answer="The policy requires manager approval before purchase.",
    )
    short = AnswerArtifact(query_id="q2", answer_text="manager approval")
    result = evaluate_answer_artifact(short, query=query, hits=[])
    # 2 shared tokens / (2 answer tokens, 7 reference tokens): P=1, R=2/7, F1=4/9.
    assert result["metrics"]["reference_token_f1"] == pytest.approx(4 / 9)
    assert result["metrics"]["reference_exact_match"] == 0.0
    assert answer_tokens("Café,  DON'T — 42%!") == ["café", "don", "t", "42"]
    paraphrase = AnswerArtifact(query_id="q2", answer_text="Buying needs a boss's consent.")
    assert evaluate_answer_artifact(paraphrase, query=query, hits=[])["metrics"]["reference_token_f1"] < 0.5
    wrong_query_artifact = AnswerArtifact(query_id="other", answer_text="x")
    with pytest.raises(ConfigError, match="query_id"):
        evaluate_answer_artifact(wrong_query_artifact, query=query, hits=[])


def _answer_document_for(
    bundle,
    *,
    only_query_ids: set[str] | None = None,
    with_claims: bool = True,
) -> AnswerArtifactDocument:
    answers: list[AnswerArtifact] = []
    for query in bundle.queries:
        if only_query_ids is not None and query.id not in only_query_ids:
            continue
        claims: list[AnswerClaim] = []
        if with_claims:
            claims = [
                AnswerClaim(
                    id="claim-1",
                    text=query.expected_answer or "",
                    citations=[AnswerCitation(hit_rank=1)],
                )
            ]
        answers.append(
            AnswerArtifact(
                query_id=query.id,
                answer_text=query.expected_answer or "",
                claims=claims,
            )
        )
    return AnswerArtifactDocument(
        producer={"kind": "test-fixture", "note": "Expected answers used as synthetic outputs."},
        answers=answers,
    )


def test_evaluate_answers_for_run_covers_all_queries_and_rejects_partial_silently(
    workspace: Workspace, bundle, config_factory, run_local
) -> None:
    config = config_factory(keys=("local-bm25",), k=5, bootstrap_samples=10)
    run = run_local(config=config)
    run_id = run["run_id"]
    document = _answer_document_for(bundle)
    result = evaluate_answers_for_run(
        store=RunStore(workspace),
        workspace=workspace,
        run_id=run_id,
        provider_id="local-bm25",
        answer_document=document,
    )
    assert result["schema_version"] == "1.0"
    assert result["kind"] == "grounded_answer_evaluation"
    assert result["evaluator"]["id"] == ANSWER_EVALUATOR["id"]
    assert result["coverage"] == {
        "expected_queries": len(bundle.queries),
        "evaluated_queries": len(bundle.queries),
        "missing_answer_ids": [],
        "missing_retrieval_ids": [],
        "partial": False,
    }
    assert len(result["results"]) == len(bundle.queries)
    assert result["summary"]["metrics"]["reference_token_f1"]["mean"] == 1.0
    assert result["summary"]["metrics"]["reference_token_f1"]["n"] == len(bundle.queries)
    assert result["summary"]["metrics"]["citation_in_context_rate"]["mean"] == 1.0
    assert result["summary"]["metrics"]["claim_citation_coverage"]["mean"] == 1.0
    assert result["limitations"] == ANSWER_LIMITATIONS
    assert "does not generate answers" in result["limitations"][0]
    assert "deterministic extractive baseline" in result["limitations"][0]
    assert result["answer_artifact"]["producer"]["kind"] == "test-fixture"
    # A partial document must be rejected unless allow_partial is explicit.
    one_id = bundle.queries[0].id
    partial_document = _answer_document_for(bundle, only_query_ids={one_id}, with_claims=False)
    with pytest.raises(ConfigError, match="incomplete"):
        evaluate_answers_for_run(
            store=RunStore(workspace),
            workspace=workspace,
            run_id=run_id,
            provider_id="local-bm25",
            answer_document=partial_document,
        )
    partial = evaluate_answers_for_run(
        store=RunStore(workspace),
        workspace=workspace,
        run_id=run_id,
        provider_id="local-bm25",
        answer_document=partial_document,
        allow_partial=True,
    )
    assert partial["coverage"]["evaluated_queries"] == 1
    assert partial["coverage"]["partial"] is True
    assert partial["coverage"]["missing_answer_ids"] == [q.id for q in bundle.queries[1:]]
    assert partial["summary"]["answers_evaluated"] == 1
    assert partial["summary"]["metrics"]["claim_citation_coverage"]["mean"] is None
    with pytest.raises(ConfigError, match="not part of run"):
        evaluate_answers_for_run(
            store=RunStore(workspace),
            workspace=workspace,
            run_id=run_id,
            provider_id="not-a-provider",
            answer_document=document,
        )
    unknown_document = AnswerArtifactDocument(
        answers=[AnswerArtifact(query_id="q-not-selected", answer_text="unknown")]
    )
    with pytest.raises(ConfigError, match="outside the run's selected queries"):
        evaluate_answers_for_run(
            store=RunStore(workspace),
            workspace=workspace,
            run_id=run_id,
            provider_id="local-bm25",
            answer_document=unknown_document,
            allow_partial=True,
        )


def test_summary_bootstrap_is_seeded_macro_and_handles_undefined_values() -> None:
    results = [
        {"status": "answered", "metrics": {"reference_token_f1": 1.0, "claim_citation_coverage": None}},
        {"status": "answered", "metrics": {"reference_token_f1": 0.5, "claim_citation_coverage": None}},
        {"status": "abstained", "metrics": {"reference_token_f1": 0.0, "claim_citation_coverage": None}},
    ]
    first = summarize_answer_evaluations(results, bootstrap_samples=50, seed=7)
    second = summarize_answer_evaluations(results, bootstrap_samples=50, seed=7)
    assert first == second
    metric = first["metrics"]["reference_token_f1"]
    assert metric["mean"] == pytest.approx(0.5)
    assert metric["n"] == 3
    assert metric["missing"] == 0
    assert metric["ci_low"] is not None and metric["ci_high"] is not None
    assert first["metrics"]["claim_citation_coverage"]["n"] == 0
    assert first["metrics"]["claim_citation_coverage"]["mean"] is None
    assert first["status_counts"] == {"answered": 2, "abstained": 1}
    assert set(first["metrics"]) == set(ANSWER_METRIC_DEFINITIONS)
    assert "not proof" in ANSWER_METRIC_DEFINITIONS["claim_relevant_citation_rate"]["definition"]


def test_answers_evaluate_cli_json_and_partial_contract(
    workspace: Workspace,
    bundle,
    tmp_path: Path,
    config_factory,
    run_local,
) -> None:
    config = config_factory(keys=("local-bm25",), k=5, bootstrap_samples=10)
    run_id = run_local(config=config)["run_id"]
    answer_path = tmp_path / "answers.json"
    one_id = bundle.queries[0].id
    document = _answer_document_for(bundle, only_query_ids={one_id}, with_claims=False)
    answer_path.write_text(json.dumps(document.model_dump(mode="json")), encoding="utf-8")
    runner = CliRunner()
    base = [
        "-w",
        str(workspace.root),
        "answers",
        "evaluate",
        "--run",
        run_id,
        "--provider",
        "local-bm25",
        "--answers",
        str(answer_path),
        "--json",
    ]
    rejected = runner.invoke(app, base)
    assert rejected.exit_code == 2
    rejected_payload: dict[str, Any] = json.loads(rejected.stdout)
    assert rejected_payload["ok"] is False
    assert rejected_payload["error"]["code"] == "CONFIG_ERROR"
    accepted = runner.invoke(app, [*base, "--allow-partial"])
    assert accepted.exit_code == 0, accepted.output
    payload = json.loads(accepted.stdout)
    assert payload["ok"] is True
    assert payload["kind"] == "grounded_answer_evaluation"
    assert payload["evaluation_id"].startswith("answer_")
    assert payload["evaluated_at"]
    assert payload["coverage"]["partial"] is True
    assert payload["coverage"]["evaluated_queries"] == 1
    assert payload["summary"]["answers_evaluated"] == 1
    output_path = tmp_path / "answer-evaluation.json"
    human = runner.invoke(
        app,
        [*base[:-1], "--allow-partial", "--output", str(output_path)],
    )
    assert human.exit_code == 0, human.output
    assert "Deterministic grounded-answer evaluation (experimental)" in human.stdout
    assert "no semantic entailment" in human.stdout
    written = json.loads(output_path.read_text(encoding="utf-8"))
    assert written["kind"] == "grounded_answer_evaluation"
    assert written["coverage"]["evaluated_queries"] == 1
    with RunStore(workspace) as store:
        listed = store.list_answer_evaluations(run_id)
        assert len(listed) == 2
        assert listed[0]["id"] == written["evaluation_id"]
        assert {item["id"] for item in listed} == {payload["evaluation_id"], written["evaluation_id"]}
        assert listed[0]["summary"]["answers_evaluated"] == 1
        assert "result" not in listed[0]
        detail = store.get_answer_evaluation(payload["evaluation_id"])
        assert detail is not None
        assert detail["result"]["evaluation_id"] == payload["evaluation_id"]
        assert detail["result"]["limitations"] == ANSWER_LIMITATIONS
        assert store.get_answer_evaluation("answer_does_not_exist") is None


def test_answer_evaluation_persistence_is_append_only_and_cascades_with_run(
    workspace: Workspace, bundle, config_factory, run_local
) -> None:
    config = config_factory(keys=("local-bm25",), k=5, bootstrap_samples=10)
    run_id = run_local(config=config)["run_id"]
    document = _answer_document_for(bundle, only_query_ids={bundle.queries[0].id}, with_claims=False)
    with RunStore(workspace) as store:
        evaluated = evaluate_answers_for_run(
            store=store,
            workspace=workspace,
            run_id=run_id,
            provider_id="local-bm25",
            answer_document=document,
            allow_partial=True,
        )
        first = store.save_answer_evaluation(run_id=run_id, provider_id="local-bm25", result=evaluated)
        second = store.save_answer_evaluation(run_id=run_id, provider_id="local-bm25", result=evaluated)
        assert first["id"] != second["id"]
        assert evaluated.get("evaluation_id") is None  # caller dict is not mutated
        listed = store.list_answer_evaluations(run_id)
        assert len(listed) == 2
        assert {item["id"] for item in listed} == {first["id"], second["id"]}
        assert store.get_answer_evaluation(first["id"])["result"]["coverage"]["partial"] is True
        assert store.list_answer_evaluations()  # global listing also includes these
        store.delete_run(run_id)
        assert store.get_answer_evaluation(first["id"]) is None
        with pytest.raises(NotFoundError):
            store.list_answer_evaluations(run_id)


def test_required_fact_coverage_uses_human_supplied_facts_and_stays_lexical() -> None:
    query = Query(
        id="q", text="Question", required_facts=["  requires approval ", "security review", "not present"],
    )
    assert query.required_facts == ["requires approval", "security review", "not present"]
    artifact = AnswerArtifact(
        query_id="q",
        answer_text="The policy requires approval; no security review is required.",
        claims=[AnswerClaim(id="c1", text="The policy requires approval.", citations=[AnswerCitation(hit_rank=1)])],
    )
    result = evaluate_answer_artifact(artifact, query=query, hits=[RetrievedHit(rank=1, document_id="d1")])
    assert result["metrics"]["required_fact_coverage"] == pytest.approx(2 / 3)
    assert result["diagnostics"]["required_facts_total"] == 3
    assert result["diagnostics"]["required_facts_matched"] == 2
    # Negation is intentionally not modeled: "no security review" still contains the phrase.
    assert any("ignores negation" in item for item in ANSWER_LIMITATIONS)
    assert "not semantic completeness" in ANSWER_METRIC_DEFINITIONS["required_fact_coverage"]["definition"]
    abstained = AnswerArtifact(query_id="q", status="abstained", answer_text="", claims=[])
    assert evaluate_answer_artifact(abstained, query=query, hits=[])["metrics"]["required_fact_coverage"] == 0.0
    no_facts = evaluate_answer_artifact(artifact, query=Query(id="q", text="Question"), hits=[])
    assert no_facts["metrics"]["required_fact_coverage"] is None
    assert no_facts["diagnostics"]["required_facts_total"] == 0


def test_query_required_facts_reject_blank_duplicate_and_unreadable_entries() -> None:
    for bad in ([""], ["   "], ["!!!"], ["a" * 501], ["Fact one", " fact   ONE "]):
        with pytest.raises(ValidationError, match="required_facts"):
            Query(id="q", text="Question", required_facts=bad)
