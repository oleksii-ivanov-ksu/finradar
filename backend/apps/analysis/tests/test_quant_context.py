from datetime import UTC, date, datetime, timedelta
from decimal import Decimal

import pytest
from django.utils import timezone

from apps.analysis.services import QuantContextBuilder
from apps.market.models import AnalystEstimate, DataSource, FundamentalRecord
from apps.market.tests.factories import FilingFactory, InstrumentFactory, PriceBarFactory

pytestmark = pytest.mark.django_db


def _prices(instrument, n=70, start=date(2026, 5, 1)):
    d = start
    for i in range(n):
        while d.weekday() >= 5:
            d += timedelta(days=1)
        PriceBarFactory(instrument=instrument, date=d, close=Decimal(100 + i))
        d += timedelta(days=1)


def _income(instrument, period_end, published, eps, revenue):
    FundamentalRecord.objects.create(
        instrument=instrument,
        statement="income",
        period_type="quarter",
        fiscal_year=period_end.year,
        fiscal_period=f"Q{(period_end.month - 1) // 3 + 1}",
        period_end=period_end,
        published_at=published,
        available_at=published,
        values={"epsDiluted": eps, "revenue": revenue},
        source=DataSource.FMP,
    )


def test_quant_context_uses_only_data_published_before_the_view_date():
    instrument = InstrumentFactory(ticker="AOS", sector="Industrials")
    filing = FilingFactory(instrument=instrument, filing_date=date(2026, 7, 30))
    _prices(instrument)
    _income(
        instrument, date(2026, 6, 30), datetime(2026, 7, 30, 16, tzinfo=UTC), eps=1.0, revenue=1.0e9
    )  # same day: before view_date (+1)
    _income(
        instrument, date(2026, 9, 30), datetime(2026, 10, 30, tzinfo=UTC), eps=9.0, revenue=9e9
    )  # future: ignored
    AnalystEstimate.objects.create(
        instrument=instrument,
        period_end=date(2026, 6, 28),
        eps_avg=0.8,
        eps_high=0.9,
        eps_low=0.7,
        revenue_avg=0.95e9,
        source=DataSource.FMP,
        retrieved_at=timezone.now(),
    )

    quant = QuantContextBuilder().build(filing)

    assert quant.view_date == "2026-07-31" and quant.sector == "Industrials"
    assert quant.eps_surprise_pct == 25.0 and quant.revenue_surprise_pct == pytest.approx(
        5.26, abs=0.01
    )
    assert quant.dispersion == 0.25
    assert (
        quant.price_return_1m is not None
        and quant.price_return_3m is not None
        and quant.price_volatility_60d > 0
    )


def test_extreme_eps_surprise_is_nullified_and_short_history_gives_none():
    instrument = InstrumentFactory(ticker="XYZ")
    filing = FilingFactory(instrument=instrument, filing_date=date(2026, 7, 30))
    _prices(instrument, n=10)
    _income(instrument, date(2026, 6, 30), datetime(2026, 7, 1, tzinfo=UTC), eps=10.0, revenue=1e9)
    AnalystEstimate.objects.create(
        instrument=instrument,
        period_end=date(2026, 6, 30),
        eps_avg=1.0,
        source=DataSource.FMP,
        retrieved_at=timezone.now(),
    )
    quant = QuantContextBuilder().build(filing)
    assert quant.eps_surprise_pct is None and quant.price_return_1m is None
