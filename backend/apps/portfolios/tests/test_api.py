from datetime import date
from decimal import Decimal

import pytest
from django.urls import reverse

from apps.market.tests.factories import InstrumentFactory, PriceBarFactory
from apps.portfolios.tests.factories import PortfolioFactory, UserFactory

pytestmark = pytest.mark.django_db


@pytest.fixture
def user_client(api_client):
    user = UserFactory()
    api_client.force_authenticate(user)
    return api_client, user


def test_portfolio_crud_is_owner_scoped(user_client):
    client, user = user_client
    other = PortfolioFactory()  # someone else's
    created = client.post(
        reverse("portfolios:portfolio-list"), {"name": "Пенсійний", "kind": "model"}
    )
    assert created.status_code == 201 and created.data["cash"] == "0.00"
    assert [p["name"] for p in client.get(reverse("portfolios:portfolio-list")).data] == [
        "Пенсійний"
    ]
    assert client.get(reverse("portfolios:portfolio-detail", args=[other.id])).status_code == 404
    assert (
        client.patch(
            reverse("portfolios:portfolio-detail", args=[created.data["id"]]), {"name": "Мета"}
        ).data["name"]
        == "Мета"
    )


def test_transactions_valuation_and_history(user_client, monkeypatch):
    client, user = user_client
    portfolio = PortfolioFactory(owner=user)
    nvda = InstrumentFactory(ticker="NVDA", is_tracked=False)
    from apps.market import tasks

    activated = []
    monkeypatch.setattr(tasks.activate_instrument, "delay", lambda *a: activated.append(a))
    url = reverse("portfolios:portfolio-transactions", args=[portfolio.id])
    assert (
        client.post(
            url, {"kind": "deposit", "amount": "1000", "executed_at": "2026-09-01T10:00:00Z"}
        ).status_code
        == 201
    )
    bad = client.post(
        url,
        {
            "kind": "buy",
            "ticker": "NVDA",
            "quantity": "1000",
            "price": "10",
            "executed_at": "2026-09-01T11:00:00Z",
        },
    )
    assert bad.status_code == 400 and "Insufficient" in bad.data["error"]
    ok = client.post(
        url,
        {
            "kind": "buy",
            "ticker": "nvda",
            "quantity": "10",
            "price": "10",
            "executed_at": "2026-09-01T11:00:00Z",
        },
    )
    assert ok.status_code == 201 and ok.data["cash_after"] == "900.00" and activated
    assert (
        client.post(
            url,
            {
                "kind": "buy",
                "ticker": "NOPE",
                "quantity": "1",
                "price": "1",
                "executed_at": "2026-09-01T11:00:00Z",
            },
        ).status_code
        == 400
    )

    PriceBarFactory(instrument=nvda, date=date(2026, 9, 1), close=Decimal("11"))
    valuation = client.get(
        reverse("portfolios:portfolio-valuation", args=[portfolio.id]), {"as_of": "2026-09-01"}
    ).data
    assert valuation["total_value"] == "1010.00" and valuation["positions"][0]["ticker"] == "NVDA"
    history = client.get(
        reverse("portfolios:portfolio-history", args=[portfolio.id]), {"period": "all"}
    ).data
    assert history["portfolio"][-1]["value"] == 1010.0 and history["benchmark"]["ticker"] == "SPY"
    assert len(client.get(url).data) == 2


def test_report_endpoint(user_client):
    client, user = user_client
    portfolio = PortfolioFactory(owner=user)
    data = client.get(reverse("portfolios:portfolio-report", args=[portfolio.id])).data
    assert (
        data["portfolio"]["name"] == portfolio.name
        and data["positions"] == []
        and data["proposal"] is None
    )
    assert data["method"]["architecture"] == "one_stage"


@pytest.mark.django_db
def test_transactions_are_paged_with_total_and_summary(api_client):
    from datetime import UTC, datetime
    from decimal import Decimal

    from apps.portfolios.services import TransactionService
    from apps.portfolios.tests.factories import PortfolioFactory

    portfolio = PortfolioFactory()
    api_client.force_authenticate(portfolio.owner)
    ledger = TransactionService()
    for i in range(7):
        ledger.record(
            portfolio,
            kind="deposit",
            executed_at=datetime(2026, 1, 1 + i, tzinfo=UTC),
            amount=Decimal("100"),
        )
    url = reverse("portfolios:portfolio-transactions", args=[portfolio.id])
    everything = api_client.get(url)
    assert len(everything.data) == 7 and everything["X-Total-Count"] == "7"
    page = api_client.get(url, {"limit": 3, "offset": 3})
    assert len(page.data) == 3 and page["X-Total-Count"] == "7"
    summary = api_client.get(reverse("portfolios:transaction-summary", args=[portfolio.id])).data
    assert summary["deposited"] == "700.00" and summary["total"] == 7
    ledger.record(
        portfolio,
        kind="withdrawal",
        executed_at=datetime(2026, 1, 9, tzinfo=UTC),
        amount=Decimal("50"),
    )
    instrument = InstrumentFactory(ticker="XYZ")
    ledger.record(
        portfolio,
        kind="buy",
        executed_at=datetime(2026, 1, 10, tzinfo=UTC),
        instrument=instrument,
        quantity=Decimal("2"),
        price=Decimal("10"),
    )
    only = api_client.get(url, {"ticker": "xyz"})
    assert len(only.data) == 1 and only.data[0]["ticker"] == "XYZ" and only["X-Total-Count"] == "1"
    summary = api_client.get(reverse("portfolios:transaction-summary", args=[portfolio.id])).data
    assert summary["withdrawn"] == "50.00"
