"""Turn an accepted proposal into a batch of demo-ledger operations — after a double confirmation.

``plan()`` prices the move from today's holdings to the proposal's target weights (shares of
the whole portfolio, cash included) at the last available closes and returns
an ordered batch: sells first, then buys. ``apply()`` re-builds the plan, refuses if it
differs from what the person confirmed (``plan_hash``), records every row through
``TransactionService`` inside one transaction, marks the proposal applied and makes it the
portfolio's target. Demo mode: last closes are not execution prices, shares are fractional.
"""

import hashlib
import json
from dataclasses import asdict, dataclass, field, replace
from datetime import date
from decimal import ROUND_DOWN, ROUND_HALF_UP, Decimal
from typing import Any

from django.db import transaction
from django.utils import timezone
from django.utils.translation import gettext as _

from apps.market.models import Instrument
from apps.portfolios.models import Decision, Portfolio, ProposalVersion, Transaction
from apps.portfolios.services.transaction_service import TransactionService
from apps.portfolios.services.valuation_service import ValuationService

MIN_TRADE_AMOUNT = Decimal("25")
SHARE_PLACES = Decimal("0.0001")
TWO = Decimal("0.01")


@dataclass(frozen=True, slots=True)
class PlannedOperation:
    ticker: str
    name: str
    side: str  # buy | sell
    quantity: str
    price: str
    price_date: str
    amount: str  # cash effect, negative for buys
    quantity_before: str
    quantity_after: str
    weight_before_pct: float
    weight_after_pct: float
    opens: bool = False
    closes: bool = False


@dataclass(frozen=True, slots=True)
class ApplyPlan:
    proposal_id: str
    plan_hash: str
    operations: list[PlannedOperation]
    cash_before: str
    cash_after: str
    sell_total: str
    buy_total: str
    invested_value: str
    price_dates: list[str]
    blockers: list[dict[str, str]] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)

    @property
    def executable(self) -> bool:
        return not self.blockers and bool(self.operations)

    def as_dict(self) -> dict[str, Any]:
        data = asdict(self)
        data["executable"] = self.executable
        data["counts"] = {
            "sell": sum(1 for o in self.operations if o.side == "sell"),
            "buy": sum(1 for o in self.operations if o.side == "buy"),
            "opens": sum(1 for o in self.operations if o.opens),
            "closes": sum(1 for o in self.operations if o.closes),
        }
        return data


def _hash(operations: list[PlannedOperation]) -> str:
    canonical = json.dumps(
        [[o.ticker, o.side, o.quantity, o.price] for o in operations], separators=(",", ":")
    )
    return hashlib.sha256(canonical.encode()).hexdigest()


def _trim_buys(ops: list[PlannedOperation], shortfall: Decimal) -> list[PlannedOperation]:
    """Reduce buys (largest first) by ``shortfall`` so the plan fits the available cash."""
    trimmed: list[PlannedOperation] = []
    for op in sorted(ops, key=lambda o: Decimal(o.amount)):  # buys are negative: largest first
        if op.side != "buy" or shortfall <= 0:
            trimmed.append(op)
            continue
        amount, price = -Decimal(op.amount), Decimal(op.price)
        cut = min(shortfall, amount)
        quantity = ((amount - cut) / price).quantize(SHARE_PLACES, rounding=ROUND_DOWN)
        new_amount = (quantity * price).quantize(TWO)
        shortfall -= amount - new_amount
        if quantity <= 0:
            continue
        qty_before = Decimal(op.quantity_before)
        trimmed.append(
            replace(
                op,
                quantity=str(quantity.normalize()),
                amount=str(-new_amount),
                quantity_after=str((qty_before + quantity).normalize()),
            )
        )
    trimmed.sort(key=lambda o: (0 if o.side == "sell" else 1, o.ticker))
    return trimmed


class ProposalApplyService:
    def plan(self, proposal: ProposalVersion) -> ApplyPlan:
        portfolio = Portfolio.objects.get(pk=proposal.portfolio_id)
        blockers: list[dict[str, str]] = []
        if proposal.applied_at is not None:
            blockers.append(
                {"code": "already_applied", "message": _("This plan was already applied.")}
            )
        if proposal.status != ProposalVersion.Status.READY:
            blockers.append(
                {"code": "not_ready", "message": _("Only a ready proposal can be applied.")}
            )
        if not proposal.constraints.get("feasible", False):
            blockers.append(
                {
                    "code": "infeasible",
                    "message": _("The proposal violates the profile constraints."),
                }
            )

        valuation = ValuationService().valuate(portfolio)
        held = {p.ticker: p for p in valuation.positions}
        # Target weights are shares of the whole portfolio (positions + cash).
        invested = (
            Decimal(str(valuation.market_value)) if valuation.market_value else Decimal("0")
        ) + Decimal(str(valuation.cash))
        targets = {t: Decimal(str(w)) for t, w in (proposal.target_weights or {}).items()}
        tickers = sorted(set(held) | {t for t, w in targets.items() if w > 0})
        instruments = {i.ticker: i for i in Instrument.objects.filter(ticker__in=tickers)}
        # Prices for tickers not held yet come from their latest bar.
        missing_ids = [instruments[t].id for t in tickers if t not in held and t in instruments]
        extra_bars = ValuationService.last_bars(missing_ids, date.today()) if missing_ids else {}

        ops: list[PlannedOperation] = []
        price_dates: set[str] = set()
        for ticker in tickers:
            instrument = instruments.get(ticker)
            if instrument is None:
                blockers.append({"code": "unknown_ticker", "message": ticker})
                continue
            position = held.get(ticker)
            if position is not None:
                price, price_date = position.price, position.price_date
                qty_before = Decimal(position.quantity)
                value_before = Decimal(str(position.value)) if position.value is not None else None
            else:
                bar = extra_bars.get(str(instrument.id), (None, None))[0]
                price, price_date = (bar.close, bar.date) if bar else (None, None)
                qty_before, value_before = Decimal("0"), Decimal("0")
            target_value = (targets.get(ticker, Decimal("0")) / 100 * invested).quantize(TWO)
            if value_before is None or price is None or price <= 0:
                if target_value != (value_before or Decimal("0")):
                    blockers.append({"code": "no_price", "message": ticker})
                continue
            diff = target_value - value_before
            if abs(diff) < MIN_TRADE_AMOUNT:
                continue
            side = "buy" if diff > 0 else "sell"
            quantity = (abs(diff) / price).quantize(SHARE_PLACES, rounding=ROUND_HALF_UP)
            closes = side == "sell" and targets.get(ticker, Decimal("0")) == 0
            if closes:
                quantity = qty_before  # sell everything, never leave dust
            elif side == "sell" and quantity > qty_before:
                quantity = qty_before
            if quantity <= 0:
                continue
            amount = (quantity * price).quantize(TWO)
            qty_after = qty_before + quantity if side == "buy" else qty_before - quantity
            price_dates.add(price_date.isoformat() if price_date else "")
            ops.append(
                PlannedOperation(
                    ticker=ticker,
                    name=instrument.name,
                    side=side,
                    quantity=str(quantity.normalize()),
                    price=str(price.quantize(TWO)),
                    price_date=price_date.isoformat() if price_date else "",
                    amount=str(-amount if side == "buy" else amount),
                    quantity_before=str(qty_before.normalize()),
                    quantity_after=str(qty_after.normalize()),
                    weight_before_pct=round(float(value_before / invested * 100), 2)
                    if invested
                    else 0.0,
                    weight_after_pct=round(float(targets.get(ticker, Decimal("0"))), 2),
                    opens=qty_before == 0,
                    closes=closes,
                )
            )
        ops.sort(key=lambda o: (0 if o.side == "sell" else 1, o.ticker))
        sell_total = sum((Decimal(o.amount) for o in ops if o.side == "sell"), Decimal("0"))
        buy_total = sum((-Decimal(o.amount) for o in ops if o.side == "buy"), Decimal("0"))
        cash_after = (portfolio.cash + sell_total - buy_total).quantize(TWO)
        if cash_after < 0 and -cash_after <= MIN_TRADE_AMOUNT:
            # Rounding and skipped dust sells can leave the buys a few cents or dollars
            # over the cash; trim the largest buys rather than block the whole plan.
            ops = _trim_buys(ops, -cash_after)
            buy_total = sum((-Decimal(o.amount) for o in ops if o.side == "buy"), Decimal("0"))
            cash_after = (portfolio.cash + sell_total - buy_total).quantize(TWO)
        if cash_after < 0:
            blockers.append(
                {
                    "code": "insufficient_cash",
                    "message": _("The buys exceed the cash available after the sells by %(gap)s.")
                    % {"gap": f"{-cash_after:.2f}"},
                }
            )
        notes = ["last_close_prices", "fractional_shares", "append_only", "sells_first"]
        if not ops and not blockers:
            notes.append("nothing_to_trade")
        return ApplyPlan(
            proposal_id=str(proposal.id),
            plan_hash=_hash(ops),
            operations=ops,
            cash_before=str(portfolio.cash),
            cash_after=str(cash_after),
            sell_total=str(sell_total.quantize(TWO)),
            buy_total=str(buy_total.quantize(TWO)),
            invested_value=str(invested.quantize(TWO)),
            price_dates=sorted(d for d in price_dates if d),
            blockers=blockers,
            notes=notes,
        )

    @transaction.atomic
    def apply(
        self, proposal: ProposalVersion, user, plan_hash: str
    ) -> tuple[ApplyPlan | None, str, str]:
        """Execute the confirmed batch. Returns ``(plan, error, code)``."""
        proposal = ProposalVersion.objects.select_for_update().get(pk=proposal.pk)
        plan = self.plan(proposal)
        if plan.blockers:
            return plan, plan.blockers[0]["message"], plan.blockers[0]["code"]
        if not plan.operations:
            return (
                plan,
                _("Nothing to trade: the portfolio already matches the plan."),
                "nothing_to_trade",
            )
        if plan.plan_hash != plan_hash:
            return (
                plan,
                _("Prices or holdings changed since the preview — review the plan again."),
                "plan_changed",
            )
        portfolio = Portfolio.objects.get(pk=proposal.portfolio_id)
        import_id = f"proposal:{proposal.id}"[:64]
        ledger = TransactionService()
        now = timezone.now()
        instruments = {
            i.ticker: i
            for i in Instrument.objects.filter(ticker__in=[o.ticker for o in plan.operations])
        }
        for op in plan.operations:
            quantity, price = Decimal(op.quantity), Decimal(op.price)
            if op.side == "buy":
                # The plan rounds amounts to cents; trim the last cents of a buy so exact
                # ledger costs never overdraw the cash left after the sells.
                portfolio.refresh_from_db()
                if quantity * price > portfolio.cash:
                    quantity = (portfolio.cash / price).quantize(SHARE_PLACES, rounding=ROUND_DOWN)
                    if quantity <= 0:
                        continue
            row, error = ledger.record(
                portfolio,
                kind=Transaction.Kind.BUY if op.side == "buy" else Transaction.Kind.SELL,
                executed_at=now,
                instrument=instruments[op.ticker],
                quantity=quantity,
                price=price,
                note=_("Rebalance plan %(id)s") % {"id": str(proposal.id)[:8]},
                import_id=import_id,
            )
            if row is None:
                transaction.set_rollback(True)
                return plan, error, "ledger_error"
        portfolio.refresh_from_db()
        portfolio.active_proposal = proposal
        portfolio.save(update_fields=["active_proposal", "updated_at"])
        proposal.applied_at = now
        proposal.applied_import_id = import_id
        proposal.applied_summary = {
            "operations": len(plan.operations),
            "sell_total": plan.sell_total,
            "buy_total": plan.buy_total,
            "cash_before": plan.cash_before,
            "cash_after": str(portfolio.cash),
        }
        proposal.save(
            update_fields=["applied_at", "applied_import_id", "applied_summary", "updated_at"]
        )
        if not proposal.decisions.filter(action=Decision.Action.ACCEPT).exists():
            Decision.objects.create(
                proposal=proposal,
                user=user,
                action=Decision.Action.ACCEPT,
                reason=_("Applied as %(n)d ledger operations.") % {"n": len(plan.operations)},
            )
        return plan, "", ""
