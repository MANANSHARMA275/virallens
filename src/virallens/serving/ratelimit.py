"""Per-IP rate limit for the expensive endpoints (each analysis costs ~20 s of worker time).

A sliding window kept in memory: for every client IP, the times of its recent analyses. Enough for one
API process (our setup). With several API processes you'd keep the counts in Redis instead.
Behind Caddy, run uvicorn with --proxy-headers so request.client.host is the visitor's IP, not Caddy's.
"""

from __future__ import annotations

import threading
import time
from collections import defaultdict, deque


class RateLimiter:
    def __init__(self, per_hour: int, window_s: float = 3600.0):
        self.per_hour, self.window_s = per_hour, window_s
        self._hits: dict[str, deque[float]] = defaultdict(deque)
        self._lock = threading.Lock()  # FastAPI runs plain `def` endpoints in a thread pool

    def allow(self, key: str, cost: int = 1, now: float | None = None) -> bool:
        """Record `cost` analyses for this key if they fit in the window; False (nothing recorded) if not."""
        now = time.monotonic() if now is None else now
        with self._lock:
            q = self._hits[key]
            while q and q[0] <= now - self.window_s:  # forget hits older than the window
                q.popleft()
            if len(q) + cost > self.per_hour:
                return False
            q.extend([now] * cost)
            return True

    def retry_after(self, key: str, now: float | None = None) -> int:
        """Seconds until the oldest hit leaves the window (for the Retry-After header)."""
        now = time.monotonic() if now is None else now
        q = self._hits.get(key)
        return max(1, int(q[0] + self.window_s - now)) if q else 1
