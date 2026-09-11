from datetime import UTC, date, datetime
from decimal import Decimal

import pytest

from apps.market.tests.factories import InstrumentFactory, PriceBarFactory
from apps.portfolios.services import TransactionService, ValuationService
from apps.portfolios.tests.factories import PortfolioFactory

pytestmark = pytest.mark.django_db
AT = datetime(2026, 9, 1, 15, tzinfo=UTC)


def test_ledger_updates_cash_and_positions_with_average_cost():
    portfolio = PortfolioFactory()
    nvda = InstrumentFactory(ticker="NVDA")
    ledger = TransactionService()
    assert ledger.record(
        portfolio,
        kind="buy",
        executed_at=AT,
        instrument=nvda,
        quantity=Decimal("1"),
        price=Decimal("10"),
    )[1].startswith("Недостатньо")
    ledger.record(portfolio, kind="deposit", executed_at=AT, amount=Decimal("1000"))
    ledger.record(
        portfolio,
        kind="buy",
        executed_at=AT,
        instrument=nvda,
        quantity=Decimal("10"),
        price=Decimal("10"),
        fee=Decimal("1"),
    )
    ledger.record(
        portfolio,
        kind="buy",
        executed_at=AT,
        instrument=nvda,
        quantity=Decimal("10"),
        price=Decimal("20"),
    )
    portfolio.refresh_from_db()
    position = portfolio.positions.get()
    assert (
        position.quantity == 20
        and position.avg_cost == Decimal("15")
        and portfolio.cash == Decimal("699")
    )

    row, error = ledger.record(
        portfolio,
        kind="sell",
        executed_at=AT,
        instrument=nvda,
        quantity=Decimal("25"),
        price=Decimal("30"),
    )
    assert row is None and "продати більше неможливо" in error
    ledger.record(
        portfolio,
        kind="sell",
        executed_at=AT,
        instrument=nvda,
        quantity=Decimal("20"),
        price=Decimal("30"),
    )
    portfolio.refresh_from_db()
    assert portfolio.positions.count() == 0 and portfolio.cash == Decimal("1299")
    assert portfolio.transactions.first().cash_after == Decimal("1299")


def test_valuation_marks_missing_prices_as_incomplete():
    portfolio = PortfolioFactory()
    a, b = (
        InstrumentFactory(ticker="AAA", sector="Tech"),
        InstrumentFactory(ticker="BBB", sector="Energy"),
    )
    ledger = TransactionService()
    ledger.record(portfolio, kind="deposit", executed_at=AT, amount=Decimal("1000"))
    ledger.record(
        portfolio,
        kind="buy",
        executed_at=AT,
        instrument=a,
        quantity=Decimal("10"),
        price=Decimal("10"),
    )
    ledger.record(
        portfolio,
        kind="buy",
        executed_at=AT,
        instrument=b,
        quantity=Decimal("5"),
        price=Decimal("20"),
    )
    PriceBarFactory(instrument=a, date=date(2026, 9, 1), close=Decimal("12"))
    PriceBarFactory(instrument=a, date=date(2026, 9, 2), close=Decimal("15"))
    portfolio.refresh_from_db()

    valuation = ValuationService().valuate(portfolio, date(2026, 9, 2))
    assert not valuation.complete and valuation.missing == ["BBB"]
    aaa = next(p for p in valuation.positions if p.ticker == "AAA")
    assert aaa.value == Decimal("150") and aaa.pnl == Decimal("50") and aaa.day_change_pct == 25.0
    assert valuation.total_value == Decimal("950")  # 150 + 800 cash; BBB unknown, not zero
    assert valuation.by_sector == {"Tech": pytest.approx(15.789, abs=0.01)}


def test_value_series_reconstructs_holdings_over_time():
    portfolio = PortfolioFactory()
    a = InstrumentFactory(ticker="AAA")
    ledger = TransactionService()
    ledger.record(
        portfolio,
        kind="deposit",
        executed_at=datetime(2026, 9, 1, tzinfo=UTC),
        amount=Decimal("100"),
    )
    ledger.record(
        portfolio,
        kind="buy",
        executed_at=datetime(2026, 9, 2, tzinfo=UTC),
        instrument=a,
        quantity=Decimal("5"),
        price=Decimal("10"),
    )
    for day, close in ((1, "10"), (2, "10"), (3, "12")):
        PriceBarFactory(instrument=a, date=date(2026, 9, day), close=Decimal(close))
    series = ValuationService.value_series(portfolio, date(2026, 9, 1), date(2026, 9, 3))
    assert [(s["date"], s["value"]) for s in series] == [
        ("2026-09-01", 100.0),
        ("2026-09-02", 100.0),
        ("2026-09-03", 110.0),
    ]
