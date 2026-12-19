"""Server-side cooperative cancellation registry for synchronous LLM API requests."""

from __future__ import annotations

import re
import threading

from .cancellation import CancellationToken
from .errors import ConfigError, ConflictError, NotFoundError

REQUEST_ID_RE = re.compile(r"^[A-Za-z0-9._-]{8,128}$")


class LLMRequestRegistry:
    """Tracks active generation/judge requests so another HTTP request can cancel them."""

    def __init__(self, *, max_active: int = 32) -> None:
        self._lock = threading.Lock()
        self._tokens: dict[str, CancellationToken] = {}
        self._max_active = max_active

    def start(self, request_id: str) -> CancellationToken:
        if not isinstance(request_id, str) or not REQUEST_ID_RE.fullmatch(request_id):
            raise ConfigError("request_id must match [A-Za-z0-9._-]{8,128}.")
        token = CancellationToken()
        with self._lock:
            if request_id in self._tokens:
                raise ConflictError(f"LLM request id '{request_id}' is already active.")
            if len(self._tokens) >= self._max_active:
                raise ConflictError("Too many active cancellable LLM requests; wait or cancel one first.")
            self._tokens[request_id] = token
        return token

    def finish(self, request_id: str) -> None:
        with self._lock:
            self._tokens.pop(request_id, None)

    def cancel(self, request_id: str) -> bool:
        with self._lock:
            token = self._tokens.get(request_id)
        if token is None:
            raise NotFoundError(f"No active LLM request with id '{request_id}'.")
        token.cancel()
        return True

    def cancel_all(self) -> int:
        with self._lock:
            tokens = list(self._tokens.values())
        for token in tokens:
            token.cancel()
        return len(tokens)

    def active_ids(self) -> list[str]:
        with self._lock:
            return sorted(self._tokens)
