"""Security primitives: API-key auth, rate limiting, safe comparison.

Kept dependency-free and unit-tested. Policy:
- If VERITRACE_API_KEY is set, write endpoints require a matching
  X-API-Key header (constant-time comparison). Read endpoints stay
  public so the demo is open; deployments that need privacy set
  VERITRACE_REQUIRE_AUTH=1 to protect everything except /health.
- Per-IP token-bucket rate limiting on every request.
- Request bodies are size-capped by the server before parsing.
"""

from __future__ import annotations

import hmac
import os
import threading
import time


def api_key_ok(provided: str | None) -> bool:
    expected = os.environ.get("VERITRACE_API_KEY", "")
    if not expected:
        return True  # auth not configured (local/demo mode)
    if not provided:
        return False
    return hmac.compare_digest(provided, expected)


def auth_required_for(method: str, path: str) -> bool:
    if path == "/health":
        return False
    if os.environ.get("VERITRACE_REQUIRE_AUTH") == "1":
        return True
    return method == "POST"  # writes protected when a key is configured


class RateLimiter:
    """Token bucket per client key. Default: 60 req/min, burst 20."""

    def __init__(self, per_minute: int = 60, burst: int = 20) -> None:
        self.rate = per_minute / 60.0
        self.capacity = float(burst)
        self._buckets: dict[str, tuple[float, float]] = {}
        self._lock = threading.Lock()

    def allow(self, key: str, now: float | None = None) -> bool:
        now = time.monotonic() if now is None else now
        with self._lock:
            tokens, last = self._buckets.get(key, (self.capacity, now))
            tokens = min(self.capacity, tokens + (now - last) * self.rate)
            if tokens < 1.0:
                self._buckets[key] = (tokens, now)
                return False
            self._buckets[key] = (tokens - 1.0, now)
            return True
