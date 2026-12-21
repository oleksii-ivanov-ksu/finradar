"""Build the (PII-free) context Sofia reasons over.

Only documents and numbers go to the model: weights, per-position P&L in percent, the
profile constraints, the active proposal's reasons, and the latest views with their
reasoning and *grounded* quotes. No user name, e-mail, absolute balances, or action log.
Every view and quote carries an ID the model must cite (``[view:<id>]``, ``[quote:<id>#n]``).
"""

import hashlib
import json
from dataclasses import dataclass, field
from datetime import UTC, date, datetime, timedelta

from apps.analysis.models import InvestmentView
from apps.analysis.services import ViewService
from apps.market.models import Instrument
from apps.portfolios.models import Portfolio
from apps.portfolios.services import ProposalService, ValuationService
from apps.users.services import ProfileService

MAX_QUOTES_PER_VIEW = 3


@dataclass(frozen=True, slots=True)
class AssistantContext:
    text: str
    views: dict[str, InvestmentView]  # id -> view (for citation resolution)
    digest: str
    tickers: list[str] = field(default_factory=list)


class ContextBuilder:
    def header(self, portfolio: Portfolio | None, user, as_of: date | None = None) -> str:
        """Short session header for the tool-calling mode: enough to pick the right tool.

        Names, weights and IDs only; the details are fetched on demand by tools.
        """
        lines = [
            f"Mode: {'historical snapshot as of ' + as_of.isoformat() if as_of else 'current portfolio (today ' + date.today().isoformat() + ')'}."
        ]
        profile = ProfileService.current(user)
        if profile:
            params = ProfileService.parameters(profile)
            depth = {
                "brief": "brief — the essentials only",
                "numbers": "with numbers and quotes",
                "novice": "step by step, plain words, define terms",
            }.get(params.behaviour.get("explanation_depth", ""), "brief — the essentials only")
            lines.append(
                f"Risk profile: {params.label} (version {profile.version}). "
                f"Preferred explanation depth: {depth}."
            )
        else:
            lines.append("Risk profile: not filled in.")
        if portfolio is None:
            lines.append("Portfolio: none selected. Company questions still work via get_signal.")
            return "\n".join(lines)
        positions = list(portfolio.positions.select_related("instrument"))
        tickers = ", ".join(sorted(p.instrument.ticker for p in positions)) or "no positions"
        lines.append(
            f"Portfolio: '{portfolio.name[:120]}' ({len(positions)} positions: {tickers})."
        )
        latest = ProposalService.for_portfolio(portfolio).first()
        if latest is None:
            lines.append("Proposal: none computed yet.")
        else:
            status = "stale" if ProposalService.is_stale(latest) else latest.status
            active = " (accepted as target)" if portfolio.active_proposal_id == latest.id else ""
            lines.append(
                f"Latest proposal: id {latest.id}, status {status}{active}, filing influence "
                f"{(latest.metrics or {}).get('tilt_label') or (latest.params or {}).get('tilt_strength')}."
            )
        return "\n".join(lines)

    def build(
        self,
        portfolio: Portfolio | None,
        user,
        as_of: date | None = None,
        extra_tickers: list[str] | None = None,
    ) -> AssistantContext:
        parts: list[str] = []
        views: dict[str, InvestmentView] = {}
        tickers: list[str] = []
        as_of_dt = datetime.combine(
            (as_of or date.today()) + timedelta(days=1), datetime.min.time(), tzinfo=UTC
        )

        profile = ProfileService.current(user)
        if profile is not None:
            params = ProfileService.parameters(profile)
            parts.append(
                "RISK PROFILE: "
                f"{params.label}; position cap {params.max_position_weight:.0%}; "
                f"horizon ≈ {params.horizon_years} y.; excluded sectors: {', '.join(params.excluded_sectors) or 'none'}; "
                f"reaction to a −20% drawdown: {params.drawdown_reaction}."
            )

        if portfolio is not None:
            valuation = ValuationService().valuate(portfolio, as_of)
            rows = []
            for p in valuation.positions:
                tickers.append(p.ticker)
                weight = f"{p.weight:.1f}%" if p.weight is not None else "no price"
                pnl = f"{p.pnl_pct:+.1f}%" if p.pnl_pct is not None else "no data"
                rows.append(
                    f"- {p.ticker} ({p.name}, {p.sector or 'sector unknown'}): share {weight}, result since purchase {pnl}"
                )
            parts.append(
                f"PORTFOLIO '{portfolio.name}' (positions, shares of portfolio value):\n"
                + ("\n".join(rows) or "- empty")
            )
            if not valuation.complete:
                parts.append(
                    f"Note: no fresh price for {', '.join(valuation.missing)} — the valuation is incomplete."
                )

            proposal = (
                ProposalService.get(portfolio, portfolio.active_proposal_id)
                if portfolio.active_proposal_id
                else None
            )
            if proposal is None:
                proposal = next(
                    (p for p in ProposalService.for_portfolio(portfolio) if p.status == "ready"),
                    None,
                )
            if proposal is not None:
                lines = [
                    f"- {r['ticker']}: now {r['base']:.1f}% → proposed {r['target']:.1f}% (equal shares {r['equal']:.1f}%); {r.get('label', '')}"
                    + (
                        f"; view {r['view_bps']:+d} bps ({r.get('confidence')}) [view:{r['view_id']}]"
                        if r.get("view_id")
                        else ""
                    )
                    for r in proposal.reasons
                ]
                status = (
                    "accepted as target"
                    if portfolio.active_proposal_id == proposal.id
                    else "not accepted"
                )
                m = proposal.metrics
                parts.append(
                    f"SHARE PROPOSAL ({status}, filing influence: {m.get('tilt_label', '')}, "
                    f"deviation from equal shares {m.get('active_share_pct', 0)}%, signals used {m.get('views_used', 0)}):\n"
                    + "\n".join(lines)
                )

        for ticker in extra_tickers or []:
            if ticker not in tickers:
                tickers.append(ticker)
        instruments = list(Instrument.objects.filter(ticker__in=tickers))
        if instruments:
            latest = ViewService.latest_per_instrument(
                instruments, as_of=as_of_dt
            ).prefetch_related("evidence")
            blocks = []
            for v in sorted(latest, key=lambda x: x.instrument.ticker):
                views[str(v.id)] = v
                quotes = [
                    f"  [quote:{v.id}#{e.position}] «{e.quote}»"
                    for e in v.evidence.all()
                    if e.grounded
                ][:MAX_QUOTES_PER_VIEW]
                blocks.append(
                    f"[view:{v.id}] {v.instrument.ticker}, {v.filing_type} of {v.filing_date.isoformat()}: view {v.view_bps:+d} bps, "
                    f"confidence {v.confidence}.\n  Reasoning: {v.reasoning}\n"
                    + ("\n".join(quotes) if quotes else "  (no verified quotes)")
                )
            if blocks:
                parts.append(
                    "FILING SIGNALS (latest report per company; quotes verified in the primary source text):\n"
                    + "\n".join(blocks)
                )

        text = "\n\n".join(parts) if parts else "No portfolio data yet."
        digest = hashlib.sha256(json.dumps({"t": text}).encode()).hexdigest()[:16]
        return AssistantContext(text=text, views=views, digest=digest, tickers=tickers)
