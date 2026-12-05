"""In-process token bucket rate limiter keyed by client address."""

from __future__ import annotations

import time
from dataclasses import dataclass


@dataclass
class _TokenBucket:
    tokens: float
    updated_at: float


class TokenBucketRateLimiter:
    """Allow ``capacity`` requests in a burst, refilled at ``refill_per_second``."""

    def __init__(self, capacity: int, refill_per_second: float, maximum_tracked_clients: int = 10_000) -> None:
        self.capacity = float(capacity)
        self.refill_per_second = refill_per_second
        self.maximum_tracked_clients = maximum_tracked_clients
        self._buckets_by_client: dict[str, _TokenBucket] = {}

    def try_acquire(self, client_key: str) -> float:
        """Consume one token. Return 0 when allowed, otherwise the seconds until a token is free."""
        now = time.monotonic()
        bucket = self._buckets_by_client.get(client_key)
        if bucket is None:
            if len(self._buckets_by_client) >= self.maximum_tracked_clients:
                self._remove_full_buckets(now)
            bucket = _TokenBucket(tokens=self.capacity, updated_at=now)
            self._buckets_by_client[client_key] = bucket
        else:
            elapsed_seconds = now - bucket.updated_at
            bucket.tokens = min(self.capacity, bucket.tokens + elapsed_seconds * self.refill_per_second)
            bucket.updated_at = now
        if bucket.tokens >= 1.0:
            bucket.tokens -= 1.0
            return 0.0
        return (1.0 - bucket.tokens) / self.refill_per_second

    def _remove_full_buckets(self, now: float) -> None:
        full_clients = [
            client_key
            for client_key, bucket in self._buckets_by_client.items()
            if bucket.tokens + (now - bucket.updated_at) * self.refill_per_second >= self.capacity
        ]
        for client_key in full_clients:
            del self._buckets_by_client[client_key]
        if len(self._buckets_by_client) >= self.maximum_tracked_clients:
            oldest_client = min(self._buckets_by_client, key=lambda key: self._buckets_by_client[key].updated_at)
            del self._buckets_by_client[oldest_client]
