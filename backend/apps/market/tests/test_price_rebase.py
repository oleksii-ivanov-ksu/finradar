"""Stored prices stay on one scale when the provider restates history after a split."""

from datetime import date
from decimal import Decimal

import pytest

from apps.market.services import PriceService
from apps.market.tests.factories import InstrumentFactory, PriceBarFactory

from .fakes import FakeFMP

pytestmark = pytest.mark.django_db


def _store(*closes, first=1):
    instrument = InstrumentFactory(ticker="AOS")
    for n, close in enumerate(closes):
        PriceBarFactory(
            instrument=instrument,
            date=date(2026, 9, first + n),
            open=Decimal(close),
            close=Decimal(close),
            volume=1000,
        )
    return instrument


def _sync(instrument, closes: dict[int, float]):
    rows = [{"date": f"2026-09-{d:02}", "close": c} for d, c in closes.items()]
    ok, _ = PriceService().sync_from_fmp(instrument, FakeFMP(prices={"AOS": rows}))
    assert ok
    return [float(b.close) for b in instrument.prices.order_by("date")]


def test_a_split_rescales_older_bars():
    instrument = _store("100", "102", "104", "106")
    assert _sync(instrument, {3: 52, 4: 53, 5: 54}) == [50, 51, 52, 53, 54]
    oldest = instrument.prices.order_by("date").first()
    assert oldest.open == Decimal("50") and oldest.volume == 2000
    assert _sync(instrument, {4: 53, 5: 54}) == [50, 51, 52, 53, 54]  # applied once


def test_split_day_already_stored_on_the_new_scale():
    instrument = _store("100", "102", "104", "53")
    assert _sync(instrument, {2: 51, 3: 52, 4: 53, 5: 54}) == [50, 51, 52, 53, 54]


def test_other_instruments_are_untouched():
    other = PriceBarFactory(instrument=InstrumentFactory(ticker="CAT"), date=date(2026, 9, 1))
    _sync(_store("100", "102", "104"), {2: 51, 3: 52})
    other.refresh_from_db()
    assert other.close == Decimal("100")


@pytest.mark.parametrize(
    "fetched",
    [
        {3: 104, 4: 106, 5: 60},  # a real fall
        {3: 104.3, 4: 106.2, 5: 107},  # small corrections
        {3: 52, 4: 106, 5: 107},  # one bad row
        {4: 53, 5: 54},  # one shared day is not enough evidence
    ],
)
def test_history_is_kept_without_a_consistent_change_of_scale(fetched):
    assert _sync(_store("100", "102", "104", "106"), fetched)[:2] == [100, 102]


def test_corpus_import_fills_gaps_on_the_stored_scale(tmp_path):
    instrument = _store("51", "52", first=2)
    path = tmp_path / "prices.csv"
    path.write_text(
        "date,open,high,low,close,volume\n"
        "2026-09-01,100,101,99,100,500\n"
        "2026-09-02,102,,,102,500\n"
        "2026-09-03,104,,,104,500\n"
    )
    assert PriceService().import_from_csv(instrument, path) == 1
    bars = list(instrument.prices.order_by("date"))
    assert [float(b.close) for b in bars] == [50, 51, 52]
    assert float(bars[0].high) == 50.5 and bars[0].volume == 1000
    assert PriceService().import_from_csv(instrument, path) == 0
