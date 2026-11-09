from __future__ import annotations

import math
import time
from collections import defaultdict, deque

from fastapi import HTTPException, status


class RateLimiter:
    """In-memory sliding-window limiter for a single API process."""

    def __init__(self, limit: int, window_seconds: int = 60) -> None:
        self.limit = limit
        self.window_seconds = window_seconds
        self._hits: dict[str, deque[float]] = defaultdict(deque)

    def reset(self) -> None:
        """Forget every recorded hit (used by tests)."""
        self._hits.clear()

    async def check(self, key: str) -> None:
        """Record a hit or raise HTTP 429 when the window is saturated."""
        now = time.monotonic()
        cutoff = now - self.window_seconds
        bucket = self._hits[key]
        while bucket and bucket[0] <= cutoff:
            bucket.popleft()

        if len(bucket) >= self.limit:
            retry_after = max(1, math.ceil(bucket[0] + self.window_seconds - now))
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail="Trop de requêtes. Réessayez dans quelques instants.",
                headers={"Retry-After": str(retry_after)},
            )
        bucket.append(now)
