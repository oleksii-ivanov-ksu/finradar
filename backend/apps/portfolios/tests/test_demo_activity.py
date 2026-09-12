# ruff: noqa: F811 — the proposal fixture is imported from test_proposals
import random
from datetime import UTC, date, datetime
from decimal import Decimal

import pytest

from apps.analysis.tests.factories import InvestmentViewFactory
from apps.market.models import InstrumentQuote
from apps.market.tests.factories import InstrumentFactory
from apps.portfolios.models import Decision, Transaction
from apps.portfolios.services import DemoActivityService
from apps.portfolios.services.demo_activity import MAX_POSITIONS
from apps.portfolios.tasks import demo_deposit, demo_rebalance
from apps.portfolios.tests.test_proposals import _seed_prices, portfolio_with_views  # noqa: F401
from apps.users.models import User

pytestmark = pytest.mark.django_db


def _quote_all():
    from apps.market.models import Instrument

    for instrument in Instrument.objects.all():
        InstrumentQuote.objects.update_or_create(
            instrument=instrument,
            defaults={"price": Decimal("100"), "retrieved_at": datetime.now(UTC)},
        )


def test_deposit_is_a_round_amount_in_range(portfolio_with_views):
    portfolio = portfolio_with_views
    cash_before = portfolio.cash
    service = DemoActivityService(rng=random.Random(7))
    for _ in range(20):
        result = service.deposit(portfolio)
        assert result.ok
        amount = Decimal(result.data["amount"])
        assert 100 <= amount <= 200 and amount % 10 == 0
    portfolio.refresh_from_db()
    assert portfolio.cash > cash_before
    assert portfolio.transactions.filter(kind=Transaction.Kind.DEPOSIT).count() == 21


def test_rebalance_accepts_and_applies_the_method(portfolio_with_views):
    portfolio = portfolio_with_views
    _quote_all()
    result = DemoActivityService(rng=random.Random(1)).rebalance(portfolio.owner, portfolio)
    assert result.ok, result.detail
    portfolio.refresh_from_db()
    assert portfolio.active_proposal_id is not None
    assert portfolio.active_proposal.applied_at is not None
    assert Decision.objects.filter(proposal=portfolio.active_proposal, action="accept").exists()
    assert portfolio.transactions.filter(import_id__startswith="proposal:").exists()
    # running it again finds nothing to trade — the demo does not churn
    again = DemoActivityService().rebalance(portfolio.owner, portfolio)
    assert again.ok and again.detail == "nothing to trade"


def test_rotate_swaps_one_company_and_keeps_the_limit(portfolio_with_views):
    portfolio = portfolio_with_views
    newcomer = InstrumentFactory(ticker="NEW", sector="Tech", industry="Software - Application")
    _seed_prices([newcomer])
    InvestmentViewFactory(
        instrument=newcomer,
        filing_date=date(2026, 8, 19),
        view_date=date(2026, 8, 20),
        view_bps=300,
        confidence="high",
        available_at=datetime(2026, 8, 20, tzinfo=UTC),
    )
    _quote_all()
    service = DemoActivityService(rng=random.Random(3))
    held_before = set(portfolio.positions.values_list("instrument__ticker", flat=True))
    add, drop = service.pick_swap(portfolio)
    assert add == "NEW" and drop == "BBB"  # strongest outside, weakest (−80 bps) inside
    result = service.rotate(portfolio.owner, portfolio)
    assert result.ok, result.detail
    held_after = set(
        portfolio.positions.filter(quantity__gt=0).values_list("instrument__ticker", flat=True)
    )
    # NEW comes in, BBB goes out; FFF (excluded Tobacco sector) is sold by the method itself
    assert held_after == (held_before - {"BBB", "FFF"}) | {"NEW"}
    assert len(held_after) <= MAX_POSITIONS


def test_tasks_find_the_demo_account(portfolio_with_views, settings):
    portfolio = portfolio_with_views
    assert demo_deposit() == {"skipped": "no demo portfolio"}
    User.objects.filter(pk=portfolio.owner_id).update(email=settings.DEMO_ACCOUNT_EMAIL)
    assert demo_deposit()["deposit"]["ok"] is True
    _quote_all()
    assert demo_rebalance()["rebalance"]["ok"] is True
