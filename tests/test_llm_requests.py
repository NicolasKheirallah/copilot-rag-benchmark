"""Server-side cancellation registry for synchronous LLM generation/judge requests."""

from __future__ import annotations

import threading

import pytest

from copilot_rag_benchmark.errors import ConfigError, ConflictError, NotFoundError
from copilot_rag_benchmark.llm_requests import LLMRequestRegistry


def test_registry_tracks_cancels_and_rejects_duplicate_or_invalid_ids() -> None:
    registry = LLMRequestRegistry(max_active=2)
    first = registry.start("request-0001")
    second = registry.start("request-0002")
    assert registry.active_ids() == ["request-0001", "request-0002"]
    with pytest.raises(ConflictError, match="already active"):
        registry.start("request-0001")
    with pytest.raises(ConflictError, match="Too many"):
        registry.start("request-0003")
    with pytest.raises(ConfigError, match=r"\[A-Za-z0-9._-\]"):
        registry.start("bad id")
    assert registry.cancel("request-0001") is True and first.cancelled is True
    assert second.cancelled is False
    registry.finish("request-0001")
    assert registry.active_ids() == ["request-0002"]
    assert registry.cancel_all() == 1 and second.cancelled is True
    with pytest.raises(NotFoundError):
        registry.cancel("request-0001")


def test_cancellation_wakes_waiters_without_deadlock() -> None:
    registry = LLMRequestRegistry()
    token = registry.start("request-wait-0001")
    assert token.wait(0.01) is False
    thread = threading.Thread(target=registry.cancel, args=("request-wait-0001",))
    thread.start()
    thread.join(timeout=1)
    assert token.wait(0.5) is True and token.cancelled is True
