import pytest

from apps.market import tasks
from apps.market.tests.factories import InstrumentFactory
from apps.market.tests.fakes import FakeFMP

pytestmark = pytest.mark.django_db


def test_sync_universe_only_queues_tracked(monkeypatch):
    InstrumentFactory(ticker="AAA", is_tracked=True)
    InstrumentFactory(ticker="BBB", is_tracked=False)
    queued = []
    monkeypatch.setattr(tasks.sync_prices, "delay", lambda *a: queued.append(("prices", a)))
    monkeypatch.setattr(
        tasks.discover_filings, "delay", lambda *a, **k: queued.append(("filings", a))
    )
    assert tasks.sync_universe("daily") == 1
    assert {q[0] for q in queued} == {"prices", "filings"}


def test_activate_instrument_marks_tracked_and_queues(monkeypatch):
    instrument = InstrumentFactory(ticker="NEW", is_tracked=False)
    for name in ("sync_instrument_profile", "sync_prices", "discover_filings", "sync_fundamentals"):
        monkeypatch.setattr(getattr(tasks, name), "delay", lambda *a, **k: None)
    assert tasks.activate_instrument(str(instrument.id)) == "queued"
    instrument.refresh_from_db()
    assert instrument.is_tracked


def test_sync_instrument_list_task_uses_client(monkeypatch):
    monkeypatch.setattr(
        tasks, "get_fmp_client", lambda: FakeFMP(screener=[{"symbol": "ZZZ", "companyName": "Z"}])
    )
    assert tasks.sync_instrument_list()["seen"] == 1
