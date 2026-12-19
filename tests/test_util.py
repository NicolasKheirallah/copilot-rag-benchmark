"""Focused utility contracts: hashing, UTC parsing, safe paths, atomic writes and redaction."""

from __future__ import annotations

import hashlib
import os
import stat
import sys
from datetime import UTC, datetime, timedelta

import pytest

from copilot_rag_benchmark.util import (
    atomic_write_text,
    chunks,
    ensure_within,
    parse_utc,
    redact_mapping,
    sha256_file,
    utc_now,
)


def test_sha256_file_matches_bytes_and_streams_large_content(tmp_path) -> None:
    payload = (b"0123456789abcdef" * 140_000) + b"tail"
    path = tmp_path / "payload.bin"
    path.write_bytes(payload)
    assert sha256_file(path) == hashlib.sha256(payload).hexdigest()


def test_utc_helpers_and_naive_timestamp_parse_as_utc() -> None:
    now = utc_now()
    assert now.tzinfo is UTC and abs(datetime.now(UTC) - now) < timedelta(seconds=5)
    assert parse_utc("2026-01-02T03:04:05") == datetime(2026, 1, 2, 3, 4, 5, tzinfo=UTC)
    assert parse_utc("2026-01-02T03:04:05Z").tzinfo is UTC


def test_ensure_within_accepts_descendants_and_refuses_traversal(tmp_path) -> None:
    root = tmp_path / "root"
    nested = root / "nested" / "file.txt"
    nested.parent.mkdir(parents=True)
    assert ensure_within(root, nested) == nested.resolve()
    with pytest.raises(ValueError, match="path escapes workspace"):
        ensure_within(root, root / ".." / "outside.txt")


def test_atomic_write_text_applies_requested_mode(tmp_path) -> None:
    target = tmp_path / "nested" / "value.txt"
    atomic_write_text(target, "hello\n", mode=0o600)
    assert target.read_text() == "hello\n"
    if sys.platform != "win32":
        assert stat.S_IMODE(os.stat(target).st_mode) == 0o600
    atomic_write_text(target, "replacement\n")
    assert target.read_text() == "replacement\n"


def test_atomic_write_text_cleans_temporary_file_when_replace_fails(tmp_path, monkeypatch) -> None:
    target = tmp_path / "value.txt"

    def fail_replace(source, destination):
        raise OSError("simulated replace failure")

    monkeypatch.setattr(os, "replace", fail_replace)
    with pytest.raises(OSError, match="simulated replace failure"):
        atomic_write_text(target, "content")
    assert target.exists() is False
    assert list(tmp_path.iterdir()) == []


def test_chunks_preserve_order_and_last_partial_chunk() -> None:
    assert list(chunks([1, 2, 3, 4, 5], 2)) == [[1, 2], [3, 4], [5]]
    assert list(chunks([], 3)) == []
    assert list(chunks(["a"], 10)) == [["a"]]


def test_redact_mapping_walks_tuples_and_ordinary_keys() -> None:
    original = {
        "visible": "ok",
        "nested": {"api_key": "do-not-log", "items": ({"client_secret": "hidden"}, 2)},
    }
    redacted = redact_mapping(original)
    assert redacted["visible"] == "ok"
    assert redacted["nested"]["api_key"] == "[REDACTED]"
    assert redacted["nested"]["items"] == [{"client_secret": "[REDACTED]"}, 2]
    assert original["nested"]["api_key"] == "do-not-log"
