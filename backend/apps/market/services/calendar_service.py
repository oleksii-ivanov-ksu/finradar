"""Corporate and macro calendar synced from FMP."""

import logging
from datetime import date, datetime, timedelta
from typing import Any

from django.utils import timezone

from apps.market.models import CorporateEvent, DataSource, Instrument
from finradar_core.data import FMPClient, FMPEmptyResponseError, FMPForbiddenError

logger = logging.getLogger(__name__)

MACRO_COUNTRIES = ("US",)
MACRO_IMPACTS = ("High", "Medium")


def _day(value: str) -> date:
    return datetime.strptime(value[:10], "%Y-%m-%d").date()


class CalendarService:
    @staticmethod
    def events(
        start: date,
        end: date,
        instruments: list[Instrument] | None = None,
        include_macro: bool = True,
    ):
        queryset = CorporateEvent.objects.filter(date__gte=start, date__lte=end).select_related(
            "instrument"
        )
        if instruments is not None:
            from django.db.models import Q

            cond = Q(instrument__in=instruments)
            if include_macro:
                cond |= Q(kind=CorporateEvent.Kind.MACRO)
            queryset = queryset.filter(cond)
        elif not include_macro:
            queryset = queryset.exclude(kind=CorporateEvent.Kind.MACRO)
        return queryset.order_by("date", "kind")

    def upsert(self, rows: list[dict[str, Any]]) -> int:
        now = timezone.now()
        count = 0
        for row in rows:
            CorporateEvent.objects.update_or_create(
                instrument=row.get("instrument"),
                kind=row["kind"],
                date=row["date"],
                title=row["title"],
                defaults={
                    "country": row.get("country", ""),
                    "impact": row.get("impact", ""),
                    "payload": row.get("payload", {}),
                    "source": DataSource.FMP,
                    "retrieved_at": now,
                },
            )
            count += 1
        return count

    def sync_instrument(self, instrument: Instrument, client: FMPClient) -> tuple[bool, str]:
        rows: list[dict[str, Any]] = []
        try:
            for e in client.earnings(instrument.ticker, limit=8):
                if not e.get("date"):
                    continue
                rows.append(
                    {
                        "instrument": instrument,
                        "kind": CorporateEvent.Kind.EARNINGS,
                        "date": _day(e["date"]),
                        "title": f"Earnings report {instrument.ticker}",
                        "payload": {
                            k: e.get(k)
                            for k in (
                                "epsEstimated",
                                "epsActual",
                                "revenueEstimated",
                                "revenueActual",
                            )
                        },
                    }
                )
            for d in client.dividends(instrument.ticker)[:8]:
                if not d.get("date"):
                    continue
                rows.append(
                    {
                        "instrument": instrument,
                        "kind": CorporateEvent.Kind.DIVIDEND,
                        "date": _day(d["date"]),
                        "title": f"Ex-dividend date {instrument.ticker}",
                        "payload": {
                            k: d.get(k)
                            for k in (
                                "dividend",
                                "adjDividend",
                                "paymentDate",
                                "recordDate",
                                "frequency",
                            )
                        },
                    }
                )
        except FMPForbiddenError:
            return False, "not covered by the FMP plan"
        except FMPEmptyResponseError:
            pass
        self.upsert(rows)
        return True, ""

    def sync_macro(self, client: FMPClient, days_ahead: int = 45) -> int:
        start = date.today() - timedelta(days=7)
        end = date.today() + timedelta(days=days_ahead)
        rows = [
            {
                "instrument": None,
                "kind": CorporateEvent.Kind.MACRO,
                "date": _day(e["date"]),
                "title": e["event"],
                "country": e.get("country", ""),
                "impact": e.get("impact", ""),
                "payload": {
                    k: e.get(k) for k in ("previous", "estimate", "actual", "unit", "currency")
                },
            }
            for e in client.economic_calendar(start.isoformat(), end.isoformat())
            if e.get("country") in MACRO_COUNTRIES
            and e.get("impact") in MACRO_IMPACTS
            and e.get("event")
        ]
        return self.upsert(rows)

    # --- market-wide feeds (one call each instead of one per company) ---------------------

    def sync_market_wide(
        self,
        client: FMPClient,
        instruments: list[Instrument],
        days_back: int = 30,
        days_ahead: int = 90,
    ) -> int:
        """Earnings, dividends and splits calendars for the whole universe in three calls."""
        by_ticker = {i.ticker: i for i in instruments}
        start = (date.today() - timedelta(days=days_back)).isoformat()
        end = (date.today() + timedelta(days=days_ahead)).isoformat()
        rows: list[dict[str, Any]] = []
        try:
            for e in client.earnings_calendar(start, end):
                instrument = by_ticker.get((e.get("symbol") or "").upper())
                if instrument is None or not e.get("date"):
                    continue
                rows.append(
                    {
                        "instrument": instrument,
                        "kind": CorporateEvent.Kind.EARNINGS,
                        "date": _day(e["date"]),
                        "title": f"Earnings report {instrument.ticker}",
                        "payload": {
                            k: e.get(k)
                            for k in (
                                "epsEstimated",
                                "epsActual",
                                "revenueEstimated",
                                "revenueActual",
                                "lastUpdated",
                            )
                        },
                    }
                )
        except (FMPForbiddenError, FMPEmptyResponseError):
            pass
        try:
            for d in client.dividends_calendar(start, end):
                instrument = by_ticker.get((d.get("symbol") or "").upper())
                if instrument is None or not d.get("date"):
                    continue
                rows.append(
                    {
                        "instrument": instrument,
                        "kind": CorporateEvent.Kind.DIVIDEND,
                        "date": _day(d["date"]),
                        "title": f"Ex-dividend date {instrument.ticker}",
                        "payload": {
                            k: d.get(k)
                            for k in (
                                "dividend",
                                "adjDividend",
                                "paymentDate",
                                "recordDate",
                                "declarationDate",
                                "frequency",
                                "yield",
                            )
                        },
                    }
                )
        except (FMPForbiddenError, FMPEmptyResponseError):
            pass
        try:
            for sp in client.splits_calendar(start, end):
                instrument = by_ticker.get((sp.get("symbol") or "").upper())
                if instrument is None or not sp.get("date"):
                    continue
                rows.append(
                    {
                        "instrument": instrument,
                        "kind": CorporateEvent.Kind.SPLIT,
                        "date": _day(sp["date"]),
                        "title": f"Stock split {instrument.ticker}",
                        "payload": {
                            k: sp.get(k) for k in ("numerator", "denominator", "splitType")
                        },
                    }
                )
        except (FMPForbiddenError, FMPEmptyResponseError):
            pass
        return self.upsert(rows)

    def sync_8k(
        self, client: FMPClient, instruments: list[Instrument], days_back: int = 120
    ) -> int:
        """Material events (8-K) filed by universe companies — a filing with an EDGAR link."""
        by_cik = {i.cik.lstrip("0"): i for i in instruments if i.cik}
        start = (date.today() - timedelta(days=days_back)).isoformat()
        end = date.today().isoformat()
        rows: list[dict[str, Any]] = []
        page = 0
        while page < 20:
            try:
                batch = client.sec_filings_8k(start, end, page=page, limit=1000)
            except (FMPForbiddenError, FMPEmptyResponseError):
                break
            for f in batch:
                # ``symbol`` can be the string "None" — match on CIK instead
                instrument = by_cik.get(str(f.get("cik") or "").lstrip("0"))
                if instrument is None or not f.get("filingDate"):
                    continue
                rows.append(
                    {
                        "instrument": instrument,
                        "kind": CorporateEvent.Kind.FILING_8K,
                        "date": _day(f["filingDate"]),
                        "title": f"8-K {instrument.ticker}",
                        "payload": {
                            "form": f.get("formType"),
                            "accepted": f.get("acceptedDate"),
                            "has_financials": f.get("hasFinancials"),
                            "link": f.get("link"),
                            "final_link": f.get("finalLink"),
                        },
                    }
                )
            if len(batch) < 1000:
                break
            page += 1
        return self.upsert(rows)
