"""Build the FMP client from Django settings with the shared Redis rate limiter."""

from functools import lru_cache

from django.conf import settings

from core.ratelimit import SharedRateLimiter
from finradar_core.data import FMPClient


@lru_cache(maxsize=1)
def get_fmp_client() -> FMPClient:
    return FMPClient(
        settings.FMP_API_KEY,
        base_url=settings.FMP_BASE_URL,
        rate_limiter=SharedRateLimiter("fmp", settings.FMP_RATE_LIMIT_PER_MINUTE),
    )
