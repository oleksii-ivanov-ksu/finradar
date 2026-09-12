"""Delayed quotes for the universe in one provider call; the provider timestamp is kept."""

import logging
from datetime import UTC, datetime
from decimal import Decimal

from django.utils import timezone

from apps.market.models import Instrument, InstrumentQuote
from finradar_core.data import FMPClient, FMPEmptyResponseError, FMPForbiddenError

logger = logging.getLogger(__name__)


def _dec(value) -> Decimal | None:
    try:
        return Decimal(str(value)) if value not in (None, "") else None
    except (ArithmeticError, ValueError):
        return None


class QuoteService:
    def sync_batch(self, instruments: list[Instrument], client: FMPClient) -> int:
        by_ticker = {i.ticker: i for i in instruments}
        count = 0
        for start in range(0, len(instruments), 100):
            chunk = [i.ticker for i in instruments[start : start + 100]]
            try:
                rows = client.batch_quote(chunk)
            except (FMPForbiddenError, FMPEmptyResponseError) as exc:
                logger.warning("batch quote failed: %s", exc)
                continue
            now = timezone.now()
            for row in rows:
                instrument = by_ticker.get((row.get("symbol") or "").upper())
                if instrument is None:
                    continue
                market_cap = row.get("marketCap")
                InstrumentQuote.objects.update_or_create(
                    instrument=instrument,
                    defaults={
                        "price": _dec(row.get("price")),
                        "change": _dec(row.get("change")),
                        "change_pct": row.get("changePercentage"),
                        "volume": row.get("volume"),
                        "day_low": _dec(row.get("dayLow")),
                        "day_high": _dec(row.get("dayHigh")),
                        "year_low": _dec(row.get("yearLow")),
                        "year_high": _dec(row.get("yearHigh")),
                        "price_avg_50": _dec(row.get("priceAvg50")),
                        "price_avg_200": _dec(row.get("priceAvg200")),
                        "open": _dec(row.get("open")),
                        "previous_close": _dec(row.get("previousClose")),
                        # 0 ≠ missing: indexes report 0 market cap
                        "market_cap": int(market_cap) if market_cap else None,
                        "quote_at": datetime.fromtimestamp(row["timestamp"], tz=UTC)
                        if row.get("timestamp")
                        else None,
                        "retrieved_at": now,
                    },
                )
                count += 1
        return count
