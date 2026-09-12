"""Append-only ledger with cash and position bookkeeping."""

from datetime import datetime
from decimal import Decimal

from django.db import transaction
from django.utils.translation import gettext as _

from apps.market.models import Instrument
from apps.portfolios.models import Portfolio, Position, Transaction

TWO_PLACES = Decimal("0.01")
_NEEDS_INSTRUMENT = {Transaction.Kind.BUY, Transaction.Kind.SELL, Transaction.Kind.DIVIDEND}
_NEEDS_QTY_PRICE = {Transaction.Kind.BUY, Transaction.Kind.SELL}


class TransactionService:
    def validate(
        self,
        portfolio: Portfolio,
        kind: str,
        instrument: Instrument | None,
        quantity: Decimal,
        price: Decimal,
        amount: Decimal | None,
    ) -> tuple[bool, str]:
        if kind in _NEEDS_INSTRUMENT and instrument is None:
            return False, _("Choose an asset.")
        if kind in _NEEDS_QTY_PRICE and (quantity <= 0 or price <= 0):
            return False, _("Quantity and price must be greater than zero.")
        if kind not in _NEEDS_QTY_PRICE and (amount is None or amount <= 0):
            return False, _("Enter an amount greater than zero.")
        if kind == Transaction.Kind.SELL:
            position = portfolio.positions.filter(instrument=instrument).first()
            held = position.quantity if position else Decimal("0")
            if quantity > held:
                return (
                    False,
                    _("Only %(held)s %(ticker)s in the portfolio — cannot sell more.")
                    % {"held": held.normalize(), "ticker": instrument.ticker},
                )
        if kind in (Transaction.Kind.BUY, Transaction.Kind.WITHDRAWAL, Transaction.Kind.FEE):
            needed = (quantity * price) if kind == Transaction.Kind.BUY else amount
            if needed > portfolio.cash:
                return False, _("Insufficient funds: %(cash)s %(ccy)s available.") % {
                    "cash": portfolio.cash,
                    "ccy": portfolio.currency,
                }
        return True, ""

    @transaction.atomic
    def record(
        self,
        portfolio: Portfolio,
        *,
        kind: str,
        executed_at: datetime,
        instrument: Instrument | None = None,
        quantity: Decimal = Decimal("0"),
        price: Decimal = Decimal("0"),
        amount: Decimal | None = None,
        fee: Decimal = Decimal("0"),
        note: str = "",
        import_id: str = "",
    ) -> tuple[Transaction | None, str]:
        """Validate, apply to cash/positions, and append the ledger row."""
        portfolio = Portfolio.objects.select_for_update().get(pk=portfolio.pk)
        ok, error = self.validate(portfolio, kind, instrument, quantity, price, amount)
        if not ok:
            return None, error

        cash_effect = self._cash_effect(kind, quantity, price, amount, fee)
        portfolio.cash = (portfolio.cash + cash_effect).quantize(TWO_PLACES)
        portfolio.save(update_fields=["cash", "updated_at"])
        if kind in _NEEDS_QTY_PRICE:
            self._apply_to_position(portfolio, instrument, kind, quantity, price)

        row = Transaction.objects.create(
            portfolio=portfolio,
            kind=kind,
            instrument=instrument,
            quantity=quantity,
            price=price,
            amount=cash_effect,
            fee=fee,
            cash_after=portfolio.cash,
            executed_at=executed_at,
            note=note,
            import_id=import_id,
        )
        return row, ""

    @staticmethod
    def _cash_effect(
        kind: str, quantity: Decimal, price: Decimal, amount: Decimal | None, fee: Decimal
    ) -> Decimal:
        if kind == Transaction.Kind.BUY:
            return -(quantity * price + fee)
        if kind == Transaction.Kind.SELL:
            return quantity * price - fee
        if kind in (Transaction.Kind.DEPOSIT, Transaction.Kind.DIVIDEND):
            return amount - fee
        return -(amount + fee)  # withdrawal, fee

    @staticmethod
    def _apply_to_position(
        portfolio: Portfolio, instrument: Instrument, kind: str, quantity: Decimal, price: Decimal
    ) -> None:
        position, _ = Position.objects.select_for_update().get_or_create(
            portfolio=portfolio, instrument=instrument
        )
        if kind == Transaction.Kind.BUY:
            total_cost = position.quantity * position.avg_cost + quantity * price
            position.quantity += quantity
            position.avg_cost = (total_cost / position.quantity).quantize(Decimal("0.0001"))
            position.save()
            return
        position.quantity -= quantity
        if position.quantity <= 0:
            position.delete()
        else:
            position.save()
