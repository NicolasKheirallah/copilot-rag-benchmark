"""Optional AES-256-GCM encrypted stopped-workspace backup roundtrip and tamper checks."""

from __future__ import annotations

from pathlib import Path

import pytest

from copilot_rag_benchmark.errors import ConfigError
from copilot_rag_benchmark.workspace import Workspace
from copilot_rag_benchmark.workspace_encryption import (
    CHUNK_BYTES,
    decrypt_workspace_backup,
    encrypt_workspace_backup,
)


def test_encrypted_backup_roundtrip_multichunk_and_rejects_bad_passphrase(tmp_path: Path) -> None:
    source = Workspace(tmp_path / "source")
    source.initialize()
    (source.root / "large.bin").write_bytes(b"abc123" * (CHUNK_BYTES // 2))
    archive = tmp_path / "backup.crabenc"
    result = encrypt_workspace_backup(source.root, archive, "correct horse battery staple")
    assert result["ok"] and result["cipher"] == "AES-256-GCM" and result["bytes"] > CHUNK_BYTES
    raw = archive.read_bytes()
    assert b"abc123" not in raw and b"SQLite" not in raw
    target = tmp_path / "restored"
    restored = decrypt_workspace_backup(archive, target, "correct horse battery staple")
    assert restored["authenticated"] is True and restored["chunks"] >= 2
    assert (target / "large.bin").read_bytes() == b"abc123" * (CHUNK_BYTES // 2)
    assert Workspace(target).integrity_report()["ok"] is True
    with pytest.raises(ConfigError, match="authentication failed"):
        decrypt_workspace_backup(archive, tmp_path / "wrong", "incorrect passphrase value")
    tampered = bytearray(raw)
    tampered[-40] ^= 1
    bad = tmp_path / "tampered.crabenc"
    bad.write_bytes(tampered)
    with pytest.raises(ConfigError, match="authentication failed"):
        decrypt_workspace_backup(bad, tmp_path / "tampered-out", "correct horse battery staple")
    with pytest.raises(ConfigError, match="fresh"):
        decrypt_workspace_backup(archive, target, "correct horse battery staple")
    with pytest.raises(ConfigError, match="at least 12"):
        encrypt_workspace_backup(source.root, tmp_path / "short.crabenc", "short")
