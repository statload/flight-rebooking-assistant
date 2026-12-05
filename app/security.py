"""Request limits and response headers for the service.

The service runs next to the agent page on one machine and holds a Supabase service-role key
and an OpenRouter key, so it limits how fast any one client can call it, answers only for the
host names it is configured for, and never lets a browser frame or sniff its responses.
"""

import math
import threading
import time
from collections import defaultdict, deque

from fastapi import HTTPException, Request

WINDOW_SECONDS = 60.0

BOOKING_ID_PATTERN = r"^BKG-\d{1,10}$"

# The interactive docs load Swagger UI from a CDN, so they cannot carry the strict policy.
DOCS_PATHS = ("/docs", "/redoc", "/openapi.json")

SECURITY_HEADERS = {
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
    "Referrer-Policy": "no-referrer",
    "Cache-Control": "no-store",  # responses carry passenger names
}
API_CONTENT_SECURITY_POLICY = "default-src 'none'; frame-ancestors 'none'"


class RateLimiter:
    """Sliding window per (bucket, client), in memory.

    One process, one machine: enough for a local agent tool. Behind several workers or a
    proxy this needs a shared store and the proxy's client address instead.
    """

    def __init__(self, clock=time.monotonic):
        self._clock = clock
        self._hits: dict[tuple[str, str], deque[float]] = defaultdict(deque)
        self._lock = threading.Lock()

    def retry_after(self, bucket: str, client: str, limit: int) -> float:
        """Record one request. Returns 0 if it is allowed, else the seconds until it would be."""
        now = self._clock()
        with self._lock:
            hits = self._hits[(bucket, client)]
            while hits and now - hits[0] >= WINDOW_SECONDS:
                hits.popleft()
            if len(hits) >= limit:
                return WINDOW_SECONDS - (now - hits[0])
            hits.append(now)
            return 0.0

    def reset(self) -> None:
        with self._lock:
            self._hits.clear()


limiter = RateLimiter()


def enforce(bucket: str, request: Request, limit: int) -> None:
    client = request.client.host if request.client else "unknown"
    wait = limiter.retry_after(bucket, client, limit)
    if wait:
        seconds = math.ceil(wait)
        raise HTTPException(
            status_code=429,
            detail=f"Too many requests. Try again in {seconds} seconds.",
            headers={"Retry-After": str(seconds)},
        )


def response_headers(path: str) -> dict[str, str]:
    headers = dict(SECURITY_HEADERS)
    if not path.startswith(DOCS_PATHS):
        headers["Content-Security-Policy"] = API_CONTENT_SECURITY_POLICY
    return headers
