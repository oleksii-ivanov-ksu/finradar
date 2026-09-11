"""Redis-backed rate limiter shared by every worker process.

Implements the ``finradar_core.data.RateLimiter`` protocol with a fixed one-minute
window on the Django cache, so the FMP quota is respected across all Celery workers.
"""

import logging
import time

from django.core.cache import cache

logger = logging.getLogger(__name__)


class SharedRateLimiter:
    def __init__(self, key: str, per_minute: int) -> None:
        self._key = key
        self._per_minute = max(per_minute, 1)

    def acquire(self) -> None:
        while True:
            window = int(time.time() // 60)
            cache_key = f"ratelimit:{self._key}:{window}"
            cache.add(cache_key, 0, timeout=120)
            try:
                count = cache.incr(cache_key)
            except ValueError:  # key expired between add and incr
                continue
            if count <= self._per_minute:
                return
            sleep_for = 60 - (time.time() % 60) + 0.05
            logger.debug("rate limit %s reached, sleeping %.1fs", self._key, sleep_for)
            time.sleep(sleep_for)
