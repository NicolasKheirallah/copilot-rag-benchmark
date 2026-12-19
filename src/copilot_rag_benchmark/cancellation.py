"""Cooperative cancellation scope shared by the runner and transport seam.

Providers remain optional participants: built-in transports register their
active socket and honor the token carried in a context variable, while custom
providers can call :func:`current_cancellation` from their execute/query code.
"""

from __future__ import annotations

import threading
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from contextvars import ContextVar


class CancellationToken:
    """Thread-safe cancellation flag with registered best-effort abort callbacks."""

    def __init__(self) -> None:
        self._event = threading.Event()
        self._lock = threading.Lock()
        self._callbacks: set[Callable[[], None]] = set()

    @property
    def cancelled(self) -> bool:
        return self._event.is_set()

    def cancel(self) -> None:
        with self._lock:
            if self._event.is_set():
                return
            self._event.set()
            callbacks = list(self._callbacks)
            self._callbacks.clear()
        for callback in callbacks:
            try:
                callback()
            except Exception:
                # Abort hooks must never prevent cancellation of later hooks.
                continue

    def register(self, callback: Callable[[], None]) -> Callable[[], None]:
        """Run ``callback`` on cancellation; returns an idempotent unregister hook."""

        called_now = False
        with self._lock:
            if self._event.is_set():
                called_now = True
            else:
                self._callbacks.add(callback)
        if called_now:
            try:
                callback()
            except Exception:
                pass
            return lambda: None

        def unregister() -> None:
            with self._lock:
                self._callbacks.discard(callback)

        return unregister

    def wait(self, timeout: float | None = None) -> bool:
        return self._event.wait(timeout)


_CURRENT: ContextVar[CancellationToken | None] = ContextVar("rab_cancellation", default=None)


def current_cancellation() -> CancellationToken | None:
    return _CURRENT.get()


@contextmanager
def cancellation_scope(token: CancellationToken | None) -> Iterator[None]:
    if token is None:
        yield
        return
    reset = _CURRENT.set(token)
    try:
        yield
    finally:
        _CURRENT.reset(reset)
