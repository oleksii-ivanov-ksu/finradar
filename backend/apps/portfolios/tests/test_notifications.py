from datetime import UTC, datetime
from decimal import Decimal

import pytest
from django.urls import reverse

from apps.analysis.tasks import InvestmentViewSender, view_generated
from apps.analysis.tests.factories import InvestmentViewFactory
from apps.market.tests.factories import InstrumentFactory
from apps.portfolios.models import Notification
from apps.portfolios.services import NotificationService, TransactionService
from apps.portfolios.tests.factories import PortfolioFactory

pytestmark = pytest.mark.django_db


def test_new_view_notifies_holders_once(api_client):
    nvda = InstrumentFactory(ticker="NVDA")
    holder, other = PortfolioFactory(), PortfolioFactory()
    ledger = TransactionService()
    ledger.record(
        holder, kind="deposit", executed_at=datetime(2026, 8, 1, tzinfo=UTC), amount=Decimal("1000")
    )
    ledger.record(
        holder,
        kind="buy",
        executed_at=datetime(2026, 8, 1, tzinfo=UTC),
        instrument=nvda,
        quantity=Decimal("1"),
        price=Decimal("10"),
    )
    view = InvestmentViewFactory(instrument=nvda, view_bps=120, confidence="high")

    view_generated.send(sender=InvestmentViewSender, view=view)
    view_generated.send(sender=InvestmentViewSender, view=view)  # retry-safe

    assert Notification.objects.filter(user=holder.owner).count() == 1
    assert Notification.objects.filter(user=other.owner).count() == 0
    note = Notification.objects.get()
    assert note.kind == "new_signal" and "+120" in note.text and note.payload["ticker"] == "NVDA"

    api_client.force_authenticate(holder.owner)
    data = api_client.get(reverse("portfolios:notification-list")).data
    assert data["unread"] == 1 and data["results"][0]["title"].startswith("Новий звіт NVDA")
    assert (
        api_client.post(reverse("portfolios:notification-list"), {}, format="json").data["marked"]
        == 1
    )
    assert api_client.get(reverse("portfolios:notification-list")).data["unread"] == 0
    assert NotificationService.mark_read(holder.owner) == 0
