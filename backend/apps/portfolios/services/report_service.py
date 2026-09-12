"""Everything the printable report needs, assembled by IDs (no re-computation, no LLM)."""

from datetime import UTC, date, datetime, timedelta

from django.utils.translation import gettext as _

from apps.analysis.services import ViewService
from apps.market.models import Instrument
from apps.portfolios.models import Portfolio
from apps.portfolios.services.proposal_service import ProposalService
from apps.portfolios.services.valuation_service import ValuationService
from apps.users.services import ProfileMapper, ProfileService


class ReportService:
    def build(self, portfolio: Portfolio, as_of: date | None = None) -> dict:
        as_of = as_of or date.today()
        valuation = ValuationService().valuate(portfolio, as_of)
        profile = portfolio.profile_version or ProfileService.current(portfolio.owner)
        proposal = (
            ProposalService.get(portfolio, portfolio.active_proposal_id)
            if portfolio.active_proposal_id
            else None
        )
        tickers = [p.ticker for p in valuation.positions]
        instruments = list(Instrument.objects.filter(ticker__in=tickers))
        as_of_dt = datetime.combine(as_of + timedelta(days=1), datetime.min.time(), tzinfo=UTC)
        views = {
            v.instrument.ticker: v
            for v in ViewService.latest_per_instrument(
                instruments, as_of=as_of_dt
            ).prefetch_related("evidence")
        }
        reasons = {r["ticker"]: r for r in (proposal.reasons if proposal else [])}

        positions = []
        for p in valuation.positions:
            view = views.get(p.ticker)
            positions.append(
                {
                    "ticker": p.ticker,
                    "name": p.name,
                    "sector": p.sector,
                    "weight": p.weight,
                    "pnl_pct": p.pnl_pct,
                    "target_weight": reasons.get(p.ticker, {}).get("target"),
                    "reason": reasons.get(p.ticker, {}).get("label"),
                    "view": None
                    if view is None
                    else {
                        "id": str(view.id),
                        "filing_type": view.filing_type,
                        "filing_date": view.filing_date.isoformat(),
                        "view_bps": view.view_bps,
                        "confidence": view.confidence,
                        "reasoning": view.reasoning,
                        "edgar_url": view.edgar_url,
                        "grounding": view.grounding,
                        "source": view.source,
                        "model": view.model,
                        "evidence": [
                            {
                                "position": e.position,
                                "quote": e.quote,
                                "grounded": e.grounded,
                                "method": e.method,
                            }
                            for e in view.evidence.all()
                        ],
                    },
                }
            )
        params = ProfileService.parameters(profile) if profile else None
        return {
            "generated_at": datetime.now(UTC).isoformat(),
            "as_of": as_of.isoformat(),
            "portfolio": {
                "name": portfolio.name,
                "kind": portfolio.kind,
                "benchmark": portfolio.benchmark,
            },
            "valuation": {
                "total_value": str(valuation.total_value),
                "invested": str(valuation.invested),
                "pnl_pct": valuation.pnl_pct,
                "cash": str(valuation.cash),
                "complete": valuation.complete,
                "missing": valuation.missing,
                "by_sector": valuation.by_sector,
            },
            "profile": None
            if params is None
            else {
                "label": params.label,
                "version": profile.version,
                "explanation": ProfileMapper.explain(params),
            },
            "proposal": None
            if proposal is None
            else {
                "id": str(proposal.id),
                "status": proposal.status,
                "as_of": proposal.as_of.isoformat(),
                "metrics": proposal.metrics,
                "constraints": proposal.constraints,
                "params": proposal.params,
                "profile_version": proposal.profile_version.version,
            },
            "positions": positions,
            "method": {
                "architecture": "one_stage",
                "note": _(
                    "Views are produced by a single LLM call over the filing text and quantitative context; every quote is verified in the primary source. Shares come from Black-Litterman with a tilt only on confident positive views, within the profile constraints."
                ),
            },
        }
