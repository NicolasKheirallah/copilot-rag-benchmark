"""Optional authenticated encryption for at-rest workspace backup archives.

This protects stopped workspace exports with a passphrase-derived AES-256-GCM
key. It does not encrypt the live SQLite workspace in place.
"""

from __future__ import annotations

import hashlib
import io
import secrets
import tarfile
from pathlib import Path
from typing import BinaryIO

from .errors import ConfigError

MAGIC = b"CRABENC1"
SALT_BYTES = 16
NONCE_BYTES = 12
CHUNK_BYTES = 1024 * 1024
MIN_PASSPHRASE_BYTES = 12


def _crypto():
    try:
        from cryptography.hazmat.primitives.ciphers.aead import AESGCM
    except ImportError as exc:
        raise ConfigError(
            "Encrypted workspace backup requires the optional 'encryption' extra "
            "(pip install 'copilot-rag-benchmark[encryption]')."
        ) from exc
    return AESGCM


def _derive_key(passphrase: str, salt: bytes) -> bytes:
    if not isinstance(passphrase, str) or len(passphrase.encode("utf-8")) < MIN_PASSPHRASE_BYTES:
        raise ConfigError(f"Backup passphrase must contain at least {MIN_PASSPHRASE_BYTES} UTF-8 bytes.")
    return hashlib.scrypt(
        passphrase.encode("utf-8"), salt=salt, n=2**15, r=8, p=1, dklen=32,
        maxmem=64 * 1024 * 1024,
    )


def _aad(salt: bytes, index: int) -> bytes:
    return MAGIC + salt + index.to_bytes(8, "big")


class _EncryptedSink(io.RawIOBase):
    def __init__(self, destination: BinaryIO, aead, key: bytes, salt: bytes) -> None:
        self._destination = destination
        self._aead = aead
        self._key = key
        self._salt = salt
        self._buffer = bytearray()
        self._index = 0
        self._closed_ok = False

    def writable(self) -> bool:
        return True

    def write(self, data: bytes) -> int:
        self._buffer.extend(data)
        while len(self._buffer) >= CHUNK_BYTES:
            self._flush_chunk(bytes(self._buffer[:CHUNK_BYTES]))
            del self._buffer[:CHUNK_BYTES]
        return len(data)

    def _flush_chunk(self, plaintext: bytes) -> None:
        nonce = secrets.token_bytes(NONCE_BYTES)
        ciphertext = self._aead.encrypt(nonce, plaintext, _aad(self._salt, self._index))
        self._destination.write(nonce + len(ciphertext).to_bytes(4, "big") + ciphertext)
        self._index += 1

    def finish(self) -> None:
        if self._buffer:
            self._flush_chunk(bytes(self._buffer))
            self._buffer.clear()
        self._destination.write(b"\x00" * (NONCE_BYTES + 4))  # EOF sentinel
        self._destination.flush()
        self._closed_ok = True


def encrypt_workspace_backup(source: str | Path, destination: str | Path, passphrase: str) -> dict:
    """Encrypt a stopped workspace directory into a fresh authenticated archive."""

    source_path = Path(source).expanduser().resolve()
    destination_path = Path(destination).expanduser().resolve()
    if not source_path.is_dir():
        raise ConfigError(f"Workspace source directory does not exist: {source_path}")
    if destination_path.exists() or destination_path.parent == source_path or source_path in destination_path.parents:
        raise ConfigError("Encrypted backup destination must be fresh and outside the source workspace.")
    if any((source_path / name).exists() for name in ("copilot-rag-benchmark.db-wal", "copilot-rag-benchmark.db-shm")):
        raise ConfigError("Stop the local engine first; active SQLite WAL/SHM files indicate an open workspace.")
    AEAD = _crypto()
    salt = secrets.token_bytes(SALT_BYTES)
    key = _derive_key(passphrase, salt)
    destination_path.parent.mkdir(parents=True, exist_ok=True)
    created = False
    try:
        with destination_path.open("xb") as output:
            created = True
            output.write(MAGIC + salt + CHUNK_BYTES.to_bytes(4, "big"))
            sink = _EncryptedSink(output, AEAD(key), key, salt)
            with tarfile.open(fileobj=sink, mode="w|") as archive:  # type: ignore[arg-type]
                for path in sorted(source_path.rglob("*")):
                    relative = path.relative_to(source_path).as_posix()
                    if path.is_symlink() or path.is_dir():
                        if path.is_symlink():
                            raise ConfigError("Workspace backup must not contain symlinks.")
                        continue
                    archive.add(path, arcname=relative, recursive=False)
            sink.finish()
            size = destination_path.stat().st_size
    except Exception:
        if created:
            destination_path.unlink(missing_ok=True)
        raise
    return {
        "ok": True,
        "source": str(source_path),
        "destination": str(destination_path),
        "format": "crab-encrypted-workspace-v1",
        "cipher": "AES-256-GCM",
        "kdf": "scrypt(N=32768,r=8,p=1)",
        "bytes": size,
        "online_snapshot": False,
        "note": "Encrypts stopped-workspace backup archives only; live SQLite/workspace files are not encrypted in place.",
    }


def decrypt_workspace_backup(archive_path: str | Path, destination: str | Path, passphrase: str) -> dict:
    """Authenticate, decrypt and unpack a workspace archive into a fresh directory."""

    archive = Path(archive_path).expanduser().resolve()
    target = Path(destination).expanduser().resolve()
    if not archive.is_file():
        raise ConfigError(f"Encrypted workspace archive does not exist: {archive}")
    if target.exists():
        raise ConfigError("Restore destination must be fresh (it already exists).")
    AEAD = _crypto()
    with archive.open("rb") as source:
        header = source.read(len(MAGIC) + SALT_BYTES + 4)
        if len(header) != len(MAGIC) + SALT_BYTES + 4 or not header.startswith(MAGIC):
            raise ConfigError("Unsupported or corrupt encrypted workspace archive header.")
        salt = header[len(MAGIC):len(MAGIC) + SALT_BYTES]
        key = _derive_key(passphrase, salt)
        chunks: list[bytes] = []
        index = 0
        while True:
            record = source.read(NONCE_BYTES + 4)
            if len(record) != NONCE_BYTES + 4:
                raise ConfigError("Truncated encrypted workspace archive.")
            nonce = record[:NONCE_BYTES]
            length = int.from_bytes(record[NONCE_BYTES:], "big")
            if nonce == b"\x00" * NONCE_BYTES and length == 0:
                break
            encrypted = source.read(length)
            if length > CHUNK_BYTES + 16 or len(encrypted) != length:
                raise ConfigError("Truncated or invalid encrypted chunk length.")
            try:
                chunks.append(AEAD(key).decrypt(nonce, encrypted, _aad(salt, index)))
            except Exception as exc:
                raise ConfigError("Encrypted workspace authentication failed (wrong passphrase or modified archive).") from exc
            index += 1
        if source.read(1):
            raise ConfigError("Trailing data after encrypted workspace EOF sentinel.")
    target.mkdir(parents=True)
    try:
        with tarfile.open(fileobj=io.BytesIO(b"".join(chunks)), mode="r:") as tar:
            tar.extractall(target, filter="data")
    except Exception as exc:
        raise ConfigError(f"Decrypted workspace archive could not be restored safely: {type(exc).__name__}") from exc
    return {
        "ok": True, "archive": str(archive), "destination": str(target),
        "format": "crab-encrypted-workspace-v1", "chunks": len(chunks),
        "authenticated": True, "online_snapshot": False,
    }
