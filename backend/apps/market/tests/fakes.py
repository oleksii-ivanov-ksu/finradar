"""A fake FMP client with the surface the market services use."""

from finradar_core.data import FMPEmptyResponseError, FMPForbiddenError


class FakeFMP:
    def __init__(
        self,
        *,
        profiles=None,
        prices=None,
        filings=None,
        statements=None,
        screener=None,
        html=None,
        forbidden=(),
    ):
        self.profiles = profiles or {}
        self.prices = prices or {}
        self.filings = filings or {}
        self.statements = statements or {}
        self.screener = screener or []
        self.html = html or {}
        self.forbidden = set(forbidden)
        self.calls: list[tuple] = []

    def _guard(self, symbol):
        if symbol in self.forbidden:
            raise FMPForbiddenError("forbidden", "/x", 403)

    def profile(self, symbol):
        self.calls.append(("profile", symbol))
        self._guard(symbol)
        if symbol not in self.profiles:
            raise FMPEmptyResponseError("no data", "/profile")
        return self.profiles[symbol]

    def price_history(self, symbol, start, end):
        self.calls.append(("prices", symbol, start, end))
        self._guard(symbol)
        rows = self.prices.get(symbol)
        if not rows:
            raise FMPEmptyResponseError("no data", "/historical-price-eod/full")
        return rows

    def sec_filings(self, symbol, start=None, end=None, form_types=("10-K", "10-Q")):
        self.calls.append(("filings", symbol, start))
        self._guard(symbol)
        return [r for r in self.filings.get(symbol, []) if r["formType"] in form_types]

    def _statement(self, kind, symbol, period):
        self._guard(symbol)
        rows = self.statements.get((kind, symbol, period))
        if not rows:
            raise FMPEmptyResponseError("no data", f"/{kind}")
        return rows

    def income_statement(self, symbol, period="quarter", limit=400):
        return self._statement("income", symbol, period)

    def balance_sheet(self, symbol, period="quarter", limit=400):
        return self._statement("balance", symbol, period)

    def cash_flow(self, symbol, period="quarter", limit=400):
        return self._statement("cash_flow", symbol, period)

    def available_exchanges(self):
        return ["NASDAQ"]

    def analyst_estimates(self, symbol, period="quarter", limit=200):
        self._guard(symbol)
        rows = self.statements.get(("estimates", symbol, period))
        if not rows:
            raise FMPEmptyResponseError("no data", "/analyst-estimates")
        return rows

    def iter_company_screener(self, **filters):
        self.calls.append(("screener", filters.get("exchange")))
        yield from self.screener

    def fetch_filing_html(self, url):
        self.calls.append(("html", url))
        if url not in self.html:
            raise ConnectionError(url)
        return self.html[url]
