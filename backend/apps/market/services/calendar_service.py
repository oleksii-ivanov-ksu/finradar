"""Corporate and macro calendar synced from FMP."""

import logging
from datetime import date, datetime, timedelta
from typing import Any

from django.utils import timezone

from apps.market.models import CorporateEvent, DataSource, Instrument
from finradar_core.data import FMPClient, FMPEmptyResponseError, FMPForbiddenError

logger = logging.getLogger(__name__)

MACRO_COUNTRIES = ("US",)
MACRO_IMPACTS = ("High",)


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
                        "title": f"Звіт про прибутки {instrument.ticker}",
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
                        "title": f"Екс-дивідендна дата {instrument.ticker}",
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
