"""A living demo portfolio: the shared demo account behaves like an investor who follows
the method — deposits a little cash every day, rebalances on weekdays with the proposal the
method produces, and once a week swaps one company for another (never more than
``MAX_POSITIONS`` holdings). Everything goes through the same services a person uses
(ledger, proposals, decisions, apply), so the demo history is a genuine method history.
"""

from __future__ import annotations

import logging
import random
from dataclasses import dataclass, field
from decimal import Decimal

from django.conf import settings
from django.db.models import Max
from django.utils import timezone
from django.utils.translation import gettext as _

from apps.analysis.models import InvestmentView
from apps.market.models import Instrument, InstrumentQuote
from apps.portfolios.models import Decision, Portfolio, ProposalVersion, Transaction
from apps.portfolios.services.apply_service import ProposalApplyService
from apps.portfolios.services.proposal_service import ProposalService
from apps.portfolios.services.transaction_service import TransactionService
from apps.users.models import User

logger = logging.getLogger(__name__)

MAX_POSITIONS = 10
DEPOSIT_MIN, DEPOSIT_MAX, DEPOSIT_STEP = 100, 200, 10
CANDIDATES = 5  # the swap picks randomly among the strongest fresh signals


@dataclass(slots=True)
class ActivityResult:
    action: str
    ok: bool
    detail: str = ""
    data: dict = field(default_factory=dict)


class DemoActivityService:
    def __init__(self, rng: random.Random | None = None) -> None:
        self.rng = rng or random.SystemRandom()

    # --- demo account lookup ------------------------------------------------------

    @staticmethod
    def demo_portfolio() -> tuple[User, Portfolio] | None:
        user = User.objects.filter(email__iexact=settings.DEMO_ACCOUNT_EMAIL).first()
        if user is None:
            return None
        portfolio = user.portfolios.order_by("created_at").first()
        return (user, portfolio) if portfolio is not None else None

    # --- daily deposit --------------------------------------------------------------

    def deposit(self, portfolio: Portfolio) -> ActivityResult:
        """Top up cash by 100–200 $ in steps of 10 $, like a monthly saver would."""
        steps = self.rng.randint(DEPOSIT_MIN // DEPOSIT_STEP, DEPOSIT_MAX // DEPOSIT_STEP)
        amount = Decimal(steps * DEPOSIT_STEP)
        row, error = TransactionService().record(
            portfolio,
            kind=Transaction.Kind.DEPOSIT,
            executed_at=timezone.now(),
            amount=amount,
            note=_("Demo: regular contribution"),
        )
        if row is None:
            return ActivityResult("deposit", False, error)
        return ActivityResult("deposit", True, data={"amount": str(amount)})

    # --- rebalance with the method ------------------------------------------------

    def rebalance(
        self,
        user: User,
        portfolio: Portfolio,
        *,
        extra_tickers: list[str] | None = None,
        drop_tickers: list[str] | None = None,
    ) -> ActivityResult:
        """Compute a proposal, accept it and apply the plan — the full method loop."""
        service = ProposalService()
        proposal, error = service.create(
            portfolio, user, extra_tickers=extra_tickers, drop_tickers=drop_tickers
        )
        if proposal is None:
            return ActivityResult("rebalance", False, error)
        ok, error = service.compute(proposal)
        if not ok:
            return ActivityResult("rebalance", False, error, {"proposal": str(proposal.id)})
        proposal.refresh_from_db()
        if not proposal.constraints.get("feasible", False):
            return ActivityResult(
                "rebalance", False, "infeasible under the profile", {"proposal": str(proposal.id)}
            )
        decision, error = service.decide(
            proposal, user, Decision.Action.ACCEPT, reason=_("Demo: scheduled rebalance")
        )
        if decision is None:
            return ActivityResult("rebalance", False, error, {"proposal": str(proposal.id)})
        applier = ProposalApplyService()
        plan = applier.plan(proposal)
        if not plan.operations:
            return ActivityResult(
                "rebalance", True, "nothing to trade", {"proposal": str(proposal.id)}
            )
        applied, error, code = applier.apply(proposal, user, plan.plan_hash)
        if code:
            return ActivityResult(
                "rebalance", False, f"{code}: {error}", {"proposal": str(proposal.id)}
            )
        return ActivityResult(
            "rebalance",
            True,
            data={
                "proposal": str(proposal.id),
                "operations": len(applied.operations) if applied else 0,
                "extra": extra_tickers or [],
                "drop": drop_tickers or [],
            },
        )

    # --- weekly swap ----------------------------------------------------------------

    def pick_swap(self, portfolio: Portfolio) -> tuple[str, str] | None:
        """(ticker to add, ticker to drop): a random pick among the strongest fresh signals
        outside the portfolio, and the weakest signal inside it."""
        held = {p.instrument.ticker: p for p in portfolio.positions.select_related("instrument")}
        if not held:
            return None
        latest = (
            InvestmentView.objects.filter(instrument__is_tracked=True)
            .values("instrument__ticker")
            .annotate(at=Max("available_at"))
        )
        latest_at = {r["instrument__ticker"]: r["at"] for r in latest}
        signal: dict[str, int] = {}
        for view in InvestmentView.objects.filter(
            instrument__ticker__in=list(latest_at), available_at__lte=timezone.now()
        ).select_related("instrument"):
            t = view.instrument.ticker
            if view.available_at == latest_at[t]:
                signal[t] = view.view_bps
        quoted = set(
            InstrumentQuote.objects.filter(price__isnull=False).values_list(
                "instrument__ticker", flat=True
            )
        )
        excluded = (
            set(portfolio.profile_version.excluded_tickers) if portfolio.profile_version else set()
        )
        candidates = [
            t
            for t in Instrument.objects.filter(is_tracked=True, is_etf=False).values_list(
                "ticker", flat=True
            )
            if t not in held and t in signal and t in quoted and t not in excluded
        ]
        if not candidates:
            return None
        candidates.sort(key=lambda t: signal[t], reverse=True)
        add = self.rng.choice(candidates[:CANDIDATES])
        drop = min(held, key=lambda t: signal.get(t, 0))
        return add, drop

    def rotate(self, user: User, portfolio: Portfolio) -> ActivityResult:
        """Swap one company for another and rebalance; never more than MAX_POSITIONS."""
        swap = self.pick_swap(portfolio)
        if swap is None:
            return ActivityResult("rotate", False, "no candidate to add")
        add, drop = swap
        drops = [drop]
        # keep the holding count within the limit even if positions were added elsewhere
        held = list(portfolio.positions.values_list("instrument__ticker", flat=True))
        while len(held) - len(drops) + 1 > MAX_POSITIONS:
            drops.append(next(t for t in held if t not in drops))
        result = self.rebalance(user, portfolio, extra_tickers=[add], drop_tickers=drops)
        result.action = "rotate"
        return result


def summarize(results: list[ActivityResult]) -> dict:
    return {r.action: {"ok": r.ok, "detail": r.detail, **r.data} for r in results}


__all__ = ["ActivityResult", "DemoActivityService", "ProposalVersion", "summarize"]
