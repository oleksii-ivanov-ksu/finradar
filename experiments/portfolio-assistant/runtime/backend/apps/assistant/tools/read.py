"""Read-only tools: they call existing services and return facts by ID.

No business logic lives here — only field selection, rounding and truncation. Missing
data is ``None`` (never ``0``); every payload names the as-of date it was computed for.
"""

import re
from datetime import date, timedelta
from typing import Any, Literal

from pydantic import Field, field_validator

from apps.analysis.models import InvestmentView
from apps.analysis.services import ViewService
from apps.assistant import blocks as bb
from apps.assistant.tools.base import (
    TICKER_PATTERN,
    MoneyScope,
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
from apps.market.models import Instrument
from apps.market.services import CalendarService, InstrumentService, PriceService
from apps.portfolios.models import ProposalVersion
from apps.portfolios.services import PortfolioService, ProposalService, ValuationService
from apps.users.services import ProfileService
from finradar_core.portfolio.what_if import Changes, what_if

MAX_ROWS_FOR_MODEL = 25
MAX_QUOTES = 3
Ticker = Field(pattern=TICKER_PATTERN, description="Ticker symbol, e.g. NVDA")


def _upper(value: str | None) -> str | None:
    return value.upper().strip() if isinstance(value, str) else value


# --- shared helpers ---------------------------------------------------------------------


def _valuation(ctx: ToolContext):
    portfolio = ctx.require_portfolio()
    key = ("valuation", str(portfolio.id), ctx.as_of)
    if key not in ctx.memo:
        ctx.memo[key] = ValuationService().valuate(portfolio, ctx.as_of)
    return ctx.memo[key]


def _instrument(ticker: str) -> Instrument:
    instrument = InstrumentService.get_by_ticker(ticker)
    if instrument is None or not instrument.is_tracked:
        raise ToolError(
            "outside_universe",
            f"{ticker} is outside the system's universe of 100 research companies: no signals, "
            "prices or news are analysed for it.",
        )
    return instrument


def _proposal(ctx: ToolContext, which: str = "latest", proposal_id: str | None = None):
    portfolio = ctx.require_portfolio()
    if which == "by_id" and proposal_id:
        proposal = ProposalService.get(portfolio, proposal_id)
    elif which == "active":
        proposal = (
            ProposalService.get(portfolio, portfolio.active_proposal_id)
            if portfolio.active_proposal_id
            else None
        )
        if proposal is None:
            raise ToolError("no_active_proposal", "No proposal is accepted as the target yet.")
    else:
        proposal = ProposalService.for_portfolio(portfolio).first()
    if proposal is None:
        raise ToolError(
            "no_proposal",
            "There is no proposal for this portfolio yet; it can be computed on request.",
        )
    return proposal


def _cap_pct(ctx: ToolContext) -> float | None:
    profile = ProfileService.current(ctx.user)
    return float(profile.max_position_weight) * 100 if profile else None


def _view_for_model(view: InvestmentView) -> dict[str, Any]:
    grounding = view.grounding or {}
    return {
        "view_id": str(view.id),
        "ticker": view.instrument.ticker,
        "view_bps": view.view_bps,
        "confidence": view.confidence,
        "filing_type": view.filing_type,
        "filing_date": view.filing_date.isoformat() if view.filing_date else None,
        "grounding": {
            "quotes_total": grounding.get("total_quotes"),
            "grounded": grounding.get("grounded"),
        },
        "architecture_id": view.architecture_id,
    }


def _citation_items(view: InvestmentView, with_quotes: bool = True) -> list[dict[str, Any]]:
    base = {
        "view_id": str(view.id),
        "ticker": view.instrument.ticker,
        "filing_type": view.filing_type,
        "filing_date": view.filing_date.isoformat() if view.filing_date else None,
        "view_bps": view.view_bps,
        "confidence": view.confidence,
        "edgar_url": view.edgar_url,
    }
    quotes = [e for e in view.evidence.all() if e.grounded][:MAX_QUOTES] if with_quotes else []
    if not quotes:
        return [{**base, "quote": None, "position": None}]
    return [{**base, "quote": e.quote, "position": e.position} for e in quotes]


def _remember(ctx: ToolContext, view: InvestmentView) -> None:
    ctx.views[str(view.id)] = view


def _positions_rows(valuation) -> list[dict[str, Any]]:
    return [
        {
            "ticker": p.ticker,
            "name": p.name,
            "sector": p.sector or None,
            "weight": pct(p.weight),
            "pnl_pct": pct(p.pnl_pct),
            "value": money(p.value),
            "price_missing": p.price is None,
        }
        for p in valuation.positions
    ]


def _strip_money(rows: list[dict[str, Any]], ctx: ToolContext) -> list[dict[str, Any]]:
    if ctx.money_scope != "percent_only":
        return rows
    return [
        {k: v for k, v in r.items() if k not in ("value", "amount", "cash", "price", "fee")}
        for r in rows
    ]


# --- R1 / R2 ------------------------------------------------------------------------------


class OverviewArgs(ToolArgs):
    pass


def get_portfolio_overview(ctx: ToolContext, _: OverviewArgs) -> ToolResult:
    valuation = _valuation(ctx)
    rows = _positions_rows(valuation)
    top = sorted(
        (r for r in rows if r["weight"] is not None), key=lambda r: r["weight"], reverse=True
    )
    aggregate = {
        "total_value": money(valuation.total_value),
        "invested": money(valuation.invested),
        "cash": money(valuation.cash),
    }
    if ctx.money_scope == "percent_only":
        aggregate = {}
    for_model = {
        "as_of": valuation.as_of.isoformat(),
        "mode": ctx.mode,
        "currency": "USD",
        "weights_basis": "share of total value including cash — the same basis as a proposal's "
        "base/target weights (a target minus today's weight is the remaining deviation)",
        **aggregate,
        "pnl_pct": pct(valuation.pnl_pct),
        "complete": valuation.complete,
        "missing_prices": valuation.missing,
        "positions_count": len(rows),
        "positions": _strip_money(top[:MAX_ROWS_FOR_MODEL], ctx),
        "by_sector": {k: pct(v) for k, v in valuation.by_sector.items()},
    }
    if ctx.as_of:
        for_model["historical_note"] = (
            "today's holdings and cash re-priced with prices available on the as-of date; the "
            "operations ledger is not replayed to that date"
        )
    columns = ["ticker", "weight", "pnl_pct"] + (
        ["value"] if ctx.money_scope != "percent_only" else []
    )
    return ToolResult(
        for_model,
        [
            bb.position_list(
                "positions",
                columns,
                top,
                incomplete=valuation.missing,
                source="get_portfolio_overview",
            )
        ],
    )


class ListPositionsArgs(ToolArgs):
    sort: Literal["weight", "pnl_pct", "ticker", "value"] = "weight"
    desc: bool = True
    limit: int = Field(default=20, ge=1, le=50)


def list_positions(ctx: ToolContext, args: ListPositionsArgs) -> ToolResult:
    valuation = _valuation(ctx)
    rows = _positions_rows(valuation)
    key = args.sort

    def sort_key(r: dict[str, Any]):
        value = r.get(key)
        return (value is None, value if value is not None else "")

    rows.sort(key=sort_key, reverse=args.desc and key != "ticker")
    shown = rows[: args.limit]
    columns = ["ticker", "weight", "pnl_pct"] + (
        ["value"] if ctx.money_scope != "percent_only" else []
    )
    return ToolResult(
        {
            "as_of": valuation.as_of.isoformat(),
            "sort": key,
            "rows": _strip_money(shown[:MAX_ROWS_FOR_MODEL], ctx),
            "truncated": max(0, len(rows) - len(shown)),
        },
        [
            bb.position_list(
                "positions",
                columns,
                shown,
                truncated=max(0, len(rows) - len(shown)),
                incomplete=valuation.missing,
                source="list_positions",
            )
        ],
    )


# --- R3 / R4 ------------------------------------------------------------------------------


class GetProposalArgs(ToolArgs):
    which: Literal["active", "latest", "by_id"] = "latest"
    proposal_id: str | None = None


def _proposal_for_model(proposal: ProposalVersion, portfolio) -> dict[str, Any]:
    reasons = proposal.reasons or []
    metrics = proposal.metrics or {}
    changed = sorted(
        (r for r in reasons if abs(r.get("target", 0) - r.get("base", 0)) >= 0.1),
        key=lambda r: abs(r["target"] - r["base"]),
        reverse=True,
    )
    latest = ProposalService.for_portfolio(portfolio).first()
    return {
        "weights_basis": "base and target are shares of total portfolio value (cash included), as "
        "of the proposal's snapshot; today's weights may have drifted since",
        "proposal_id": str(proposal.id),
        "status": "stale" if ProposalService.is_stale(proposal) else proposal.status,
        "is_active": portfolio.active_proposal_id == proposal.id,
        "is_latest": latest is not None and latest.id == proposal.id,
        "note": (
            "the accepted target and the latest computed proposal are different versions"
            if portfolio.active_proposal_id and latest and latest.id != portfolio.active_proposal_id
            else None
        ),
        "created_at": proposal.created_at.isoformat(),
        "as_of": proposal.as_of.isoformat() if proposal.as_of else None,
        "params": {
            "tilt_strength": (proposal.params or {}).get("tilt_strength"),
            "tilt_label": metrics.get("tilt_label"),
            "drop_tickers": (proposal.params or {}).get("drop_tickers") or [],
            "extra_tickers": (proposal.params or {}).get("extra_tickers") or [],
            "method": (proposal.params or {}).get("method"),
        },
        "counts": {
            a: sum(1 for r in reasons if r.get("action") == a) for a in ("buy", "sell", "hold")
        },
        "metrics": {
            k: metrics.get(k)
            for k in (
                "expected_return_current_pct",
                "expected_return_equal_pct",
                "expected_return_target_pct",
                "volatility_current_pct",
                "volatility_equal_pct",
                "volatility_target_pct",
                "return_per_risk_current",
                "return_per_risk_equal",
                "return_per_risk_target",
                "active_share_vs_current_pct",
                "turnover_pct",
                "cash_target_pct",
                "views_used",
            )
        },
        "constraints": proposal.constraints or {},
        "largest_changes": [
            {
                "ticker": r["ticker"],
                "base": pct(r.get("base")),
                "target": pct(r.get("target")),
                "action": r.get("action"),
                "status": r.get("status"),
                "view_bps": r.get("view_bps"),
                "confidence": r.get("confidence"),
                "view_id": r.get("view_id"),
            }
            for r in changed[:8]
        ],
        "positions_total": len(reasons),
        "error": proposal.error or None,
    }


def get_proposal(ctx: ToolContext, args: GetProposalArgs) -> ToolResult:
    portfolio = ctx.require_portfolio()
    proposal = _proposal(ctx, args.which, args.proposal_id)
    blocks = [bb.proposal_summary(proposal, portfolio, "get_proposal")]
    if proposal.reasons:
        blocks.append(bb.weights_table(proposal, "get_proposal"))
    return ToolResult(_proposal_for_model(proposal, portfolio), blocks)


class CompareArgs(ToolArgs):
    proposal_id: str | None = None


def compare_current_vs_proposed(ctx: ToolContext, args: CompareArgs) -> ToolResult:
    portfolio = ctx.require_portfolio()
    proposal = _proposal(ctx, "by_id" if args.proposal_id else "latest", args.proposal_id)
    cap = _cap_pct(ctx)
    payload = _proposal_for_model(proposal, portfolio)
    binding = [
        r["ticker"]
        for r in proposal.reasons or []
        if cap is not None and r.get("target") is not None and r["target"] >= cap - 0.05
    ]
    return ToolResult(
        {
            "proposal_id": payload["proposal_id"],
            "metrics": payload["metrics"],
            "params": payload["params"],
            "constraints": payload["constraints"],
            "position_cap_pct": cap,
            "capped_tickers": binding,
            "basis": "model estimate from filings and price history, not a forecast",
        },
        [bb.metrics_compare(proposal, cap, "compare_current_vs_proposed")],
    )


# --- R5 / R6 / R7 ------------------------------------------------------------------------


class ExplainPositionArgs(ToolArgs):
    ticker: str = Ticker
    proposal_id: str | None = None

    _norm = field_validator("ticker", mode="before")(_upper)


def explain_position(ctx: ToolContext, args: ExplainPositionArgs) -> ToolResult:
    instrument = _instrument(args.ticker)
    row: dict[str, Any] | None = None
    proposal = None
    if ctx.portfolio is not None:
        try:
            proposal = _proposal(ctx, "by_id" if args.proposal_id else "latest", args.proposal_id)
        except ToolError:
            proposal = None
    if proposal is not None:
        row = next((r for r in proposal.reasons or [] if r.get("ticker") == args.ticker), None)
    view = None
    if row and row.get("view_id"):
        view = ViewService.get(row["view_id"])
    if view is None:
        view = (
            ViewService.latest_per_instrument([instrument], as_of=ctx.as_of_dt)
            .prefetch_related("evidence")
            .first()
        )
    held = None
    if ctx.portfolio is not None:
        valuation = _valuation(ctx)
        position = next((p for p in valuation.positions if p.ticker == args.ticker), None)
        held = (
            {"weight": pct(position.weight), "pnl_pct": pct(position.pnl_pct)} if position else None
        )
    payload: dict[str, Any] = {
        "ticker": args.ticker,
        "name": instrument.name,
        "sector": instrument.sector or None,
        "held": held,
        "proposal_row": None,
        "view": None,
        "quotes": [],
    }
    if row:
        payload["proposal_row"] = {
            "proposal_id": str(proposal.id),
            "base": pct(row.get("base")),
            "target": pct(row.get("target")),
            "equal": pct(row.get("equal")),
            "delta_vs_equal_pp": pct(row.get("delta_pp"), 2),
            "action": row.get("action"),
            "status": row.get("status"),
            "multiplier": row.get("multiplier"),
            "capped": (
                _cap_pct(ctx) is not None and row.get("target", 0) >= (_cap_pct(ctx) or 0) - 0.05
            ),
        }
    blocks: list[dict[str, Any]] = []
    cites: list[dict[str, Any]] = []
    if view is not None:
        _remember(ctx, view)
        payload["view"] = {
            **_view_for_model(view),
            "reasoning": sanitize_for_model(view.reasoning, 600),
        }
        payload["quotes"] = [
            {"position": e.position, "quote": sanitize_for_model(e.quote, 200)}
            for e in view.evidence.all()
            if e.grounded
        ][:MAX_QUOTES]
        cites = _citation_items(view)
        blocks.append(bb.citations(cites))
    else:
        payload["view"] = None
        payload["note"] = "no filing view for this company before the as-of date"
    blocks.append(bb.link("company", ticker=args.ticker, style="link"))
    return ToolResult(payload, blocks, cites)


class GetSignalArgs(ToolArgs):
    ticker: str | None = Field(default=None, pattern=TICKER_PATTERN)
    tickers: list[str] | None = Field(
        default=None,
        max_length=12,
        description="Batch mode: latest and previous view for several companies in ONE call "
        "(use for 'what changed across my companies'). Omit both to cover the portfolio.",
    )
    history: int = Field(default=1, ge=1, le=12, description="How many past views to include")

    _norm = field_validator("ticker", mode="before")(_upper)
    _norm_many = field_validator("tickers", mode="before")(
        lambda v: [str(x).upper().strip() for x in v] if isinstance(v, list) else v
    )


def _signal_batch(ctx: ToolContext, tickers: list[str]) -> ToolResult:
    rows: list[dict[str, Any]] = []
    cites: list[dict[str, Any]] = []
    for ticker in tickers[:12]:
        try:
            instrument = _instrument(ticker)
        except ToolError as exc:
            rows.append({"ticker": ticker, "error": exc.code})
            continue
        views = list(
            ViewService.timeline(instrument, as_of=ctx.as_of_dt).prefetch_related("evidence")[:2]
        )
        if not views:
            rows.append({"ticker": ticker, "latest": None, "note": "no filing view"})
            continue
        latest, previous = views[0], (views[1] if len(views) > 1 else None)
        _remember(ctx, latest)
        rows.append(
            {
                "ticker": ticker,
                "latest": _view_for_model(latest),
                "previous": _view_for_model(previous) if previous else None,
                "change_bps": (latest.view_bps - previous.view_bps) if previous else None,
                "reasoning": sanitize_for_model(latest.reasoning, 300),
            }
        )
        cites.extend(_citation_items(latest, with_quotes=False))
    rows.sort(key=lambda r: -abs(r.get("change_bps") or 0))
    return ToolResult(
        {"as_of": (ctx.as_of or date.today()).isoformat(), "companies": rows},
        [bb.citations(cites)] if cites else [],
        cites,
    )


def get_signal(ctx: ToolContext, args: GetSignalArgs) -> ToolResult:
    if args.tickers or not args.ticker:
        tickers = args.tickers or (
            [p.ticker for p in _valuation(ctx).positions] if ctx.portfolio else []
        )
        if not tickers:
            raise ToolError("ticker_required", "Name a company or select a portfolio.")
        return _signal_batch(ctx, tickers)
    instrument = _instrument(args.ticker)
    views = list(
        ViewService.timeline(instrument, as_of=ctx.as_of_dt).prefetch_related("evidence")[
            : args.history
        ]
    )
    if not views:
        return ToolResult(
            {"ticker": args.ticker, "views": [], "note": "no filing view before the as-of date"},
            [bb.link("company", ticker=args.ticker, style="link")],
        )
    for v in views:
        _remember(ctx, v)
    latest = views[0]
    payload = {
        "ticker": args.ticker,
        "as_of": (ctx.as_of or date.today()).isoformat(),
        "latest": {
            **_view_for_model(latest),
            "reasoning": sanitize_for_model(latest.reasoning, 600),
            "quotes": [
                {"position": e.position, "quote": sanitize_for_model(e.quote, 200)}
                for e in latest.evidence.all()
                if e.grounded
            ][:MAX_QUOTES],
        },
        "history": [_view_for_model(v) for v in views[1:]],
    }
    blocks: list[dict[str, Any]] = []
    if len(views) > 1:
        points = [
            {"x": v.filing_date.isoformat(), "y": v.view_bps}
            for v in sorted(views, key=lambda v: v.filing_date)
        ]
        blocks.append(
            bb.chart(
                "bar",
                [{"name_key": "sofia.chart.viewBps", "data": points}],
                "signal_history",
                {"ticker": args.ticker},
                source="get_signal",
            )
        )
    cites = _citation_items(latest)
    blocks.append(bb.citations(cites))
    return ToolResult(payload, blocks, cites)


class GetEvidenceArgs(ToolArgs):
    view_id: str = Field(description="ID of a view returned by another tool")


def get_evidence(ctx: ToolContext, args: GetEvidenceArgs) -> ToolResult:
    view = ViewService.get(args.view_id)
    if view is None or view.available_at and view.available_at >= ctx.as_of_dt:
        raise ToolError("not_found", "No such view before the as-of date.")
    _remember(ctx, view)
    quotes = [e for e in view.evidence.all() if e.grounded]
    payload = {
        **_view_for_model(view),
        "edgar_url": view.edgar_url,
        "reasoning": sanitize_for_model(view.reasoning, 600),
        "quotes": [
            {
                "position": e.position,
                "quote": sanitize_for_model(e.quote, 240),
                "method": e.method,
                "score": round(float(e.score), 2) if e.score is not None else None,
            }
            for e in quotes
        ],
        "dropped_quotes": (view.grounding or {}).get("dropped"),
    }
    cites = [
        {
            "view_id": str(view.id),
            "ticker": view.instrument.ticker,
            "filing_type": view.filing_type,
            "filing_date": view.filing_date.isoformat() if view.filing_date else None,
            "view_bps": view.view_bps,
            "confidence": view.confidence,
            "edgar_url": view.edgar_url,
            "quote": e.quote,
            "position": e.position,
        }
        for e in quotes
    ]
    return ToolResult(payload, [bb.citations(cites)] if cites else [], cites)


# --- R8 -----------------------------------------------------------------------------------


class FindCandidatesArgs(ToolArgs):
    sector: str | None = Field(default=None, max_length=60)
    min_confidence: Literal["low", "medium", "high"] = "medium"
    only_positive: bool = True
    exclude_held: bool = True
    limit: int = Field(default=5, ge=1, le=10)


_CONF_RANK = {"low": 0, "medium": 1, "high": 2}


def find_candidates(ctx: ToolContext, args: FindCandidatesArgs) -> ToolResult:
    instruments = InstrumentService.list_with_latest("tracked")
    if args.sector:
        instruments = instruments.filter(sector__iexact=args.sector)
    held: set[str] = set()
    if args.exclude_held and ctx.portfolio is not None:
        held = {p.ticker for p in _valuation(ctx).positions}
    views = ViewService.latest_per_instrument(instruments, as_of=ctx.as_of_dt)
    rows = []
    for v in views:
        if v.instrument.ticker in held:
            continue
        if args.only_positive and v.view_bps <= 0:
            continue
        if _CONF_RANK[v.confidence] < _CONF_RANK[args.min_confidence]:
            continue
        rows.append(
            {
                "ticker": v.instrument.ticker,
                "name": v.instrument.name,
                "sector": v.instrument.sector or None,
                "view_bps": v.view_bps,
                "confidence": v.confidence,
                "filing_type": v.filing_type,
                "filing_date": v.filing_date.isoformat() if v.filing_date else None,
                "view_id": str(v.id),
            }
        )
    rows.sort(key=lambda r: (-r["view_bps"], r["ticker"]))
    shown = rows[: args.limit]
    return ToolResult(
        {
            "as_of": (ctx.as_of or date.today()).isoformat(),
            "filters": args.model_dump(),
            "rows": shown,
            "total_matching": len(rows),
            "note": "system signals, not a recommendation to buy",
        },
        [
            bb.position_list(
                "candidates",
                ["ticker", "sector", "view", "filing"],
                shown,
                truncated=max(0, len(rows) - len(shown)),
                source="find_candidates",
            ),
            bb.link("screener", style="link"),
        ],
    )


# --- R9 -----------------------------------------------------------------------------------


class GetCalendarArgs(ToolArgs):
    from_date: date | None = Field(default=None, alias="from")
    to_date: date | None = Field(default=None, alias="to")
    scope: Literal["portfolio", "all", "macro"] = "portfolio"
    limit: int = Field(default=15, ge=1, le=30)

    model_config = {"populate_by_name": True, "extra": "forbid"}


def get_calendar(ctx: ToolContext, args: GetCalendarArgs) -> ToolResult:
    today = ctx.as_of or date.today()
    start = args.from_date or today
    end = args.to_date or (start + timedelta(days=45))
    instruments = None
    if args.scope == "portfolio":
        tickers = [p.ticker for p in _valuation(ctx).positions]
        instruments = list(Instrument.objects.filter(ticker__in=tickers))
    elif args.scope == "macro":
        instruments = []
    events = CalendarService.events(
        start, end, instruments=instruments, include_macro=args.scope != "portfolio"
    ).select_related("instrument")[: args.limit + 1]
    rows = [
        {
            "date": e.date.isoformat(),
            "kind": e.kind,
            "ticker": e.instrument.ticker if e.instrument_id else None,
            "title": sanitize_for_model(e.title, 120),
            "impact": e.impact or None,
        }
        for e in events[: args.limit]
    ]
    return ToolResult(
        {
            "from": start.isoformat(),
            "to": end.isoformat(),
            "scope": args.scope,
            "rows": rows,
            "truncated": 1 if len(events) > args.limit else 0,
            "note": "dates come from the data provider's calendar",
        },
        [
            bb.position_list(
                "events",
                ["date", "kind", "ticker", "title"],
                rows,
                truncated=1 if len(events) > args.limit else 0,
                source="get_calendar",
            ),
            bb.link("calendar", style="link"),
        ],
    )


# --- R10 ----------------------------------------------------------------------------------


class GetProfileArgs(ToolArgs):
    pass


def get_profile(ctx: ToolContext, _: GetProfileArgs) -> ToolResult:
    profile = ProfileService.current(ctx.user)
    if profile is None:
        raise ToolError("no_profile", "The risk profile has not been filled in yet.")
    params = ProfileService.parameters(profile)
    data = {
        "version": profile.version,
        "label": params.label,
        "band": params.band,
        "risk_tolerance": params.risk_tolerance,
        "scores": {
            "knowledge": params.knowledge_score,
            "capacity": params.capacity_score,
            "tolerance": params.tolerance_score,
            "composite": params.score,
        },
        "goal": params.goal,
        "horizon_years": params.horizon_years,
        "max_position_weight_pct": round(params.max_position_weight * 100, 1),
        "max_sector_weight_pct": (
            None if params.max_sector_weight >= 1 else round(params.max_sector_weight * 100, 1)
        ),
        "min_cash_pct": round(params.min_cash_weight * 100, 1),
        "sigma_scale": params.sigma_scale,
        "covariance_window_months": params.covariance_window_months,
        "rebalance_frequency": params.rebalance_frequency,
        "excluded_sectors": params.excluded_sectors,
        "excluded_industries": params.excluded_industries,
        "excluded_tickers": list(profile.excluded_tickers or []),
        "drawdown_reaction": params.drawdown_reaction,
        "comfort_range_pct": [params.range_floor_pct, params.range_ceiling_pct],
        "need_fit": params.need_fit,
        "flags": [f["code"] for f in (profile.consistency_flags or [])],
        "note": (
            "Scores are 0–100 self-assessments mapped deterministically; the level is bounded by "
            "financial capacity. Never call the level a judgement of the person."
        ),
    }
    return ToolResult(
        data,
        [bb.profile_card(data, "get_profile"), bb.link("risk-profile", style="link")],
    )


class CheckProfileFitArgs(ToolArgs):
    pass


def check_profile_fit(ctx: ToolContext, _: CheckProfileFitArgs) -> ToolResult:
    """Parameter · limit · current state · fit for the selected portfolio (same rows as the page)."""
    from apps.users.services.compliance_service import ComplianceService

    portfolio = ctx.require_portfolio()
    profile = portfolio.profile_version or ProfileService.current(ctx.user)
    if profile is None:
        raise ToolError("no_profile", "The risk profile has not been filled in yet.")
    rows = ComplianceService.as_dicts(ComplianceService.rows(portfolio, profile, ctx.as_of))
    data = {
        "profile_version": profile.version,
        "rows": rows,
        "breaches": [r["code"] for r in rows if r["status"] == "breached"],
        "note": (
            "Shares are of the whole portfolio including cash. 'no_data' means the check could "
            "not be made, not that it passed. Row 'excluded': limit 0 = no excluded holding is "
            "allowed, actual = how many excluded companies are held (subject names them)."
        ),
    }
    return ToolResult(
        data,
        [
            bb.position_list(
                "compliance",
                ["code", "limit", "actual", "subject", "status"],
                rows,
                source="check_profile_fit",
            ),
            bb.link("risk-profile", style="link"),
        ],
    )


# --- R11 / R12 ----------------------------------------------------------------------------


class GetTransactionsArgs(ToolArgs):
    limit: int = Field(default=10, ge=1, le=50)
    kind: Literal["buy", "sell", "dividend", "deposit", "withdrawal", "fee"] | None = None
    ticker: str | None = Field(default=None, pattern=TICKER_PATTERN)
    since: date | None = None

    _norm = field_validator("ticker", mode="before")(_upper)


def get_transactions(ctx: ToolContext, args: GetTransactionsArgs) -> ToolResult:
    portfolio = ctx.require_portfolio()
    qs = portfolio.transactions.select_related("instrument")
    if args.kind:
        qs = qs.filter(kind=args.kind)
    if args.ticker:
        qs = qs.filter(instrument__ticker=args.ticker)
    if args.since:
        qs = qs.filter(executed_at__date__gte=args.since)
    if ctx.as_of:
        qs = qs.filter(executed_at__date__lte=ctx.as_of)
    rows_all = list(qs[: args.limit + 1])
    rows = [
        {
            "id": str(t.id),
            "kind": t.kind,
            "ticker": t.instrument.ticker if t.instrument_id else None,
            "quantity": float(t.quantity) if t.quantity else None,
            "price": money(t.price) if t.price else None,
            "amount": money(t.amount),
            "fee": money(t.fee),
            "executed_at": t.executed_at.isoformat(),
        }
        for t in rows_all[: args.limit]
    ]
    net = round(sum(r["amount"] or 0 for r in rows), 2)
    for_model_rows = _strip_money(rows, ctx)
    ledger = portfolio.transactions.all()
    newest = ledger.first()
    return ToolResult(
        {
            "currency": "USD",
            "filters": {k: v for k, v in args.model_dump(mode="json").items() if v is not None},
            "rows": for_model_rows[:MAX_ROWS_FOR_MODEL],
            "count": len(rows),
            "ledger_total": ledger.count(),
            "ledger_newest_at": newest.executed_at.date().isoformat() if newest else None,
            "note": (
                "no records match these filters; the ledger itself is not empty"
                if not rows and newest
                else None
            ),
            "truncated": 1 if len(rows_all) > args.limit else 0,
            **({} if ctx.money_scope == "percent_only" else {"net_cash_effect": net}),
        },
        [
            bb.position_list(
                "ledger",
                ["executed_at", "kind", "ticker", "quantity", "price", "amount"],
                rows,
                truncated=1 if len(rows_all) > args.limit else 0,
                source="get_transactions",
            ),
            bb.link("operations", style="link"),
        ],
    )


class GetPriceArgs(ToolArgs):
    ticker: str = Ticker
    date_: date | None = Field(default=None, alias="date")

    model_config = {"populate_by_name": True, "extra": "forbid"}
    _norm = field_validator("ticker", mode="before")(_upper)


def get_price(ctx: ToolContext, args: GetPriceArgs) -> ToolResult:
    instrument = _instrument(args.ticker)
    upto = args.date_ or ctx.as_of or date.today()
    bar = PriceService.bars(instrument, end=upto).last()
    if bar is None:
        return ToolResult(
            {
                "ticker": args.ticker,
                "close": None,
                "date": None,
                "note": "no price on or before that date",
            }
        )
    stale_days = (upto - bar.date).days
    payload = {
        "ticker": args.ticker,
        "date": bar.date.isoformat(),
        "stale_days": stale_days,
        "note": "last close on or before the requested date; not real-time",
    }
    if ctx.money_scope != "percent_only":
        payload["close"] = money(bar.close)
    return ToolResult(payload)


# --- R15: news headlines --------------------------------------------------------------------


class GetNewsArgs(ToolArgs):
    ticker: str | None = Field(
        default=None, pattern=TICKER_PATTERN, description="Only with scope=ticker"
    )
    scope: Literal["ticker", "portfolio", "market"] = "portfolio"
    days: int = Field(default=7, ge=1, le=30)
    limit: int = Field(default=8, ge=1, le=30, description="Max headlines in total")
    per_ticker: int = Field(default=3, ge=1, le=10, description="Cap per company (portfolio scope)")

    _norm = field_validator("ticker", mode="before")(_upper)


def get_news(ctx: ToolContext, args: GetNewsArgs) -> ToolResult:
    """Headlines only (title, publisher, date, link) — the system stores no article bodies."""
    from django.db.models import Q
    from django.utils import timezone

    from apps.market.models import NewsItem

    rows = NewsItem.objects.select_related("instrument").order_by("-published_at")
    # An explicit portfolio/market scope wins over a stray ticker (one call covers everyone).
    scope = args.scope if args.scope in ("portfolio", "market") else "ticker"
    if scope == "ticker" and not args.ticker:
        scope = "portfolio"
    if scope == "ticker":
        instrument = _instrument(args.ticker)
        rows = rows.filter(instrument=instrument)
    elif scope == "portfolio":
        tickers = [p.ticker for p in _valuation(ctx).positions]
        rows = rows.filter(instrument__ticker__in=tickers)
    else:
        rows = rows.filter(Q(kind="general") | Q(instrument__is_tracked=True))
    upto = ctx.as_of_dt if ctx.as_of else timezone.now()
    since = upto - timedelta(days=args.days)
    rows = rows.filter(published_at__gte=since, published_at__lt=upto)
    if scope == "portfolio":
        # Round-robin across companies so one noisy ticker does not crowd out the others.
        per: dict[str, int] = {}
        picked = []
        for n in rows[:400]:
            key = n.instrument.ticker if n.instrument_id else "*"
            if per.get(key, 0) >= args.per_ticker:
                continue
            per[key] = per.get(key, 0) + 1
            picked.append(n)
        items = picked[: max(args.limit, 3 * len(per)) + 1]
        limit = max(args.limit, 3 * len(per))
    else:
        items = list(rows[: args.limit + 1])
        limit = args.limit
    out = [
        {
            "date": n.published_at.date().isoformat(),
            "ticker": n.instrument.ticker if n.instrument_id else None,
            "kind": n.kind,
            "title": sanitize_for_model(n.title, 160),
            "publisher": sanitize_for_model(n.publisher or n.site, 60),
            "url": n.url,
        }
        for n in items[:limit]
    ]
    covered = sorted({r["ticker"] for r in out if r["ticker"]})
    return ToolResult(
        {
            "scope": scope,
            "ticker": args.ticker,
            "since": since.date().isoformat(),
            "until": upto.date().isoformat(),
            "companies_with_headlines": covered,
            "rows": [{k: v for k, v in r.items() if k != "url"} for r in out],
            "truncated": 1 if len(items) > limit else 0,
            "note": (
                "headlines from the data provider; not analysed by the system and not an input "
                "of the filing signals or the optimiser"
            ),
        },
        [
            bb.position_list(
                "news",
                ["date", "ticker", "title"],
                out,
                truncated=1 if len(items) > limit else 0,
                source="get_news",
            ),
            bb.link("news", style="link"),
        ],
    )


# --- R13 / R14 ----------------------------------------------------------------------------


class ListPortfoliosArgs(ToolArgs):
    pass


def list_portfolios(ctx: ToolContext, _: ListPortfoliosArgs) -> ToolResult:
    rows = [
        {
            "id": str(p.id),
            "name": sanitize_for_model(p.name, 120),
            "kind": p.kind,
            "positions_count": p.positions.count(),
            "has_active_proposal": bool(p.active_proposal_id),
            "selected": ctx.portfolio is not None and p.id == ctx.portfolio.id,
        }
        for p in PortfolioService.for_user(ctx.user).order_by("created_at")
    ]
    chips = [
        {"label": r["name"], "send": f"Switch to the portfolio «{r['name']}»"}
        for r in rows
        if not r["selected"]
    ][:4]
    blocks = [bb.quick_replies(chips)] if chips else []
    return ToolResult({"rows": rows}, blocks)


class ShowScreenArgs(ToolArgs):
    screen: Literal[
        "portfolio.overview",
        "portfolio.positions",
        "portfolio.analysis",
        "portfolio.optimize",
        "screener",
        "operations",
        "calendar",
        "company",
        "risk-profile",
        "report",
    ]
    ticker: str | None = Field(default=None, pattern=TICKER_PATTERN)

    _norm = field_validator("ticker", mode="before")(_upper)


def show_screen(ctx: ToolContext, args: ShowScreenArgs) -> ToolResult:
    return ToolResult(
        {
            "screen": args.screen,
            "ticker": args.ticker,
            "note": "a button was rendered; nothing was navigated",
        },
        [bb.link(args.screen, ticker=args.ticker)],
    )


class WhatIfArgs(ToolArgs):
    # One list instead of many optional fields: some providers force a model to fill every
    # field, which silently adds changes nobody asked for.
    proposal_id: str | None = None
    changes: list[str] = Field(
        default_factory=list,
        max_length=8,
        description="Only the changes the person asked about, one string each: "
        "max_position_pct=15, max_sector_pct=40, min_cash_pct=30, "
        "filing_influence=0 (0 none, 1 default, 2 double), confidence:TICKER=low|medium|high, "
        "ignore_signal:TICKER",
    )


_WHAT_IF_NOTES = {
    "signal_not_used": "this company's signal is not used in the weights, so nothing changes",
    "no_signal": "there is no filing signal for this company",
    "signal_not_positive": "a signal that is not positive is not used at any confidence",
}


_LIMIT_RE = re.compile(
    r"^(max_position_pct|max_sector_pct|min_cash_pct|filing_influence)=(\d+(?:\.\d+)?)$"
)
_CONFIDENCE_RE = re.compile(r"^confidence:([A-Z.\-]{1,6})=(low|medium|high)$")
_IGNORE_RE = re.compile(r"^ignore_signal:([A-Z.\-]{1,6})$")


def _normalise(change: str) -> str:
    """Lower-case the setting and the level, upper-case the ticker, drop spaces."""
    key, sep, value = change.replace(" ", "").partition("=")
    name, colon, ticker = key.partition(":")
    return f"{name.lower()}{colon}{ticker.upper()}{sep}{value.lower()}"


def _changes(items: list[str]) -> Changes:
    limits: dict[str, float] = {}
    confidence: list[tuple[str, str]] = []
    ignored: list[str] = []
    for item in items:
        if match := _LIMIT_RE.match(item):
            name, value = match.group(1), float(match.group(2))
            if name in limits:
                raise ToolError("invalid_arguments", f"{name} is given twice.")
            limits[name] = value if name == "filing_influence" else value / 100
        elif match := _CONFIDENCE_RE.match(item):
            confidence.append((match.group(1), match.group(2)))
        elif match := _IGNORE_RE.match(item):
            ignored.append(match.group(1))
        else:
            raise ToolError("invalid_arguments", f"Unknown change: {item}")
    changes = Changes(
        max_asset_weight=limits.get("max_position_pct"),
        max_sector_weight=limits.get("max_sector_pct"),
        min_cash=limits.get("min_cash_pct"),
        tilt_strength=limits.get("filing_influence"),
        confidence=tuple(confidence),
        remove_views=tuple(ignored),
    )
    if changes.empty:
        raise ToolError("invalid_arguments", "Name at least one change to recalculate.")
    return changes


def what_if_proposal(ctx: ToolContext, args: WhatIfArgs) -> ToolResult:
    """Recalculate the latest (or given) proposal with changed inputs; nothing is saved."""
    proposal = _proposal(ctx, "by_id" if args.proposal_id else "latest", args.proposal_id)
    snapshot = (proposal.params or {}).get("allocation_snapshot")
    if not snapshot:
        raise ToolError(
            "no_saved_calculation",
            "This proposal has no saved calculation; a new proposal has to be computed first.",
        )
    applied = [_normalise(item) for item in args.changes]
    changes = _changes(applied)
    try:
        outcome = what_if(snapshot, changes)
    except ValueError as exc:
        raise ToolError("cannot_recalculate", str(exc)) from exc

    before = snapshot["outputs"]["target_weights_pct"]
    after = outcome.result["target_weights_pct"]
    total = (proposal.metrics or {}).get("total_value")
    with_money = ctx.money_scope != "percent_only" and total is not None
    rows = []
    for ticker in sorted(before, key=lambda t: (-before[t], t)):
        row = {
            "ticker": ticker,
            "before_pct": before[ticker],
            "after_pct": after[ticker],
            "change_pp": round(after[ticker] - before[ticker], 2),
        }
        if with_money:
            row["value_usd_before"] = money(total * before[ticker] / 100)
            row["value_usd_after"] = money(total * after[ticker] / 100)
            row["value_usd_change"] = money(total * (after[ticker] - before[ticker]) / 100)
        rows.append(row)
    cash_before = snapshot["outputs"]["cash_target_pct"]
    cash_after = outcome.result["cash_target_pct"]
    return ToolResult(
        {
            "what_if_only": True,
            "note": "Recalculated copy. The saved proposal and the portfolio are unchanged.",
            "proposal_id": str(proposal.id),
            "applied": applied,
            "weights_basis": "share of total portfolio value including cash",
            "how_limits_work": "Company and sector limits are shares of total portfolio value, "
            "like the weights. Cash is at least the cash minimum; it is higher when the limits "
            "leave money that no company can take.",
            "rows": rows,
            "cash_before_pct": cash_before,
            "cash_after_pct": cash_after,
            "cash_change_pp": round(cash_after - cash_before, 2),
            "invested_before_pct": round(100 - cash_before, 2),
            "invested_after_pct": round(100 - cash_after, 2),
            "no_effect": [
                {"ticker": ticker, "reason": _WHAT_IF_NOTES[code]} for ticker, code in outcome.notes
            ],
            "constraints": outcome.result["constraints"],
        }
    )


READ_TOOLS: tuple[ToolSpec, ...] = (
    ToolSpec(
        "what_if_proposal",
        "Recalculate the latest proposal with changed inputs and return target weights before "
        "and after: another limit per company or sector, another cash reserve, another "
        "influence of filings, another confidence of a company's signal, or ignoring a signal. "
        "Use for any 'what if' question. Saves and changes nothing.",
        WhatIfArgs,
        ToolKind.READ,
        MoneyScope.AGGREGATE,
        run=what_if_proposal,
    ),
    ToolSpec(
        "get_portfolio_overview",
        "The selected portfolio as of the session date: total value, cash, result since "
        "purchase, positions with weights, sector split, and which tickers lack a fresh price. "
        "Use first for any question about what the person holds or how it is doing.",
        OverviewArgs,
        ToolKind.READ,
        MoneyScope.AGGREGATE,
        run=get_portfolio_overview,
    ),
    ToolSpec(
        "list_positions",
        "Positions of the selected portfolio sorted server-side (weight, result, ticker, value).",
        ListPositionsArgs,
        ToolKind.READ,
        MoneyScope.AGGREGATE,
        run=list_positions,
    ),
    ToolSpec(
        "get_proposal",
        "The active or latest target-weight proposal for this portfolio: status, parameters "
        "(filing influence, dropped/added tickers), counts of buys/sells, metrics, constraint "
        "check and the largest changes. Use before answering anything about weights, "
        "turnover, or accepting.",
        GetProposalArgs,
        ToolKind.READ,
        run=get_proposal,
    ),
    ToolSpec(
        "compare_current_vs_proposed",
        "Expected effect of the proposal: current vs equal vs proposed weights (expected "
        "return, volatility, return per unit of risk), turnover, and which positions hit the "
        "position cap. Model estimates, never forecasts.",
        CompareArgs,
        ToolKind.READ,
        run=compare_current_vs_proposed,
    ),
    ToolSpec(
        "explain_position",
        "Why one company has its weight: the proposal row (current → proposed, status, cap), "
        "the filing view behind it (bps, confidence, reasoning) and the verified quotes. "
        "The explanation chain weight ← view ← facts ← quotes.",
        ExplainPositionArgs,
        ToolKind.READ,
        run=explain_position,
    ),
    ToolSpec(
        "get_signal",
        "The latest filing view for a company (and optionally its history): sign in bps, "
        "confidence, grounding state, reasoning and verified quotes. Works for any company "
        "in the universe, held or not. Pass `tickers` (or nothing) to get latest vs previous "
        "view for many companies in one call.",
        GetSignalArgs,
        ToolKind.READ,
        run=get_signal,
    ),
    ToolSpec(
        "get_evidence",
        "All verified quotes behind one view (by view_id), with the EDGAR link.",
        GetEvidenceArgs,
        ToolKind.READ,
        run=get_evidence,
    ),
    ToolSpec(
        "find_candidates",
        "Companies in the universe with a positive, confident filing signal that the person "
        "does not hold. System signals the optimiser would consider — not a recommendation.",
        FindCandidatesArgs,
        ToolKind.READ,
        run=find_candidates,
    ),
    ToolSpec(
        "get_calendar",
        "Upcoming earnings, dividends and macro events (provider calendar) for the portfolio's "
        "companies or the whole universe.",
        GetCalendarArgs,
        ToolKind.READ,
        run=get_calendar,
    ),
    ToolSpec(
        "get_profile",
        "The person's current risk profile and the optimiser parameters it drives (position "
        "cap, view trust scale, covariance window, excluded sectors/tickers).",
        GetProfileArgs,
        ToolKind.READ,
        run=get_profile,
    ),
    ToolSpec(
        "check_profile_fit",
        "Does the selected portfolio respect the person's profile? Rows: position cap, sector "
        "cap, exclusions, minimum cash, horizon, realised one-year range vs the comfortable "
        "range — each with the limit, the current value and a status.",
        CheckProfileFitArgs,
        ToolKind.READ,
        run=check_profile_fit,
    ),
    ToolSpec(
        "get_transactions",
        "Recent records of the demo operations ledger (buys, sells, deposits, …). "
        "Append-only: nothing can be deleted, only compensated.",
        GetTransactionsArgs,
        ToolKind.READ,
        MoneyScope.LEDGER,
        run=get_transactions,
    ),
    ToolSpec(
        "get_price",
        "Last close of a company on or before a date (never real-time).",
        GetPriceArgs,
        ToolKind.READ,
        MoneyScope.AGGREGATE,
        run=get_price,
    ),
    ToolSpec(
        "get_news",
        "Recent news headlines (title, publisher, date) for one company in the universe, for ALL "
        "the portfolio's companies at once (scope=portfolio — one call, never per ticker), or "
        "the market. Headlines only: the system does not analyse news, and news never enters "
        "the filing signals or the optimiser.",
        GetNewsArgs,
        ToolKind.READ,
        run=get_news,
    ),
    ToolSpec(
        "list_portfolios",
        "The person's portfolios (names, kind, position counts). Use before switching context.",
        ListPortfoliosArgs,
        ToolKind.READ,
        run=list_portfolios,
    ),
    ToolSpec(
        "show_screen",
        "Render a button that opens a screen of the interface (optionally a company page). "
        "You do not navigate yourself.",
        ShowScreenArgs,
        ToolKind.READ,
        run=show_screen,
    ),
)
