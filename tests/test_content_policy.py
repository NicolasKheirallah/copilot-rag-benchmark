"""Fail-closed content-protection and outbound evidence policy tests."""

from __future__ import annotations

import pytest

from copilot_rag_benchmark.content_policy import (
    content_protection_allowed,
    ensure_outbound_evidence_allowed,
)
from copilot_rag_benchmark.errors import ConfigError
from copilot_rag_benchmark.llm_answer_generation import (
    LLMGenerationConfig,
    generate_answer_for_query,
)
from copilot_rag_benchmark.models import Query, RetrievedHit


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        ({"status": "allowed"}, True),
        ({"status": "Allowed"}, True),
        ("allowed", True),
        ({"status": "blocked"}, False),
        ({"status": "failed"}, False),
        ({"status": "allowed", "blocked": True}, False),
        ({"status": "allowed", "allowed": False}, False),
        ({"status": None}, False),
        ({"status": "unrecognized"}, False),
        ({}, False),
        (None, False),
        (True, False),
        ("blocked", False),
    ],
)
def test_content_protection_requires_recognized_explicit_allow(value: object, expected: bool) -> None:
    assert content_protection_allowed(value) is expected


def _hit(metadata: dict[str, object]) -> RetrievedHit:
    return RetrievedHit(rank=1, document_id="d1", text="enterprise text", metadata=metadata)


def test_outbound_policy_allows_non_workiq_hits_and_blocks_non_allow_workiq_hits() -> None:
    ensure_outbound_evidence_allowed([_hit({})])
    ensure_outbound_evidence_allowed([_hit({"content_protection": {"status": "allowed"}})])
    for metadata in (
        {"content_protection": None},
        {"content_protection": {"status": "blocked"}},
        {"content_protection": {"status": "needs-review"}},
    ):
        with pytest.raises(ConfigError, match="contentProtection"):
            ensure_outbound_evidence_allowed([_hit(metadata)])


class _MustNotCallTransport:
    def request(self, *args, **kwargs):
        raise AssertionError("transport must not be called when content protection withholds a hit")


def test_llm_generation_refuses_blocked_recorded_content_before_transport() -> None:
    config = LLMGenerationConfig(
        endpoint="https://model.example/v1/chat/completions",
        model="test-model",
    )
    with pytest.raises(ConfigError, match="contentProtection"):
        generate_answer_for_query(
            query=Query(id="q1", text="policy"),
            hits=[
                _hit({"content_protection": {"status": "allowed"}}),
                _hit({"content_protection": {"status": "blocked"}}),
            ],
            config=config,
            transport=_MustNotCallTransport(),  # type: ignore[arg-type]
            api_key="test-key",
            consent_to_send_content=True,
        )
