"""Phase A/B/C market context: exchange sessions, risk-free rate, 8-K feed, company data."""

from datetime import UTC, date, datetime, time
from zoneinfo import ZoneInfo

import pytest
from django.urls import reverse

from apps.market.models import (
    CorporateEvent,
    ExchangeHoliday,
    ExchangeStatus,
    TreasuryRate,
)
from apps.market.services import (
    CalendarService,
    CompanyDataService,
    MacroService,
    MarketHoursService,
)
from apps.market.tests.factories import InstrumentFactory
from apps.portfolios.tests.factories import PortfolioFactory

pytestmark = pytest.mark.django_db
NY = ZoneInfo("America/New_York")


def _status(is_open: bool):
    ExchangeStatus.objects.update_or_create(
        exchange="NYSE",
        defaults={
            "name": "NYSE",
            "timezone": "America/New_York",
            "is_open": is_open,
            "fetched_at": datetime.now(UTC),
        },
    )


def test_session_state_closed_on_saturday_points_to_monday_open():
    _status(False)
    saturday = datetime.combine(date(2026, 9, 12), time(12, 0), tzinfo=NY)
    state = MarketHoursService().state("NYSE", now=saturday)
    assert not state.is_open
    assert state.opens_at == datetime.combine(date(2026, 9, 14), time(9, 30), tzinfo=NY).astimezone(
        UTC
    )
    assert state.closes_at == datetime.combine(
        date(2026, 9, 14), time(16, 0), tzinfo=NY
    ).astimezone(UTC)


def test_session_state_open_and_holiday_and_half_day():
    _status(True)
    tuesday = datetime.combine(date(2026, 9, 15), time(11, 0), tzinfo=NY)
    state = MarketHoursService().state("NYSE", now=tuesday)
    assert state.is_open and state.closes_at == datetime.combine(
        date(2026, 9, 15), time(16, 0), tzinfo=NY
    ).astimezone(UTC)
    # Thanksgiving closes Thursday; Friday is a half day closing 13:00
    ExchangeHoliday.objects.create(
        exchange="NYSE",
        date=date(2026, 11, 26),
        name="Thanksgiving Day",
        is_closed=True,
        retrieved_at=datetime.now(UTC),
    )
    ExchangeHoliday.objects.create(
        exchange="NYSE",
        date=date(2026, 11, 27),
        name="Thanksgiving Day",
        is_closed=False,
        adj_close_time="13:00",
        retrieved_at=datetime.now(UTC),
    )
    _status(False)
    wednesday_evening = datetime.combine(date(2026, 11, 25), time(18, 0), tzinfo=NY)
    state = MarketHoursService().state("NYSE", now=wednesday_evening)
    assert state.opens_at == datetime.combine(
        date(2026, 11, 27), time(9, 30), tzinfo=NY
    ).astimezone(UTC)
    assert state.early_close and state.closes_at == datetime.combine(
        date(2026, 11, 27), time(13, 0), tzinfo=NY
    ).astimezone(UTC)


def test_risk_free_rate_is_point_in_time():
    TreasuryRate.objects.create(date=date(2026, 9, 1), month3=4.1, retrieved_at=datetime.now(UTC))
    TreasuryRate.objects.create(date=date(2026, 9, 10), month3=4.0, retrieved_at=datetime.now(UTC))
    assert MacroService.risk_free_rate() == (4.0, date(2026, 9, 10))
    assert MacroService.risk_free_rate(as_of=date(2026, 9, 5)) == (4.1, date(2026, 9, 1))
    assert MacroService.risk_free_rate(as_of=date(2026, 8, 1)) is None


class FakeFMP:
    def sec_filings_8k(self, start, end, page=0, limit=1000):
        return [
            {
                "symbol": "None",
                "cik": "0000066740",
                "filingDate": "2026-09-01",
                "formType": "8-K",
                "link": "l",
                "finalLink": "f",
            },
            {"symbol": "XYZ", "cik": "0000000001", "filingDate": "2026-09-02", "formType": "8-K"},
        ]

    def earnings_calendar(self, start, end):
        return [{"symbol": "MMM", "date": "2026-10-20", "epsEstimated": 2.1, "epsActual": None}]

    def dividends_calendar(self, start, end):
        return []

    def splits_calendar(self, start, end):
        return [
            {
                "symbol": "MMM",
                "date": "2026-11-01",
                "numerator": 2,
                "denominator": 1,
                "splitType": "forward",
            }
        ]

    def key_metrics_ttm(self, symbol):
        return {"priceToEarningsRatioTTM": 18.0, "returnOnEquityTTM": 0.25}

    def ratios_ttm(self, symbol):
        return {"netProfitMarginTTM": 0.12, "dividendYieldTTM": 0.02}

    def financial_scores(self, symbol):
        return {"altmanZScore": 3.5, "piotroskiScore": 7}

    def discounted_cash_flow(self, symbol):
        return {"dcf": 120.0, "Stock Price": 100.0, "date": "2026-09-12"}

    def ratings_snapshot(self, symbol):
        return {"rating": "A", "overallScore": 4}

    def shares_float(self, symbol):
        return {
            "freeFloat": 95.0,
            "floatShares": 9e8,
            "outstandingShares": 1e9,
            "date": "2026-09-11",
        }

    def employee_count(self, symbol):
        return [
            {
                "periodOfReport": "2025-12-31",
                "filingDate": "2026-02-01",
                "employeeCount": 1000,
                "formType": "10-K",
                "source": "u",
            }
        ]

    def sec_profile(self, symbol):
        return {"sicCode": "3990", "sicDescription": "Misc", "city": "Saint Paul", "state": "MN"}

    def stock_peers(self, symbol):
        return [{"symbol": "HON", "companyName": "Honeywell", "price": 200.0, "mktCap": 1.3e11}]


def test_8k_feed_matches_on_cik_and_market_wide_calendar_filters_to_universe():
    mmm = InstrumentFactory(ticker="MMM", cik="0000066740", is_tracked=True)
    service = CalendarService()
    assert service.sync_8k(FakeFMP(), [mmm]) == 1
    event = CorporateEvent.objects.get(kind="filing_8k")
    assert event.instrument == mmm and event.payload["final_link"] == "f"
    assert service.sync_market_wide(FakeFMP(), [mmm]) == 2
    assert set(CorporateEvent.objects.filter(instrument=mmm).values_list("kind", flat=True)) == {
        "filing_8k",
        "earnings",
        "split",
    }


def test_company_snapshot_endpoint(api_client):
    mmm = InstrumentFactory(ticker="MMM", is_tracked=True)
    assert CompanyDataService().sync_snapshot(mmm, FakeFMP())
    api_client.force_authenticate(PortfolioFactory().owner)
    data = api_client.get(reverse("market:instrument-metrics", args=["MMM"])).data
    snap = data["snapshot"]
    assert snap["key_figures"]["pe"] == 18.0 and snap["key_figures"]["net_margin"] == 0.12
    assert snap["scores"]["piotroskiScore"] == 7 and snap["dcf"]["dcf"] == 120.0
    assert snap["peers"][0]["symbol"] == "HON" and snap["employees"][0]["count"] == 1000
    mmm.refresh_from_db()
    assert mmm.metrics_snapshot.pe_ttm == 18.0 and mmm.metrics_snapshot.roe_ttm == 25.0


class FakeNewsFMP:
    def stock_news_latest(self, page=0, limit=250):
        if page:
            return []
        return [
            {
                "symbol": "MMM",
                "publishedDate": "2026-09-12 10:00:00",
                "title": "3M wins",
                "url": "https://x/1",
                "publisher": "P",
                "site": "x",
                "image": "https://x/i.jpg",
            },
            {
                "symbol": "ZZZZ",
                "publishedDate": "2026-09-12 09:00:00",
                "title": "not ours",
                "url": "https://x/2",
            },
        ]

    def press_releases_latest(self, page=0, limit=250):
        return (
            []
            if page
            else [
                {
                    "symbol": "MMM",
                    "publishedDate": "2026-09-12 08:00:00",
                    "title": "3M announces",
                    "url": "https://x/3",
                }
            ]
        )

    def general_news_latest(self, page=0, limit=100):
        return (
            []
            if page
            else [
                {
                    "symbol": None,
                    "publishedDate": "2026-09-12 07:00:00",
                    "title": "Markets today",
                    "url": "https://x/4",
                }
            ]
        )


def test_news_latest_filters_to_universe_and_feed_endpoint(api_client):
    from apps.market.models import NewsItem
    from apps.market.services import NewsService

    mmm = InstrumentFactory(ticker="MMM", is_tracked=True)
    result = NewsService().sync_latest(FakeNewsFMP())
    assert result == {"news": 1, "press": 1, "general": 1}
    assert (
        NewsItem.objects.count() == 3 and NewsItem.objects.get(url="https://x/1").instrument == mmm
    )
    api_client.force_authenticate(PortfolioFactory().owner)
    feed = api_client.get(reverse("market:news-feed"), {"tickers": "MMM"}).data
    assert feed["count"] == 2 and feed["results"][0]["image"] == "https://x/i.jpg"
    general = api_client.get(reverse("market:news-feed"), {"kind": "general"}).data
    assert general["count"] == 1 and general["results"][0]["ticker"] is None
    assert api_client.get(reverse("market:news-feed"), {"q": "announces"}).data["count"] == 1


def test_tape_is_public_and_benchmarks_first(api_client):
    from apps.market.models import InstrumentQuote

    spy = InstrumentFactory(ticker="SPY", is_tracked=True, is_etf=True)
    aos = InstrumentFactory(ticker="AOS", is_tracked=True)
    now = datetime.now(UTC)
    InstrumentQuote.objects.create(instrument=aos, price="70.10", change_pct=1.2, retrieved_at=now)
    InstrumentQuote.objects.create(
        instrument=spy, price="500.00", change_pct=-0.3, retrieved_at=now
    )
    # anonymous: the landing page shows the tape without an account
    response = api_client.get(reverse("market:markets-tape"))
    assert response.status_code == 200
    assert [i["ticker"] for i in response.data["items"]] == ["SPY", "AOS"]
    assert response.data["items"][0]["is_etf"] is True
