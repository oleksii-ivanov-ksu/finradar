"""Exchange sessions: provider state + a regular-session table + holidays → "closes in…",
"opens Mon 09:30 ET". Everything is computed with the exchange's IANA zone on the server."""

import logging
from dataclasses import dataclass
from datetime import UTC, date, datetime, time, timedelta
from zoneinfo import ZoneInfo

from django.utils import timezone

from apps.market.models import ExchangeHoliday, ExchangeStatus
from finradar_core.data import FMPClient, FMPEmptyResponseError, FMPForbiddenError

logger = logging.getLogger(__name__)

# Regular sessions (local exchange time). FMP's opening/closing strings are not a schedule
# (they read "CLOSED" outside trading hours), so the regular session lives here.
SESSIONS: dict[str, tuple[time, time, str]] = {
    "NYSE": (time(9, 30), time(16, 0), "America/New_York"),
    "NASDAQ": (time(9, 30), time(16, 0), "America/New_York"),
    "AMEX": (time(9, 30), time(16, 0), "America/New_York"),
    "LSE": (time(8, 0), time(16, 30), "Europe/London"),
    "TSX": (time(9, 30), time(16, 0), "America/Toronto"),
}
TRACKED_EXCHANGES = ("NYSE", "NASDAQ")


@dataclass(frozen=True, slots=True)
class SessionState:
    exchange: str
    name: str
    timezone: str
    is_open: bool
    opens_at: datetime | None  # next open (UTC) when closed, today's open when open
    closes_at: datetime | None  # today's close (UTC) when open, next session close when closed
    early_close: bool
    holiday_name: str  # non-empty when today is a (full or half) holiday
    fetched_at: datetime | None
    next_holidays: list[dict]


class MarketHoursService:
    # --- sync ---------------------------------------------------------------------------

    def sync_status(self, client: FMPClient) -> int:
        try:
            rows = client.all_exchange_market_hours()
        except (FMPForbiddenError, FMPEmptyResponseError) as exc:
            logger.warning("market hours unavailable: %s", exc)
            return 0
        now = timezone.now()
        count = 0
        for row in rows:
            code = (row.get("exchange") or "").upper()
            if not code:
                continue
            ExchangeStatus.objects.update_or_create(
                exchange=code,
                defaults={
                    "name": row.get("name") or code,
                    "timezone": row.get("timezone") or "America/New_York",
                    "is_open": bool(row.get("isMarketOpen")),
                    "opening_hour": str(row.get("openingHour") or ""),
                    "closing_hour": str(row.get("closingHour") or ""),
                    "fetched_at": now,
                },
            )
            count += 1
        return count

    def sync_holidays(self, client: FMPClient, exchanges=TRACKED_EXCHANGES) -> int:
        now = timezone.now()
        year = date.today().year
        count = 0
        for exchange in exchanges:
            try:
                rows = client.holidays_by_exchange(exchange, f"{year}-01-01", f"{year + 1}-12-31")
            except (FMPForbiddenError, FMPEmptyResponseError):
                continue
            for row in rows:
                if not row.get("date"):
                    continue
                full = row.get("isClosed") is True or (
                    row.get("isFullyClosed") is None and not row.get("adjCloseTime")
                )
                ExchangeHoliday.objects.update_or_create(
                    exchange=exchange,
                    date=datetime.strptime(row["date"][:10], "%Y-%m-%d").date(),
                    defaults={
                        "name": row.get("name") or "",
                        "is_closed": bool(full),
                        "adj_open_time": row.get("adjOpenTime") or "",
                        "adj_close_time": row.get("adjCloseTime") or "",
                        "retrieved_at": now,
                    },
                )
                count += 1
        return count

    # --- state ---------------------------------------------------------------------------

    @staticmethod
    def _holiday(exchange: str, day: date) -> ExchangeHoliday | None:
        return ExchangeHoliday.objects.filter(exchange=exchange, date=day).first()

    def _session_bounds(self, exchange: str, day: date) -> tuple[datetime, datetime, bool] | None:
        """(open, close, early_close) in the exchange zone for ``day``; None when closed."""
        open_t, close_t, tz = SESSIONS.get(exchange, SESSIONS["NYSE"])
        if day.weekday() >= 5:
            return None
        holiday = self._holiday(exchange, day)
        early = False
        if holiday is not None:
            if holiday.is_closed:
                return None
            if holiday.adj_close_time:
                hh, mm = holiday.adj_close_time.split(":")[:2]
                close_t = time(int(hh), int(mm))
                early = True
            if holiday.adj_open_time:
                hh, mm = holiday.adj_open_time.split(":")[:2]
                open_t = time(int(hh), int(mm))
        zone = ZoneInfo(tz)
        return (
            datetime.combine(day, open_t, tzinfo=zone),
            datetime.combine(day, close_t, tzinfo=zone),
            early,
        )

    def state(self, exchange: str, now: datetime | None = None) -> SessionState:
        now = now or timezone.now()
        status = ExchangeStatus.objects.filter(exchange=exchange).first()
        _, _, tz = SESSIONS.get(exchange, SESSIONS["NYSE"])
        zone = ZoneInfo(status.timezone if status and status.timezone else tz)
        local_now = now.astimezone(zone)
        today = local_now.date()
        holiday = self._holiday(exchange, today)
        bounds = self._session_bounds(exchange, today)
        # Provider says open → trust it (it knows about unscheduled closures); otherwise use
        # the schedule so "closes in" works even between provider refreshes.
        is_open = bool(status and status.is_open) or (
            bounds is not None and bounds[0] <= local_now < bounds[1] and status is None
        )
        if bounds is not None and not (bounds[0] <= local_now < bounds[1]):
            is_open = False
        opens_at = closes_at = None
        early = False
        if is_open and bounds is not None:
            opens_at, closes_at, early = bounds
        else:
            probe = (
                today
                if (bounds is not None and local_now < bounds[0])
                else today + timedelta(days=1)
            )
            for _ in range(14):
                candidate = self._session_bounds(exchange, probe)
                if candidate is not None:
                    opens_at, closes_at, early = candidate
                    break
                probe += timedelta(days=1)
        upcoming = list(
            ExchangeHoliday.objects.filter(exchange=exchange, date__gte=today).order_by("date")[:4]
        )
        return SessionState(
            exchange=exchange,
            name=status.name if status else exchange,
            timezone=str(zone),
            is_open=is_open,
            opens_at=opens_at.astimezone(UTC) if opens_at else None,
            closes_at=closes_at.astimezone(UTC) if closes_at else None,
            early_close=early,
            holiday_name=holiday.name if holiday else "",
            fetched_at=status.fetched_at if status else None,
            next_holidays=[
                {
                    "date": h.date.isoformat(),
                    "name": h.name,
                    "is_closed": h.is_closed,
                    "adj_close_time": h.adj_close_time,
                }
                for h in upcoming
            ],
        )

    def states(self, exchanges=TRACKED_EXCHANGES) -> list[SessionState]:
        return [self.state(x) for x in exchanges]
