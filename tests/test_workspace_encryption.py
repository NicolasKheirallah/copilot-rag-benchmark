"""Optional AES-256-GCM encrypted stopped-workspace backup roundtrip and tamper checks."""

from __future__ import annotations

import json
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


def test_encrypted_backup_refusals_and_malformed_archives(tmp_path: Path) -> None:
    source = Workspace(tmp_path / "source2")
    source.initialize()
    archive = tmp_path / "ok.crabenc"
    encrypt_workspace_backup(source.root, archive, "correct horse battery staple")
    with pytest.raises(ConfigError, match="fresh and outside"):
        encrypt_workspace_backup(source.root, source.root / "inside.crabenc", "correct horse battery staple")
    with pytest.raises(ConfigError, match="fresh and outside"):
        encrypt_workspace_backup(source.root, archive, "correct horse battery staple")
    with pytest.raises(ConfigError, match="Stop the local engine"):
        (source.root / "copilot-rag-benchmark.db-wal").write_bytes(b"wal")
        encrypt_workspace_backup(source.root, tmp_path / "wal.crabenc", "correct horse battery staple")
    (source.root / "copilot-rag-benchmark.db-wal").unlink()
    link_target = source.root / "link-target.bin"
    link_target.write_bytes(b"target")
    (source.root / "link.bin").symlink_to(link_target)
    with pytest.raises(ConfigError, match="symlinks"):
        encrypt_workspace_backup(source.root, tmp_path / "symlink.crabenc", "correct horse battery staple")
    (source.root / "link.bin").unlink()
    bad = tmp_path / "bad.crabenc"
    bad.write_bytes(b"not an archive")
    with pytest.raises(ConfigError, match="header"):
        decrypt_workspace_backup(bad, tmp_path / "bad-out", "correct horse battery staple")
    raw = archive.read_bytes()
    trailing = tmp_path / "trailing.crabenc"
    trailing.write_bytes(raw + b"x")
    with pytest.raises(ConfigError, match="[Tt]railing data"):
        decrypt_workspace_backup(trailing, tmp_path / "trail-out", "correct horse battery staple")
    truncated = tmp_path / "truncated.crabenc"
    truncated.write_bytes(raw[:-20])  # valid header, truncated final record
    with pytest.raises(ConfigError, match="Truncated"):
        decrypt_workspace_backup(truncated, tmp_path / "trunc-out", "correct horse battery staple")


def test_encrypted_backup_cli_json_roundtrip_and_missing_key(tmp_path: Path) -> None:
    from typer.testing import CliRunner

    from copilot_rag_benchmark.cli import app

    runner = CliRunner()
    source = Workspace(tmp_path / "cli-source")
    source.initialize()
    archive = tmp_path / "cli.crabenc"
    target = tmp_path / "cli-restored"
    env = {"COPILOT_RAG_BACKUP_KEY": "correct horse battery staple"}
    signed = runner.invoke(
        app, ["backup-encrypt", str(source.root), str(archive), "--json"], env=env
    )
    assert signed.exit_code == 0, signed.output
    assert json.loads(signed.output)["cipher"] == "AES-256-GCM"
    restored = runner.invoke(
        app, ["restore-decrypt", str(archive), str(target), "--json"], env=env
    )
    assert restored.exit_code == 0, restored.output
    assert json.loads(restored.output)["authenticated"] is True
    assert Workspace(target).integrity_report()["ok"] is True
    missing = runner.invoke(app, ["backup-encrypt", str(source.root), str(tmp_path / "x.crabenc")], env={"COPILOT_RAG_BACKUP_KEY": ""})
    assert missing.exit_code != 0 and "not set" in missing.output
    missing_restore = runner.invoke(app, ["restore-decrypt", str(archive), str(tmp_path / "y")], env={"COPILOT_RAG_BACKUP_KEY": ""})
    assert missing_restore.exit_code != 0 and "not set" in missing_restore.output
    human = runner.invoke(app, ["restore-decrypt", str(archive), str(tmp_path / "human"), "--key-env", "NONEXISTENT_KEY_VAR"], env={"COPILOT_RAG_BACKUP_KEY": "x"})
    assert human.exit_code != 0
