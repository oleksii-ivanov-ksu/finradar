from datetime import UTC, date, datetime, timedelta
from decimal import Decimal

import numpy as np
import pytest
from django.urls import reverse

from apps.analysis.tests.factories import InvestmentViewFactory
from apps.market.models import PriceBar
from apps.market.tests.factories import InstrumentFactory
from apps.portfolios.models import Decision, ProposalVersion
from apps.portfolios.services import ProposalService, TransactionService
from apps.portfolios.tests.factories import PortfolioFactory
from apps.users.services import ProfileService
from apps.users.use_cases.create_demo_user import DEMO_ANSWERS

pytestmark = pytest.mark.django_db
AS_OF = date(2026, 9, 1)
TICKERS = ["AAA", "BBB", "CCC", "DDD", "EEE", "FFF"]


def _seed_prices(instruments, days=320):
    rng = np.random.default_rng(1)
    start = AS_OF - timedelta(days=int(days * 1.5))
    rows = []
    for k, instrument in enumerate(instruments):
        level = 100.0
        d = start
        while d <= AS_OF:
            if d.weekday() < 5:
                level *= 1 + rng.normal(0.0003 + 0.0002 * k, 0.012)
                rows.append(
                    PriceBar(
                        instrument=instrument,
                        date=d,
                        close=Decimal(f"{level:.4f}"),
                        source="fmp",
                        retrieved_at=datetime.now(UTC),
                    )
                )
            d += timedelta(days=1)
    PriceBar.objects.bulk_create(rows)


@pytest.fixture
def portfolio_with_views():
    portfolio = PortfolioFactory()
    profile = ProfileService().create_version(
        portfolio.owner,
        {
            **DEMO_ANSWERS,
            "excluded_sectors": ["Tobacco"],
            "max_position": "0.25",
            "max_sector": "1",
            "min_cash": "0",
        },
    )
    portfolio.profile_version = profile
    portfolio.save()
    instruments = [
        InstrumentFactory(
            ticker=t,
            sector="Tobacco" if t == "FFF" else "Tech",
            industry="Aerospace & Defense" if t == "EEE" else "Software - Application",
        )
        for t in TICKERS
    ]
    _seed_prices(instruments)
    ledger = TransactionService()
    at = datetime(2026, 8, 1, tzinfo=UTC)
    ledger.record(portfolio, kind="deposit", executed_at=at, amount=Decimal("10000"))
    for instrument in instruments:
        ledger.record(
            portfolio,
            kind="buy",
            executed_at=at,
            instrument=instrument,
            quantity=Decimal("10"),
            price=Decimal("100"),
        )
    available = datetime(2026, 8, 20, tzinfo=UTC)
    InvestmentViewFactory(
        instrument=instruments[0],
        filing_date=date(2026, 8, 19),
        view_date=date(2026, 8, 20),
        view_bps=200,
        confidence="high",
        available_at=available,
    )
    InvestmentViewFactory(
        instrument=instruments[1],
        filing_date=date(2026, 8, 19),
        view_date=date(2026, 8, 20),
        view_bps=-80,
        confidence="high",
        available_at=available,
    )
    InvestmentViewFactory(
        instrument=instruments[2],
        filing_date=date(2026, 8, 19),
        view_date=date(2026, 8, 20),
        view_bps=150,
        confidence="low",
        available_at=available,
    )
    portfolio.refresh_from_db()
    return portfolio


def test_proposal_tilts_toward_confident_positive_view_and_excludes_sector(portfolio_with_views):
    portfolio = portfolio_with_views
    service = ProposalService()
    proposal, error = service.create(portfolio, portfolio.owner, tilt_strength=1.0, as_of=AS_OF)
    assert error == ""
    ok, error = service.compute(proposal)
    assert ok, error
    proposal.refresh_from_db()
    assert proposal.status == ProposalVersion.Status.READY
    weights = proposal.target_weights
    assert (
        weights["FFF"] == 0.0
        and weights["AAA"] > weights["BBB"]
        and weights["AAA"] > weights["CCC"]
    )
    assert abs(sum(weights.values()) - 100) <= 0.05  # display rounding to 2 dp
    by_ticker = {r["ticker"]: r for r in proposal.reasons}
    assert by_ticker["AAA"]["status"] == "used" and by_ticker["BBB"]["status"] == "negative"
    assert by_ticker["CCC"]["status"] == "weak" and by_ticker["FFF"]["status"] == "excluded"
    assert by_ticker["AAA"]["view_id"]
    assert proposal.constraints["feasible"] is True
    assert proposal.metrics["views_used"] == 1 and proposal.metrics["active_share_pct"] > 0
    assert max(weights.values()) <= 25.0 + 1e-6 and proposal.metrics["cash_target_pct"] == 0.0


def test_zero_tilt_returns_equal_weights_and_pit_ignores_future_views(portfolio_with_views):
    portfolio = portfolio_with_views
    service = ProposalService()
    proposal, _ = service.create(portfolio, portfolio.owner, tilt_strength=0.0, as_of=AS_OF)
    service.compute(proposal)
    proposal.refresh_from_db()
    assert {round(v, 2) for t, v in proposal.target_weights.items() if t != "FFF"} == {20.0}

    historical, _ = service.create(
        portfolio, portfolio.owner, tilt_strength=1.0, as_of=date(2026, 8, 10)
    )
    service.compute(historical)
    historical.refresh_from_db()
    assert {r["status"] for r in historical.reasons if r["ticker"] != "FFF"} == {"no_view"}


def test_decisions_and_staleness(portfolio_with_views):
    portfolio = portfolio_with_views
    service = ProposalService()
    proposal, _ = service.create(portfolio, portfolio.owner, as_of=AS_OF)
    service.compute(proposal)
    proposal.refresh_from_db()
    decision, error = service.decide(proposal, portfolio.owner, "accept")
    assert decision is not None and error == ""
    portfolio.refresh_from_db()
    assert portfolio.active_proposal_id == proposal.id
    assert portfolio.positions.count() == 6  # accepting never trades

    ProfileService().create_version(portfolio.owner, DEMO_ANSWERS)
    assert ProposalService.is_stale(proposal)
    again, error = service.decide(proposal, portfolio.owner, "accept")
    assert again is None and "stale" in error
    assert Decision.objects.count() == 1


def test_proposal_api_flow(api_client, portfolio_with_views, monkeypatch):
    portfolio = portfolio_with_views
    api_client.force_authenticate(portfolio.owner)
    from apps.portfolios import tasks

    computed = []
    monkeypatch.setattr(tasks.compute_proposal, "delay", lambda pid: computed.append(pid))
    url = reverse("portfolios:proposal-list", args=[portfolio.id])
    with_key = {"HTTP_IDEMPOTENCY_KEY": "k1"}
    first = api_client.post(
        url, {"tilt_strength": 1.0, "as_of": AS_OF.isoformat()}, format="json", **with_key
    )
    second = api_client.post(
        url, {"tilt_strength": 1.0, "as_of": AS_OF.isoformat()}, format="json", **with_key
    )
    assert (
        first.status_code == 202 and first.data == second.data and len(computed) == 0
    )  # on_commit not fired in test transaction

    proposal = ProposalVersion.objects.get(id=first.data["id"])
    ProposalService().compute(proposal)
    detail = api_client.get(
        reverse("portfolios:proposal-detail", args=[portfolio.id, proposal.id])
    ).data
    assert (
        detail["status"] == "ready"
        and detail["target_weights"]["FFF"] == 0.0
        and detail["profile_version_number"] == 1
    )
    decided = api_client.post(
        reverse("portfolios:proposal-decide", args=[portfolio.id, proposal.id]),
        {"action": "accept"},
        format="json",
    )
    assert (
        decided.status_code == 201
        and decided.data["is_active"] is True
        and decided.data["decisions"][0]["action"] == "accept"
    )
    assert api_client.get(reverse("portfolios:portfolio-detail", args=[portfolio.id])).data[
        "active_proposal_id"
    ] == str(proposal.id)


def test_proposal_requires_profile_and_two_positions(api_client):
    portfolio = PortfolioFactory()
    api_client.force_authenticate(portfolio.owner)
    response = api_client.post(
        reverse("portfolios:proposal-list", args=[portfolio.id]), {}, format="json"
    )
    assert response.status_code == 400 and "profile" in response.data["error"]


def test_dropped_position_gets_zero_weight_and_full_sale(portfolio_with_views):
    portfolio = portfolio_with_views
    service = ProposalService()
    proposal, error = service.create(
        portfolio, portfolio.owner, tilt_strength=1.0, as_of=AS_OF, drop_tickers=["ccc"]
    )
    assert error == "" and proposal.params["drop_tickers"] == ["CCC"]
    ok, error = service.compute(proposal)
    assert ok, error
    proposal.refresh_from_db()
    by_ticker = {r["ticker"]: r for r in proposal.reasons}
    assert proposal.target_weights["CCC"] == 0.0
    assert by_ticker["CCC"]["status"] == "dropped" and by_ticker["CCC"]["action"] == "sell"
    assert by_ticker["CCC"]["trade_amount"] < 0 and by_ticker["CCC"]["base"] > 0
    assert abs(sum(proposal.target_weights.values()) - 100) <= 0.05
    assert proposal.constraints["feasible"] is True


def test_sector_cap_and_industry_exclusion_from_profile(portfolio_with_views):
    portfolio = portfolio_with_views
    # Everything is «Tech» except FFF: a 50 % sector cap leaves half of the invested part
    # in cash; the defence screen removes EEE on top of the sector exclusion.
    profile = ProfileService().create_version(
        portfolio.owner,
        {
            **DEMO_ANSWERS,
            "excluded_sectors": ["Tobacco"],
            "excluded_industries": ["defense"],
            "max_position": "0.25",
            "max_sector": "0.50",
        },
    )
    portfolio.profile_version = profile
    portfolio.save()
    service = ProposalService()
    proposal, error = service.create(portfolio, portfolio.owner, tilt_strength=1.0, as_of=AS_OF)
    assert error == ""
    ok, error = service.compute(proposal)
    assert ok, error
    proposal.refresh_from_db()
    weights = proposal.target_weights
    by_ticker = {r["ticker"]: r for r in proposal.reasons}
    assert weights["EEE"] == 0.0 and by_ticker["EEE"]["status"] == "excluded"
    tech = sum(w for t, w in weights.items() if t not in ("FFF", "EEE"))
    assert tech <= 50.0 + 0.05
    assert proposal.metrics["cash_target_pct"] == pytest.approx(100 - tech, abs=0.1)
    assert proposal.constraints["feasible"] is True


def test_apply_plan_and_execution_double_confirmed(api_client, portfolio_with_views, monkeypatch):
    from apps.portfolios.services import ProposalApplyService

    portfolio = portfolio_with_views
    service = ProposalService()
    proposal, _ = service.create(portfolio, portfolio.owner, tilt_strength=1.0, as_of=AS_OF)
    assert service.compute(proposal)[0]
    proposal.refresh_from_db()
    api_client.force_authenticate(portfolio.owner)
    url = reverse("portfolios:proposal-apply", args=[portfolio.id, proposal.id])

    preview = api_client.get(url)
    assert preview.status_code == 200
    plan = preview.data
    assert plan["executable"] is True and plan["plan_hash"]
    sides = [op["side"] for op in plan["operations"]]
    assert sides == sorted(sides, key=lambda s: 0 if s == "sell" else 1)  # sells first
    fff = next(op for op in plan["operations"] if op["ticker"] == "FFF")
    assert fff["side"] == "sell" and fff["closes"] is True and fff["quantity_after"] == "0"
    assert Decimal(plan["cash_after"]) >= 0
    cash_before = portfolio.cash

    # a stale hash (prices changed since the preview) is refused
    refused = api_client.post(url, {"plan_hash": "0" * 64}, format="json")
    assert refused.status_code == 409 and refused.data["code"] == "plan_changed"
    assert portfolio.transactions.filter(import_id__startswith="proposal:").count() == 0

    applied = api_client.post(
        url, {"plan_hash": plan["plan_hash"]}, format="json", HTTP_IDEMPOTENCY_KEY="k1"
    )
    assert applied.status_code == 201, applied.data
    assert applied.data["proposal"]["status"] == "applied"
    assert applied.data["proposal"]["is_active"] is True
    rows = portfolio.transactions.filter(import_id=f"proposal:{proposal.id}")
    assert rows.count() == len(plan["operations"])
    portfolio.refresh_from_db()
    assert portfolio.cash != cash_before
    assert not portfolio.positions.filter(instrument__ticker="FFF").exists()
    # the applied proposal is not reported stale even though the ledger moved
    proposal.refresh_from_db()
    assert ProposalService.is_stale(proposal) is False and proposal.applied_at is not None
    assert proposal.decisions.filter(action="accept").exists()
    # replay with the same idempotency key does not trade twice
    again = api_client.post(
        url, {"plan_hash": plan["plan_hash"]}, format="json", HTTP_IDEMPOTENCY_KEY="k1"
    )
    assert again.status_code == 200 and rows.count() == len(plan["operations"])
    # a second application is blocked
    blocked = ProposalApplyService().plan(proposal)
    assert blocked.blockers[0]["code"] == "already_applied"


def test_recompute_after_applying_finds_nothing_to_trade(portfolio_with_views):
    """Weights are shares of total value: applying a plan must not create a new plan that
    sells the same positions again (the cap-induced cash is part of the target)."""
    from apps.portfolios.services import ProposalApplyService

    portfolio = portfolio_with_views
    profile = ProfileService().create_version(
        portfolio.owner,
        {
            **DEMO_ANSWERS,
            "excluded_sectors": ["Tobacco"],
            "max_position": "0.15",
            "max_sector": "1",
            "min_cash": "0",
        },
    )
    portfolio.profile_version = profile
    portfolio.save()
    service = ProposalService()
    first, _ = service.create(portfolio, portfolio.owner, tilt_strength=1.0, as_of=AS_OF)
    assert service.compute(first)[0]
    first.refresh_from_db()
    # 5 usable positions × 15 % cap → 75 % invested, 25 % cash target
    assert first.metrics["cash_target_pct"] == pytest.approx(25.0, abs=0.1)
    applier = ProposalApplyService()
    plan = applier.plan(first)
    _, error, _ = applier.apply(first, portfolio.owner, plan.plan_hash)
    assert error == ""

    second, _ = service.create(portfolio, portfolio.owner, tilt_strength=1.0, as_of=AS_OF)
    assert service.compute(second)[0]
    second.refresh_from_db()
    again = applier.plan(second)
    assert again.operations == [], [(o.ticker, o.side, o.amount) for o in again.operations]
