"""Rates, macro indicators, sector snapshots, risk premium, index membership, benchmark mix."""

import logging
from datetime import date, datetime, timedelta

from django.utils import timezone

from apps.market.models import (
    BenchmarkSectorWeight,
    EconomicIndicator,
    IndexMembershipChange,
    Instrument,
    MarketRiskPremium,
    SectorSnapshot,
    TreasuryRate,
)
from finradar_core.data import FMPClient, FMPEmptyResponseError, FMPForbiddenError

logger = logging.getLogger(__name__)

INDICATORS = ("CPI", "inflationRate", "unemploymentRate", "federalFunds")
TREASURY_FIELDS = (
    "month1",
    "month2",
    "month3",
    "month6",
    "year1",
    "year2",
    "year3",
    "year5",
    "year7",
    "year10",
    "year20",
    "year30",
)


def _day(value: str) -> date:
    return datetime.strptime(value[:10], "%Y-%m-%d").date()


def _windows(days: int, size: int = 88):
    """FMP caps treasury/indicator responses at ~90 days per call: walk back in windows."""
    end = date.today()
    start_limit = end - timedelta(days=days)
    while end > start_limit:
        start = max(start_limit, end - timedelta(days=size))
        yield start.isoformat(), end.isoformat()
        end = start - timedelta(days=1)


class MacroService:
    # --- treasury ---------------------------------------------------------------------------

    def sync_treasury(self, client: FMPClient, days: int = 60) -> int:
        now = timezone.now()
        total = 0
        for start, end in _windows(days):
            try:
                rows = client.treasury_rates(start, end)
            except (FMPForbiddenError, FMPEmptyResponseError):
                continue
            for row in rows:
                if not row.get("date"):
                    continue
                TreasuryRate.objects.update_or_create(
                    date=_day(row["date"]),
                    defaults={**{f: row.get(f) for f in TREASURY_FIELDS}, "retrieved_at": now},
                )
                total += 1
        return total

    @staticmethod
    def risk_free_rate(
        as_of: date | None = None, tenor: str = "month3"
    ) -> tuple[float, date] | None:
        """Latest treasury yield on or before ``as_of`` (percent) — point-in-time."""
        queryset = TreasuryRate.objects.exclude(**{f"{tenor}__isnull": True})
        if as_of:
            queryset = queryset.filter(date__lte=as_of)
        row = queryset.order_by("-date").first()
        return (float(getattr(row, tenor)), row.date) if row else None

    # --- indicators -------------------------------------------------------------------------

    def sync_indicators(self, client: FMPClient, years: int = 10) -> int:
        now = timezone.now()
        total = 0
        for name in INDICATORS:
            for start, end in _windows(365 * years):
                try:
                    rows = client.economic_indicator(name, start, end)
                except (FMPForbiddenError, FMPEmptyResponseError):
                    continue
                for row in rows:
                    if row.get("date") is None or row.get("value") is None:
                        continue
                    EconomicIndicator.objects.update_or_create(
                        name=name,
                        date=_day(row["date"]),
                        defaults={"value": float(row["value"]), "retrieved_at": now},
                    )
                    total += 1
        return total

    def sync_risk_premium(self, client: FMPClient) -> int:
        try:
            rows = client.market_risk_premium()
        except (FMPForbiddenError, FMPEmptyResponseError):
            return 0
        now = timezone.now()
        for row in rows:
            if not row.get("country"):
                continue
            MarketRiskPremium.objects.update_or_create(
                country=row["country"],
                defaults={
                    "continent": row.get("continent") or "",
                    "country_risk_premium": row.get("countryRiskPremium"),
                    "total_equity_risk_premium": row.get("totalEquityRiskPremium"),
                    "retrieved_at": now,
                },
            )
        return len(rows)

    # --- sectors ----------------------------------------------------------------------------

    def sync_sector_snapshots(self, client: FMPClient, day: date | None = None) -> int:
        """Snapshot for ``day`` (default: the last weekday with data — FMP has no rows for
        weekends and not-yet-published days, so walk back up to a week)."""
        if day is None:
            probe = date.today()
            for _ in range(7):
                if probe.weekday() < 5:
                    try:
                        if client.sector_performance_snapshot(probe.isoformat()):
                            break
                    except (FMPForbiddenError, FMPEmptyResponseError):
                        pass
                probe -= timedelta(days=1)
            day = probe
        now = timezone.now()
        merged: dict[tuple[str, str], dict] = {}

        def collect(rows, level, key, field):
            for row in rows:
                name = row.get(key)
                if not name:
                    continue
                entry = merged.setdefault(
                    (level, name), {"date": _day(row.get("date") or day.isoformat())}
                )
                entry[field] = (
                    row.get("averageChange") if field == "average_change" else row.get("pe")
                )

        calls = [
            (
                lambda: client.sector_performance_snapshot(day.isoformat()),
                "sector",
                "sector",
                "average_change",
            ),
            (lambda: client.sector_pe_snapshot(day.isoformat()), "sector", "sector", "pe"),
            (
                lambda: client.industry_performance_snapshot(day.isoformat()),
                "industry",
                "industry",
                "average_change",
            ),
            (lambda: client.industry_pe_snapshot(day.isoformat()), "industry", "industry", "pe"),
        ]
        for call, level, key, field in calls:
            try:
                collect(call(), level, key, field)
            except (FMPForbiddenError, FMPEmptyResponseError):
                continue
        for (level, name), values in merged.items():
            SectorSnapshot.objects.update_or_create(
                date=values["date"],
                exchange="NASDAQ",
                level=level,
                name=name,
                defaults={
                    "average_change": values.get("average_change"),
                    "pe": values.get("pe"),
                    "retrieved_at": now,
                },
            )
        return len(merged)

    def sync_sector_history(self, client: FMPClient, sectors: list[str], days: int = 400) -> int:
        end = date.today()
        start = end - timedelta(days=days)
        now = timezone.now()
        total = 0
        for sector in sectors:
            rows_perf: dict[date, float] = {}
            rows_pe: dict[date, float] = {}
            try:
                for row in client.historical_sector_performance(
                    sector, start.isoformat(), end.isoformat()
                ):
                    rows_perf[_day(row["date"])] = row.get("averageChange")
            except (FMPForbiddenError, FMPEmptyResponseError):
                pass
            try:
                for row in client.historical_sector_pe(sector, start.isoformat(), end.isoformat()):
                    rows_pe[_day(row["date"])] = row.get("pe")
            except (FMPForbiddenError, FMPEmptyResponseError):
                pass
            for day in set(rows_perf) | set(rows_pe):
                SectorSnapshot.objects.update_or_create(
                    date=day,
                    exchange="NASDAQ",
                    level=SectorSnapshot.Level.SECTOR,
                    name=sector,
                    defaults={
                        "average_change": rows_perf.get(day),
                        "pe": rows_pe.get(day),
                        "retrieved_at": now,
                    },
                )
                total += 1
        return total

    @staticmethod
    def latest_sector_date() -> date | None:
        row = (
            SectorSnapshot.objects.filter(level=SectorSnapshot.Level.SECTOR)
            .order_by("-date")
            .first()
        )
        return row.date if row else None

    # --- index membership & benchmark mix -------------------------------------------------

    def sync_index_membership(self, client: FMPClient) -> int:
        try:
            rows = client.historical_sp500_constituents()
        except (FMPForbiddenError, FMPEmptyResponseError):
            return 0
        now = timezone.now()
        count = 0
        for row in rows:
            if not row.get("date"):
                continue
            IndexMembershipChange.objects.update_or_create(
                index="SP500",
                date=_day(row["date"]),
                symbol=row.get("symbol") or "",
                removed_ticker=row.get("removedTicker") or "",
                defaults={
                    "added_security": row.get("addedSecurity") or "",
                    "removed_security": row.get("removedSecurity") or "",
                    "reason": row.get("reason") or "",
                    "retrieved_at": now,
                },
            )
            count += 1
        return count

    def sync_benchmark_weights(self, client: FMPClient, tickers=("SPY", "QQQ")) -> int:
        now = timezone.now()
        count = 0
        for ticker in tickers:
            instrument = Instrument.objects.filter(ticker=ticker).first()
            if instrument is None:
                continue
            try:
                rows = client.etf_sector_weightings(ticker)
            except (FMPForbiddenError, FMPEmptyResponseError):
                continue
            for row in rows:
                if not row.get("sector"):
                    continue
                weight = row.get("weightPercentage")
                if isinstance(weight, str):
                    weight = weight.rstrip("%")
                try:
                    weight = float(weight)
                except (TypeError, ValueError):
                    continue
                BenchmarkSectorWeight.objects.update_or_create(
                    instrument=instrument,
                    sector=row["sector"],
                    defaults={"weight_pct": weight, "retrieved_at": now},
                )
                count += 1
        return count
