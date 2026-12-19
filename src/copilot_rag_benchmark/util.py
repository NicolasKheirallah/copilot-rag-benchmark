"""Small, dependency-free helpers shared by domain modules."""

from __future__ import annotations

import contextlib
import hashlib
import json
import os
import secrets
from collections.abc import Iterable
from datetime import UTC, datetime
from pathlib import Path
from typing import Any


def canonical_json(value: Any) -> str:
    """JSON suitable for hashing and reproducible artifacts."""

    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def sha256_file(path: str | Path) -> str:
    digest = hashlib.sha256()
    with Path(path).open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def utc_now_iso() -> str:
    return datetime.now(UTC).isoformat()


def utc_now() -> datetime:
    return datetime.now(UTC)


def parse_utc(value: str) -> datetime:
    parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=UTC)
    return parsed.astimezone(UTC)


def new_id(prefix: str) -> str:
    stamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%S")
    return f"{prefix}_{stamp}_{secrets.token_hex(3)}"


def ensure_within(root: Path, candidate: Path) -> Path:
    """Resolve path and refuse traversal outside root."""

    resolved_root = root.resolve()
    resolved = candidate.resolve()
    if resolved != resolved_root and resolved_root not in resolved.parents:
        raise ValueError(f"path escapes workspace: {candidate}")
    return resolved


def atomic_write_text(path: str | Path, text: str, *, mode: int | None = None) -> None:
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    temporary = target.with_name(f".{target.name}.{secrets.token_hex(4)}.tmp")
    flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL
    descriptor = os.open(temporary, flags, mode if mode is not None else 0o644)
    try:
        with os.fdopen(descriptor, "w", encoding="utf-8", newline="\n") as handle:
            handle.write(text)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temporary, target)
        if mode is not None:
            os.chmod(target, mode)
    except BaseException:
        with contextlib.suppress(OSError):
            temporary.unlink()
        raise


def chunks(items: list[Any], size: int) -> Iterable[list[Any]]:
    for start in range(0, len(items), size):
        yield items[start : start + size]


def redact_mapping(data: dict[str, Any], extra_keys: Iterable[str] = ()) -> dict[str, Any]:
    """Redact obvious credential-bearing keys recursively for logs and reports."""

    sensitive = {
        "authorization",
        "access_token",
        "refresh_token",
        "id_token",
        "client_secret",
        "token",
        "password",
        "api_key",
        "apikey",
        "cookie",
        "set-cookie",
        "x-api-key",
        *[key.lower() for key in extra_keys],
    }
    result: dict[str, Any] = {}
    for key, value in data.items():
        if str(key).lower() in sensitive:
            result[key] = "[REDACTED]"
        elif isinstance(value, dict):
            result[key] = redact_mapping(value, sensitive)
        elif isinstance(value, list):
            result[key] = [
                redact_mapping(item, sensitive) if isinstance(item, dict) else item for item in value
            ]
        else:
            result[key] = value
    return result
