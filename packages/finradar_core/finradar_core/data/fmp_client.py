"""Financial Modeling Prep (stable API) client.

Web-ready version of the research client:

- every request has a timeout and bounded retries with exponential backoff on
  429 / 5xx / connection errors;
- distinct exceptions for forbidden (plan/coverage), rate-limited, server errors and
  empty payloads, so callers can store an honest ``quality_status``;
- the API key never appears in log messages or exception text — URLs are logged
  without the query string;
- the rate limiter is injected (:class:`RateLimiter` protocol) so all workers can share
  one Redis-backed limiter; the default is an in-process token bucket.
"""

import logging
import threading
import time
from datetime import date
from typing import Any, Protocol

import requests
from tenacity import retry, retry_if_exception_type, stop_after_attempt, wait_exponential

logger = logging.getLogger(__name__)

DEFAULT_BASE_URL = "https://financialmodelingprep.com/stable"
DEFAULT_TIMEOUT = (5.0, 30.0)  # connect, read
NO_DATA_MARKER = "No Data for this symbol or invalid API call."


class FMPError(Exception):
    """Base class; ``endpoint`` never carries the key. Picklable (Celery moves it around)."""

    def __init__(self, message: str, endpoint: str, status: int | None = None) -> None:
        super().__init__(message, endpoint, status)
        self.message = message
        self.endpoint = endpoint
        self.status = status

    def __str__(self) -> str:
        return f"{self.message} [{self.endpoint}]"


class FMPForbiddenError(FMPError):
    """401/402/403: the subscription does not cover this endpoint, symbol or exchange."""


class FMPRateLimitedError(FMPError):
    """429: retried and still rate limited."""


class FMPServerError(FMPError):
    """5xx after retries."""


class FMPEmptyResponseError(FMPError):
    """The provider returned no data; not an error of ours, but not a zero either."""


class RateLimiter(Protocol):
    def acquire(self) -> None: ...


class LocalRateLimiter:
    """Token bucket for a single process; ``per_minute`` calls per rolling minute."""

    def __init__(self, per_minute: int) -> None:
        self._interval = 60.0 / max(per_minute, 1)
        self._lock = threading.Lock()
        self._next_allowed = 0.0

    def acquire(self) -> None:
        with self._lock:
            now = time.monotonic()
            wait = self._next_allowed - now
            if wait > 0:
                time.sleep(wait)
                now = time.monotonic()
            self._next_allowed = now + self._interval


class _RetryableError(Exception):
    def __init__(self, status: int | None, endpoint: str) -> None:
        super().__init__(f"retryable status={status} [{endpoint}]")
        self.status = status
        self.endpoint = endpoint


class FMPClient:
    def __init__(
        self,
        api_key: str,
        *,
        base_url: str = DEFAULT_BASE_URL,
        rate_limiter: RateLimiter | None = None,
        per_minute: int = 300,
        timeout: tuple[float, float] = DEFAULT_TIMEOUT,
        session: requests.Session | None = None,
    ) -> None:
        if not api_key:
            raise ValueError("FMP api_key is required")
        self._api_key = api_key
        self.base_url = base_url.rstrip("/")
        self._limiter = rate_limiter or LocalRateLimiter(per_minute)
        self._timeout = timeout
        self._session = session or requests.Session()

    # --- transport -----------------------------------------------------------

    def get(self, endpoint: str, params: dict[str, Any] | None = None) -> Any:
        """GET ``endpoint`` (path starting with ``/``) and return parsed JSON."""
        try:
            return self._get_with_retry(endpoint, params or {})
        except _RetryableError as exc:
            if exc.status == 429:
                raise FMPRateLimitedError("rate limited", endpoint, 429) from None
            raise FMPServerError("server error", endpoint, exc.status) from None

    @retry(
        retry=retry_if_exception_type(_RetryableError),
        wait=wait_exponential(multiplier=1, min=2, max=30),
        stop=stop_after_attempt(4),
        reraise=True,
    )
    def _get_with_retry(self, endpoint: str, params: dict[str, Any]) -> Any:
        self._limiter.acquire()
        url = f"{self.base_url}{endpoint}"
        try:
            response = self._session.get(
                url, params={**params, "apikey": self._api_key}, timeout=self._timeout
            )
        except requests.RequestException as exc:
            logger.warning("FMP %s: connection error %s", endpoint, type(exc).__name__)
            raise _RetryableError(None, endpoint) from None

        status = response.status_code
        if status == 429 or status >= 500:
            logger.warning("FMP %s: HTTP %d", endpoint, status)
            raise _RetryableError(status, endpoint)
        if status in (401, 402, 403):
            raise FMPForbiddenError("forbidden by plan or invalid key", endpoint, status)
        if status >= 400:
            raise FMPError(f"HTTP {status}", endpoint, status)

        data = response.json()
        if data in ([], {}, None) or (isinstance(data, dict) and NO_DATA_MARKER in str(data)):
            raise FMPEmptyResponseError("no data", endpoint, status)
        return data

    # --- endpoints ------------------------------------------------------------

    def profile(self, symbol: str) -> dict[str, Any]:
        data = self.get("/profile", {"symbol": symbol})
        return data[0] if isinstance(data, list) else data

    def available_exchanges(self) -> list[str]:
        """Exchange codes accepted by the screener (``NASDAQ``, ``NYSE``, ``LSE``, ...)."""
        return [row["exchange"] for row in self.get("/available-exchanges") if row.get("exchange")]

    def stock_list(self) -> list[dict[str, Any]]:
        """Every symbol FMP knows (``symbol``, ``companyName``); includes ETFs and funds."""
        return list(self.get("/stock-list"))

    def company_screener(
        self, *, page: int = 0, limit: int = 10_000, **filters: Any
    ) -> list[dict[str, Any]]:
        """One page of the screener (sector, industry, exchange, market cap, flags)."""
        params: dict[str, Any] = {"limit": limit, "page": page}
        params.update({k: v for k, v in filters.items() if v is not None})
        try:
            return list(self.get("/company-screener", params))
        except FMPEmptyResponseError:
            return []

    def iter_company_screener(self, *, page_size: int = 10_000, **filters: Any):
        """Walk every screener page for the given filters."""
        page = 0
        while True:
            rows = self.company_screener(page=page, limit=page_size, **filters)
            if not rows:
                return
            yield from rows
            if len(rows) < page_size:
                return
            page += 1

    def search_symbol(self, query: str, limit: int = 10) -> list[dict[str, Any]]:
        return list(self.get("/search-symbol", {"query": query, "limit": limit}))

    def price_history(self, symbol: str, start: str, end: str) -> list[dict[str, Any]]:
        """Daily EOD bars (``date, open, high, low, close, volume, ...``), oldest first."""
        data = self.get("/historical-price-eod/full", {"symbol": symbol, "from": start, "to": end})
        rows = data["historical"] if isinstance(data, dict) and "historical" in data else data
        return sorted(rows, key=lambda r: r["date"])

    def sec_filings(
        self,
        symbol: str,
        start: str | None = None,
        end: str | None = None,
        form_types: tuple[str, ...] = ("10-K", "10-Q"),
    ) -> list[dict[str, Any]]:
        """All filings of ``form_types`` for a symbol, walking the paginated endpoint.

        The endpoint rejects requests without *both* ``from`` and ``to``, so defaults
        cover the whole EDGAR era.
        """
        params: dict[str, Any] = {
            "symbol": symbol,
            "from": start or "2000-01-01",
            "to": end or date.today().isoformat(),
            "limit": 1000,
            "page": 0,
        }
        rows: list[dict[str, Any]] = []
        while True:
            try:
                page = self.get("/sec-filings-search/symbol", params)
            except FMPEmptyResponseError:
                break
            rows.extend(page)
            if len(page) < params["limit"]:
                break
            params["page"] += 1
        return [r for r in rows if r.get("formType") in form_types]

    def income_statement(
        self, symbol: str, period: str = "quarter", limit: int = 400
    ) -> list[dict[str, Any]]:
        return list(
            self.get("/income-statement", {"symbol": symbol, "period": period, "limit": limit})
        )

    def balance_sheet(
        self, symbol: str, period: str = "quarter", limit: int = 400
    ) -> list[dict[str, Any]]:
        return list(
            self.get(
                "/balance-sheet-statement", {"symbol": symbol, "period": period, "limit": limit}
            )
        )

    def cash_flow(
        self, symbol: str, period: str = "quarter", limit: int = 400
    ) -> list[dict[str, Any]]:
        return list(
            self.get("/cash-flow-statement", {"symbol": symbol, "period": period, "limit": limit})
        )

    def market_cap_history(
        self, symbol: str, start: str | None = None, end: str | None = None, limit: int = 5000
    ) -> list[dict[str, Any]]:
        params: dict[str, Any] = {"symbol": symbol, "limit": limit}
        if start:
            params["from"] = start
        if end:
            params["to"] = end
        return list(self.get("/historical-market-capitalization", params))

    def analyst_estimates(
        self, symbol: str, period: str = "quarter", limit: int = 200
    ) -> list[dict[str, Any]]:
        return list(
            self.get("/analyst-estimates", {"symbol": symbol, "period": period, "limit": limit})
        )

    # --- analyst consensus (external data, shown for comparison only) ---------------

    def grades_consensus(self, symbol: str) -> dict[str, Any]:
        """Current buy/hold/sell counts and the consensus verdict."""
        rows = list(self.get("/grades-consensus", {"symbol": symbol}))
        return rows[0] if rows else {}

    def price_target_consensus(self, symbol: str) -> dict[str, Any]:
        rows = list(self.get("/price-target-consensus", {"symbol": symbol}))
        return rows[0] if rows else {}

    def price_target_summary(self, symbol: str) -> dict[str, Any]:
        rows = list(self.get("/price-target-summary", {"symbol": symbol}))
        return rows[0] if rows else {}

    def grades(self, symbol: str, limit: int = 20) -> list[dict[str, Any]]:
        """Recent rating actions by analyst firms (upgrade / downgrade / maintain)."""
        return list(self.get("/grades", {"symbol": symbol, "limit": limit}))

    def grades_historical(self, symbol: str, limit: int = 12) -> list[dict[str, Any]]:
        """Monthly snapshots of rating counts."""
        return list(self.get("/grades-historical", {"symbol": symbol, "limit": limit}))

    def earnings(self, symbol: str, limit: int = 12) -> list[dict[str, Any]]:
        """Past and upcoming earnings dates with EPS/revenue estimates and actuals."""
        return list(self.get("/earnings", {"symbol": symbol, "limit": limit}))

    def economic_calendar(self, start: str, end: str) -> list[dict[str, Any]]:
        """Macro events (CPI, FOMC, GDP, ...) between two dates, all countries."""
        try:
            return list(self.get("/economic-calendar", {"from": start, "to": end}))
        except FMPEmptyResponseError:
            return []

    def dividends(self, symbol: str) -> list[dict[str, Any]]:
        return list(self.get("/dividends", {"symbol": symbol}))

    def splits(self, symbol: str) -> list[dict[str, Any]]:
        return list(self.get("/splits", {"symbol": symbol}))

    def fetch_filing_html(self, url: str) -> str:
        """Download a filing document from SEC EDGAR (not FMP). SEC requires a UA header."""
        headers = {"User-Agent": "FinRadar research prototype (contact: admin@finradar.local)"}
        response = self._session.get(url, headers=headers, timeout=self._timeout)
        response.raise_for_status()
        return response.text
