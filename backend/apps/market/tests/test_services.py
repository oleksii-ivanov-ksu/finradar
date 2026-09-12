from datetime import date
from decimal import Decimal

import pytest
from django.core.files.storage import default_storage

from apps.market.models import DataSource, Filing, FundamentalRecord, Instrument, QualityStatus
from apps.market.services import FilingService, FundamentalService, InstrumentService, PriceService
from apps.market.tests.factories import InstrumentFactory, PriceBarFactory
from apps.market.tests.fakes import FakeFMP

pytestmark = pytest.mark.django_db

MDA = (
    "\nItem 2. Management's Discussion and Analysis\n"
    + "Sales grew strongly in the quarter. " * 120
    + "\nItem 3. Quantitative"
)


def test_seed_universe_creates_tracked_instruments_and_default_universe():
    outsider = InstrumentFactory(ticker="ZZZ", is_tracked=True)
    universe = InstrumentService().seed_universe()
    assert universe.is_default
    assert universe.instruments.count() == 100  # the research corpus
    mmm = Instrument.objects.get(ticker="MMM")
    assert mmm.is_tracked and mmm.sector == "Industrials" and mmm.cik == "0000066740"
    assert Instrument.objects.get(ticker="SPY").is_tracked  # benchmarks stay tracked
    outsider.refresh_from_db()
    assert not outsider.is_tracked  # anything outside the universe is untracked


def test_sync_instrument_list_upserts_and_deactivates():
    stale = InstrumentFactory(ticker="OLD", is_tracked=False, list_synced_at="2026-01-01T00:00:00Z")
    tracked = InstrumentFactory(
        ticker="KEEP", is_tracked=True, list_synced_at="2026-01-01T00:00:00Z"
    )
    client = FakeFMP(
        screener=[
            {
                "symbol": "NVDA",
                "companyName": "NVIDIA",
                "sector": "Technology",
                "industry": "Semis",
                "exchangeShortName": "NASDAQ",
                "country": "US",
                "marketCap": 5.2e12,
                "isActivelyTrading": True,
            },
            {"symbol": "nvda", "companyName": "dup"},
        ]
    )
    result = InstrumentService().sync_instrument_list(client)
    assert result == {"seen": 1, "deactivated": 1, "skipped_exchanges": 0}
    assert ("screener", "NASDAQ") in client.calls
    nvda = Instrument.objects.get(ticker="NVDA")
    assert (
        nvda.market_cap == 5_200_000_000_000 and nvda.exchange == "NASDAQ" and not nvda.is_tracked
    )
    stale.refresh_from_db()
    tracked.refresh_from_db()
    assert not stale.is_active and tracked.is_active


def test_sync_profile_records_plan_coverage():
    covered = InstrumentFactory(ticker="AOS", sector="")
    blocked = InstrumentFactory(ticker="PG")
    client = FakeFMP(
        profiles={
            "AOS": {
                "companyName": "A. O. Smith",
                "sector": "Industrials",
                "cik": "91142",
                "exchange": "NYSE",
                "marketCap": 7.9e9,
            }
        },
        forbidden={"PG"},
    )
    service = InstrumentService()
    assert service.sync_profile(covered, client) == (True, "")
    assert service.sync_profile(blocked, client) == (False, "not covered by the FMP plan")
    covered.refresh_from_db()
    blocked.refresh_from_db()
    assert (
        covered.cik == "0000091142"
        and covered.fmp_coverage == QualityStatus.OK
        and covered.market_cap == 7_900_000_000
    )
    assert blocked.fmp_coverage == QualityStatus.NOT_COVERED


def test_price_sync_is_incremental_and_upserts():
    instrument = InstrumentFactory(ticker="AOS")
    PriceBarFactory(instrument=instrument, date=date(2026, 9, 1), close=Decimal("50"))
    client = FakeFMP(
        prices={
            "AOS": [
                {
                    "date": "2026-09-01",
                    "open": 49,
                    "high": 51,
                    "low": 48,
                    "close": 50.5,
                    "volume": 100,
                },
                {"date": "2026-09-02", "close": "51.25", "volume": None},
                {"date": "2026-09-03", "close": None},
            ]
        }
    )
    ok, _ = PriceService().sync_from_fmp(instrument, client)
    assert ok
    assert client.calls[0][2] == "2026-08-27"  # five-day overlap before the last stored bar
    bars = {b.date: b for b in instrument.prices.all()}
    assert bars[date(2026, 9, 1)].close == Decimal("50.5") and bars[date(2026, 9, 2)].volume is None
    assert date(2026, 9, 3) not in bars


def test_close_frame_is_wide_and_float():
    a, b = InstrumentFactory(ticker="AAA"), InstrumentFactory(ticker="BBB")
    for d, ca, cb in ((date(2026, 1, 2), "10", "20"), (date(2026, 1, 3), "11", "21")):
        PriceBarFactory(instrument=a, date=d, close=Decimal(ca))
        PriceBarFactory(instrument=b, date=d, close=Decimal(cb))
    frame = PriceService.close_frame([a, b], date(2026, 1, 1), date(2026, 1, 31))
    assert list(frame.columns) == ["AAA", "BBB"] and frame.iloc[1]["BBB"] == 21.0


def test_fundamentals_keep_period_and_availability_apart():
    instrument = InstrumentFactory(ticker="AOS")
    row = {
        "date": "2026-06-30",
        "symbol": "AOS",
        "filingDate": "2026-07-30",
        "acceptedDate": "2026-07-30 16:07:23",
        "fiscalYear": "2026",
        "period": "Q2",
        "reportedCurrency": "USD",
        "revenue": 1_004_300_000,
    }
    client = FakeFMP(statements={("income", "AOS", "quarter"): [row]})
    ok, _ = FundamentalService().sync_from_fmp(instrument, client)
    assert ok
    record = FundamentalRecord.objects.get(
        instrument=instrument, statement="income", fiscal_period="Q2"
    )
    assert str(record.period_end) == "2026-06-30"
    assert record.available_at.isoformat().startswith("2026-07-30T16:07:23")
    assert record.values == {"revenue": 1_004_300_000} and record.currency == "USD"


def test_filings_are_discovered_downloaded_parsed_and_point_in_time():
    instrument = InstrumentFactory(ticker="AOS", cik="0000091142")
    url = "https://www.sec.gov/Archives/edgar/data/91142/000009114226000010/aos-20260630.htm"
    rows = [
        {
            "symbol": "AOS",
            "cik": "0000091142",
            "filingDate": "2026-07-30 00:00:00",
            "acceptedDate": "2026-07-30 11:04:35",
            "formType": "10-Q",
            "link": "https://www.sec.gov/Archives/edgar/data/91142/000009114226000010/0000091142-26-000010-index.htm",
            "finalLink": url,
        },
        {
            "symbol": "AOS",
            "formType": "SC 13G/A",
            "filingDate": "2026-08-07 00:00:00",
            "link": "x",
            "finalLink": "y",
        },
    ]
    client = FakeFMP(filings={"AOS": rows}, html={url: f"<html><body>{MDA}</body></html>"})
    service = FilingService()
    created, error = service.discover_from_fmp(instrument, client)
    assert error == "" and len(created) == 1
    filing = created[0]
    assert filing.accession == "0000091142-26-000010" and filing.status == Filing.Status.DISCOVERED
    assert service.discover_from_fmp(instrument, client)[0] == []  # idempotent

    ok, _ = service.download(filing, client)
    assert ok
    filing.refresh_from_db()
    assert filing.status == Filing.Status.PARSED and filing.sections_found == ["mda"]
    assert default_storage.exists(filing.storage_key) and len(filing.content_hash) == 64
    assert "Sales grew strongly" in service.load_sections(filing)["mda"]

    from datetime import UTC, datetime

    assert service.available_before(instrument, datetime(2026, 7, 30, 12, tzinfo=UTC)).count() == 1
    assert service.available_before(instrument, datetime(2026, 7, 30, 10, tzinfo=UTC)).count() == 0


def test_failed_download_is_recorded_not_raised():
    instrument = InstrumentFactory(ticker="AOS")
    from apps.market.tests.factories import FilingFactory

    filing = FilingFactory(instrument=instrument)
    ok, error = FilingService().download(filing, FakeFMP())
    filing.refresh_from_db()
    assert not ok and filing.status == Filing.Status.FAILED and "download failed" in error


def test_import_from_research_corpus(tmp_path):
    instrument = InstrumentFactory(ticker="AOS")
    raw = tmp_path / "AOS"
    (raw / "filings").mkdir(parents=True)
    (raw / "prices.csv").write_text(
        "date,symbol,open,high,low,close,volume,change,changePercent,vwap\n2012-11-06,AOS,10,11,9,10.5,1000,0,0,10\n"
    )
    (raw / "filings.json").write_text(
        '[{"symbol":"AOS","cik":"0000091142","filingDate":"2012-11-06 00:00:00","acceptedDate":"2012-11-06 16:00:00","formType":"10-Q","link":"https://www.sec.gov/Archives/edgar/data/91142/000009114212000020/0000091142-12-000020-index.htm","finalLink":"https://www.sec.gov/x.htm"}]'
    )
    (raw / "filings" / "10-Q_2012-11-06.html").write_text(f"<html><body>{MDA}</body></html>")
    assert PriceService().import_from_csv(instrument, raw / "prices.csv") == 1
    assert FilingService().import_from_research(instrument, raw) == 1
    filing = instrument.filings.get()
    assert filing.source == DataSource.RESEARCH_CORPUS and filing.status == Filing.Status.PARSED
