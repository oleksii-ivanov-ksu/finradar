"""Financial Modeling Prep client (phase 1).

Fixes over the research client (WEB_SYSTEM_REQUIREMENTS §8):
- every request has a timeout;
- retries with backoff on 429/5xx, distinct errors for 403/429/5xx/empty;
- the API key is *never* part of a logged URL or exception message;
- rate limit is injected (shared limiter lives in the backend, backed by Redis).

Endpoints used: /profile, /search-symbol, /historical-price-eod/full,
/income-statement, /balance-sheet-statement, /cash-flow-statement,
/historical-market-capitalization, /analyst-estimates, /sec-filings-search/symbol,
/dividends, /splits.
"""
