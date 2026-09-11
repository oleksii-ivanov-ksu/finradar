"""Daily prices: upsert from FMP rows or the research CSV, and frames for the optimiser."""

import csv
import logging
from datetime import date, datetime, timedelta
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Any

import pandas as pd
from django.utils import timezone

from apps.market.models import DataSource, Instrument, PriceBar
from finradar_core.data import FMPClient, FMPEmptyResponseError

logger = logging.getLogger(__name__)

_BAR_FIELDS = ("open", "high", "low", "close", "volume")


def _decimal(value: Any) -> Decimal | None:
    if value in (None, ""):
        return None
    try:
        return Decimal(str(value))
    except InvalidOperation:
        return None


class PriceService:
    @staticmethod
    def latest_bar(instrument: Instrument) -> PriceBar | None:
        return instrument.prices.order_by("-date").first()

    @staticmethod
    def bars(instrument: Instrument, start: date | None = None, end: date | None = None):
        queryset = instrument.prices.order_by("date")
        if start:
            queryset = queryset.filter(date__gte=start)
        if end:
            queryset = queryset.filter(date__lte=end)
        return queryset

    @staticmethod
    def close_frame(instruments: list[Instrument], start: date, end: date) -> pd.DataFrame:
        """Wide frame of closes (index=date, columns=ticker) for covariance / BL."""
        rows = PriceBar.objects.filter(
            instrument__in=instruments, date__gte=start, date__lte=end
        ).values_list("instrument__ticker", "date", "close")
        frame = pd.DataFrame(list(rows), columns=["ticker", "date", "close"])
        if frame.empty:
            return frame
        frame["close"] = frame["close"].astype(float)
        wide = frame.pivot(index="date", columns="ticker", values="close").sort_index()
        wide.index = pd.to_datetime(wide.index)
        return wide

    def upsert_bars(self, instrument: Instrument, rows: list[dict[str, Any]], source: str) -> int:
        """Insert or update bars; rows need ``date`` and ``close`` (other fields optional)."""
        now = timezone.now()
        bars = []
        for row in rows:
            close = _decimal(row.get("close"))
            if close is None:
                continue
            bars.append(
                PriceBar(
                    instrument=instrument,
                    date=_parse_date(row["date"]),
                    open=_decimal(row.get("open")),
                    high=_decimal(row.get("high")),
                    low=_decimal(row.get("low")),
                    close=close,
                    volume=int(row["volume"]) if row.get("volume") not in (None, "") else None,
                    source=source,
                    retrieved_at=now,
                )
            )
        if not bars:
            return 0
        PriceBar.objects.bulk_create(
            bars,
            update_conflicts=True,
            unique_fields=["instrument", "date"],
            update_fields=[*_BAR_FIELDS, "source", "retrieved_at", "updated_at"],
            batch_size=2000,
        )
        return len(bars)

    def sync_from_fmp(
        self, instrument: Instrument, client: FMPClient, start: date | None = None
    ) -> tuple[bool, str]:
        """Fetch bars since the last stored date (or ``start``) and upsert them."""
        latest = self.latest_bar(instrument)
        begin = start or (
            latest.date - timedelta(days=5) if latest else date.today() - timedelta(days=365 * 5)
        )
        try:
            rows = client.price_history(
                instrument.ticker, begin.isoformat(), date.today().isoformat()
            )
        except FMPEmptyResponseError:
            return False, "no price data"
        count = self.upsert_bars(instrument, rows, DataSource.FMP)
        logger.info("prices synced", extra={"ticker": instrument.ticker, "bars": count})
        return True, ""

    def import_from_csv(self, instrument: Instrument, path: Path) -> int:
        """Load the research corpus ``prices.csv`` (date,symbol,open,high,low,close,volume,...)."""
        with path.open(encoding="utf-8") as handle:
            rows = list(csv.DictReader(handle))
        return self.upsert_bars(instrument, rows, DataSource.RESEARCH_CORPUS)


def _parse_date(value: str | date) -> date:
    if isinstance(value, date):
        return value
    return datetime.strptime(value[:10], "%Y-%m-%d").date()
