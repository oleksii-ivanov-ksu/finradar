from datetime import date

import pytest
from django.urls import reverse

from apps.market.models import CorporateEvent
from apps.market.services import CalendarService
from apps.market.tests.factories import InstrumentFactory
from apps.users.models import User

pytestmark = pytest.mark.django_db


class FakeClient:
    def earnings(self, symbol, limit=12):
        return [{"symbol": symbol, "date": "2026-11-18", "epsEstimated": 2.47, "epsActual": None}]

    def dividends(self, symbol):
        return [
            {"symbol": symbol, "date": "2026-09-10", "dividend": 0.25, "paymentDate": "2026-10-01"}
        ]

    def economic_calendar(self, start, end):
        return [
            {
                "date": "2026-09-16 18:00:00",
                "country": "US",
                "event": "Fed Interest Rate Decision",
                "impact": "High",
                "estimate": 4.0,
            },
            {"date": "2026-09-16 09:00:00", "country": "UK", "event": "CPI", "impact": "High"},
            {
                "date": "2026-09-17 09:00:00",
                "country": "US",
                "event": "Minor thing",
                "impact": "Low",
            },
        ]


def test_calendar_sync_and_query(api_client):
    nvda = InstrumentFactory(ticker="NVDA")
    service = CalendarService()
    assert service.sync_instrument(nvda, FakeClient()) == (True, "")
    assert service.sync_instrument(nvda, FakeClient()) == (True, "")  # idempotent
    assert service.sync_macro(FakeClient()) == 1
    assert CorporateEvent.objects.count() == 3

    api_client.force_authenticate(
        User.objects.create_user(email="u@example.com", password="secret123")
    )
    rows = api_client.get(
        reverse("market:event-list"), {"from": "2026-09-01", "to": "2026-12-31", "tickers": "NVDA"}
    ).data
    assert [r["kind"] for r in rows] == ["dividend", "macro", "earnings"]
    assert rows[1]["title"] == "Fed Interest Rate Decision" and rows[0]["ticker"] == "NVDA"
    no_macro = api_client.get(
        reverse("market:event-list"),
        {"from": "2026-09-01", "to": "2026-12-31", "tickers": "NVDA", "macro": "0"},
    ).data
    assert len(no_macro) == 2
    assert date.fromisoformat(rows[2]["date"]) == date(2026, 11, 18)
