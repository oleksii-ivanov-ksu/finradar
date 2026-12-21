"""External data adapters (Financial Modeling Prep, SEC EDGAR documents)."""

from finradar_core.data.fmp_client import (
    FMPClient,
    FMPEmptyResponseError,
    FMPError,
    FMPForbiddenError,
    FMPRateLimitedError,
    FMPServerError,
    LocalRateLimiter,
    RateLimiter,
)

__all__ = [
    "FMPClient",
    "FMPEmptyResponseError",
    "FMPError",
    "FMPForbiddenError",
    "FMPRateLimitedError",
    "FMPServerError",
    "LocalRateLimiter",
    "RateLimiter",
]
