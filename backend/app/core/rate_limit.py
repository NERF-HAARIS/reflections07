import time
from collections import defaultdict, deque

from fastapi import HTTPException, Request, status


class SlidingWindowRateLimiter:
    """In-memory per-key sliding-window rate limiter with O(1) amortized updates."""

    def __init__(self, max_requests: int, window_seconds: int = 60) -> None:
        self.max_requests = max_requests
        self.window_seconds = window_seconds
        self._buckets: dict[str, deque[float]] = defaultdict(deque)

    def check(self, key: str) -> None:
        now = time.monotonic()
        cutoff = now - self.window_seconds
        bucket = self._buckets[key]
        while bucket and bucket[0] <= cutoff:
            bucket.popleft()
        if len(bucket) >= self.max_requests:
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail="Rate limit exceeded. Please wait briefly before retrying.",
            )
        bucket.append(now)

        # Periodically evict stale buckets to keep memory bounded
        if len(self._buckets) > 2048:
            stale_keys = [k for k, dq in self._buckets.items() if not dq or dq[-1] <= cutoff]
            for k in stale_keys:
                del self._buckets[k]


_AUTH_LIMITER = SlidingWindowRateLimiter(max_requests=20, window_seconds=60)
_LLM_LIMITER = SlidingWindowRateLimiter(max_requests=15, window_seconds=60)


async def enforce_auth_rate_limit(request: Request) -> None:
    client_ip = request.client.host if request.client else "unknown"
    _AUTH_LIMITER.check(f"auth:{client_ip}")


async def enforce_llm_rate_limit(request: Request) -> None:
    client_ip = request.client.host if request.client else "unknown"
    _LLM_LIMITER.check(f"llm:{client_ip}")
