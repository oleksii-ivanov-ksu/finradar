"""Celery tasks for market data. Arguments are IDs, tasks are idempotent (upserts)."""

import logging
from datetime import date, timedelta

from celery import shared_task
from django.dispatch import Signal

from apps.market.models import Filing, Instrument, QualityStatus
from apps.market.services import (
    AnalystConsensusService,
    CalendarService,
    EstimateService,
    FilingService,
    FundamentalService,
    InstrumentService,
    PriceService,
    get_fmp_client,
)
from core.cache import bump
from finradar_core.data import FMPRateLimitedError, FMPServerError

logger = logging.getLogger(__name__)

RETRYABLE = (FMPRateLimitedError, FMPServerError)
filing_parsed = Signal()  # sent with ``filing=<Filing>`` after a successful parse


def _tracked_instruments():
    return Instrument.objects.filter(is_active=True, is_tracked=True).exclude(
        fmp_coverage=QualityStatus.NOT_COVERED
    )


@shared_task(
    name="market.sync_instrument_list",
    bind=True,
    max_retries=2,
    autoretry_for=RETRYABLE,
    retry_backoff=300,
)
def sync_instrument_list(self) -> dict[str, int]:
    """Daily: refresh the full list of stocks known to FMP."""
    return InstrumentService().sync_instrument_list(get_fmp_client())


@shared_task(name="market.activate_instrument")
def activate_instrument(instrument_id: str) -> str:
    """Start tracking an instrument someone used: profile, prices and filings right away."""
    instrument = Instrument.objects.get(id=instrument_id)
    InstrumentService.activate(instrument)
    sync_instrument_profile.delay(instrument_id)
    sync_prices.delay(instrument_id)
    discover_filings.delay(instrument_id, lookback_days=400)
    sync_fundamentals.delay(instrument_id)
    sync_calendar.delay(instrument_id)
    return "queued"


@shared_task(
    name="market.sync_instrument_profile",
    bind=True,
    max_retries=3,
    autoretry_for=RETRYABLE,
    retry_backoff=60,
)
def sync_instrument_profile(self, instrument_id: str) -> str:
    instrument = Instrument.objects.get(id=instrument_id)
    ok, error = InstrumentService().sync_profile(instrument, get_fmp_client())
    return "ok" if ok else error


@shared_task(
    name="market.sync_prices", bind=True, max_retries=3, autoretry_for=RETRYABLE, retry_backoff=60
)
def sync_prices(self, instrument_id: str, start: str | None = None) -> str:
    instrument = Instrument.objects.get(id=instrument_id)
    ok, error = PriceService().sync_from_fmp(
        instrument, get_fmp_client(), start=date.fromisoformat(start) if start else None
    )
    return "ok" if ok else error


@shared_task(
    name="market.sync_fundamentals",
    bind=True,
    max_retries=3,
    autoretry_for=RETRYABLE,
    retry_backoff=60,
)
def sync_fundamentals(self, instrument_id: str) -> str:
    instrument = Instrument.objects.get(id=instrument_id)
    client = get_fmp_client()
    ok, error = FundamentalService().sync_from_fmp(instrument, client)
    EstimateService().sync_from_fmp(instrument, client)
    AnalystConsensusService().sync_from_fmp(instrument, client)
    return "ok" if ok else error


@shared_task(
    name="market.discover_filings",
    bind=True,
    max_retries=3,
    autoretry_for=RETRYABLE,
    retry_backoff=60,
)
def discover_filings(self, instrument_id: str, lookback_days: int = 120) -> int:
    """Register new 10-K/10-Q filings and queue their download."""
    instrument = Instrument.objects.get(id=instrument_id)
    start = (date.today() - timedelta(days=lookback_days)).isoformat()
    created, error = FilingService().discover_from_fmp(instrument, get_fmp_client(), start=start)
    if error:
        logger.info("discover_filings %s: %s", instrument.ticker, error)
    for filing in created:
        download_filing.delay(str(filing.id))
    return len(created)


@shared_task(name="market.download_filing", bind=True, max_retries=3, retry_backoff=120)
def download_filing(self, filing_id: str) -> str:
    """Download + parse one filing; on success the analysis app picks it up (phase 3)."""
    filing = FilingService.get(filing_id)
    if filing is None:
        return "missing"
    ok, error = FilingService().download(filing, get_fmp_client())
    if not ok and "download failed" in error:
        raise self.retry(countdown=120 * (2**self.request.retries))
    if ok:
        _notify_filing_parsed(filing)
    return "ok" if ok else error


def _notify_filing_parsed(filing: Filing) -> None:
    """Hook for the analysis pipeline (connected in phase 3)."""
    filing_parsed.send(sender=Filing, filing=filing)


@shared_task(
    name="market.sync_calendar",
    bind=True,
    max_retries=2,
    autoretry_for=RETRYABLE,
    retry_backoff=300,
)
def sync_calendar(self, instrument_id: str | None = None) -> str:
    """Earnings + dividend dates per tracked instrument, and US macro events."""
    client = get_fmp_client()
    if instrument_id:
        ok, error = CalendarService().sync_instrument(
            Instrument.objects.get(id=instrument_id), client
        )
        return "ok" if ok else error
    for instrument in _tracked_instruments():
        sync_calendar.delay(str(instrument.id))
    CalendarService().sync_macro(client)
    return "queued"


@shared_task(name="market.sync_universe")
def sync_universe(kind: str = "daily") -> int:
    """Beat entry point. ``daily``: prices + filings; ``weekly``: profiles + fundamentals."""
    count = 0
    bump("market")
    for instrument in _tracked_instruments():
        if kind == "daily":
            sync_prices.delay(str(instrument.id))
            discover_filings.delay(str(instrument.id))
        else:
            sync_instrument_profile.delay(str(instrument.id))
            sync_fundamentals.delay(str(instrument.id))
        count += 1
    return count
