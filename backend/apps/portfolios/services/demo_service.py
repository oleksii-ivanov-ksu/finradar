"""Seed the demo portfolio from the prototype (8 large caps, moderate profile)."""

import json
from datetime import UTC, datetime
from decimal import Decimal
from pathlib import Path

from django.conf import settings

from apps.market.models import Instrument
from apps.market.tasks import activate_instrument
from apps.portfolios.models import Portfolio, Transaction
from apps.portfolios.services.portfolio_service import PortfolioService
from apps.portfolios.services.transaction_service import TransactionService
from apps.users.models import InvestorProfileVersion, User

DEMO_FILE = Path(settings.BASE_DIR) / "config" / "data" / "demo_portfolio.json"


class DemoPortfolioService:
    def create_for(self, user: User, profile: InvestorProfileVersion | None) -> Portfolio:
        spec = json.loads(DEMO_FILE.read_text(encoding="utf-8"))
        portfolio = PortfolioService().create(
            user,
            name=spec["name"],
            kind=Portfolio.Kind.DEMO,
            profile_version=profile,
            description=spec.get("description", ""),
        )
        ledger = TransactionService()
        when = datetime.fromisoformat(spec["deposit_date"]).replace(tzinfo=UTC)
        ledger.record(
            portfolio,
            kind=Transaction.Kind.DEPOSIT,
            executed_at=when,
            amount=Decimal(str(spec["deposit"])),
            note="Стартовий капітал",
        )
        for row in spec["positions"]:
            instrument = Instrument.objects.filter(ticker=row["ticker"]).first()
            if instrument is None:
                continue
            ledger.record(
                portfolio,
                kind=Transaction.Kind.BUY,
                executed_at=datetime.fromisoformat(row["date"]).replace(tzinfo=UTC),
                instrument=instrument,
                quantity=Decimal(str(row["quantity"])),
                price=Decimal(str(row["price"])),
                note="Демо-позиція",
            )
            if not instrument.is_tracked:
                activate_instrument.delay(str(instrument.id))
        return portfolio
