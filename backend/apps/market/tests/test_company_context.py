"""Performance against the sector, reported results, valuation, and the report reader."""

from datetime import UTC, date, datetime, timedelta
from decimal import Decimal

import pytest
from rest_framework.test import APIClient

from apps.market.models import FundamentalRecord, MetricsSnapshot, PriceBar
from apps.market.services import (
    CompanyFiguresService,
    FilingService,
    FilingTextService,
    PerformanceService,
)
from apps.market.tests.factories import FilingFactory, InstrumentFactory
from apps.portfolios.tests.factories import UserFactory

pytestmark = pytest.mark.django_db
END = date(2026, 9, 1)
NOW = datetime(2026, 9, 2, tzinfo=UTC)


def _prices(ticker, first, last, days=400, sector="Tech", jump=None, end=END, **kw):
    instrument = InstrumentFactory(ticker=ticker, sector=sector, **kw)
    bars = []
    for n in range(days + 1):
        value = first + (last - first) * max(0, n - (days - 365)) / 365
        if jump and n > days - 30:
            value *= jump
        bars.append(
            PriceBar(
                instrument=instrument,
                date=end - timedelta(days=days - n),
                close=Decimal(f"{value:.4f}"),
                source="fmp",
                retrieved_at=NOW,
            )
        )
    PriceBar.objects.bulk_create(bars)
    return instrument


def test_performance_against_other_companies_of_the_sector_and_the_market():
    main = _prices("AAA", 100, 150)
    _prices("BBB", 100, 110)
    _prices("CCC", 50, 65)  # +30 %
    _prices("OTH", 100, 300, sector="Energy")
    _prices("SPY", 100, 120, sector="", is_etf=True)
    result = PerformanceService.compute([main], "1y", END)
    returns = {row.key: round(row.return_pct, 2) for row in result.lines}
    assert returns == {"company": 50.0, "sector": 20.0, "market": 20.0}
    assert result.sector_companies == 2 and result.end == END
    points = result.lines[0].points
    assert points[0][1] == 0 and points[-1] == (END, 50.0) and len(points) <= 82


def test_a_split_like_jump_is_reported_and_leaves_the_sector_average():
    main = _prices("AAA", 100, 150, jump=0.04)
    peer = _prices("BBB", 100, 110)
    result = PerformanceService.compute([main], "1y", END)
    company = result.line("company")
    assert company.return_pct is None and company.points == []
    assert company.problem == "price_break" and company.problem_date is not None
    other = PerformanceService.compute([peer], "1y", END)
    assert other.sector_companies == 0 and other.line("sector") is None


def test_short_or_stopped_history_is_no_data_not_zero():
    main = _prices("AAA", 100, 150)
    _prices("NEW", 100, 110, days=100)
    _prices("OLD", 100, 110, end=END - timedelta(days=60))
    result = PerformanceService.compute([main], "1y", END)
    assert result.sector_companies == 0
    young = PerformanceService.compute([InstrumentFactory(ticker="NEW")], "1y", END)
    assert young.line("company").problem == "no_history"
    assert PerformanceService.compute([InstrumentFactory(ticker="NOP")], "1y", END) is None


def test_performance_never_looks_past_the_as_of_date():
    main = _prices("AAA", 100, 150)
    early = END - timedelta(days=20)
    assert PerformanceService.compute([main], "6m", early).end == early


def _statement(instrument, year, quarter, revenue, income, published):
    return FundamentalRecord.objects.create(
        instrument=instrument,
        statement="income",
        period_type="quarter",
        fiscal_year=year,
        fiscal_period=quarter,
        period_end=published.date() - timedelta(days=30),
        published_at=published,
        available_at=published,
        source="fmp",
        values={"revenue": revenue, "netIncome": income, "operatingIncome": 10, "epsDiluted": 0.5},
    )


def test_reported_results_growth_and_point_in_time():
    instrument = InstrumentFactory(ticker="AAA")
    _statement(instrument, 2025, "Q1", 100, -5, datetime(2025, 5, 1, tzinfo=UTC))
    _statement(instrument, 2026, "Q1", 120, 12, datetime(2026, 5, 1, tzinfo=UTC))
    _statement(instrument, 2026, "Q2", 130, 13, datetime(2026, 8, 1, tzinfo=UTC))
    rows = CompanyFiguresService.reported(instrument, datetime(2026, 7, 1, tzinfo=UTC))
    assert [r.label for r in rows] == ["Q1 2025", "Q1 2026"]
    latest = rows[-1]
    assert round(latest.revenue_yoy_pct, 1) == 20.0 and latest.net_margin_pct == 10.0
    assert latest.net_income_yoy_pct is None  # the base was a loss
    assert rows[0].revenue_yoy_pct is None


def _snapshot(ticker, sector="Tech", **ratios):
    instrument = InstrumentFactory(ticker=ticker, sector=sector)
    MetricsSnapshot.objects.create(instrument=instrument, ratios_ttm=ratios, retrieved_at=NOW)
    return instrument


def test_valuation_uses_the_sector_median_and_hides_meaningless_multiples():
    main = _snapshot("AAA", priceToEarningsRatioTTM=20, netProfitMarginTTM=0.1)
    _snapshot("BBB", priceToEarningsRatioTTM=10)
    _snapshot("CCC", priceToEarningsRatioTTM=30)
    loss = _snapshot("DDD", priceToEarningsRatioTTM=-4)
    figures = {f.key: f for f in CompanyFiguresService.valuation(main).figures}
    assert figures["pe"].company == 20 and figures["pe"].sector_median == 20
    assert figures["pe"].companies == 2 and figures["net_margin"].company == pytest.approx(10)
    assert figures["roe"].company is None and figures["roe"].sector_median is None
    assert CompanyFiguresService.valuation(loss).figures[0].company is None
    assert CompanyFiguresService.valuation(InstrumentFactory(ticker="EEE")) is None


def _filing(text="Sales declined in China. " * 80, **kw):
    filing = FilingFactory(available_at=datetime(2026, 8, 7, tzinfo=UTC), **kw)
    FilingService().store_html(filing, f"<p>Item 2. Results</p><p>{text}</p>")
    filing.status = "parsed"
    filing.save()
    return filing


def test_selecting_a_report_is_point_in_time():
    filing = _filing()
    stored = filing.instrument
    assert FilingTextService.select(stored, NOW) == filing
    assert FilingTextService.select(stored, datetime(2026, 8, 1, tzinfo=UTC)) is None
    assert FilingTextService.select(stored, NOW, form="10-K") is None
    FilingFactory(instrument=stored, filing_date=date(2026, 8, 20), status="discovered")
    assert FilingTextService.select(stored, NOW) == filing


def test_passages_endpoint_returns_a_window():
    filing = _filing()
    url = f"/api/market/filings/{filing.id}/passages/"
    client = APIClient()
    assert client.get(url).status_code == 401
    client.force_authenticate(UserFactory())
    body = client.get(url, {"from": 1, "to": 1}).json()
    assert [p["index"] for p in body["passages"]] == [1] and body["total"] >= 2
    assert body["version"] == FilingTextService.version(filing)
    assert body["passages"][0]["section"] == "Item 2. Results"
    assert client.get(url, {"from": "x"}).status_code == 400
    assert client.get(url, {"from": 999}).json()["passages"] == []
    assert client.get(f"/api/market/filings/{FilingFactory().id}/passages/").status_code == 404
