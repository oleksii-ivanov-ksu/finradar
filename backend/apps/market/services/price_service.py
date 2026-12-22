"""Daily prices: upsert from FMP rows or the research CSV, and frames for the optimiser."""

import csv
import logging
from datetime import date, datetime, timedelta
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Any

import pandas as pd
from django.db import transaction
from django.db.models import F, FloatField
from django.db.models.functions import Cast, Round
from django.utils import timezone

from apps.market.models import DataSource, Instrument, PriceBar
from core.cache import bump
from finradar_core.data import FMPClient, FMPEmptyResponseError

logger = logging.getLogger(__name__)

_PRICE_FIELDS = ("open", "high", "low", "close")
_BAR_FIELDS = (*_PRICE_FIELDS, "volume")

# Two series of one share are on different scales when their closes differ by the same
# factor on consecutive days; smaller differences are ordinary corrections of a close.
REBASE_MIN_CHANGE = 0.01
REBASE_AGREEMENT = 0.005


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

    @staticmethod
    def _rebase(instrument: Instrument, rows: list[dict[str, Any]]) -> tuple[date, float] | None:
        """``(first shared day, rows / stored)`` when ``rows`` are on another price scale.

        Only the two oldest shared days count: that is where older bars join the series.
        Later days may already be on the new scale.
        """
        fetched = {_parse_date(row["date"]): _decimal(row.get("close")) for row in rows}
        shared = list(
            instrument.prices.filter(date__in=[day for day, close in fetched.items() if close])
            .order_by("date")
            .values_list("date", "close")[:2]
        )
        if len(shared) < 2 or not all(close for _, close in shared):
            return None
        first, second = (float(fetched[day] / close) for day, close in shared)
        if abs(first - 1) < REBASE_MIN_CHANGE or abs(second / first - 1) > REBASE_AGREEMENT:
            return None
        return shared[0][0], first

    @staticmethod
    def _rescale_before(instrument: Instrument, day: date, factor: float) -> int:
        changes: dict[str, Any] = {
            name: Round(F(name) * Decimal(str(factor)), 4) for name in _PRICE_FIELDS
        }
        changes["volume"] = Round(Cast(F("volume"), FloatField()) / factor)
        return instrument.prices.filter(date__lt=day).update(**changes, updated_at=timezone.now())

    def sync_from_fmp(
        self, instrument: Instrument, client: FMPClient, start: date | None = None
    ) -> tuple[bool, str]:
        """Fetch bars since the last stored date (or ``start``) and upsert them.

        After a share split the provider restates the whole history, while only the last days
        are fetched here. The overlap reveals it, and the older stored bars are rescaled too;
        otherwise the series would keep a false jump.
        """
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
        with transaction.atomic():
            rebase = self._rebase(instrument, rows)
            if rebase:
                rescaled = self._rescale_before(instrument, *rebase)
                logger.warning(
                    "%s: price history restated by the provider, %d older bars rescaled by %.5f",
                    instrument.ticker,
                    rescaled,
                    rebase[1],
                )
            count = self.upsert_bars(instrument, rows, DataSource.FMP)
        if rebase:
            bump("market")
        logger.info("prices synced", extra={"ticker": instrument.ticker, "bars": count})
        return True, ""

    def import_from_csv(self, instrument: Instrument, path: Path) -> int:
        """Load the research corpus ``prices.csv`` (date,symbol,open,high,low,close,volume,...).

        Fills missing days only, on the scale of the stored series: the corpus is a frozen
        file, so it does not know about later splits.
        """
        with path.open(encoding="utf-8") as handle:
            rows = list(csv.DictReader(handle))
        rebase = self._rebase(instrument, rows)
        stored = set(instrument.prices.values_list("date", flat=True))
        rows = [row for row in rows if _parse_date(row["date"]) not in stored]
        if rebase:
            rows = [_rescaled(row, 1 / rebase[1]) for row in rows]
        return self.upsert_bars(instrument, rows, DataSource.RESEARCH_CORPUS)


def _rescaled(row: dict[str, Any], factor: float) -> dict[str, Any]:
    scaled = dict(row)
    for name in _PRICE_FIELDS:
        value = _decimal(row.get(name))
        scaled[name] = None if value is None else round(value * Decimal(str(factor)), 4)
    if row.get("volume") not in (None, ""):
        scaled["volume"] = round(float(row["volume"]) / factor)
    return scaled


def _parse_date(value: str | date) -> date:
    if isinstance(value, date):
        return value
    return datetime.strptime(value[:10], "%Y-%m-%d").date()
