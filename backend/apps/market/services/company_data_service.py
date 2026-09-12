"""Company context from FMP (phase B): metrics & ratios (TTM + point-in-time history),
growth, scores, provider DCF/rating, facts, peers, revenue segments, insider trades, news.

Everything here is *display context*; none of it enters the filing signal pipeline.
"""

import logging
from datetime import UTC, date, datetime
from typing import Any

from django.utils import timezone

from apps.market.models import (
    FinancialMetricRecord,
    InsiderStat,
    InsiderTrade,
    Instrument,
    MetricsSnapshot,
    NewsItem,
    RevenueSegment,
)
from finradar_core.data import FMPClient, FMPEmptyResponseError, FMPForbiddenError

logger = logging.getLogger(__name__)

# Figures shown on the "key figures" card (provider field → our key), TTM.
KEY_FIGURES = {
    "priceToEarningsRatioTTM": "pe",
    "priceToSalesRatioTTM": "ps",
    "priceToBookRatioTTM": "pb",
    "priceToFreeCashFlowRatioTTM": "p_fcf",
    "grossProfitMarginTTM": "gross_margin",
    "operatingProfitMarginTTM": "operating_margin",
    "netProfitMarginTTM": "net_margin",
    "returnOnEquityTTM": "roe",
    "returnOnInvestedCapitalTTM": "roic",
    "debtToEquityRatioTTM": "debt_to_equity",
    "netDebtToEBITDATTM": "net_debt_to_ebitda",
    "interestCoverageRatioTTM": "interest_coverage",
    "currentRatioTTM": "current_ratio",
    "dividendYieldTTM": "dividend_yield",
    "freeCashFlowPerShareTTM": "fcf_per_share",
    "revenuePerShareTTM": "revenue_per_share",
    "earningsYieldTTM": "earnings_yield",
    "freeCashFlowYieldTTM": "fcf_yield",
    "evToEBITDATTM": "ev_to_ebitda",
    "effectiveTaxRateTTM": "tax_rate",
    "cashConversionCycleTTM": "cash_conversion_cycle",
    "researchAndDevelopementToRevenueTTM": "rnd_to_revenue",
}


def _day(value: str | None) -> date | None:
    return datetime.strptime(value[:10], "%Y-%m-%d").date() if value else None


def _safe(call, default):
    try:
        return call()
    except (FMPForbiddenError, FMPEmptyResponseError):
        return default


def _num(value) -> float | None:
    try:
        return float(value) if value not in (None, "") else None
    except (TypeError, ValueError):
        return None


class CompanyDataService:
    # --- snapshot ---------------------------------------------------------------------

    def sync_snapshot(self, instrument: Instrument, client: FMPClient) -> bool:
        t = instrument.ticker
        km = _safe(lambda: client.key_metrics_ttm(t), {})
        ratios = _safe(lambda: client.ratios_ttm(t), {})
        if not km and not ratios:
            return False
        scores = _safe(lambda: client.financial_scores(t), {})
        dcf = _safe(lambda: client.discounted_cash_flow(t), {})
        rating = _safe(lambda: client.ratings_snapshot(t), {})
        shares = _safe(lambda: client.shares_float(t), {})
        employees = _safe(lambda: client.employee_count(t), [])
        sec_profile = _safe(lambda: client.sec_profile(t), {})
        peers = _safe(lambda: client.stock_peers(t), [])
        merged = {**km, **ratios}
        MetricsSnapshot.objects.update_or_create(
            instrument=instrument,
            defaults={
                "key_metrics_ttm": km,
                "ratios_ttm": ratios,
                "scores": scores,
                "dcf": {
                    "dcf": _num(dcf.get("dcf")),
                    "price": _num(dcf.get("Stock Price") or dcf.get("price")),
                    "date": dcf.get("date"),
                }
                if dcf
                else {},
                "rating": rating,
                "shares": {
                    "free_float_pct": _num(shares.get("freeFloat")),
                    "float_shares": _num(shares.get("floatShares")),
                    "outstanding_shares": _num(shares.get("outstandingShares")),
                    "date": shares.get("date"),
                }
                if shares
                else {},
                "employees": [
                    {
                        "period": e.get("periodOfReport"),
                        "filing_date": e.get("filingDate"),
                        "count": e.get("employeeCount"),
                        "form": e.get("formType"),
                        "source": e.get("source"),
                    }
                    for e in employees[:12]
                    if e.get("employeeCount")
                ],
                "sec_profile": {
                    k: sec_profile.get(k)
                    for k in ("sicCode", "sicDescription", "sicGroup", "isin", "state", "city")
                }
                if sec_profile
                else {},
                "peers": [
                    {
                        "symbol": p.get("symbol"),
                        "name": p.get("companyName"),
                        "price": _num(p.get("price")),
                        "market_cap": _num(p.get("mktCap")),
                    }
                    for p in peers
                    if p.get("symbol")
                ],
                "pe_ttm": _num(merged.get("priceToEarningsRatioTTM")),
                "dividend_yield_ttm": (_num(merged.get("dividendYieldTTM")) or 0) * 100
                if merged.get("dividendYieldTTM") is not None
                else None,
                "roe_ttm": (_num(merged.get("returnOnEquityTTM")) or 0) * 100
                if merged.get("returnOnEquityTTM") is not None
                else None,
                "net_margin_ttm": (_num(merged.get("netProfitMarginTTM")) or 0) * 100
                if merged.get("netProfitMarginTTM") is not None
                else None,
                "retrieved_at": timezone.now(),
            },
        )
        return True

    # --- history (point-in-time) ------------------------------------------------------

    def sync_history(self, instrument: Instrument, client: FMPClient, limit: int = 60) -> int:
        t = instrument.ticker
        count = 0
        for kind, call in (
            (
                FinancialMetricRecord.Kind.KEY_METRICS,
                lambda: client.key_metrics(t, "quarter", limit),
            ),
            (FinancialMetricRecord.Kind.RATIOS, lambda: client.ratios(t, "quarter", limit)),
            (
                FinancialMetricRecord.Kind.GROWTH,
                lambda: client.financial_growth(t, "quarter", limit),
            ),
        ):
            for row in _safe(call, []):
                period_end = _day(row.get("date"))
                if period_end is None:
                    continue
                values = {
                    k: v
                    for k, v in row.items()
                    if k not in ("symbol", "date", "fiscalYear", "period", "reportedCurrency")
                }
                available = self._available_at(instrument, period_end)
                FinancialMetricRecord.objects.update_or_create(
                    instrument=instrument,
                    kind=kind,
                    period_type="quarter",
                    period_end=period_end,
                    defaults={
                        "fiscal_year": int(row.get("fiscalYear") or period_end.year),
                        "fiscal_period": str(row.get("period") or ""),
                        "values": values,
                        "published_at": available,
                        "available_at": available,
                        "retrieved_at": timezone.now(),
                    },
                )
                count += 1
        return count

    @staticmethod
    def _available_at(instrument: Instrument, period_end: date) -> datetime | None:
        """The filing that published the period (first filing after the period end)."""
        filing = (
            instrument.filings.filter(filing_date__gt=period_end).order_by("filing_date").first()
        )
        if filing is None:
            return None
        return filing.available_at or datetime.combine(
            filing.filing_date, datetime.min.time(), tzinfo=UTC
        )

    # --- segments ----------------------------------------------------------------------

    def sync_segments(self, instrument: Instrument, client: FMPClient) -> int:
        t = instrument.ticker
        count = 0
        for kind, call in (
            (RevenueSegment.Kind.PRODUCT, lambda: client.revenue_product_segmentation(t)),
            (RevenueSegment.Kind.GEOGRAPHIC, lambda: client.revenue_geographic_segmentation(t)),
        ):
            for row in _safe(call, []):
                period_end = _day(row.get("date"))
                data = row.get("data") or {}
                if period_end is None or not data:
                    continue
                period = str(row.get("period") or "FY")
                available = self._available_at(instrument, period_end)
                RevenueSegment.objects.update_or_create(
                    instrument=instrument,
                    kind=kind,
                    period_type="annual" if period.upper() == "FY" else "quarter",
                    period_end=period_end,
                    defaults={
                        "fiscal_year": int(row.get("fiscalYear") or period_end.year),
                        "fiscal_period": period,
                        "currency": str(row.get("reportedCurrency") or "USD")[:3],
                        "data": {str(k): _num(v) for k, v in data.items()},
                        "published_at": available,
                        "available_at": available,
                        "retrieved_at": timezone.now(),
                    },
                )
                count += 1
        return count

    # --- insiders ----------------------------------------------------------------------

    def sync_insiders(self, instrument: Instrument, client: FMPClient) -> int:
        t = instrument.ticker
        now = timezone.now()
        count = 0
        for row in _safe(lambda: client.insider_trades(t, limit=100), []):
            filing_date = _day(row.get("filingDate"))
            if filing_date is None:
                continue
            InsiderTrade.objects.update_or_create(
                instrument=instrument,
                filing_date=filing_date,
                reporting_name=(row.get("reportingName") or "")[:160],
                transaction_type=(row.get("transactionType") or "")[:64],
                securities_transacted=_num(row.get("securitiesTransacted")),
                price=_num(row.get("price")),
                defaults={
                    "transaction_date": _day(row.get("transactionDate")),
                    "type_of_owner": (row.get("typeOfOwner") or "")[:160],
                    "acquisition_or_disposition": (row.get("acquisitionOrDisposition") or "")[:2],
                    "direct_or_indirect": (row.get("directOrIndirect") or "")[:2],
                    "form_type": (row.get("formType") or "")[:8],
                    "securities_owned": _num(row.get("securitiesOwned")),
                    "security_name": (row.get("securityName") or "")[:120],
                    "url": (row.get("url") or "")[:400],
                    "retrieved_at": now,
                },
            )
            count += 1
        for row in _safe(lambda: client.insider_statistics(t), []):
            if row.get("year") is None or row.get("quarter") is None:
                continue
            InsiderStat.objects.update_or_create(
                instrument=instrument,
                year=int(row["year"]),
                quarter=int(row["quarter"]),
                defaults={
                    "acquired_transactions": int(row.get("acquiredTransactions") or 0),
                    "disposed_transactions": int(row.get("disposedTransactions") or 0),
                    "total_acquired": _num(row.get("totalAcquired")) or 0,
                    "total_disposed": _num(row.get("totalDisposed")) or 0,
                    "total_purchases": int(row.get("totalPurchases") or 0),
                    "total_sales": int(row.get("totalSales") or 0),
                    "retrieved_at": now,
                },
            )
        return count

    # --- news ------------------------------------------------------------------------------

    def sync_news(self, instrument: Instrument, client: FMPClient) -> int:
        t = instrument.ticker
        now = timezone.now()
        count = 0
        for kind, call in (
            (NewsItem.Kind.PRESS, lambda: client.press_releases(t, limit=30)),
            (NewsItem.Kind.NEWS, lambda: client.stock_news(t, limit=30)),
        ):
            for row in _safe(call, []):
                url = (row.get("url") or "")[:600]
                published = row.get("publishedDate")
                if not url or not published or not row.get("title"):
                    continue
                try:
                    published_at = datetime.fromisoformat(published.replace("Z", "+00:00"))
                except ValueError:
                    continue
                if published_at.tzinfo is None:
                    published_at = published_at.replace(tzinfo=UTC)
                NewsItem.objects.update_or_create(
                    url=url,
                    defaults={
                        "instrument": instrument,
                        "kind": kind,
                        "published_at": published_at,
                        "publisher": (row.get("publisher") or "")[:120],
                        "site": (row.get("site") or "")[:120],
                        "title": row["title"][:400],
                        "image": (row.get("image") or "")[:600],
                        "retrieved_at": now,
                    },
                )
                count += 1
        return count

    def sync_all(self, instrument: Instrument, client: FMPClient) -> dict[str, Any]:
        return {
            "snapshot": self.sync_snapshot(instrument, client),
            "history": self.sync_history(instrument, client),
            "segments": self.sync_segments(instrument, client),
            "insiders": self.sync_insiders(instrument, client),
            "news": self.sync_news(instrument, client),
        }
