from datetime import UTC, date, datetime, timedelta
from decimal import Decimal

import numpy as np
import pytest
from django.urls import reverse

from apps.market.models import PriceBar
from apps.market.tests.factories import InstrumentFactory
from apps.portfolios.services import TransactionService
from apps.portfolios.tests.factories import PortfolioFactory
from apps.users.services import ProfileService
from apps.users.services.compliance_service import ComplianceService
from apps.users.services.outcomes_service import OutcomesService
from apps.users.use_cases.create_demo_user import DEMO_ANSWERS

pytestmark = pytest.mark.django_db


def _prices(instruments, days=420):
    rng = np.random.default_rng(3)
    today = date.today()
    rows = []
    for k, instrument in enumerate(instruments):
        level, day = 100.0, today - timedelta(days=days)
        while day <= today:
            if day.weekday() < 5:
                level *= 1 + rng.normal(0.0004 + 0.0001 * k, 0.01)
                rows.append(
                    PriceBar(
                        instrument=instrument,
                        date=day,
                        close=Decimal(f"{level:.4f}"),
                        source="fmp",
                        retrieved_at=datetime.now(UTC),
                    )
                )
            day += timedelta(days=1)
    PriceBar.objects.bulk_create(rows)


@pytest.fixture
def concentrated_portfolio():
    portfolio = PortfolioFactory()
    profile = ProfileService().create_version(
        portfolio.owner,
        {
            **DEMO_ANSWERS,
            "excluded_industries": ["tobacco"],
            "max_position": "0.15",
            "min_cash": "0.05",
        },
    )
    portfolio.profile_version = profile
    portfolio.save()
    tech = [
        InstrumentFactory(
            ticker=t, sector="Technology", industry="Software - Application", is_tracked=True
        )
        for t in ("AAA", "BBB", "CCC")
    ]
    tobacco = InstrumentFactory(
        ticker="MO", sector="Consumer Defensive", industry="Tobacco", is_tracked=True
    )
    _prices([*tech, tobacco])
    ledger = TransactionService()
    at = datetime.now(UTC) - timedelta(days=400)
    ledger.record(portfolio, kind="deposit", executed_at=at, amount=Decimal("10000"))
    for instrument, qty in ((tech[0], 40), (tech[1], 20), (tech[2], 20), (tobacco, 10)):
        ledger.record(
            portfolio,
            kind="buy",
            executed_at=at,
            instrument=instrument,
            quantity=Decimal(qty),
            price=Decimal("100"),
        )
    portfolio.refresh_from_db()
    return portfolio, profile


def test_compliance_rows_report_breaches_and_no_data(concentrated_portfolio):
    portfolio, profile = concentrated_portfolio
    rows = {r.code: r for r in ComplianceService.rows(portfolio, profile)}
    assert rows["position_cap"].limit == 15.0 and rows["position_cap"].status == "breached"
    assert rows["position_cap"].subject == "AAA"
    assert rows["sector_cap"].subject == "Technology" and rows["sector_cap"].status == "breached"
    assert rows["excluded"].status == "breached" and rows["excluded"].subject == "MO"
    assert rows["min_cash"].limit == 5.0 and rows["min_cash"].status == "ok"  # ≈ 8 % cash
    assert rows["horizon"].status == "no_data"
    assert rows["realised_range"].status in ("ok", "borderline", "breached")
    assert len(ComplianceService.breaches(list(rows.values()))) == 3


def test_compliance_and_outcomes_endpoints(api_client, concentrated_portfolio):
    portfolio, _ = concentrated_portfolio
    api_client.force_authenticate(portfolio.owner)
    response = api_client.get(reverse("users:profile-compliance"), {"portfolio": str(portfolio.id)})
    assert response.status_code == 200, response.data
    statuses = {r["code"]: r["status"] for r in response.data["rows"]}
    assert response.data["breaches"] == 3, statuses
    assert response.data["is_current"] is True
    other = api_client.get(reverse("users:profile-compliance"), {"portfolio": "nope"})
    assert other.status_code == 404

    out = OutcomesService.compute(max_asset_weight=0.5, max_sector_weight=1.0)
    assert out and out["n_windows"] >= 3 and "survivorship" in out["notes"]
    assert out["universe_size"] == 4
    screened = OutcomesService.compute(max_asset_weight=0.5, excluded_industries=["tobacco"])
    assert screened["universe_size"] == 3
    response = api_client.get(reverse("users:profile-outcomes"), {"cap": "0.5"})
    assert response.status_code == 200 and response.data["p10"] <= response.data["p90"]
