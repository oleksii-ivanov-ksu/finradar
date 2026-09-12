"""Instruments and universes: seeding from the bundled JSON and profile sync from FMP."""

import json
import logging
from pathlib import Path

from django.conf import settings
from django.db import transaction
from django.db.models import OuterRef, QuerySet, Subquery
from django.utils import timezone

from apps.market.models import Filing, Instrument, PriceBar, QualityStatus, UniverseVersion
from core.cache import bump
from finradar_core.data import FMPClient, FMPEmptyResponseError, FMPForbiddenError

logger = logging.getLogger(__name__)

DEFAULT_UNIVERSE_FILE = Path(settings.BASE_DIR) / "config" / "data" / "universe_default.json"
PROFILE_FIELDS = (
    "companyName",
    "exchange",
    "exchangeFullName",
    "currency",
    "industry",
    "sector",
    "website",
    "description",
    "image",
    "marketCap",
    "beta",
    "lastDividend",
    "ipoDate",
    "isActivelyTrading",
)


# The universe file carries GICS sector names; FMP (profiles, sector snapshots, screener)
# uses its own taxonomy. Everything user-facing is normalised to the FMP names.
GICS_TO_FMP = {
    "Information Technology": "Technology",
    "Consumer Discretionary": "Consumer Cyclical",
    "Consumer Staples": "Consumer Defensive",
    "Health Care": "Healthcare",
    "Materials": "Basic Materials",
    "Financials": "Financial Services",
}


class InstrumentService:
    @staticmethod
    def get_by_ticker(ticker: str) -> Instrument | None:
        return Instrument.objects.filter(ticker=ticker.upper()).first()

    @staticmethod
    def default_universe() -> UniverseVersion | None:
        return UniverseVersion.objects.filter(is_default=True).order_by("-version").first()

    @staticmethod
    def list_with_latest(scope: str = "tracked") -> QuerySet[Instrument]:
        """Instruments annotated with their latest close and latest filing.

        ``scope``: ``tracked`` (default universe + activated instruments), ``all``
        (every active stock known to FMP) or ``universe`` (default universe only).
        """
        latest_price = PriceBar.objects.filter(instrument=OuterRef("pk")).order_by("-date")
        latest_filing = Filing.objects.filter(instrument=OuterRef("pk")).order_by("-filing_date")
        queryset = Instrument.objects.filter(is_active=True)
        if scope == "tracked":
            # The screener lists companies only; benchmark ETFs are tracked for prices.
            queryset = queryset.filter(is_tracked=True, is_etf=False)
        elif scope == "universe":
            universe = InstrumentService.default_universe()
            queryset = queryset.filter(universes=universe) if universe else queryset.none()
        return queryset.annotate(
            last_price_date=Subquery(latest_price.values("date")[:1]),
            last_price_close=Subquery(latest_price.values("close")[:1]),
            last_filing_form=Subquery(latest_filing.values("form")[:1]),
            last_filing_date=Subquery(latest_filing.values("filing_date")[:1]),
        )

    @staticmethod
    def sectors() -> list[str]:
        return list(
            Instrument.objects.filter(is_active=True)
            .exclude(sector="")
            .order_by("sector")
            .values_list("sector", flat=True)
            .distinct()
        )

    @transaction.atomic
    def seed_universe(self, path: Path = DEFAULT_UNIVERSE_FILE) -> UniverseVersion:
        """Create/update instruments from the JSON file and (re)build its universe version."""
        payload = json.loads(path.read_text(encoding="utf-8"))
        universe, _ = UniverseVersion.objects.update_or_create(
            name="default",
            version=payload["version"],
            defaults={"description": payload.get("description", ""), "is_default": True},
        )
        UniverseVersion.objects.filter(name="default").exclude(pk=universe.pk).update(
            is_default=False
        )
        instruments = []
        for row in payload["instruments"]:
            instrument, _ = Instrument.objects.update_or_create(
                ticker=row["ticker"].upper(),
                defaults={
                    "name": row.get("name") or row["ticker"],
                    "cik": row.get("cik", ""),
                    "sector": GICS_TO_FMP.get(row.get("sector", ""), row.get("sector", "")),
                    "sub_industry": row.get("sub_industry", ""),
                    "tags": row.get("tags", []),
                    "is_tracked": True,
                    "is_active": True,  # universe members are never hidden by the list sync
                },
            )
            instruments.append(instrument)
        for row in payload.get("benchmarks", []):
            Instrument.objects.update_or_create(
                ticker=row["ticker"].upper(),
                defaults={
                    "name": row["name"],
                    "is_etf": True,
                    "is_tracked": True,
                    "tags": row.get("tags", []),
                },
            )
        universe.instruments.set(instruments)
        # The system is scoped to the universe: anything outside it (benchmarks aside)
        # stops being tracked so syncs, the screener and the pipeline stay within it.
        keep = {i.pk for i in instruments} | set(
            Instrument.objects.filter(is_etf=True, is_tracked=True).values_list("pk", flat=True)
        )
        Instrument.objects.filter(is_tracked=True).exclude(pk__in=keep).update(is_tracked=False)
        bump("market")
        bump("signals")
        logger.info("universe %s seeded with %d instruments", universe, len(instruments))
        return universe

    def sync_instrument_list(self, client: FMPClient, **filters) -> dict[str, int]:
        """Daily refresh of *every* stock FMP lists (ETFs and funds excluded).

        Upserts metadata (name, exchange, sector, industry, country, market cap) and
        deactivates instruments that disappeared from the list. Tracked instruments and
        their prices/filings are never deleted.
        """
        now = timezone.now()
        seen: set[str] = set()
        rows: list[Instrument] = []
        # The screener caps the total rows per query (~12k), so walk it exchange by exchange.
        exchanges = filters.pop("exchanges", None) or client.available_exchanges()
        skipped: list[str] = []
        for exchange in exchanges:
            try:
                self._collect_screener_rows(client, exchange, filters, seen, rows, now)
            except FMPForbiddenError:
                skipped.append(exchange)
        if skipped:
            logger.warning("screener: exchanges not covered by the plan: %s", ", ".join(skipped))
        if not rows:
            return {"seen": 0, "deactivated": 0, "skipped_exchanges": len(skipped)}
        Instrument.objects.bulk_create(
            rows,
            update_conflicts=True,
            unique_fields=["ticker"],
            update_fields=[
                "name",
                "sector",
                "industry",
                "exchange",
                "country",
                "market_cap",
                "is_etf",
                "is_active",
                "list_synced_at",
                "updated_at",
            ],
            batch_size=2000,
        )
        deactivated = (
            Instrument.objects.filter(is_active=True, list_synced_at__isnull=False)
            .exclude(ticker__in=seen)
            .exclude(is_tracked=True)
            .update(is_active=False, updated_at=now)
        )
        bump("market")
        logger.info("instrument list synced", extra={"seen": len(seen), "deactivated": deactivated})
        return {"seen": len(seen), "deactivated": deactivated, "skipped_exchanges": len(skipped)}

    @staticmethod
    def _collect_screener_rows(client, exchange, filters, seen, rows, now) -> None:
        for row in client.iter_company_screener(
            exchange=exchange, isEtf=False, isFund=False, **filters
        ):
            ticker = (row.get("symbol") or "").upper()
            if not ticker or ticker in seen:
                continue
            seen.add(ticker)
            rows.append(
                Instrument(
                    ticker=ticker,
                    name=row.get("companyName") or ticker,
                    sector=row.get("sector") or "",
                    industry=row.get("industry") or "",
                    exchange=row.get("exchangeShortName") or row.get("exchange") or "",
                    country=(row.get("country") or "")[:4],
                    market_cap=int(row["marketCap"]) if row.get("marketCap") else None,
                    is_etf=bool(row.get("isEtf")),
                    is_active=bool(row.get("isActivelyTrading", True)),
                    list_synced_at=now,
                )
            )

    @staticmethod
    def activate(instrument: Instrument) -> bool:
        """Mark an instrument for the deep daily sync; returns True if it was not tracked yet."""
        if instrument.is_tracked:
            return False
        instrument.is_tracked = True
        instrument.save(update_fields=["is_tracked", "updated_at"])
        return True

    def sync_profile(self, instrument: Instrument, client: FMPClient) -> tuple[bool, str]:
        """Refresh name/sector/profile from FMP; records plan coverage instead of failing."""
        try:
            profile = client.profile(instrument.ticker)
        except FMPForbiddenError:
            self._mark_coverage(instrument, QualityStatus.NOT_COVERED)
            return False, "not covered by the FMP plan"
        except FMPEmptyResponseError:
            self._mark_coverage(instrument, QualityStatus.MISSING)
            return False, "empty profile"

        instrument.name = profile.get("companyName") or instrument.name
        instrument.exchange = profile.get("exchange") or instrument.exchange
        instrument.currency = profile.get("currency") or instrument.currency
        instrument.cik = (
            (profile.get("cik") or instrument.cik or "").zfill(10)
            if profile.get("cik") or instrument.cik
            else ""
        )
        if not instrument.sector and profile.get("sector"):
            instrument.sector = profile["sector"]
        if not instrument.industry and profile.get("industry"):
            instrument.industry = profile["industry"]
        if profile.get("marketCap"):
            instrument.market_cap = int(profile["marketCap"])
        instrument.profile = {k: profile.get(k) for k in PROFILE_FIELDS if k in profile}
        instrument.fmp_coverage = QualityStatus.OK
        instrument.profile_synced_at = timezone.now()
        instrument.save()
        return True, ""

    @staticmethod
    def _mark_coverage(instrument: Instrument, status: str) -> None:
        instrument.fmp_coverage = status
        instrument.profile_synced_at = timezone.now()
        instrument.save(update_fields=["fmp_coverage", "profile_synced_at", "updated_at"])
