"""Per-provider adaptive concurrency in response to observed rate limiting."""

from __future__ import annotations

import threading
from collections.abc import Iterable


class AdaptiveProviderLimiter:
    """AIMD-style in-flight budget per provider.

    Each provider starts at the configured global concurrency. A rate-limit
    response halves that provider's allowance (floor 1); a healthy streak
    restores it additively up to the global ceiling. The limiter affects only
    newly claimed work; already-running calls are never interrupted and their
    results remain part of the run. It complements per-call retry/backoff and
    is not a time-based token bucket or a guarantee of vendor quota compliance.
    """

    def __init__(self, provider_ids: Iterable[str], max_concurrency: int) -> None:
        self._max = max(1, int(max_concurrency))
        self._limits = {provider_id: self._max for provider_id in provider_ids}
        self._success_streak = {provider_id: 0 for provider_id in self._limits}
        self._throttle_count = {provider_id: 0 for provider_id in self._limits}
        self._lock = threading.Lock()

    def limit_for(self, provider_id: str) -> int:
        with self._lock:
            return self._limits.get(provider_id, self._max)

    def note_throttle(self, provider_id: str) -> int:
        with self._lock:
            current = self._limits.get(provider_id, self._max)
            updated = max(1, current // 2)
            self._limits[provider_id] = updated
            self._success_streak[provider_id] = 0
            self._throttle_count[provider_id] = self._throttle_count.get(provider_id, 0) + 1
            return updated

    def note_success(self, provider_id: str) -> int:
        with self._lock:
            current = self._limits.get(provider_id, self._max)
            if current >= self._max:
                return current
            streak = self._success_streak.get(provider_id, 0) + 1
            if streak >= max(2, current * 2):
                current = min(self._max, current + 1)
                streak = 0
            self._limits[provider_id] = current
            self._success_streak[provider_id] = streak
            return current

    def snapshot(self) -> dict[str, dict[str, int]]:
        with self._lock:
            return {
                provider_id: {
                    "limit": self._limits[provider_id],
                    "max_concurrency": self._max,
                    "success_streak": self._success_streak[provider_id],
                    "throttle_events": self._throttle_count[provider_id],
                }
                for provider_id in self._limits
            }
