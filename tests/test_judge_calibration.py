"""Human-review calibration worksheet export/scoring for LLM-judge repeat modes."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest
from typer.testing import CliRunner

from copilot_rag_benchmark.cli import app
from copilot_rag_benchmark.errors import ConfigError
from copilot_rag_benchmark.judge_calibration import (
    _bootstrap_coefficient_interval,
    _cohen_kappa,
    _quadratic_weighted_kappa,
    answer_document_sha256,
    score_calibration,
)
from copilot_rag_benchmark.llm_judge import JudgeModelConfig, judge_answers_for_run
from copilot_rag_benchmark.models import AnswerArtifact, AnswerArtifactDocument, AnswerClaim
from copilot_rag_benchmark.providers.http import HttpResponse
from copilot_rag_benchmark.store import RunStore
from copilot_rag_benchmark.workspace import Workspace


class _DynamicJudgeTransport:
    def __init__(self, *, ordinal: int = 3) -> None:
        self.ordinal = ordinal
        self.calls = 0

    def request(
        self,
        method: str,
        url: str,
        *,
        headers: dict[str, str] | None = None,
        json_body: dict[str, Any] | None = None,
        form_body: dict[str, str] | None = None,
        timeout: float = 30.0,
    ) -> HttpResponse:
        self.calls += 1
        payload = json.loads(json_body["messages"][1]["content"])
        evidence_ids = [item["evidence_id"] for item in payload["evidence"]]
        content = json.dumps(
            {
                "claims": [
                    {
                        "claim_id": claim["claim_id"],
                        "verdict": "supported",
                        "evidence_ids": evidence_ids[:1],
                        "reason": "Synthetic test judgment.",
                    }
                    for claim in payload["claims"]
                ],
                "answer_relevance": {"ordinal": self.ordinal, "reason": "Synthetic test relevance."},
            }
        )
        body = {
            "id": f"resp-{self.calls}",
            "choices": [{"index": 0, "message": {"role": "assistant", "content": content}}],
            "usage": {"prompt_tokens": 10, "completion_tokens": 5, "total_tokens": 15},
        }
        return HttpResponse(status=200, headers={"content-type": "application/json"}, body=json.dumps(body).encode())


def _seed_judge(workspace: Workspace, config_factory, run_local) -> tuple[str, AnswerArtifactDocument]:
    from copilot_rag_benchmark.datasets import DatasetStore

    bundle = DatasetStore(workspace).load("synthetic-enterprise", "1.0.0")
    query = bundle.queries[0]
    run_id = run_local(
        config=config_factory(
            keys=("local-bm25",), k=5, query_ids=[query.id], bootstrap_samples=20
        )
    )["run_id"]
    document = AnswerArtifactDocument(
        answers=[
            AnswerArtifact(
                query_id=query.id,
                answer_text="A synthetic answer for the calibration worksheet.",
                claims=[
                    AnswerClaim(id="c1", text="The synthetic answer makes its first claim."),
                    AnswerClaim(id="c2", text="The synthetic answer makes its second claim."),
                ],
            )
        ]
    )
    config = JudgeModelConfig(
        endpoint="http://127.0.0.1:11434/v1/chat/completions",
        model="fixture-judge",
        repeats=2,
    )
    with RunStore(workspace) as store:
        result = judge_answers_for_run(
            store=store,
            workspace=workspace,
            run_id=run_id,
            provider_id="local-bm25",
            answer_document=document,
            config=config,
            consent_to_send_content=True,
            transport=_DynamicJudgeTransport(ordinal=3),
            bootstrap_samples=20,
        )
        saved = store.save_judge_evaluation(run_id=run_id, provider_id="local-bm25", result=result)
    return saved["evaluation_id"], document


def _invoke_json(*args: str, expect: int = 0) -> dict[str, Any]:
    result = CliRunner().invoke(app, list(args))
    assert result.exit_code == expect, f"exit {result.exit_code} for {args}\n{result.output[:4000]}"
    return json.loads(result.stdout)


def test_calibration_template_and_score_cover_manual_labels_and_provenance(
    workspace: Workspace, config_factory, run_local, tmp_path: Path
) -> None:
    evaluation_id, document = _seed_judge(workspace, config_factory, run_local)
    answers_path = tmp_path / "answers.json"
    answers_path.write_text(document.model_dump_json(), encoding="utf-8")
    template_path = tmp_path / "calibration.json"
    template_json = _invoke_json(
        "-w",
        str(workspace.root),
        "answers",
        "calibration-template",
        evaluation_id,
        "--answers",
        str(answers_path),
        "--output",
        str(template_path),
        "--json",
    )
    assert template_json["ok"] is True
    template = json.loads(template_path.read_text(encoding="utf-8"))
    assert template == {key: value for key, value in template_json.items() if key != "ok"}
    assert template["kind"] == "llm_judge_calibration_packet"
    assert template["judge_evaluation_id"] == evaluation_id
    assert template["answers_sha256"] == answer_document_sha256(document)
    assert template["counts"] == {
        "claim_items": 2,
        "answer_relevance_items": 1,
        "total_items": 3,
        "skipped_queries_without_valid_repeats": 0,
    }
    assert all(item["label"] is None for item in template["items"])
    assert all("verdict" not in item and "reason" not in item for item in template["items"])
    claim_items = [item for item in template["items"] if item["kind"] == "claim_verdict"]
    relevance = next(item for item in template["items"] if item["kind"] == "answer_relevance")
    assert {item["claim_id"] for item in claim_items} == {"c1", "c2"}
    assert claim_items[0]["evidence"] and "text" in claim_items[0]["evidence"][0]
    assert relevance["allowed_labels"] == [0, 1, 2, 3, 4]
    assert relevance["question"] and relevance["answer_text"]

    claim_items[0]["label"] = "supported"
    claim_items[1]["label"] = "unsupported"
    relevance["label"] = 2
    template["annotator_id"] = "reviewer-a"
    labels_path = tmp_path / "labels.json"
    labels_path.write_text(json.dumps(template), encoding="utf-8")
    score_json = _invoke_json(
        "-w",
        str(workspace.root),
        "answers",
        "calibration-score",
        evaluation_id,
        "--labels-file",
        str(labels_path),
        "--json",
    )
    assert score_json["ok"] is True
    assert score_json["kind"] == "llm_judge_calibration_score"
    assert score_json["annotator_id"] == "reviewer-a"
    assert score_json["coverage"]["claim_labeled"] == 2
    assert score_json["coverage"]["answer_relevance_labeled"] == 1
    claim = score_json["claim_verdict"]
    assert claim["n"] == 2 and claim["raw_agreement"] == 0.5
    assert claim["cohen_kappa"] == pytest.approx(0.0)
    assert claim["confusion"]["supported"] == {"supported": 1, "unsupported": 0, "contradicted": 0}
    assert claim["confusion"]["unsupported"] == {"supported": 1, "unsupported": 0, "contradicted": 0}
    relevance_score = score_json["answer_relevance"]
    assert relevance_score["n"] == 1
    assert relevance_score["exact_agreement"] == 0.0
    assert relevance_score["within_one_agreement"] == 1.0
    assert relevance_score["quadratic_weighted_kappa"] is None
    assert score_json["disagreement_count"] == 2
    assert any("fallible" in text for text in score_json["limitations"])
    assert score_json["bootstrap"]["samples"] == 1000
    assert claim["cohen_kappa_ci"]["samples"] == 1000
    assert relevance_score["quadratic_weighted_kappa_ci"]["samples"] == 1000
    assert claim["cohen_kappa_ci"]["defined_samples"] <= 1000
    with RunStore(workspace) as store:
        assert len(store.list_judge_evaluations()) == 1


def test_calibration_rejects_wrong_answer_hash_different_evaluation_and_unfilled_labels(
    workspace: Workspace, config_factory, run_local, tmp_path: Path
) -> None:
    evaluation_id, document = _seed_judge(workspace, config_factory, run_local)
    answers_path = tmp_path / "answers.json"
    answers_path.write_text(document.model_dump_json(), encoding="utf-8")
    other = document.model_copy(deep=True)
    other.answers[0].answer_text = "A changed answer."
    other_path = tmp_path / "other-answers.json"
    other_path.write_text(other.model_dump_json(), encoding="utf-8")
    result = CliRunner().invoke(
        app,
        [
            "-w",
            str(workspace.root),
            "answers",
            "calibration-template",
            evaluation_id,
            "--answers",
            str(other_path),
            "--json",
        ],
    )
    assert result.exit_code == 2
    assert "answers_sha256" in result.stdout

    correct = CliRunner().invoke(
        app,
        [
            "-w",
            str(workspace.root),
            "answers",
            "calibration-template",
            evaluation_id,
            "--answers",
            str(answers_path),
            "--json",
        ],
    )
    assert correct.exit_code == 0, correct.output
    envelope = json.loads(correct.stdout)
    packet = {key: value for key, value in envelope.items() if key != "ok"}
    with RunStore(workspace) as store:
        stored = store.get_judge_evaluation(evaluation_id)["result"]
    with pytest.raises(ConfigError, match="No labels"):
        score_calibration(stored, packet)
    wrong_evaluation = dict(packet)
    wrong_evaluation["judge_evaluation_id"] = "judge_other"
    with pytest.raises(ConfigError, match="different judge evaluation"):
        score_calibration(stored, wrong_evaluation)
    invalid = json.loads(json.dumps(packet))
    invalid["items"][0]["label"] = "not-a-label"
    with pytest.raises(ConfigError, match="claim verdict"):
        score_calibration(stored, invalid)
    unknown = json.loads(json.dumps(packet))
    unknown["items"] = [{"item_id": "claim_unknown", "kind": "claim_verdict", "label": "supported"}]
    with pytest.raises(ConfigError, match="unknown or missing item_id"):
        score_calibration(stored, unknown)


def test_cohen_and_quadratic_weighted_kappa_known_examples_and_undefined_cases() -> None:
    cats = ("supported", "unsupported", "contradicted")
    assert _cohen_kappa(["supported", "unsupported"], ["supported", "unsupported"], categories=cats) == pytest.approx(1.0)
    assert _cohen_kappa(["supported", "unsupported"], ["unsupported", "supported"], categories=cats) == pytest.approx(-1.0)
    assert _cohen_kappa(["supported"], ["supported"], categories=cats) is None
    assert _cohen_kappa(["supported", "supported"], ["supported", "supported"], categories=cats) is None
    assert _quadratic_weighted_kappa([0, 4], [0, 4]) == pytest.approx(1.0)
    assert _quadratic_weighted_kappa([0, 4], [4, 0]) < 0
    assert _quadratic_weighted_kappa([2], [2]) is None


def test_calibration_agreement_reports_pairwise_human_agreement_and_missingness(
    workspace: Workspace, config_factory, run_local, tmp_path: Path
) -> None:
    evaluation_id, document = _seed_judge(workspace, config_factory, run_local)
    answers_path = tmp_path / "answers.json"
    answers_path.write_text(document.model_dump_json(), encoding="utf-8")
    envelope = _invoke_json(
        "-w",
        str(workspace.root),
        "answers",
        "calibration-template",
        evaluation_id,
        "--answers",
        str(answers_path),
        "--json",
    )
    base = {key: value for key, value in envelope.items() if key != "ok"}

    def labelled(annotator_id: str, *, c1: str, c2: str | None, relevance: int | None) -> Path:
        packet = json.loads(json.dumps(base))
        packet["annotator_id"] = annotator_id
        for item in packet["items"]:
            if item["kind"] == "claim_verdict":
                item["label"] = c1 if item["claim_id"] == "c1" else c2
            else:
                item["label"] = relevance
        target = tmp_path / f"{annotator_id}.json"
        target.write_text(json.dumps(packet), encoding="utf-8")
        return target

    reviewer_a = labelled("reviewer-a", c1="supported", c2="unsupported", relevance=2)
    reviewer_b = labelled("reviewer-b", c1="supported", c2="supported", relevance=3)
    reviewer_c = labelled("reviewer-c", c1="supported", c2=None, relevance=None)
    agreement = _invoke_json(
        "-w",
        str(workspace.root),
        "answers",
        "calibration-agreement",
        evaluation_id,
        "--labels-file",
        str(reviewer_a),
        "--labels-file",
        str(reviewer_b),
        "--labels-file",
        str(reviewer_c),
        "--json",
    )
    assert agreement["ok"] is True
    assert agreement["kind"] == "llm_judge_calibration_annotator_agreement"
    assert [item["id"] for item in agreement["annotators"]] == ["reviewer-a", "reviewer-b", "reviewer-c"]
    assert agreement["annotators"][2]["claim_labeled"] == 1
    assert agreement["annotators"][2]["answer_relevance_labeled"] == 0
    pairs = {(pair["left"], pair["right"]): pair for pair in agreement["pairwise"]}
    assert set(pairs) == {("reviewer-a", "reviewer-b"), ("reviewer-a", "reviewer-c"), ("reviewer-b", "reviewer-c")}
    ab = pairs[("reviewer-a", "reviewer-b")]
    assert ab["claim_verdict"]["n"] == 2
    assert ab["claim_verdict"]["raw_agreement"] == 0.5
    assert ab["claim_verdict"]["cohen_kappa"] == pytest.approx(0.0)
    assert ab["answer_relevance"]["n"] == 1
    assert ab["answer_relevance"]["exact_agreement"] == 0.0
    assert ab["answer_relevance"]["within_one_agreement"] == 1.0
    assert ab["answer_relevance"]["quadratic_weighted_kappa"] is None
    ac = pairs[("reviewer-a", "reviewer-c")]
    assert ac["claim_verdict"]["n"] == 1 and ac["claim_verdict"]["raw_agreement"] == 1.0
    assert ac["claim_verdict"]["cohen_kappa"] is None
    assert ac["answer_relevance"]["n"] == 0
    assert ac["answer_relevance"]["exact_agreement"] is None
    summary = agreement["summary"]
    assert summary["annotator_count"] == 3 and summary["pair_count"] == 3
    assert summary["claim_pairs_with_defined_kappa"] == 1
    assert summary["claim_mean_pairwise_raw_agreement"] == pytest.approx(5.0 / 6.0)
    assert summary["claim_mean_pairwise_cohen_kappa"] == pytest.approx(0.0)
    assert summary["answer_relevance_pairs_with_defined_kappa"] == 0
    assert summary["answer_relevance_mean_pairwise_quadratic_weighted_kappa"] is None
    assert any("listed annotators" in text for text in agreement["limitations"])
    assert agreement["bootstrap"]["samples"] == 1000
    assert ab["claim_verdict"]["cohen_kappa_ci"]["samples"] == 1000
    assert ab["answer_relevance"]["quadratic_weighted_kappa_ci"]["samples"] == 1000
    with RunStore(workspace) as store:
        assert len(store.list_judge_evaluations()) == 1

    duplicate = json.loads(reviewer_b.read_text(encoding="utf-8"))
    duplicate["annotator_id"] = "reviewer-a"
    duplicate_path = tmp_path / "duplicate.json"
    duplicate_path.write_text(json.dumps(duplicate), encoding="utf-8")
    duplicate_result = CliRunner().invoke(
        app,
        [
            "-w",
            str(workspace.root),
            "answers",
            "calibration-agreement",
            evaluation_id,
            "--labels-file",
            str(reviewer_a),
            "--labels-file",
            str(duplicate_path),
            "--json",
        ],
    )
    assert duplicate_result.exit_code == 2
    assert "unique" in duplicate_result.stdout
    one_file_result = CliRunner().invoke(
        app,
        [
            "-w",
            str(workspace.root),
            "answers",
            "calibration-agreement",
            evaluation_id,
            "--labels-file",
            str(reviewer_a),
            "--json",
        ],
    )
    assert one_file_result.exit_code == 2
    assert "at least twice" in one_file_result.stdout


def test_bootstrap_coefficient_interval_is_seeded_and_requires_defined_resamples() -> None:
    left = ["supported", "unsupported"] * 10
    right = ["supported", "supported"] * 10

    def statistic(a: object, b: object) -> float | None:
        return _cohen_kappa(list(a), list(b), categories=("supported", "unsupported", "contradicted"))

    first = _bootstrap_coefficient_interval(left, right, statistic=statistic, samples=500, seed=7)
    second = _bootstrap_coefficient_interval(left, right, statistic=statistic, samples=500, seed=7)
    assert first == second
    assert first["defined_samples"] + first["undefined_samples"] == 500
    assert first["threshold_met"] is True
    assert first["low"] is not None and first["high"] is not None
    assert first["low"] <= _cohen_kappa(left, right, categories=("supported", "unsupported", "contradicted")) <= first["high"]
    too_short = _bootstrap_coefficient_interval(
        ["supported"], ["supported"], statistic=statistic, samples=100, seed=7
    )
    assert too_short["low"] is None and too_short["high"] is None
    assert too_short["defined_samples"] == 0 and too_short["threshold_met"] is False
    undefined = _bootstrap_coefficient_interval(
        ["supported"] * 5, ["supported"] * 5, statistic=statistic, samples=100, seed=7
    )
    assert undefined["defined_samples"] == 0 and undefined["threshold_met"] is False
    disabled = _bootstrap_coefficient_interval(left, right, statistic=statistic, samples=0, seed=7)
    assert disabled["low"] is None and disabled["samples"] == 0
