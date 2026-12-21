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

    # --- market hours ------------------------------------------------------------------

    def all_exchange_market_hours(self) -> list[dict[str, Any]]:
        """One row per exchange: ``exchange, name, openingHour, closingHour, timezone,
        isMarketOpen``. ``openingHour``/``closingHour`` are the literal string ``CLOSED``
        while the market is shut, so they are not a schedule."""
        return list(self.get("/all-exchange-market-hours"))

    def holidays_by_exchange(self, exchange: str, start: str, to: str) -> list[dict[str, Any]]:
        return list(
            self.get("/holidays-by-exchange", {"exchange": exchange, "from": start, "to": to})
        )

    # --- quotes ------------------------------------------------------------------------

    def quote(self, symbol: str) -> dict[str, Any]:
        rows = list(self.get("/quote", {"symbol": symbol}))
        return rows[0] if rows else {}

    def batch_quote(self, symbols: list[str]) -> list[dict[str, Any]]:
        """Full quotes for up to ~100 symbols in one call (``timestamp`` = snapshot time)."""
        return list(self.get("/batch-quote", {"symbols": ",".join(symbols)}))

    def batch_quote_short(self, symbols: list[str]) -> list[dict[str, Any]]:
        return list(self.get("/batch-quote-short", {"symbols": ",".join(symbols)}))

    def stock_price_change(self, symbol: str) -> dict[str, Any]:
        rows = list(self.get("/stock-price-change", {"symbol": symbol}))
        return rows[0] if rows else {}

    def price_history_light(self, symbol: str, start: str, end: str) -> list[dict[str, Any]]:
        return list(
            self.get("/historical-price-eod/light", {"symbol": symbol, "from": start, "to": end})
        )

    # --- rates & macro ---------------------------------------------------------------

    def treasury_rates(self, start: str, end: str) -> list[dict[str, Any]]:
        """Daily US treasury curve: ``date, month1 … year30`` (percent)."""
        return list(self.get("/treasury-rates", {"from": start, "to": end}))

    def economic_indicator(self, name: str, start: str, end: str) -> list[dict[str, Any]]:
        """``name`` ∈ CPI, inflationRate, unemploymentRate, federalFunds, … → ``date, value``."""
        return list(self.get("/economic-indicators", {"name": name, "from": start, "to": end}))

    def market_risk_premium(self) -> list[dict[str, Any]]:
        return list(self.get("/market-risk-premium"))

    # --- sectors & industries --------------------------------------------------------

    def sector_performance_snapshot(self, day: str, exchange: str = "NASDAQ") -> list[dict]:
        return list(self.get("/sector-performance-snapshot", {"date": day, "exchange": exchange}))

    def industry_performance_snapshot(self, day: str, exchange: str = "NASDAQ") -> list[dict]:
        return list(self.get("/industry-performance-snapshot", {"date": day, "exchange": exchange}))

    def sector_pe_snapshot(self, day: str, exchange: str = "NASDAQ") -> list[dict[str, Any]]:
        return list(self.get("/sector-pe-snapshot", {"date": day, "exchange": exchange}))

    def industry_pe_snapshot(self, day: str, exchange: str = "NASDAQ") -> list[dict[str, Any]]:
        return list(self.get("/industry-pe-snapshot", {"date": day, "exchange": exchange}))

    def historical_sector_performance(
        self, sector: str, start: str, end: str, exchange: str = "NASDAQ"
    ) -> list[dict[str, Any]]:
        return list(
            self.get(
                "/historical-sector-performance",
                {"sector": sector, "from": start, "to": end, "exchange": exchange},
            )
        )

    def historical_sector_pe(
        self, sector: str, start: str, end: str, exchange: str = "NASDAQ"
    ) -> list[dict[str, Any]]:
        return list(
            self.get(
                "/historical-sector-pe",
                {"sector": sector, "from": start, "to": end, "exchange": exchange},
            )
        )

    # --- universe hygiene ------------------------------------------------------------

    def symbol_changes(self, limit: int = 200) -> list[dict[str, Any]]:
        return list(self.get("/symbol-change", {"limit": limit}))

    def delisted_companies(self, limit: int = 500) -> list[dict[str, Any]]:
        return list(self.get("/delisted-companies", {"limit": limit}))

    def sp500_constituents(self) -> list[dict[str, Any]]:
        return list(self.get("/sp500-constituent"))

    def historical_sp500_constituents(self) -> list[dict[str, Any]]:
        return list(self.get("/historical-sp500-constituent"))

    def etf_sector_weightings(self, symbol: str) -> list[dict[str, Any]]:
        return list(self.get("/etf/sector-weightings", {"symbol": symbol}))

    # --- market-wide calendars -------------------------------------------------------

    def earnings_calendar(self, start: str, end: str) -> list[dict[str, Any]]:
        return list(self.get("/earnings-calendar", {"from": start, "to": end}))

    def dividends_calendar(self, start: str, end: str) -> list[dict[str, Any]]:
        return list(self.get("/dividends-calendar", {"from": start, "to": end}))

    def splits_calendar(self, start: str, end: str) -> list[dict[str, Any]]:
        return list(self.get("/splits-calendar", {"from": start, "to": end}))

    def sec_filings_8k(self, start: str, end: str, page: int = 0, limit: int = 1000) -> list:
        return list(
            self.get("/sec-filings-8k", {"from": start, "to": end, "page": page, "limit": limit})
        )

    def sec_filings_financials(
        self, start: str, end: str, page: int = 0, limit: int = 1000
    ) -> list[dict[str, Any]]:
        return list(
            self.get(
                "/sec-filings-financials",
                {"from": start, "to": end, "page": page, "limit": limit},
            )
        )

    # --- company metrics (phase B) ---------------------------------------------------

    def key_metrics_ttm(self, symbol: str) -> dict[str, Any]:
        rows = list(self.get("/key-metrics-ttm", {"symbol": symbol}))
        return rows[0] if rows else {}

    def ratios_ttm(self, symbol: str) -> dict[str, Any]:
        rows = list(self.get("/ratios-ttm", {"symbol": symbol}))
        return rows[0] if rows else {}

    def key_metrics(self, symbol: str, period: str = "quarter", limit: int = 40) -> list[dict]:
        return list(self.get("/key-metrics", {"symbol": symbol, "period": period, "limit": limit}))

    def ratios(self, symbol: str, period: str = "quarter", limit: int = 40) -> list[dict]:
        return list(self.get("/ratios", {"symbol": symbol, "period": period, "limit": limit}))

    def financial_scores(self, symbol: str) -> dict[str, Any]:
        rows = list(self.get("/financial-scores", {"symbol": symbol}))
        return rows[0] if rows else {}

    def financial_growth(self, symbol: str, period: str = "quarter", limit: int = 40) -> list:
        return list(
            self.get("/financial-growth", {"symbol": symbol, "period": period, "limit": limit})
        )

    def revenue_product_segmentation(self, symbol: str) -> list[dict[str, Any]]:
        return list(self.get("/revenue-product-segmentation", {"symbol": symbol}))

    def revenue_geographic_segmentation(self, symbol: str) -> list[dict[str, Any]]:
        return list(self.get("/revenue-geographic-segmentation", {"symbol": symbol}))

    def insider_trades(self, symbol: str, page: int = 0, limit: int = 100) -> list[dict]:
        return list(
            self.get("/insider-trading/search", {"symbol": symbol, "page": page, "limit": limit})
        )

    def insider_statistics(self, symbol: str) -> list[dict[str, Any]]:
        return list(self.get("/insider-trading/statistics", {"symbol": symbol}))

    def stock_news(self, symbol: str, limit: int = 30) -> list[dict[str, Any]]:
        return list(self.get("/news/stock", {"symbols": symbol, "limit": limit}))

    def press_releases(self, symbol: str, limit: int = 30) -> list[dict[str, Any]]:
        return list(self.get("/news/press-releases", {"symbols": symbol, "limit": limit}))

    def stock_news_latest(self, page: int = 0, limit: int = 250) -> list[dict[str, Any]]:
        """Market-wide stock news, newest first (paged)."""
        return list(self.get("/news/stock-latest", {"page": page, "limit": limit}))

    def press_releases_latest(self, page: int = 0, limit: int = 250) -> list[dict[str, Any]]:
        return list(self.get("/news/press-releases-latest", {"page": page, "limit": limit}))

    def general_news_latest(self, page: int = 0, limit: int = 100) -> list[dict[str, Any]]:
        """General market/economy headlines (no symbol)."""
        return list(self.get("/news/general-latest", {"page": page, "limit": limit}))

    def stock_peers(self, symbol: str) -> list[dict[str, Any]]:
        return list(self.get("/stock-peers", {"symbol": symbol}))

    def discounted_cash_flow(self, symbol: str) -> dict[str, Any]:
        rows = list(self.get("/discounted-cash-flow", {"symbol": symbol}))
        return rows[0] if rows else {}

    def ratings_snapshot(self, symbol: str) -> dict[str, Any]:
        rows = list(self.get("/ratings-snapshot", {"symbol": symbol}))
        return rows[0] if rows else {}

    def shares_float(self, symbol: str) -> dict[str, Any]:
        rows = list(self.get("/shares-float", {"symbol": symbol}))
        return rows[0] if rows else {}

    def employee_count(self, symbol: str) -> list[dict[str, Any]]:
        return list(self.get("/employee-count", {"symbol": symbol}))

    def sec_profile(self, symbol: str) -> dict[str, Any]:
        rows = list(self.get("/sec-profile", {"symbol": symbol}))
        return rows[0] if rows else {}

    def acquisition_of_beneficial_ownership(self, symbol: str) -> list[dict[str, Any]]:
        return list(self.get("/acquisition-of-beneficial-ownership", {"symbol": symbol}))

    def fetch_filing_html(self, url: str) -> str:
        """Download a filing document from SEC EDGAR (not FMP). SEC requires a UA header."""
        headers = {"User-Agent": "FinRadar research prototype (contact: admin@finradar.local)"}
        response = self._session.get(url, headers=headers, timeout=self._timeout)
        response.raise_for_status()
        return response.text
