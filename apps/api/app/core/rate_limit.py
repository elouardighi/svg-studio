"""Token-bucket rate limiting.

Uses Redis when REDIS_URL is configured (shared across workers), otherwise an
in-process sliding window (per worker). Keyed by API key / user / client IP.
"""
import time
from collections import defaultdict, deque
from threading import Lock

from app.core.config import settings

_window: dict[str, deque] = defaultdict(deque)
_lock = Lock()

_redis_client = None
if settings.redis_url:
    try:
        import redis

        _redis_client = redis.Redis.from_url(settings.redis_url, decode_responses=True)
    except Exception:  # pragma: no cover - degrade to in-memory
        _redis_client = None


def check_rate_limit(key: str, limit: int | None = None, window_seconds: int = 60) -> tuple[bool, int]:
    """Returns (allowed, remaining)."""
    limit = limit or settings.rate_limit_per_minute
    if _redis_client is not None:
        try:
            bucket = f"rl:{key}:{int(time.time()) // window_seconds}"
            count = _redis_client.incr(bucket)
            if count == 1:
                _redis_client.expire(bucket, window_seconds)
            return count <= limit, max(0, limit - count)
        except Exception:  # pragma: no cover
            pass
    now = time.monotonic()
    with _lock:
        q = _window[key]
        while q and now - q[0] > window_seconds:
            q.popleft()
        if len(q) >= limit:
            return False, 0
        q.append(now)
        return True, limit - len(q)
