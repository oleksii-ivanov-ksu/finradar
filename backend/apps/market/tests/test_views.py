from datetime import date
from decimal import Decimal

import pytest
from django.urls import reverse

from apps.market.tests.factories import FilingFactory, InstrumentFactory, PriceBarFactory
from apps.users.models import User

pytestmark = pytest.mark.django_db


@pytest.fixture
def auth_client(api_client):
    user = User.objects.create_user(email="u@x.y", password="p")
    api_client.force_authenticate(user)
    return api_client


def test_instrument_list_requires_auth(api_client):
    assert api_client.get(reverse("market:instrument-list")).status_code == 401


def test_instrument_list_scope_and_annotations(auth_client):
    tracked = InstrumentFactory(ticker="AAA", is_tracked=True)
    InstrumentFactory(ticker="BBB", is_tracked=False)
    PriceBarFactory(instrument=tracked, date=date(2026, 9, 1), close=Decimal("10"))
    PriceBarFactory(instrument=tracked, date=date(2026, 9, 2), close=Decimal("11"))
    FilingFactory(instrument=tracked)

    response = auth_client.get(reverse("market:instrument-list"))
    assert response.status_code == 200
    rows = response.data["results"]
    assert [r["ticker"] for r in rows] == ["AAA"]
    assert rows[0]["last_price"] == {"date": "2026-09-02", "close": "11.0000"}
    assert rows[0]["last_filing"] == {"form": "10-Q", "filing_date": "2026-08-07"}

    response = auth_client.get(reverse("market:instrument-list"), {"scope": "all", "search": "bbb"})
    assert [r["ticker"] for r in response.data["results"]] == ["BBB"]


def test_instrument_detail_prices_filings(auth_client):
    instrument = InstrumentFactory(ticker="AOS", is_tracked=False)
    PriceBarFactory(instrument=instrument, date=date(2026, 9, 1), close=Decimal("10"))
    FilingFactory(instrument=instrument)
    assert (
        auth_client.get(reverse("market:instrument-detail", args=["aos"])).data["ticker"] == "AOS"
    )
    prices = auth_client.get(
        reverse("market:instrument-prices", args=["AOS"]), {"from": "2026-09-01"}
    ).data
    assert len(prices) == 1 and prices[0]["close"] == "10.0000"
    filings = auth_client.get(reverse("market:instrument-filings", args=["AOS"])).data["results"]
    assert filings[0]["edgar_url"].endswith("index.htm")
    assert auth_client.get(reverse("market:instrument-detail", args=["NOPE"])).status_code == 404


def test_sector_list(auth_client):
    InstrumentFactory(ticker="A", sector="Energy")
    InstrumentFactory(ticker="B", sector="Energy")
    InstrumentFactory(ticker="C", sector="")
    assert auth_client.get(reverse("market:sector-list")).data == {"sectors": ["Energy"]}
