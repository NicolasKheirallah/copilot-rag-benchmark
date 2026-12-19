"""Prompt-sensitivity variant contract: same output schema, distinct system prompt/hash."""

from __future__ import annotations

import hashlib
import json

import pytest
from pydantic import ValidationError

from copilot_rag_benchmark.llm_judge import (
    JUDGE_STRICT_SYSTEM_PROMPT,
    JUDGE_SYSTEM_PROMPT,
    JUDGE_SYSTEM_PROMPTS,
    JudgeModelConfig,
    _judge_messages,
)
from copilot_rag_benchmark.models import AnswerArtifact, AnswerClaim, Query


def test_judge_prompt_variant_changes_only_system_prompt_identity_not_payload() -> None:
    query = Query(id="q1", text="What is the policy?")
    artifact = AnswerArtifact(query_id="q1", answer_text="The policy is stated.", claims=[])
    evidence = [{"evidence_id": "E1", "text": "The policy is stated in section one.", "truncated": False}]
    standard = _judge_messages(query, artifact, evidence)
    strict = _judge_messages(query, artifact, evidence, prompt_variant="strict")
    assert standard[0]["content"] == JUDGE_SYSTEM_PROMPT
    assert strict[0]["content"] == JUDGE_STRICT_SYSTEM_PROMPT
    assert JUDGE_SYSTEM_PROMPTS["strict"] != JUDGE_SYSTEM_PROMPTS["standard"]
    assert standard[1] == strict[1]
    assert json.loads(standard[1]["content"])["question"] == "What is the policy?"
    assert hashlib.sha256(JUDGE_SYSTEM_PROMPT.encode()).hexdigest() != hashlib.sha256(
        JUDGE_STRICT_SYSTEM_PROMPT.encode()
    ).hexdigest()
    assert "Output shape:" in JUDGE_STRICT_SYSTEM_PROMPT


def test_judge_config_prompt_variant_defaults_standard_and_rejects_unknown() -> None:
    config = JudgeModelConfig(endpoint="https://judge.example.test/v1/chat/completions", model="m")
    assert config.prompt_variant == "standard"
    strict = JudgeModelConfig(
        endpoint="https://judge.example.test/v1/chat/completions", model="m", prompt_variant="strict"
    )
    assert strict.prompt_variant == "strict"
    with pytest.raises(ValidationError, match="prompt_variant"):
        JudgeModelConfig(
            endpoint="https://judge.example.test/v1/chat/completions", model="m", prompt_variant="loose"
        )
    with pytest.raises(KeyError):
        _judge_messages(
            Query(id="q", text="q"), AnswerArtifact(query_id="q", answer_text="a", claims=[]), [],
            prompt_variant="loose",  # type: ignore[arg-type]
        )


def test_reverse_answer_order_sends_claims_reversed_with_identical_ids_and_text() -> None:
    artifact = AnswerArtifact(
        query_id="q1",
        answer_text="First second.",
        claims=[AnswerClaim(id="c1", text="First."), AnswerClaim(id="c2", text="Second.")],
    )
    query = Query(id="q1", text="Question?")
    original = json.loads(_judge_messages(query, artifact, [])[1]["content"])
    reversed_payload = json.loads(_judge_messages(query, artifact, [], answer_order="reversed")[1]["content"])
    assert [claim["claim_id"] for claim in original["claims"]] == ["c1", "c2"]
    assert [claim["claim_id"] for claim in reversed_payload["claims"]] == ["c2", "c1"]
    assert sorted(original["claims"], key=lambda item: item["claim_id"]) == sorted(
        reversed_payload["claims"], key=lambda item: item["claim_id"]
    )
    assert original["question"] == reversed_payload["question"] == "Question?"


def test_control_token_guard_normalizes_compatibility_and_zero_width_forms() -> None:
    from copilot_rag_benchmark.llm_judge import _assert_no_model_control_tokens

    unsafe = [
        "prefix ＜｜im_start｜＞ suffix",  # fullwidth angle/pipe NFKC
        "prefix <|im\u200b_start|> suffix",  # zero-width inside delimiter
        "[AVAILABLE_TOOLS] call", "[/AVAILABLE_TOOLS]", "[TOOL_CALLS]", "[ARGS]", "[RESULTS]",
        "<EOT>", "<BOS>", "<EOS>", "<PAD>", "<UNK>", "<MASK>", "<FILL>", "<FILL_ME>",
        "<s>", "</s>", "<reserved_special_token_42>", "<unused12>", "\ufeff<|im_start|>",
    ]
    for value in unsafe:
        with pytest.raises(ValueError, match="control-token delimiter"):
            _assert_no_model_control_tokens({"nested": [{"text": value}]})
    _assert_no_model_control_tokens(
        {"text": "Use [NOTE] and compare a < b; ordinary ASCII angles are allowed."}
    )
