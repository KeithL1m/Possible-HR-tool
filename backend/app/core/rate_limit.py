import time
from collections import defaultdict
from collections.abc import Callable

from fastapi import HTTPException, Request, status

# In-memory sliding-window limiter, keyed per (bucket, client IP). Deliberately
# not Redis-backed — this is a single-process app (same reasoning as skipping
# Celery for the scheduler); state resets on restart and isn't shared across
# instances, which is fine until this ever needs to scale out.
_buckets: dict[tuple[str, str], list[float]] = defaultdict(list)


def reset() -> None:
    """Test-only: clears all rate-limit state between tests."""
    _buckets.clear()


def _client_ip(request: Request) -> str:
    return request.client.host if request.client else "unknown"


def rate_limit(bucket: str, *, max_requests: int, window_seconds: int) -> Callable:
    """FastAPI dependency factory: allows at most `max_requests` per client IP
    within `window_seconds`, tracked separately per `bucket` so limits on one
    endpoint don't bleed into another."""

    async def _check(request: Request) -> None:
        key = (bucket, _client_ip(request))
        now = time.monotonic()
        timestamps = _buckets[key]
        window_start = now - window_seconds
        while timestamps and timestamps[0] < window_start:
            timestamps.pop(0)
        if len(timestamps) >= max_requests:
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail="Too many attempts. Please try again later.",
            )
        timestamps.append(now)

    return _check
