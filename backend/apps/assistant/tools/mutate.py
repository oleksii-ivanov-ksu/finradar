"""Action tools: ``propose_*`` prepares a preview, ``execute`` runs after confirmation.

``prepare`` never writes to the portfolio: it validates the arguments against the real
services (dry run) and returns what the confirmation card shows. ``execute`` is the same
deterministic service call the interface makes — the model's output never reaches it.
"""

from datetime import date, datetime
from decimal import Decimal
from typing import Any, Literal
from uuid import UUID

from django.utils import timezone
from pydantic import Field, field_validator

from apps.assistant import blocks as bb
from apps.assistant.tools.base import (
    TICKER_PATTERN,
    Execution,
    MoneyScope,
    Preview,
    ToolArgs,
    ToolContext,
    ToolError,
    ToolKind,
    ToolResult,
    ToolSpec,
    money,
    pct,
    sanitize_for_model,
)
from apps.market.services import InstrumentService, PriceService
from apps.market.tasks import activate_instrument
from apps.portfolios.models import Portfolio, ProposalVersion
from apps.portfolios.services import PortfolioService, ProposalService, TransactionService
from apps.portfolios.tasks import compute_proposal
from apps.users.services import ProfileService
from core.cache import bump

TILT_LABELS = {"off": 0.0, "cautious": 0.5, "moderate": 1.0, "decisive": 2.0}
CASH_MOVE_HIGH_RISK = 0.25  # share of cash moved by one operation that needs an extra ack
Kind = Literal["buy", "sell", "dividend", "deposit", "withdrawal", "fee"]


def _upper(value):
    if isinstance(value, list):
        return [str(v).upper().strip() for v in value]
    return value.upper().strip() if isinstance(value, str) else value


def _num(value: Any) -> Decimal | None:
    return None if value is None else Decimal(str(value))


def _cash_effect(
    kind: str, quantity: Decimal, price: Decimal, amount: Decimal | None, fee: Decimal
):
    """Mirror of the ledger's cash arithmetic (see ``TransactionService``), preview only."""
    amount = amount or Decimal("0")
    if kind == "buy":
        return -(quantity * price + fee)
    if kind == "sell":
        return quantity * price - fee
    if kind in ("deposit", "dividend"):
        return amount - fee
    return -(amount + fee)


def _proposal_summary_blocks(proposal: ProposalVersion, portfolio: Portfolio, cap_pct=None):
    blocks = [bb.proposal_summary(proposal, portfolio, "propose_compute_proposal")]
    if proposal.status in ("ready", "stale") and proposal.reasons:
        blocks.append(bb.metrics_compare(proposal, cap_pct, "propose_compute_proposal"))
        blocks.append(bb.weights_table(proposal, "propose_compute_proposal"))
    return blocks


# --- W1: propose_add_operation ----------------------------------------------------------------


class AddOperationArgs(ToolArgs):
    kind: Kind
    ticker: str | None = Field(default=None, pattern=TICKER_PATTERN)
    quantity: float | None = Field(default=None, gt=0)
    price: float | None = Field(default=None, gt=0)
    amount: float | None = Field(default=None, gt=0)
    fee: float = Field(default=0, ge=0)
    executed_at: datetime | None = None
    note: str | None = Field(default=None, max_length=300)
    price_source: Literal["user", "last_close"] = "user"

    _norm = field_validator("ticker", mode="before")(_upper)


def _resolve_price(ctx: ToolContext, args: AddOperationArgs, instrument) -> tuple[Decimal, dict]:
    if args.price is not None:
        return _num(args.price), {"price_source": "user"}
    if args.price_source != "last_close":
        raise ToolError(
            "price_required",
            "The person must state the price, or ask to use the last close explicitly.",
        )
    upto = (args.executed_at or timezone.now()).date()
    bar = PriceService.bars(instrument, end=upto).last()
    if bar is None:
        raise ToolError("no_price", f"No close price for {instrument.ticker} on or before {upto}.")
    return bar.close, {"price_source": "last_close", "price_date": bar.date.isoformat()}


def prepare_add_operation(ctx: ToolContext, args: AddOperationArgs) -> Preview:
    portfolio = ctx.require_portfolio()
    if ctx.as_of:
        raise ToolError(
            "historical_mode", "Operations cannot be recorded in a historical snapshot."
        )
    instrument = None
    price = Decimal("0")
    price_meta: dict[str, Any] = {}
    quantity = _num(args.quantity) or Decimal("0")
    amount = _num(args.amount)
    fee = _num(args.fee) or Decimal("0")
    if args.kind not in ("buy", "sell", "dividend"):
        args = args.model_copy(update={"ticker": None})  # cash operations have no instrument
    if args.kind in ("buy", "sell", "dividend"):
        if not args.ticker:
            raise ToolError("ticker_required", "This kind of operation needs a ticker.")
        instrument = InstrumentService.get_by_ticker(args.ticker)
        if instrument is None:
            raise ToolError("unknown_ticker", f"{args.ticker} is not in the system's universe.")
    if args.kind in ("buy", "sell"):
        if args.quantity is None:
            raise ToolError("quantity_required", "The person must state the quantity.")
        price, price_meta = _resolve_price(ctx, args, instrument)
    ok, error = TransactionService().validate(
        portfolio, args.kind, instrument, quantity, price, amount
    )
    if not ok:
        raise ToolError("invalid_operation", error)
    effect = _cash_effect(args.kind, quantity, price, amount, fee)
    cash_before = Decimal(portfolio.cash)
    position_after = None
    closes_position = False
    if instrument is not None and args.kind in ("buy", "sell"):
        held = portfolio.positions.filter(instrument=instrument).first()
        held_qty = Decimal(held.quantity) if held else Decimal("0")
        new_qty = held_qty + quantity if args.kind == "buy" else held_qty - quantity
        closes_position = args.kind == "sell" and new_qty <= 0
        position_after = {"quantity": float(new_qty), "held_before": float(held_qty)}
    moved = abs(effect) / cash_before if cash_before > 0 else Decimal("1")
    risk = (
        "high"
        if closes_position or (args.kind != "sell" and moved > CASH_MOVE_HIGH_RISK)
        else "low"
    )
    normalized = {
        "kind": args.kind,
        "ticker": args.ticker,
        "quantity": float(quantity) if args.kind in ("buy", "sell") else None,
        "price": float(price) if args.kind in ("buy", "sell") else None,
        "amount": float(amount) if amount is not None else None,
        "fee": float(fee),
        "executed_at": (args.executed_at or timezone.now()).isoformat(),
        "note": sanitize_for_model(args.note, 300) or "",
        **price_meta,
    }
    params = [{"key": "kind", "value_code": args.kind, "display": "enum"}]
    if args.ticker:
        params.append({"key": "ticker", "value": args.ticker, "display": "ticker"})
    if normalized["quantity"] is not None:
        params.append({"key": "quantity", "value": normalized["quantity"], "display": "number"})
    if normalized["price"] is not None:
        params.append(
            {
                "key": "price",
                "value": normalized["price"],
                "display": "money",
                "note_code": "last_close"
                if price_meta.get("price_source") == "last_close"
                else None,
                "note_params": {"date": price_meta.get("price_date")},
            }
        )
    if normalized["amount"] is not None:
        params.append({"key": "amount", "value": normalized["amount"], "display": "money"})
    if float(fee):
        params.append({"key": "fee", "value": float(fee), "display": "money"})
    params.append({"key": "executed_at", "value": normalized["executed_at"], "display": "datetime"})
    preview = {
        "cash_before": money(cash_before),
        "cash_after": money(cash_before + effect),
        "position_after": position_after,
        "closes_position": closes_position,
        "demo_ledger": True,
    }
    return Preview(
        title_key="sofia.actions.operation.title",
        params=params,
        preview=preview,
        risk=risk,
        for_model={"normalized": normalized, "preview": preview, "risk": risk},
    )


def execute_add_operation(
    ctx: ToolContext, args: AddOperationArgs, stored: dict[str, Any]
) -> Execution:
    portfolio = ctx.require_portfolio()
    instrument = InstrumentService.get_by_ticker(stored["ticker"]) if stored.get("ticker") else None
    cash_before = Decimal(portfolio.cash)
    row, error = TransactionService().record(
        portfolio,
        kind=stored["kind"],
        executed_at=datetime.fromisoformat(stored["executed_at"]),
        instrument=instrument,
        quantity=_num(stored.get("quantity")) or Decimal("0"),
        price=_num(stored.get("price")) or Decimal("0"),
        amount=_num(stored.get("amount")),
        fee=_num(stored.get("fee")) or Decimal("0"),
        note=stored.get("note") or "",
    )
    if row is None:
        return Execution("failed", {}, error=error)
    bump(f"portfolio:{portfolio.id}")
    if instrument is not None and not instrument.is_tracked:
        activate_instrument.delay(str(instrument.id))
    portfolio.refresh_from_db(fields=["cash"])
    position = portfolio.positions.filter(instrument=instrument).first() if instrument else None
    stale = ProposalService.for_portfolio(portfolio).filter(status="ready").first()
    result = {
        "transaction_id": str(row.id),
        "kind": row.kind,
        "ticker": instrument.ticker if instrument else None,
        "quantity": float(row.quantity) if row.quantity else None,
        "price": money(row.price) if row.price else None,
        "amount": money(row.amount),
        "fee": money(row.fee),
        "cash_before": money(cash_before),
        "cash_after": money(row.cash_after),
        "position_after": (
            {"quantity": float(position.quantity), "avg_cost": money(position.avg_cost)}
            if position
            else None
        ),
        "executed_at": row.executed_at.isoformat(),
        "side_effects": (
            [{"code": "proposal_now_stale", "params": {"proposal_id": str(stale.id)}}]
            if stale
            else []
        ),
    }
    return Execution(
        "executed",
        result,
        [
            bb.operation_receipt(result, "propose_add_operation"),
            bb.quick_replies(
                [
                    bb.chip("sofia.chips.recompute", "sofia.chips.recomputeText"),
                    bb.chip("sofia.chips.showOperations", "sofia.chips.showOperationsText"),
                    bb.chip("sofia.chips.overview", "sofia.chips.overviewText"),
                ]
            ),
        ],
    )


# --- W3: propose_compute_proposal -------------------------------------------------------------


class ComputeProposalArgs(ToolArgs):
    tilt_strength: float | None = Field(default=None, ge=0, le=2)
    tilt_label: Literal["off", "cautious", "moderate", "decisive"] | None = Field(
        default=None,
        description="The person's words: off / cautious / moderate / decisive "
        "(«вимкнено / обережно / помірно / рішуче»)",
    )
    drop_tickers: list[str] | None = Field(default=None, max_length=20)
    extra_tickers: list[str] | None = Field(default=None, max_length=20)
    as_of: date | None = None
    method: Literal["bl_view_tilt", "bl_zscore_tilt"] = "bl_view_tilt"

    _norm = field_validator("drop_tickers", "extra_tickers", mode="before")(_upper)


def _tilt_label(value: float) -> str:
    return min(TILT_LABELS, key=lambda k: abs(TILT_LABELS[k] - value))


def prepare_compute_proposal(ctx: ToolContext, args: ComputeProposalArgs) -> Preview:
    portfolio = ctx.require_portfolio()
    if ProfileService.current(ctx.user) is None:
        raise ToolError("no_profile", "The risk profile must be filled in before a proposal.")
    previous = ProposalService.for_portfolio(portfolio).first()
    prev_params = (previous.params or {}) if previous else {}
    tilt = args.tilt_strength
    if tilt is None and args.tilt_label:
        tilt = TILT_LABELS[args.tilt_label]
    if tilt is None:
        tilt = float(prev_params.get("tilt_strength", 1.0))
    drop = (
        args.drop_tickers
        if args.drop_tickers is not None
        else list(prev_params.get("drop_tickers") or [])
    )
    extra = (
        args.extra_tickers
        if args.extra_tickers is not None
        else list(prev_params.get("extra_tickers") or [])
    )
    held = {p.instrument.ticker for p in portfolio.positions.select_related("instrument")}
    for ticker in drop:
        if ticker not in held:
            raise ToolError("not_held", f"{ticker} is not a position of this portfolio.")
    for ticker in extra:
        instrument = InstrumentService.get_by_ticker(ticker)
        if instrument is None or not instrument.is_tracked:
            raise ToolError("unknown_ticker", f"{ticker} is not in the system's universe.")
    as_of = args.as_of or ctx.as_of
    if as_of and as_of > date.today():
        raise ToolError("invalid_date", "The as-of date cannot be in the future.")
    normalized = {
        "tilt_strength": tilt,
        "drop_tickers": sorted(set(drop)),
        "extra_tickers": sorted(set(extra) - held),
        "as_of": as_of.isoformat() if as_of else None,
        "method": args.method,
    }
    universe = (held - set(normalized["drop_tickers"])) | set(normalized["extra_tickers"])
    preview = {
        "universe_size": len(universe),
        "previous_tilt": prev_params.get("tilt_strength"),
        "previous_tilt_label": _tilt_label(float(prev_params["tilt_strength"]))
        if "tilt_strength" in prev_params
        else None,
        "estimated_seconds": 20,
        "changes_nothing_in_portfolio": True,
    }
    params = [
        {
            "key": "tilt",
            "value_code": _tilt_label(tilt),
            "value": tilt,
            "display": "enum",
            "was_code": preview["previous_tilt_label"],
        },
        {"key": "drop", "value": normalized["drop_tickers"], "display": "tickers"},
        {"key": "add", "value": normalized["extra_tickers"], "display": "tickers"},
        {
            "key": "as_of",
            "value": normalized["as_of"] or date.today().isoformat(),
            "display": "date",
        },
    ]
    return Preview(
        title_key="sofia.actions.compute.title",
        params=params,
        preview=preview,
        for_model={"normalized": normalized, "preview": preview},
    )


def execute_compute_proposal(
    ctx: ToolContext, args: ComputeProposalArgs, stored: dict[str, Any]
) -> Execution:
    portfolio = ctx.require_portfolio()
    proposal, error = ProposalService().create(
        portfolio,
        ctx.user,
        tilt_strength=float(stored["tilt_strength"]),
        extra_tickers=stored.get("extra_tickers") or [],
        drop_tickers=stored.get("drop_tickers") or [],
        as_of=date.fromisoformat(stored["as_of"]) if stored.get("as_of") else None,
        method=stored.get("method") or "bl_view_tilt",
    )
    if proposal is None:
        return Execution("failed", {}, error=error)
    return Execution(
        "running",
        {"proposal_id": str(proposal.id), "status": proposal.status},
        task_signature=compute_proposal.si(str(proposal.id)),
    )


def finish_compute_proposal(ctx: ToolContext, result: dict[str, Any]) -> Execution:
    """Called by the follow-up task once the proposal is computed."""
    portfolio = ctx.require_portfolio()
    proposal = ProposalService.get(portfolio, result["proposal_id"])
    if proposal is None:
        return Execution("failed", result, error="proposal missing")
    portfolio.refresh_from_db()
    if proposal.status == "failed":
        return Execution("failed", {**result, "status": "failed"}, error=proposal.error)
    profile = ProfileService.current(ctx.user)
    cap = float(profile.max_position_weight) * 100 if profile else None
    reasons = proposal.reasons or []
    metrics = proposal.metrics or {}
    payload = {
        **result,
        "status": proposal.status,
        "counts": {
            a: sum(1 for r in reasons if r.get("action") == a) for a in ("buy", "sell", "hold")
        },
        "turnover_pct": metrics.get("turnover_pct"),
        "metrics": {
            k: metrics.get(k)
            for k in (
                "return_per_risk_current",
                "return_per_risk_target",
                "expected_return_current_pct",
                "expected_return_target_pct",
                "volatility_current_pct",
                "volatility_target_pct",
                "cash_target_pct",
                "views_used",
                "tilt_label",
            )
        },
        "constraints": proposal.constraints or {},
        "binding": [
            {"ticker": r["ticker"], "cap_pct": cap}
            for r in reasons
            if cap is not None and r.get("target") is not None and r["target"] >= cap - 0.05
        ],
        "largest_changes": [
            {"ticker": r["ticker"], "base": pct(r.get("base")), "target": pct(r.get("target"))}
            for r in sorted(
                reasons, key=lambda r: abs(r.get("target", 0) - r.get("base", 0)), reverse=True
            )[:5]
        ],
    }
    blocks = _proposal_summary_blocks(proposal, portfolio, cap)
    blocks.append(
        bb.quick_replies(
            [
                bb.chip("sofia.chips.accept", "sofia.chips.acceptText"),
                bb.chip("sofia.chips.reject", "sofia.chips.rejectText"),
                bb.chip("sofia.chips.compare", "sofia.chips.compareText"),
            ]
        )
    )
    blocks.append(bb.link("portfolio.optimize", style="link"))
    return Execution("executed", payload, blocks)


# --- W2: propose_close_position ---------------------------------------------------------------


class ClosePositionArgs(ToolArgs):
    ticker: str = Field(pattern=TICKER_PATTERN)
    mode: Literal["sell_all", "drop_from_next_proposal"]
    price: float | None = Field(default=None, gt=0)
    executed_at: datetime | None = None

    _norm = field_validator("ticker", mode="before")(_upper)


def _sell_all_args(ctx: ToolContext, args: ClosePositionArgs) -> AddOperationArgs:
    portfolio = ctx.require_portfolio()
    held = portfolio.positions.filter(instrument__ticker=args.ticker).first()
    if held is None:
        raise ToolError("not_held", f"{args.ticker} is not a position of this portfolio.")
    return AddOperationArgs(
        kind="sell",
        ticker=args.ticker,
        quantity=float(held.quantity),
        price=args.price,
        executed_at=args.executed_at,
        price_source="user" if args.price is not None else "last_close",
    )


def prepare_close_position(ctx: ToolContext, args: ClosePositionArgs) -> Preview:
    if args.mode == "sell_all":
        preview = prepare_add_operation(ctx, _sell_all_args(ctx, args))
        return Preview(
            title_key="sofia.actions.close.title",
            params=preview.params,
            preview=preview.preview,
            risk="high",
            for_model={**preview.for_model, "mode": "sell_all", "risk": "high"},
        )
    inner = prepare_compute_proposal(
        ctx, ComputeProposalArgs(drop_tickers=_merged_drops(ctx, args.ticker))
    )
    return Preview(
        title_key="sofia.actions.compute.title",
        params=inner.params,
        preview=inner.preview,
        for_model={**inner.for_model, "mode": "drop_from_next_proposal"},
    )


def _merged_drops(ctx: ToolContext, ticker: str) -> list[str]:
    portfolio = ctx.require_portfolio()
    previous = ProposalService.for_portfolio(portfolio).first()
    drops = list((previous.params or {}).get("drop_tickers") or []) if previous else []
    return sorted({*drops, ticker})


def execute_close_position(
    ctx: ToolContext, args: ClosePositionArgs, stored: dict[str, Any]
) -> Execution:
    if stored.get("mode") == "sell_all":
        return execute_add_operation(ctx, _sell_all_args(ctx, args), stored)
    return execute_compute_proposal(ctx, ComputeProposalArgs(), stored)


# --- W4: propose_decision ---------------------------------------------------------------------


class DecisionArgs(ToolArgs):
    action: Literal["accept", "reject", "defer", "restore"]
    proposal_id: UUID | None = None
    reason: str | None = Field(default=None, max_length=500)


def _decision_target(ctx: ToolContext, proposal_id: UUID | None) -> ProposalVersion:
    portfolio = ctx.require_portfolio()
    proposal = (
        ProposalService.get(portfolio, str(proposal_id))
        if proposal_id
        else ProposalService.for_portfolio(portfolio).first()
    )
    if proposal is None:
        raise ToolError("no_proposal", "There is no proposal to decide on.")
    return proposal


def prepare_decision(ctx: ToolContext, args: DecisionArgs) -> Preview:
    portfolio = ctx.require_portfolio()
    proposal = _decision_target(ctx, args.proposal_id)
    blockers: list[dict[str, Any]] = []
    if args.action in ("accept", "restore"):
        if proposal.status != "ready":
            blockers.append({"code": "proposal_not_ready", "params": {"status": proposal.status}})
        if ProposalService.is_stale(proposal):
            blockers.append({"code": "proposal_stale", "params": {}})
        if (proposal.constraints or {}).get("feasible") is False:
            blockers.append({"code": "proposal_infeasible", "params": {}})
        if portfolio.active_proposal_id == proposal.id and args.action == "accept":
            blockers.append({"code": "already_active", "params": {}})
    normalized = {
        "action": args.action,
        "proposal_id": str(proposal.id),
        "reason": sanitize_for_model(args.reason, 500) or "",
    }
    preview = {
        "proposal_id": str(proposal.id),
        "status": proposal.status,
        "is_active": portfolio.active_proposal_id == proposal.id,
        "can_proceed": not blockers,
        "creates_trades": False,
    }
    return Preview(
        title_key=f"sofia.actions.decision.{args.action}.title",
        params=[
            {"key": "action", "value_code": args.action, "display": "enum"},
            {"key": "proposal", "value": str(proposal.id)[:8], "display": "id"},
        ],
        preview=preview,
        risk="medium" if args.action in ("accept", "restore") else "low",
        blockers=blockers,
        for_model={"normalized": normalized, "preview": preview, "blockers": blockers},
    )


def execute_decision(ctx: ToolContext, args: DecisionArgs, stored: dict[str, Any]) -> Execution:
    portfolio = ctx.require_portfolio()
    proposal = ProposalService.get(portfolio, stored["proposal_id"])
    if proposal is None:
        return Execution("failed", {}, error="proposal missing")
    decision, error = ProposalService().decide(
        proposal, ctx.user, stored["action"], stored.get("reason", "")
    )
    if decision is None:
        return Execution("failed", {}, error=error)
    portfolio.refresh_from_db()
    result = {
        "proposal_id": str(proposal.id),
        "action": stored["action"],
        "is_active": portfolio.active_proposal_id == proposal.id,
        "decided_at": decision.created_at.isoformat(),
        "creates_trades": False,
        "how_to_apply": (
            "The ledger operations of this plan are recorded only from the Optimize tab "
            "(«Прийняти й застосувати» → preview of the batch → second confirmation)."
        ),
    }
    summary = bb.proposal_summary(proposal, portfolio, "propose_decision")
    summary["data"]["decided"] = stored["action"]
    chips = (
        [bb.chip("sofia.chips.restore", "sofia.chips.restoreText")]
        if stored["action"] == "reject"
        else [bb.chip("sofia.chips.compare", "sofia.chips.compareText")]
    )
    chips.append(bb.chip("sofia.chips.recompute", "sofia.chips.recomputeText"))
    return Execution(
        "executed",
        result,
        [summary, bb.quick_replies(chips), bb.link("portfolio.optimize", style="link")],
    )


# --- W5: set_session_context (soft, announced) --------------------------------------------------


class SessionContextArgs(ToolArgs):
    portfolio_id: UUID | None = None
    portfolio_name: str | None = Field(default=None, max_length=120)
    as_of: date | None = None
    clear_as_of: bool = False


def set_session_context(ctx: ToolContext, args: SessionContextArgs) -> ToolResult:
    session = ctx.session
    portfolios = PortfolioService.for_user(ctx.user)
    target = ctx.portfolio
    if args.portfolio_id:
        target = portfolios.filter(pk=args.portfolio_id).first()
        if target is None:
            raise ToolError("not_found", "No such portfolio.")
    elif args.portfolio_name:
        matches = list(portfolios.filter(name__icontains=args.portfolio_name.strip())[:5])
        if len(matches) != 1:
            names = [sanitize_for_model(p.name, 60) for p in matches]
            raise ToolError(
                "ambiguous_portfolio",
                "Zero or several portfolios match; ask which one.",
                candidates=names,
            )
        target = matches[0]
    as_of = None if args.clear_as_of else (args.as_of if args.as_of is not None else ctx.as_of)
    if as_of and as_of > date.today():
        raise ToolError("invalid_date", "The as-of date cannot be in the future.")
    session.portfolio = target
    session.as_of = as_of
    session.save(update_fields=["portfolio", "as_of", "updated_at"])
    ctx.portfolio = target
    ctx.as_of = as_of
    ctx.memo.clear()
    mode = "historical" if as_of else "current"
    payload = {
        "portfolio": {"id": str(target.id), "name": sanitize_for_model(target.name, 120)}
        if target
        else None,
        "as_of": as_of.isoformat() if as_of else None,
        "mode": mode,
        "note": "historical mode sees only data available before the as-of date",
    }
    return ToolResult(
        payload,
        [
            bb.notice(
                "context_switched",
                "info",
                {"portfolio": payload["portfolio"], "as_of": payload["as_of"], "mode": mode},
                "set_session_context",
            )
        ],
    )


PROPOSE_TOOLS: tuple[ToolSpec, ...] = (
    ToolSpec(
        "propose_add_operation",
        "Prepare a record in the demo ledger (buy/sell/dividend/deposit/withdrawal/fee). Only "
        "when the person stated the side, the instrument and the size. Price may be filled "
        "from the last close ONLY if the person asked for it (price_source=last_close). "
        "Nothing is written until the person confirms in the interface.",
        AddOperationArgs,
        ToolKind.PROPOSE,
        MoneyScope.LEDGER,
        prepare=prepare_add_operation,
        execute=execute_add_operation,
    ),
    ToolSpec(
        "propose_close_position",
        "Prepare closing a position: sell_all (a ledger record for the whole quantity) or "
        "drop_from_next_proposal (the optimiser zeroes it in a new proposal; no ledger effect). "
        "If the person's words are ambiguous, ask which one first.",
        ClosePositionArgs,
        ToolKind.PROPOSE,
        MoneyScope.LEDGER,
        prepare=prepare_close_position,
        execute=execute_close_position,
    ),
    ToolSpec(
        "propose_compute_proposal",
        "Prepare a NEW target-weight proposal with the given parameters (filing influence 0..2 "
        "or a label, positions to drop, tickers to add, as-of date). Omitted parameters are "
        "inherited from the previous proposal. Takes about 20 seconds once confirmed. Does not "
        "buy or sell anything.",
        ComputeProposalArgs,
        ToolKind.PROPOSE,
        prepare=prepare_compute_proposal,
        execute=execute_compute_proposal,
    ),
    ToolSpec(
        "propose_decision",
        "Prepare accepting, rejecting, deferring or restoring a proposal. Accepting sets target "
        "weights only and creates no trades; the batch of ledger operations is applied from the "
        "Optimize tab after a double confirmation (`link` to portfolio.optimize).",
        DecisionArgs,
        ToolKind.PROPOSE,
        prepare=prepare_decision,
        execute=execute_decision,
    ),
)

CONTEXT_TOOLS: tuple[ToolSpec, ...] = (
    ToolSpec(
        "set_session_context",
        "Switch this conversation to another portfolio of the person, or to a historical "
        "snapshot date (as_of), or back to today (clear_as_of). Chat-local and reversible.",
        SessionContextArgs,
        ToolKind.CONTEXT,
        run=set_session_context,
    ),
)
