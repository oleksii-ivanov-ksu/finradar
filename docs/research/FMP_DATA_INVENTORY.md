# FMP data inventory for FinRadar

Research note. Base URL `https://financialmodelingprep.com/stable` (`FMP_BASE_URL`).
Verified live against our own API key on **2026-09-12** (Saturday, US markets closed — this
matters for the market-hours section below). Every endpoint listed as `200` was called once
with a small `limit`; the field names in this document are copied from the actual responses,
not from the docs.

The full public catalogue of the `stable` API is **276 documented endpoints in 29 categories**
(Search, Directory, Company, Quote, Statements, Chart, Economics, Calendar, Earnings
Transcript, News, Form 13F, Analyst, Market Performance, Technical Indicators, ETF & Mutual
Funds, SEC Filings, Insider Trades, Indexes, Market Hours, Commodity, Discounted Cash Flow,
Forex, Crypto, Senate, ESG, Commitment Of Traders, Fundraisers, Bulk, TipRanks).

## Our plan

The 402 pattern we observe matches FMP's **Premium** tier exactly (the features that fail are
precisely the ones the pricing page lists as *Ultimate*: earnings call transcripts, ETF &
mutual fund holdings, 13F institutional holdings, bulk and batch delivery, global coverage).

| Tier | Calls/min | 30-day bandwidth | Notable extras |
|---|---|---|---|
| Starter | 300 | 20 GB | 5 y history, US only, annual fundamentals |
| **Premium (ours)** | **750** | **50 GB** | 30 y history, US/UK/CA, intraday charts, technical indicators, corporate calendars, custom DCF, news |
| Ultimate | 3 000 | 150 GB | transcripts, ETF/fund holdings, 13F, bulk/batch, global coverage, 1-min charting, ESG |

No `X-RateLimit-*` headers are returned, so the client-side limiter in
`packages/finradar_core/finradar_core/data/fmp_client.py` (`LocalRateLimiter`) stays the only
guard. Its default `per_minute=300` can safely be raised towards 750 for the `ingest` queue,
but the 50 GB/30 d bandwidth cap is the real constraint — prefer `-light` and `quote-short`
variants and cache aggressively.

---

## 1. Summary table

Status: `200` = works on our key today · `402` = restricted by plan · `404` = path does not exist.
Priority: **P1** = clear product value, cheap to add · **P2** = valuable but needs modelling/UI work ·
**P3** = nice to have / out of scope for the dissertation.

### Already integrated (for reference)

`/profile`, `/historical-price-eod/full`, `/income-statement`, `/balance-sheet-statement`,
`/cash-flow-statement`, `/analyst-estimates`, `/sec-filings-search/symbol`, `/company-screener`,
`/available-exchanges`, `/stock-list`, `/earnings`, `/dividends`, `/splits`,
`/economic-calendar`, `/historical-market-capitalization`, `/grades-consensus`,
`/price-target-consensus`, `/price-target-summary`, `/grades`, `/grades-historical`.

### Market hours & exchanges

| Endpoint | Key fields | Status | Cadence | Where in FinRadar | Prio |
|---|---|---|---|---|---|
| `/all-exchange-market-hours` | `exchange, name, openingHour, closingHour, timezone, isMarketOpen` | 200 | 1–5 min | topbar market chip | **P1** — one call covers NYSE+NASDAQ |
| `/exchange-market-hours?exchange=NASDAQ` | same, one row | 200 | 1–5 min | topbar chip fallback | P2 |
| `/holidays-by-exchange?exchange=NYSE&from&to` | `exchange, date, name, isClosed, adjOpenTime, adjCloseTime, isFullyClosed` | 200 | weekly | Calendar page, "next open" logic | **P1** |

### Quote & price

| Endpoint | Key fields | Status | Cadence | Where | Prio |
|---|---|---|---|---|---|
| `/quote?symbol=` | `symbol, name, price, changePercentage, change, volume, dayLow, dayHigh, yearHigh, yearLow, marketCap, priceAvg50, priceAvg200, exchange, open, previousClose, timestamp` | 200 | 15 min (market hours) | Company header, Positions | **P1** — `timestamp` is the honest snapshot time |
| `/batch-quote?symbols=A,B,…` | same, array | 200 | 15 min | Positions table, Screener (one call for the whole portfolio) | **P1** |
| `/batch-quote-short?symbols=` | `symbol, price, change, volume` | 200 | 5–15 min | cheapest refresh for 100 tickers | **P1** |
| `/quote-short?symbol=` | `symbol, price, change, volume` | 200 | 15 min | — | P3 |
| `/stock-price-change?symbol=` | `1D, 5D, 1M, 3M, 6M, ytd, 1Y, 3Y, 5Y, 10Y, max` | 200 | daily | Company → Overview "performance" strip | **P1** — removes several client-side computations |
| `/aftermarket-quote?symbol=` | `bidSize, bidPrice, askSize, askPrice, volume, timestamp` | 200 | on demand | (skip — invites a "real-time" reading) | P3 |
| `/aftermarket-trade?symbol=` | `price, tradeSize, timestamp` | 200 | — | skip | P3 |
| `/batch-exchange-quote`, `/batch-index-quotes`, `/batch-commodity-quotes`, `/batch-crypto-quotes`, `/batch-forex-quotes` | — | **402** | — | — | — |
| `/quote?symbol=^GSPC` / `SPY` / `EURUSD` / `BTCUSD` | as `/quote` | 200 | daily | benchmark cards | P2 |
| `/quote?symbol=CLUSD` (commodities) | — | **402** | — | commodity symbols are gated | — |

### Chart & technicals

| Endpoint | Key fields | Status | Cadence | Where | Prio |
|---|---|---|---|---|---|
| `/historical-price-eod/light?symbol&from&to` | `symbol, date, price, volume` | 200 | daily | portfolio-vs-benchmark chart (≈3× smaller payload than `/full`) | **P1** |
| `/historical-price-eod/full` | `… open, high, low, close, volume, change, changePercent, vwap` | 200 (in use) | daily | — | — |
| `/historical-price-eod/dividend-adjusted` | `adjOpen, adjHigh, adjLow, adjClose, volume` | 200 | daily | total-return series for benchmark comparison | **P1** |
| `/historical-price-eod/non-split-adjusted` | as full | not probed | — | — | P3 |
| `/historical-chart/{1min,5min,15min,30min,1hour,4hour}?symbol&from&to` | `date, open, low, high, close, volume` | 200 (1min and 5min verified) | on demand | Company intraday tab (optional — TradingView already covers it) | P3 |
| `/technical-indicators/sma\|ema\|wma\|dema\|tema\|rsi\|standarddeviation\|williams\|adx?symbol&periodLength&timeframe&from&to` | `date, open, high, low, close, volume, <indicator>` | 200 (sma, ema, rsi, standarddeviation verified) | daily | Company → technicals card; `standarddeviation` also usable as a volatility cross-check | P2 |

### Company fundamentals & reference

| Endpoint | Key fields | Status | Cadence | Where | Prio |
|---|---|---|---|---|---|
| `/key-metrics-ttm?symbol=` | 44 fields: `marketCap, enterpriseValueTTM, evToSalesTTM, evToEBITDATTM, netDebtToEBITDATTM, currentRatioTTM, incomeQualityTTM, grahamNumberTTM, returnOnEquityTTM, returnOnInvestedCapitalTTM, earningsYieldTTM, freeCashFlowYieldTTM, capexToRevenueTTM, researchAndDevelopementToRevenueTTM, daysOfSalesOutstandingTTM, cashConversionCycleTTM, freeCashFlowToEquityTTM, …` | 200 | daily | Company → Financials "key figures" card | **P1** |
| `/ratios-ttm?symbol=` | 62 fields: `grossProfitMarginTTM, operatingProfitMarginTTM, netProfitMarginTTM, currentRatioTTM, quickRatioTTM, priceToEarningsRatioTTM, priceToBookRatioTTM, priceToSalesRatioTTM, priceToFreeCashFlowRatioTTM, debtToEquityRatioTTM, interestCoverageRatioTTM, dividendYieldTTM, revenuePerShareTTM, bookValuePerShareTTM, freeCashFlowPerShareTTM, effectiveTaxRateTTM, …` | 200 | daily | Company → Financials ratios table, Screener filters | **P1** |
| `/key-metrics?symbol&period&limit` | same names without `TTM`, plus `date, fiscalYear, period, reportedCurrency` | 200 | on new filing | Financials history chart | **P1** (point-in-time friendly: has `date`+`period`) |
| `/ratios?symbol&period&limit` | same + `dividendYieldPercentage` | 200 | on new filing | Financials history | **P1** |
| `/financial-scores?symbol=` | `altmanZScore, piotroskiScore, workingCapital, totalAssets, retainedEarnings, ebit, marketCap, totalLiabilities, revenue` | 200 | weekly | Portfolio → "Health" card (bankruptcy-risk flag) | **P1** |
| `/enterprise-values?symbol&limit` | `date, stockPrice, numberOfShares, marketCapitalization, minusCashAndCashEquivalents, addTotalDebt, enterpriseValue` | 200 | on new filing | Financials | P2 |
| `/financial-growth?symbol&limit` | `revenueGrowth, grossProfitGrowth, ebitgrowth, operatingIncomeGrowth, netIncomeGrowth, epsgrowth, epsdilutedGrowth, weightedAverageSharesGrowth, …` | 200 | on new filing | Company → Reports, growth column | **P1** |
| `/income-statement-growth`, `/balance-sheet-statement-growth`, `/cash-flow-statement-growth` | `growth<LineItem>` per statement line | 200 (income verified) | on new filing | Financials drill-down | P2 |
| `/revenue-product-segmentation?symbol=` | `symbol, fiscalYear, period, reportedCurrency, date, data{<segment>: value}` | 200 | on new 10-K | Company → new **Segments** tab | **P1** — strong evidence context next to filing quotes |
| `/revenue-geographic-segmentation?symbol=` | same shape, geographic keys | 200 | on new 10-K | Segments tab | **P1** |
| `/owner-earnings?symbol&limit` | `fiscalYear, period, date, averagePPE, maintenanceCapex, ownersEarnings, growthCapex, ownersEarningsPerShare` | 200 | on new filing | Financials (advanced) | P3 |
| `/income-statement-as-reported` (+ balance / cash-flow / `/financial-statement-full-as-reported`) | `fiscalYear, period, date, data{<us-gaap tag>: value}` | 200 | on new filing | Company → Reports, "as reported by the company" toggle | P2 — the XBRL tag names are exactly what the filing says |
| `/financial-reports-dates?symbol=` | `symbol, fiscalYear, period, linkJson, linkXlsx` | 200 | monthly | Reports tab index | P2 |
| `/financial-reports-json?symbol&year&period` | full 10-K/10-Q statement-by-statement JSON (`Cover Page`, `Document Type`, …) | 200 | on demand | Reports tab, "full financial report" | P2 |
| `/discounted-cash-flow?symbol=` | `symbol, date, dcf, "Stock Price"` | 200 | weekly | Company → Overview (label clearly as a **provider model**, not ours) | P2 |
| `/levered-discounted-cash-flow?symbol=` | same | 200 | weekly | — | P3 |
| `/stock-peers?symbol=` | `symbol, companyName, price, mktCap` | 200 | monthly | Company → **Peers** card | **P1** — natural "compare" entry point |
| `/employee-count?symbol=` / `/historical-employee-count` | `symbol, cik, acceptanceTime, periodOfReport, companyName, formType, filingDate, employeeCount, source` | 200 | on new 10-K | Company → Overview fact; filing-linked (`source` is an EDGAR URL) | P2 |
| `/shares-float?symbol=` | `symbol, date, freeFloat, floatShares, outstandingShares, source` | 200 | weekly | Company → Overview | P2 |
| `/key-executives?symbol=` | `title, name, pay, currencyPay, gender, yearBorn, titleSince, active` | 200 | quarterly | Company → Overview "leadership" | P3 |
| `/governance-executive-compensation?symbol=` | `cik, filingDate, acceptedDate, nameAndPosition, year, salary, bonus, stockAward, optionAward, incentivePlanCompensation, allOtherCompensation, total, link` | 200 | annually | Governance card | P3 |
| `/executive-compensation-benchmark?year=` | `industryTitle, year, averageCompensation` | 200 | annually | — | P3 |
| `/sec-profile?symbol=` | `cik, registrantName, sicCode, sicDescription, sicGroup, isin, businessAddress, mailingAddress, phoneNumber, postalCode, city, state, …` | 200 | rarely | Company → Overview (SIC code next to EDGAR links) | P2 |
| `/industry-classification-search?symbol=` | `symbol, name, cik, sicCode, industryTitle, businessAddress, phoneNumber` | 200 | rarely | — | P3 |
| `/market-capitalization?symbol=` / `-batch?symbols=` | `symbol, date, marketCap` | 200 | daily | cheap current market cap for 100 tickers in one call | **P1** |
| `/company-notes?symbol=` | `[]` for AMZN (bonds/notes issued) | 200 (empty) | — | — | P3 |
| `/search-exchange-variants?symbol=` | cross-listing rows (`symbol, exchange, exchangeShortName, isin, …`) | 200 | rarely | — | P3 |
| `/symbol-change?limit=` | `date, companyName, oldSymbol, newSymbol` | 200 | weekly | universe maintenance job (rename detection) | **P1** — protects a 100-ticker universe from silently rotting |
| `/delisted-companies?limit=` | `symbol, companyName, exchange, ipoDate, delistedDate` | 200 | weekly | universe maintenance | P2 |
| `/actively-trading-list` | `symbol, name` | 200 | weekly | universe maintenance | P2 |
| `/available-sectors`, `/available-industries`, `/available-countries` | `{sector}` / `{industry}` / `{country}` | 200 | rarely | Screener filter vocabularies (avoids hard-coded lists) | **P1** |
| `/mergers-acquisitions-latest?page&limit` | `symbol, companyName, cik, targetedCompanyName, targetedCik, targetedSymbol, transactionDate, acceptedDate, link` | 200 | daily | Portfolio → "Needs attention" (a holding is being acquired) | P2 |
| `/income-statement-ttm`, `/balance-sheet-statement-ttm`, `/cash-flow-statement-ttm` | — | **402** | — | use `/key-metrics-ttm` + `/ratios-ttm` instead | — |
| `/latest-financial-statements` | — | **402** | — | — | — |

### Analyst

| Endpoint | Key fields | Status | Cadence | Where | Prio |
|---|---|---|---|---|---|
| `/ratings-snapshot?symbol=` | `symbol, rating, overallScore, discountedCashFlowScore, returnOnEquityScore, returnOnAssetsScore, debtToEquityScore, priceToEarningsScore, priceToBookScore` | 200 | daily | Company → Analyst estimates, as an *external* scorecard | P2 — must never be confused with our own signal |
| `/ratings-historical?symbol&limit` | same + `date` | 200 | weekly | rating history sparkline | P3 |
| `/grades-consensus?symbol=` | `strongBuy, buy, hold, sell, strongSell, consensus` | 200 (in use) | — | — | — |
| `/price-target-summary?symbol=` | `lastMonthCount, lastMonthAvgPriceTarget, lastQuarterCount, lastQuarterAvgPriceTarget, lastYearCount, lastYearAvgPriceTarget, allTimeCount, allTimeAvgPriceTarget, publishers` | 200 (in use) | — | — | — |
| `/analyst-estimates?symbol&period&limit` | `date, revenueLow/High/Avg, ebitdaLow/High/Avg, ebitLow/High/Avg, netIncomeLow/High/Avg, epsLow/High/Avg, numAnalystsRevenue, numAnalystsEps` | 200 (in use) | — | — | — |

### News & filings

| Endpoint | Key fields | Status | Cadence | Where | Prio |
|---|---|---|---|---|---|
| `/news/stock?symbols=AMZN&limit=` | `symbol, publishedDate, publisher, title, image, site, text, url` | 200 | hourly | Company → News tab (already a planned tab in UI_SPEC) | **P1** |
| `/news/press-releases?symbols=` | same shape | 200 | hourly | Company → News, "company statements" group | **P1** — first-party text, safest to display |
| `/news/stock-latest?page&limit` | same + `symbol` may be any ticker | 200 | hourly | Portfolio overview "what moved" feed, filtered to our universe | P2 |
| `/news/general-latest`, `/news/press-releases-latest` | same; `symbol` may be `null` | 200 | hourly | Markets page | P3 |
| `/fmp-articles?page&limit` | `title, date, content (HTML), …` | 200 | daily | — | P3 (FMP-authored, HTML blob) |
| `/sec-filings-8k?from&to&page&limit` | `symbol, cik, filingDate, acceptedDate, formType, hasFinancials, link, finalLink` | 200 | daily | Calendar / alerts: material events between 10-Qs | **P1** |
| `/sec-filings-financials?from&to` | same, only filings with financials | 200 | daily | ingest trigger for new 10-K/10-Q across the universe | **P1** — replaces per-symbol polling |
| `/sec-filings-search/form-type?formType&from&to` | `symbol, cik, filingDate, acceptedDate, formType, link, finalLink` | 200 | daily | generic filing sweep | P2 |
| `/sec-filings-search/symbol` | in use | 200 | — | — | — |

### Insider & ownership

| Endpoint | Key fields | Status | Cadence | Where | Prio |
|---|---|---|---|---|---|
| `/insider-trading/search?symbol&page&limit` | `symbol, filingDate, transactionDate, reportingCik, companyCik, transactionType, securitiesOwned, reportingName, typeOfOwner, acquisitionOrDisposition, directOrIndirect, formType, securitiesTransacted, price, securityName, url` | 200 | daily | Company → **Insiders** tab | **P1** — Form 4 is a filing, fits the "evidence" framing |
| `/insider-trading/statistics?symbol=` | `year, quarter, acquiredTransactions, disposedTransactions, acquiredDisposedRatio, totalAcquired, totalDisposed, averageAcquired, averageDisposed, totalPurchases, totalSales` | 200 | weekly | Insiders tab summary bar | **P1** |
| `/insider-trading/latest?page&limit` | same as search | 200 | daily | Markets page | P3 |
| `/acquisition-of-beneficial-ownership?symbol=` | `cik, filingDate, acceptedDate, cusip, nameOfReportingPerson, citizenshipOrPlaceOfOrganization, soleVotingPower, sharedVotingPower, soleDispositivePower, sharedDispositivePower, amountBeneficiallyOwned, percentOfClass, typeOfReportingPerson` | 200 | weekly | Ownership card (SC 13D/G) | P2 — our only working ownership source |
| `/institutional-ownership/*` (8 endpoints: `latest, extract, dates, extract-analytics/holder, holder-performance-summary, holder-industry-breakdown, symbol-positions-summary, industry-summary`) | — | **402** | — | 13F is Ultimate-only | — |

### Market-wide & macro

| Endpoint | Key fields | Status | Cadence | Where | Prio |
|---|---|---|---|---|---|
| `/sector-performance-snapshot?date&exchange` | `date, sector, exchange, averageChange` | 200 | daily | Portfolio → Overview, next to the sector donut | **P1** |
| `/industry-performance-snapshot?date&exchange` | `date, industry, exchange, averageChange` | 200 | daily | Markets page | P2 |
| `/sector-pe-snapshot?date&exchange` | `date, sector, exchange, pe` | 200 | daily | Company valuation context ("its sector trades at …") | **P1** |
| `/industry-pe-snapshot?date&exchange` | `date, industry, exchange, pe` | 200 | daily | Company valuation context | **P1** |
| `/historical-sector-performance?sector&exchange&from&to` | `date, sector, exchange, averageChange` | 200 | daily | Markets page sector chart | P2 |
| `/historical-sector-pe`, `/historical-industry-pe`, `/historical-industry-performance` | same + `pe` | 200 | daily | Markets page | P2 |
| `/biggest-gainers`, `/biggest-losers`, `/most-actives` | `symbol, price, name, change, changesPercentage, exchange` | 200 | 15 min | Markets page — **filter to our 100-ticker universe**, the raw feed is full of micro-caps and leveraged ETFs | P3 |
| `/index-list` | `symbol, name, exchange, currency` | 200 | rarely | benchmark picker | P3 |
| `/sp500-constituent` | `symbol, name, sector, subSector, headQuarter, dateFirstAdded, cik, founded` | 200 | weekly | universe definition (our 100 are an S&P 500 subset) | **P1** |
| `/historical-sp500-constituent` | `dateAdded, addedSecurity, removedTicker, removedSecurity, date, symbol, reason` | 200 | weekly | **survivorship-bias control for the 2006–2025 corpus** | **P1** — methodologically important |
| `/nasdaq-constituent`, `/dowjones-constituent`, `/historical-nasdaq-constituent`, `/historical-dowjones-constituent` | as above | 200 (nasdaq verified) | weekly | QQQ benchmark composition | P2 |
| `/treasury-rates?from&to` | `date, month1, month2, month3, month6, year1, year2, year3, year5, year7, year10, year20, year30` | 200 | daily | **risk-free rate for Sharpe / Black-Litterman** (today hard-coded at 0) | **P1** |
| `/economic-indicators?name&from&to` | `name, date, value` | 200 | daily/monthly | Markets → macro strip | **P1** |
| `/market-risk-premium` | `country, continent, countryRiskPremium, totalEquityRiskPremium` | 200 | monthly | BL prior / Risk profile explainer | P2 |
| `/commodities-list`, `/forex-list`, `/cryptocurrency-list` | directory rows | 200 | rarely | — | P3 |
| commodity quotes and commodity EOD by symbol | — | **402** | — | commodity *symbols* are gated even on working endpoints | — |
| `/etf/info?symbol=SPY` | `symbol, name, description, isin, assetClass, securityCusip, domicile, website, etfCompany, expenseRatio, assetsUnderManagement, avgVolume, inceptionDate, nav, navCurrency, holdingsCount, isActivelyTrading, updatedAt, sectorsList` | 200 | monthly | benchmark info tooltip for SPY/QQQ | P2 |
| `/etf/sector-weightings?symbol=SPY` | `symbol, sector, weightPercentage` | 200 | monthly | **benchmark sector mix vs portfolio sector mix** | **P1** |
| `/etf/country-weightings?symbol=SPY` | `country, weightPercentage` (string with `%`) | 200 | monthly | P3 |
| `/etf/holdings`, `/etf/asset-exposure` | — | **402** | — | — | — |
| `/senate-latest`, `/house-latest` (+ 10 more) | `symbol, disclosureDate, transactionDate, firstName, lastName, office, district, owner, assetDescription, assetType, type, amount, comment, link` | 200 | daily | out of scope | P3 |
| `/esg-disclosures`, `/esg-ratings`, `/esg-benchmark` | — | **402** | — | ESG is Ultimate-only — **plan around this**, not for it | — |
| all `*-bulk` and `/eod-bulk` | — | **402** | — | per-symbol loops stay the only option | — |
| `/tipranks-*` (7) | — | **402** (separate add-on, not just a tier) | — | — | — |

### Calendars

| Endpoint | Key fields | Status | Cadence | Where | Prio |
|---|---|---|---|---|---|
| `/earnings-calendar?from&to` | `symbol, date, epsActual, epsEstimated, revenueActual, revenueEstimated, lastUpdated` | 200 | daily | Calendar page — market-wide, filter to portfolio | **P1** |
| `/earnings?symbol&limit` | same, per symbol | 200 (in use) | — | — | — |
| `/dividends-calendar?from&to` | `symbol, date, recordDate, paymentDate, declarationDate, adjDividend, dividend, yield, frequency` | 200 | daily | Calendar page | **P1** |
| `/splits-calendar?from&to` | `symbol, date, numerator, denominator, splitType` | 200 | daily | Calendar page + price-series correction alert | P2 |
| `/ipos-calendar?from&to` | `symbol, date, daa, company, exchange, actions, shares, priceRange, marketCap` | 200 | weekly | Calendar page (informational) | P3 |
| `/ipos-prospectus?from&to` | `symbol, acceptedDate, filingDate, ipoDate, cik, pricePublicPerShare, pricePublicTotal, discountsAndCommissionsPerShare, …` | 200 | weekly | — | P3 |
| `/ipos-disclosure` | not probed | — | — | — | P3 |
| `/economic-calendar?from&to` | `date, country, event, currency, previous, estimate, actual, change, impact, changePercentage, unit` | 200 (in use) | daily | Calendar → Macro | — |

### Not available / wrong path

| Path | Result |
|---|---|
| `/index-quote?symbol=^GSPC` | **404** — there is no such path; indexes use `/quote?symbol=^GSPC` |
| everything marked 402 above | `"Restricted Endpoint: This endpoint is not available under your current subscription…"` |
| `/quote?symbol=CLUSD` | `"Premium Query Parameter: 'Special Endpoint : This value set for 'symbol' is not available under your current subscription"` — a *parameter-level* restriction, not an endpoint one |

---

## 2. Market hours & exchanges

### Endpoints

```
GET /all-exchange-market-hours
GET /exchange-market-hours?exchange=NASDAQ
GET /holidays-by-exchange?exchange=NYSE&from=2027-01-01&to=2027-12-31
```

### Actual responses (2026-09-12, a Saturday)

```json
// /all-exchange-market-hours  (one row per exchange, ~30 rows)
[
  { "exchange": "ASX", "name": "Australian Securities Exchange",
    "openingHour": "CLOSED", "closingHour": "CLOSED",
    "timezone": "Australia/Sydney", "isMarketOpen": false },
  { "exchange": "NASDAQ", "name": "NASDAQ",
    "openingHour": "CLOSED", "closingHour": "CLOSED",
    "timezone": "America/New_York", "isMarketOpen": false }
]
```

```json
// /holidays-by-exchange?exchange=NASDAQ&from=2026-01-01&to=2026-12-31
[
  { "exchange": "NASDAQ", "date": "2026-12-25", "name": "Christmas",
    "isClosed": true,  "adjOpenTime": null, "adjCloseTime": null },
  { "exchange": "NASDAQ", "date": "2026-12-24", "name": "Christmas",
    "isClosed": null,  "adjOpenTime": null, "adjCloseTime": "13:00",
    "isFullyClosed": false },
  { "exchange": "NASDAQ", "date": "2026-11-27", "name": "Thanksgiving Day",
    "isClosed": null,  "adjOpenTime": null, "adjCloseTime": "13:00",
    "isFullyClosed": false }
]
```

### Critical caveat — `openingHour`/`closingHour` are not a schedule

When the exchange is currently closed, FMP returns the **string `"CLOSED"`** in
`openingHour`/`closingHour` rather than the session times (the docs' sample shows
`"09:30 AM -04:00"` for an open market). So:

- You **cannot** compute "opens Monday 09:30 ET" from `/all-exchange-market-hours` alone.
- `isMarketOpen` and `timezone` are the only reliably parseable fields at all times.
- Treat `openingHour`/`closingHour` as *optional*: parse `"HH:MM AM ±HH:MM"` when present,
  otherwise fall back to a static session table.

### Proposed widget: topbar market chip

Sits next to the existing "Data as of …" chip; it reports exchange state, never our data
freshness, and the two must stay visually distinct.

- **Open:** `● NYSE open · closes in 3h 12m` (green dot). Countdown computed client-side from
  a server-provided `closes_at` ISO timestamp, not from a client clock guess.
- **Closed:** `○ NYSE closed · opens Mon 09:30 ET`.
- **Half day:** `○ NYSE closed · opens Fri 09:30 ET, early close 13:00` (from `adjCloseTime`).
- **Holiday today:** `○ NYSE closed · Thanksgiving Day` (from `holidays-by-exchange.name`).
- Tooltip: full weekly schedule, the exchange timezone, and the next three holidays.
- Ukrainian wording: «NYSE відкрито · закриється через 3 год 12 хв» / «NYSE закрито ·
  відкриється у пн 09:30 за Нью-Йорком». Never «в реальному часі».

### Backend design

- A `market.MarketSession` model or a plain Redis document, refreshed by a Celery beat task on
  the `default` queue every 1–5 minutes, storing `exchange, is_open, timezone, opens_at,
  closes_at, source_fetched_at`.
- Holidays synced weekly into a small table (`exchange, date, name, is_closed,
  adj_open_time, adj_close_time`), 2 calls covering NYSE + NASDAQ for the current and next year.
- **Timezone handling:** store everything in UTC, keep `America/New_York` as the display
  timezone for US exchanges, and render with `zoneinfo` on the backend — do not let the
  browser's local timezone decide what "09:30" means. DST shifts are already baked into the
  `-04:00`/`-05:00` offset FMP returns while the market is open, but the static fallback table
  must use the IANA zone, not a fixed offset.
- Cache namespace: `market` (existing), bumped by the refresh task.
- Degradation: if the call fails, show the chip with the last known state and its
  `source_fetched_at`; never show a guessed state.

---

## 3. Company page additions

Current tabs: Overview · Reports & analysis · Financials · News · Analyst estimates.
Proposed additions, all P1/P2 and all backed by endpoints verified `200`:

**Overview — new cards**

- *Performance strip* from `/stock-price-change`: `1D, 5D, 1M, 3M, 6M, ytd, 1Y, 3Y, 5Y`.
- *Valuation in context*: `priceToEarningsRatioTTM` (`/ratios-ttm`) against
  `/sector-pe-snapshot` and `/industry-pe-snapshot` for the same date — "this company 34,2 ×
  vs its industry 17,3 ×". This is exactly the "немає даних" discipline: if either side is
  missing, show «немає даних», not 0.
- *Company facts*: `fullTimeEmployees` / `/employee-count` (with the EDGAR `source` link),
  `floatShares` and `outstandingShares` from `/shares-float`, `sicCode`+`sicDescription` from
  `/sec-profile`.
- *Provider valuation model*: `/discounted-cash-flow` (`dcf` vs `Stock Price`), labelled
  explicitly as FMP's own model, next to but never mixed with our filing-based view.

**Financials tab — key metrics & ratios**

- TTM snapshot card: `/key-metrics-ttm` + `/ratios-ttm` (106 fields between them). Pick ~16
  and translate them into the glossary's plain wording — margins, return on equity,
  debt-to-equity, interest coverage, free cash flow per share, effective tax rate.
- History: `/key-metrics?period=quarter` and `/ratios?period=quarter` carry `date`,
  `fiscalYear`, `period`, so they slot straight into `PointInTimeModel`
  (`period_end = date`, `available_at` from the matching filing).
- Growth column from `/financial-growth` (`revenueGrowth`, `netIncomeGrowth`, `epsgrowth`).
- Score badges from `/financial-scores` (`altmanZScore`, `piotroskiScore`) — described as
  third-party screening scores, not our confidence.

**New tab: Segments**

`/revenue-product-segmentation` + `/revenue-geographic-segmentation`. The response is
`{ fiscalYear, period, date, data: { "Amazon Web Services": 128725000000, … } }` → a stacked
bar by fiscal year plus a share-of-revenue donut. This is the single best addition for the
dissertation's explanation chain: when a filing quote mentions a segment, the chart shows what
that segment actually is.

**New tab: Insiders**

`/insider-trading/search` (Form 4 rows with `url` to EDGAR) + `/insider-trading/statistics`
(quarterly buy/sell counts). Present as filings, with the same «першоджерело EDGAR ↗» link
pattern used for 10-K/10-Q. **Never** feed these into the LLM view — they are not part of the
one-stage filing pipeline.

**Ownership card (partial)**

13F is 402, so the only ownership data we can show is `/acquisition-of-beneficial-ownership`
(SC 13D/G: `nameOfReportingPerson`, `amountBeneficiallyOwned`, `percentOfClass`). Show it as
"large stakeholders that filed with the SEC"; do not promise an institutional holders table.

**Peers card**

`/stock-peers` → `symbol, companyName, price, mktCap`. Clicking a peer opens its company page;
peers already in the portfolio get the existing "У портфелі" marker.

**News tab (already in UI_SPEC, now feasible)**

Two groups: `/news/press-releases?symbols=` (company's own statements) and
`/news/stock?symbols=` (third-party coverage). Fields: `publishedDate, publisher, title, site,
text, url, image`. Display title + publisher + date, link out; see licensing caveat below.

**Technicals card (optional, P2)**

`/technical-indicators/sma?periodLength=50` and `?periodLength=200`, `/technical-indicators/rsi`.
Only as a chart overlay with plain wording; no trading signals, no jargon on screen.

**Transcripts and ESG: not available.** `/earning-call-transcript*` and `/esg-*` are all 402.
Do not design tabs around them.

---

## 4. Market & macro

Proposal: a new **`/markets`** page (8th nav item) or, more conservatively, three widgets on
Portfolio → Overview. Everything here is *external context*, strictly outside the filing
signal — it must never enter the LLM prompt or the view pipeline.

**Sectors**

- `/sector-performance-snapshot?date=YYYY-MM-DD&exchange=NASDAQ` → `sector, averageChange`.
  Bar chart of 11 sectors; overlay the user's own sector weights from the existing donut.
- `/sector-pe-snapshot` → `sector, pe`, shown as a second axis or a table column.
- `/historical-sector-performance?sector&from&to` for a 1M/3M/1Y sector trend.
- Note: `exchange` is required in practice — omitting it returns NASDAQ rows anyway, so pass it
  explicitly and label which exchange the averages cover.

**Indexes / benchmarks**

- `/quote?symbol=^GSPC` and `?symbol=SPY` / `QQQ` for the header cards (`price`,
  `changePercentage`, `yearHigh`, `yearLow`, `priceAvg50`, `priceAvg200`, `timestamp`).
- `/historical-price-eod/light?symbol=^GSPC` for the comparison chart (smaller than `/full`).
- `/etf/sector-weightings?symbol=SPY` to answer "how does my sector mix differ from the
  benchmark's" — a genuinely useful portfolio-analysis card.
- `/sp500-constituent` and `/historical-sp500-constituent` to state the universe honestly and
  to control survivorship bias in the 2006–2025 backtest (`dateAdded`, `removedTicker`,
  `reason`).

**Rates & macro**

- `/treasury-rates?from&to` → `month3, year2, year10, year30`. **Wire `year10` (or `month3`)
  into the risk-free rate** currently assumed to be 0 in the "дохідність на одиницю ризику"
  calculation, and into the Black-Litterman prior. Store point-in-time (`date`) so a saved
  proposal reproduces with the rate that was available then.
- `/economic-indicators?name=<name>&from&to` → `{name, date, value}`. Verified working names:
  `CPI` (index level, monthly), `inflationRate` (daily series), `unemploymentRate` (monthly),
  `federalFunds` (monthly). **`GDP` and `realGDP` returned `[]`** — either a different name or
  not covered; verify before promising a GDP card.
- `/market-risk-premium` → `country, continent, countryRiskPremium, totalEquityRiskPremium`
  (`US` row). Useful as a documented input to the BL prior rather than a magic constant, and as
  a Risk-profile explainer.

**Commodities / forex / crypto**

Directories work (`/commodities-list`, `/forex-list`, `/cryptocurrency-list`) and
`/quote?symbol=EURUSD|BTCUSD` works, but **commodity symbols are 402** and every
`batch-*-quotes` is 402. Since the universe is US equities in USD, skip this entirely.

**Movers**

`/biggest-gainers`, `/biggest-losers`, `/most-actives` return `symbol, price, name, change,
changesPercentage, exchange` — but the live rows are dominated by sub-dollar micro-caps and
leveraged ETFs (`CHPGR` +125 %, `TRUG` +76 %). If used at all, **intersect with our 100-ticker
universe** before display; otherwise it looks like a pump board, not a research tool.

**Snapshot-time rule for this whole page.** Every card carries the provider timestamp
(`quote.timestamp`, the snapshot `date`, or our own `retrieved_at`) and the wording is
«Дані станом на …» / "Data as of …". Nothing on this page says "live", "real-time" or
"now"; delayed EOD and 15-minute-ish quote data must not masquerade as either.

---

## 5. Calendars

The Calendar page today filters Всі / Портфель / Макро. All five feeds below are `200`.

**Earnings** — `/earnings-calendar?from&to`
`symbol, date, epsActual, epsEstimated, revenueActual, revenueEstimated, lastUpdated`.
Fetch a ±60-day window once a day, filter server-side to the universe. `epsActual == null`
means *not reported yet* — display «очікується» / "expected", never `0`. FMP does not expose a
confirmed/estimated flag on `stable`; infer it instead: a row whose `date` is in the future and
whose `epsEstimated` is present is an *estimated* date, and `lastUpdated` tells you how stale
the schedule is. Say «дата очікується» rather than claiming confirmation.

**Dividends** — `/dividends-calendar?from&to`
`symbol, date` (ex-date), `recordDate, paymentDate, declarationDate, adjDividend, dividend,
yield, frequency`. Four distinct dates — label each one; the ex-date is what the Calendar
should key on, and the payment date is what the user actually cares about.

**Splits** — `/splits-calendar?from&to`
`symbol, date, numerator, denominator, splitType`. Two uses: a calendar entry, and a
housekeeping alert — an upcoming split for a held position means the stored price history and
the position's share count need attention.

**IPOs** — `/ipos-calendar?from&to`
`symbol, date, daa, company, exchange, actions, shares, priceRange, marketCap`. `actions` takes
values like `"Expected"`. Informational only; our universe is fixed. `/ipos-prospectus` adds
pricing detail (`pricePublicPerShare`, `discountsAndCommissionsPerShare`).

**Economic calendar** — `/economic-calendar?from&to` (already used)
`date, country, event, currency, previous, estimate, actual, change, impact, changePercentage,
unit`. Verified: `impact ∈ {High, Medium, Low, None}`; `country` is an ISO-2 code (`US`, `CL`,
`NP`, …); 3 663 rows for a 7-week window across all countries, so **filter to `country=US`
and `impact ∈ {High, Medium}`** before storing, or the macro tab is unreadable. `unit` carries
`"M"`, `"K"`, `"%"` etc. and must be rendered with the number, not dropped. Public holidays
appear as rows with `impact: "None"` and all-null values — useful for the market-hours widget
as a cross-check, useless as a macro event.

**8-K events (new feed)** — `/sec-filings-8k?from&to&page&limit`
`symbol, cik, filingDate, acceptedDate, formType, hasFinancials, link, finalLink`. Material
events filed between quarterly reports. This is the one genuinely new *calendar* category that
fits the dissertation framing — it is a filing, it has an EDGAR link, and it explains gaps
between our 10-K/10-Q-based views. Add as a Calendar category «Суттєві події (8-K)».

**Earnings transcripts: not available** (`/earning-call-transcript*` → 402). Do not add
transcript links to calendar rows.

---

## 6. Caveats

**Rate limits and bandwidth**
- Premium: 750 calls/min; no `X-RateLimit-*` headers are returned, so the client limiter is
  authoritative. `LocalRateLimiter(per_minute=300)` is currently conservative; if raised, it
  must stay shared across `worker`, `worker-ingest` and `beat` (the Redis-backed limiter the
  client's docstring anticipates), or three processes will each think they own 750/min.
- The binding constraint is **50 GB per trailing 30 days**. `/historical-price-eod/full` for
  100 tickers × 20 years is measured in hundreds of MB per full refresh; prefer
  `/historical-price-eod/light` for charts and `batch-quote-short` for quote refreshes, and
  keep the existing `versioned_key` caching.
- No bulk endpoints on our plan, so universe-wide refreshes are 100 sequential calls. At
  750/min that is ~8 s of wall clock — fine, but it must run on the `ingest` queue.

**Plan restrictions confirmed by 402**
`batch-exchange-quote`, `batch-index-quotes`, `batch-commodity-quotes`, `batch-crypto-quotes`,
`batch-forex-quotes`, `income-statement-ttm` (and the other two `-ttm` statements),
`latest-financial-statements`, all four `earning-call-transcript*` endpoints,
`earnings-transcript-list`, all eight `institutional-ownership/*` (13F), `etf/holdings`,
`etf/asset-exposure`, `esg-disclosures`, `esg-ratings`, `esg-benchmark`, every `*-bulk`
endpoint including `eod-bulk`, and all `tipranks-*` (the last is a paid **add-on**, with its own
message pointing at the dashboard add-ons tab, not a tier upgrade).

Parameter-level restriction: commodity symbols (`CLUSD`) are rejected on otherwise-working
endpoints with `"Premium Query Parameter: 'Special Endpoint …"`. Our `FMPClient` maps 401/402/403
to `FMPForbiddenError`, so this already surfaces as a plan problem rather than a data gap —
good, but the message text differs, so do not pattern-match on it.

**Data reliability notes**
- `/all-exchange-market-hours` returns the literal string `"CLOSED"` in `openingHour` /
  `closingHour` while a market is closed — never parse it as a time.
- `/holidays-by-exchange` mixes two row shapes: full closures (`isClosed: true`, no
  `isFullyClosed` key) and half days (`isClosed: null`, `adjCloseTime: "13:00"`,
  `isFullyClosed: false`). Treat a missing `isFullyClosed` as "unknown" and branch on
  `adjCloseTime`.
- `/sec-filings-8k` and `/sec-filings-financials` return `"symbol": "None"` (the string, not
  `null`) for filers FMP cannot map to a ticker. Filter on `cik`, not on `symbol`.
- `/dividends?symbol=AMZN` returns `[]` — correct (no dividend), but a reminder that empty is
  not an error. `FMPEmptyResponseError` must not be recorded as a failed sync.
- `/etf/country-weightings` returns `weightPercentage` as a **string with a `%` sign**
  (`"97.81%"`), while `/etf/sector-weightings` returns a **number** (`1.68`). Parse separately.
- `/economic-indicators?name=GDP` and `?name=realGDP` return `[]` on our key; `CPI`,
  `inflationRate`, `unemploymentRate`, `federalFunds` work. Enumerate the supported names
  empirically before building a macro picker.
- `/stock-peers` peers are loose (AMZN → BABA, CASY, ETSY, GME, LITB). Present them as
  "similar companies by classification", not as a comparable set.
- `/price-target-summary.publishers` arrives as a JSON **string** containing an array, not an
  array — it needs a second `json.loads`.
- `/quote.marketCap` is `0` for indexes (`^GSPC`) and `null` for forex — a textbook `0 ≠ missing`
  trap; normalise to `NULL` at ingest.
- `/biggest-gainers` / `/most-actives` are unfiltered market-wide feeds dominated by
  sub-dollar tickers.
- `/index-quote` does not exist (404). Indexes go through `/quote`.

**Licensing**
FMP's terms state that *displaying or redistributing data sourced from FMP requires a specific
Data Display and Licensing Agreement*. For a non-commercial demo dissertation prototype this is
a documentation matter, but news is the sharpest case: `/news/stock` returns a `text` field with
article body text from third-party publishers (Motley Fool, Seeking Alpha, CNBC …). **Show
`title`, `publisher`, `site`, `publishedDate` and link out via `url`; do not render `text`.**
Press releases (`/news/press-releases`, Business Wire / PR Newswire) are the safer of the two.
FMP-authored `/fmp-articles` come as raw HTML and should not be embedded.

**Domain boundaries (FinRadar invariants)**
- None of the endpoints in this document may enter the one-stage LLM pipeline. The prompt keeps
  taking filing text plus numeric quant context only. Ratios, sector P/E, news headlines, insider
  trades and analyst grades are *display context* and comparison baselines.
- Anything with a period (`key-metrics`, `ratios`, segments, growth) is point-in-time data and
  belongs in `PointInTimeModel`: `period_end` from `date`/`fiscalYear`+`period`, `available_at`
  from the filing that published it — not from the day we downloaded it.
- Quote-derived cards must show `timestamp` as the snapshot time and must not be labelled
  real-time.
- Every new user-visible string goes through vue-i18n (`en`/`uk`) and Django gettext, in the
  glossary's plain wording — no "P/E", "TTM", "EV/EBITDA" raw on screen.

---

## 7. Recommended roadmap

### Phase A — quick wins (new endpoints + widgets only, no new domain concepts)

1. **Market-hours chip** in the topbar — `/all-exchange-market-hours` + `/holidays-by-exchange`,
   one beat task, one Redis document, one component. Highest visible value per line of code.
2. **Risk-free rate from `/treasury-rates`** — replaces the hard-coded 0 in the risk/return card
   and in the Black-Litterman prior; stored point-in-time so saved proposals reproduce.
3. **Batch quotes** — swap the per-symbol quote path for `/batch-quote-short?symbols=…`
   (100 tickers, 1 call) and add `timestamp` as the displayed snapshot time.
4. **`/stock-price-change`** performance strip on the company page.
5. **Sector context** — `/sector-performance-snapshot` next to the existing sector donut, and
   `/sector-pe-snapshot` + `/industry-pe-snapshot` on the company page.
6. **Universe hygiene job** — weekly `/symbol-change`, `/delisted-companies`,
   `/sp500-constituent`; alerts instead of silent data rot.
7. **Calendar feeds** — `/earnings-calendar`, `/dividends-calendar`, `/splits-calendar`
   replacing per-symbol polling, plus `country=US` + `impact ∈ {High, Medium}` filtering on the
   economic calendar.

### Phase B — medium (new cards and one new tab; some modelling)

8. **Key metrics & ratios** — `/key-metrics-ttm`, `/ratios-ttm` for the snapshot and
   `/key-metrics`, `/ratios` (quarterly) for history, stored as point-in-time rows; drives both
   the Financials tab and new Screener filters.
9. **Segments tab** — `/revenue-product-segmentation` + `/revenue-geographic-segmentation`;
   ties filing quotes to what the segments actually are. Highest dissertation value of the lot.
10. **Insiders tab** — `/insider-trading/search` + `/insider-trading/statistics`, presented as
    filings with EDGAR links, explicitly outside the signal pipeline.
11. **News tab** — `/news/press-releases` and `/news/stock`, headline + link only.
12. **8-K feed** — `/sec-filings-financials` and `/sec-filings-8k` as the ingest trigger for new
    reports *and* as a new Calendar category for material events between quarters.
13. **Health card upgrade** — `/financial-scores` (`altmanZScore`, `piotroskiScore`) and
    `/financial-growth` alongside the existing portfolio health signals.
14. **Peers card** — `/stock-peers`, with "already in your portfolio" markers.

### Phase C — large (new page / new analysis)

15. **Markets page** — sectors (snapshot + history), index cards, treasury curve, macro
    indicators (`CPI`, `inflationRate`, `unemploymentRate`, `federalFunds`), universe-filtered
    movers, all under one explicit snapshot-time header.
16. **Benchmark composition analysis** — `/etf/sector-weightings?symbol=SPY|QQQ` vs the
    portfolio's own sector mix, as an "active sector bet" card on Portfolio → Analysis.
17. **Survivorship-bias control for the corpus** — `/historical-sp500-constituent` folded into
    the 2006–2025 backtest so the historical universe is the one that existed at each as-of date.
    Methodological, not cosmetic.
18. **`/market-risk-premium` as a documented BL prior input**, surfaced in Risk profile → "Як
    профіль впливає на оптимізацію".
19. **Provider valuation comparison** — `/discounted-cash-flow` and `/ratings-snapshot` shown
    side by side with our filing-based view, as an explicit "what others say" panel that makes
    the contrast with our evidence chain visible.
20. **Technical indicators overlay** — `/technical-indicators/sma|ema|rsi` on the company chart
    (optional; lowest priority, and the hardest to phrase without jargon).
