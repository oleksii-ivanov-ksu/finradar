"""Share price performance of companies against their sector and the market.

The sector line is the plain average of the *other* companies of that sector in the
universe, bought in equal parts at the start of the period. Dividends are not included.
A stored price history can contain an unadjusted split; a day that moves a price almost
twofold is treated as such a break and the series is reported as unreliable, not plotted.
"""

from dataclasses import dataclass, field
from datetime import date, timedelta

import pandas as pd

from apps.market.models import Instrument
from apps.market.services.price_service import PriceService

BENCHMARK = "SPY"
PERIOD_DAYS = {"1m": 30, "3m": 91, "6m": 182, "1y": 365, "3y": 1096, "5y": 1826}
PERIODS = (*PERIOD_DAYS, "ytd")
BREAK_DOWN, BREAK_UP = 0.55, 1.8
MAX_GAP_DAYS = 7  # a base price may be this old (weekends, holidays)
MAX_POINTS = 80


@dataclass(frozen=True, slots=True)
class PerformanceLine:
    key: str  # "company" | "sector" | "market"
    ticker: str | None
    return_pct: float | None
    points: list[tuple[date, float]] = field(default_factory=list)
    problem: str = ""  # "no_history" | "price_break"
    problem_date: date | None = None


@dataclass(frozen=True, slots=True)
class Performance:
    period: str
    start: date
    end: date
    sector: str
    sector_companies: int  # how many other companies form the sector average
    lines: list[PerformanceLine]

    def line(self, key: str) -> PerformanceLine | None:
        return next((row for row in self.lines if row.key == key), None)


def _start(period: str, end: date) -> date:
    if period == "ytd":
        return date(end.year - 1, 12, 31)
    return end - timedelta(days=PERIOD_DAYS[period])


def _rebase(closes: pd.Series, start: date, end: date) -> tuple[pd.Series | None, str, date | None]:
    """Change in percent from the last close on or before ``start``."""
    closes = closes.dropna()
    before = closes[: pd.Timestamp(start)]
    gap = timedelta(days=MAX_GAP_DAYS)
    if before.empty or closes.index[-1].date() < end - gap:
        return None, "no_history", None
    window = closes[before.index[-1] :]
    ratio = window / window.shift(1)
    broken = ratio[(ratio < BREAK_DOWN) | (ratio > BREAK_UP)]
    if not broken.empty:
        return None, "price_break", broken.index[-1].date()
    return (window / window.iloc[0] - 1) * 100, "", None


def _points(series: pd.Series) -> list[tuple[date, float]]:
    step = max(1, -(-len(series) // MAX_POINTS))
    kept = series.iloc[::step]
    if kept.index[-1] != series.index[-1]:
        kept = pd.concat([kept, series.iloc[-1:]])
    return [(day.date(), round(float(value), 2)) for day, value in kept.items()]


class PerformanceService:
    @staticmethod
    def compute(instruments: list[Instrument], period: str, upto: date) -> Performance | None:
        """Performance of ``instruments`` (the first one is the main company) up to ``upto``.

        ``None`` when the main company has no price on or before that date.
        """
        main = instruments[0]
        last = PriceService.bars(main, end=upto).last()
        if last is None:
            return None
        end, start = last.date, _start(period, last.date)
        peers = list(
            Instrument.objects.filter(is_tracked=True, is_etf=False, sector=main.sector).exclude(
                id=main.id
            )
            if main.sector
            else []
        )
        market = Instrument.objects.filter(ticker=BENCHMARK).first()
        wanted = {i.id: i for i in [*instruments, *peers, *([market] if market else [])]}
        frame = PriceService.close_frame(
            list(wanted.values()), start - timedelta(days=MAX_GAP_DAYS), end
        )

        def rebased(instrument: Instrument):
            if instrument.ticker not in frame:
                return None, "no_history", None
            return _rebase(frame[instrument.ticker], start, end)

        def line(key: str, ticker: str | None, result) -> PerformanceLine:
            series, problem, day = result
            if series is None:
                return PerformanceLine(key, ticker, None, [], problem, day)
            return PerformanceLine(key, ticker, float(series.iloc[-1]), _points(series))

        lines = [line("company", i.ticker, rebased(i)) for i in instruments]
        usable = [s for s, _, _ in map(rebased, peers) if s is not None]
        if usable:
            average = pd.concat(usable, axis=1).sort_index().ffill().dropna().mean(axis=1)
            lines.append(line("sector", None, (average, "", None)))
        if market and market.id != main.id:
            lines.append(line("market", market.ticker, rebased(market)))
        return Performance(period, start, end, main.sector, len(usable), lines)
