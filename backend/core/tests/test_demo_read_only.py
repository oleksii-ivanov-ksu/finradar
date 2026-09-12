"""Demo accounts browse everything and run the method, but never write."""

import pytest
from django.urls import reverse

from apps.portfolios.tests.factories import PortfolioFactory
from apps.users.use_cases.create_demo_user import DEMO_ANSWERS

pytestmark = pytest.mark.django_db


@pytest.fixture
def demo_portfolio():
    portfolio = PortfolioFactory()
    portfolio.owner.is_demo = True
    portfolio.owner.save(update_fields=["is_demo"])
    return portfolio


def test_demo_cannot_write_but_can_read_and_compute(api_client, demo_portfolio):
    api_client.force_authenticate(demo_portfolio.owner)
    pid = demo_portfolio.id
    # reads are fine
    assert api_client.get(reverse("portfolios:portfolio-list")).status_code == 200
    assert (
        api_client.get(reverse("portfolios:portfolio-transactions", args=[pid])).status_code == 200
    )
    # ledger, profile, portfolio edits are refused with a stable code
    refused = api_client.post(
        reverse("portfolios:portfolio-transactions", args=[pid]),
        {"kind": "deposit", "amount": "100", "executed_at": "2026-01-01T00:00:00Z"},
        format="json",
    )
    assert refused.status_code == 403 and refused.data["code"] == "demo_read_only"
    assert (
        api_client.post(
            reverse("users:profile"), {"answers": DEMO_ANSWERS}, format="json"
        ).status_code
        == 403
    )
    assert (
        api_client.patch(
            reverse("portfolios:portfolio-detail", args=[pid]), {"name": "x"}
        ).status_code
        == 403
    )
    assert api_client.delete(reverse("portfolios:portfolio-detail", args=[pid])).status_code == 403
    # the method itself is allowed (it fails for lack of a profile here, but is not forbidden)
    computed = api_client.post(reverse("portfolios:proposal-list", args=[pid]), {}, format="json")
    assert computed.status_code != 403
    # Sofia is read-only too: no new chats, no messages; language preference is allowed
    assert api_client.post(reverse("assistant:session"), {}, format="json").status_code == 403
    assert api_client.get(reverse("assistant:session")).status_code == 200
    assert api_client.patch(reverse("users:me"), {"language": "uk"}).status_code == 200


def test_regular_user_is_not_restricted(api_client):
    portfolio = PortfolioFactory()
    api_client.force_authenticate(portfolio.owner)
    response = api_client.patch(
        reverse("portfolios:portfolio-detail", args=[portfolio.id]), {"name": "Renamed"}
    )
    assert response.status_code == 200


def test_sofia_offers_no_actions_to_demo_users(demo_portfolio):
    from apps.assistant.tools import available
    from apps.assistant.tools.base import ToolContext, ToolKind

    ctx = ToolContext(user=demo_portfolio.owner, session=None, portfolio=demo_portfolio, as_of=None)
    assert all(spec.kind != ToolKind.PROPOSE for spec in available(ctx))
    demo_portfolio.owner.is_demo = False
    assert any(spec.kind == ToolKind.PROPOSE for spec in available(ctx))
