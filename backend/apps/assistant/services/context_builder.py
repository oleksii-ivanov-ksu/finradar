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
                "ПРОФІЛЬ РИЗИКУ: "
                f"{params.label}; ліміт частки позиції {params.max_position_weight:.0%}; "
                f"горизонт ≈ {params.horizon_years} р.; виключені сектори: {', '.join(params.excluded_sectors) or 'немає'}; "
                f"реакція на просадку −20 %: {params.drawdown_reaction}."
            )

        if portfolio is not None:
            valuation = ValuationService().valuate(portfolio, as_of)
            rows = []
            for p in valuation.positions:
                tickers.append(p.ticker)
                weight = f"{p.weight:.1f} %" if p.weight is not None else "немає ціни"
                pnl = f"{p.pnl_pct:+.1f} %" if p.pnl_pct is not None else "немає даних"
                rows.append(
                    f"- {p.ticker} ({p.name}, {p.sector or 'сектор невідомий'}): частка {weight}, результат з купівлі {pnl}"
                )
            parts.append(
                f"ПОРТФЕЛЬ «{portfolio.name}» (позиції, частки від вартості портфеля):\n"
                + ("\n".join(rows) or "- порожній")
            )
            if not valuation.complete:
                parts.append(
                    f"Увага: немає свіжої ціни для {', '.join(valuation.missing)} — оцінка неповна."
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
                    f"- {r['ticker']}: зараз {r['base']:.1f} % → пропоновано {r['target']:.1f} % (рівні частки {r['equal']:.1f} %); {r.get('label', '')}"
                    + (
                        f"; погляд {r['view_bps']:+d} бп ({r.get('confidence')}) [view:{r['view_id']}]"
                        if r.get("view_id")
                        else ""
                    )
                    for r in proposal.reasons
                ]
                status = (
                    "прийнята як цільова"
                    if portfolio.active_proposal_id == proposal.id
                    else "не прийнята"
                )
                m = proposal.metrics
                parts.append(
                    f"ПРОПОЗИЦІЯ ЧАСТОК ({status}, вплив звітності: {m.get('tilt_label', '')}, "
                    f"відхилення від рівних часток {m.get('active_share_pct', 0)} %, сигналів враховано {m.get('views_used', 0)}):\n"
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
                    f"[view:{v.id}] {v.instrument.ticker}, {v.filing_type} від {v.filing_date.isoformat()}: погляд {v.view_bps:+d} бп, "
                    f"впевненість {v.confidence}.\n  Обґрунтування: {v.reasoning}\n"
                    + ("\n".join(quotes) if quotes else "  (підтверджених цитат немає)")
                )
            if blocks:
                parts.append(
                    "СИГНАЛИ ЗІ ЗВІТНОСТІ (останній звіт кожної компанії, цитати перевірені в тексті першоджерела):\n"
                    + "\n".join(blocks)
                )

        text = "\n\n".join(parts) if parts else "Даних про портфель ще немає."
        digest = hashlib.sha256(json.dumps({"t": text}).encode()).hexdigest()[:16]
        return AssistantContext(text=text, views=views, digest=digest, tickers=tickers)
