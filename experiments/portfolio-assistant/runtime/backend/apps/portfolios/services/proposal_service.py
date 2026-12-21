"""Build a target allocation from the portfolio, the profile and the latest views.

Pipeline (the "BL-Filing+" strategy validated in the research backtest):

1. universe = current positions ∪ extra tickers − profile exclusions;
2. covariance from daily closes over the profile's window, strictly before ``as_of``;
3. views available before ``as_of``; only confident (medium/high) positive views enter
   Black-Litterman (others are reported as «слабкий/негативний сигнал — без змін»);
4. equal-weight prior tilted by the posterior (``tilt_strength`` = «вплив звітності»);
5. final-constraint verification and per-ticker reasons linked to view IDs.
"""

import hashlib
import logging
from dataclasses import asdict
from datetime import UTC, date, datetime, timedelta
from pathlib import Path

import numpy as np
import pandas as pd
from django.db import transaction
from django.utils import timezone
from django.utils.translation import gettext as _

from apps.analysis.services import ViewService
from apps.market.models import Instrument
from apps.market.services import MacroService, PriceService
from apps.portfolios.models import Decision, Portfolio, ProposalVersion
from apps.portfolios.services.valuation_service import ValuationService
from apps.users.services import INDUSTRY_SCREENS, ProfileService
from finradar_core.pipeline import calibrate_sigma
from finradar_core.portfolio import (
    PortfolioConstraints,
    ViewData,
    apply_sector_caps,
    check_constraints,
    check_feasibility,
    compute_bl_returns,
    compute_prior,
    tilt_weights,
    view_tilt_weights,
)
from finradar_core.portfolio.black_litterman import DEFAULT_DELTA, DEFAULT_TAU
from finradar_core.portfolio.constraints import invested_part_limit, round_targets_with_cash
from finradar_core.portfolio.replay import (
    SNAPSHOT_VERSION,
    implementation_fingerprint,
    seal_snapshot,
)

logger = logging.getLogger(__name__)

MIN_WEIGHT = 0.005
DEFAULT_METHOD = "bl_view_tilt"  # or "bl_zscore_tilt" (research replica)
MIN_OBSERVATIONS = 60
USABLE_CONFIDENCE = ("medium", "high")
TILT_WORDS = {0.0: "off", 0.5: "cautious", 1.0: "moderate", 2.0: "decisive"}


class ProposalService:
    # --- queries ---------------------------------------------------------------

    @staticmethod
    def for_portfolio(portfolio: Portfolio):
        return portfolio.proposals.select_related("profile_version").order_by("-created_at")

    @staticmethod
    def get(portfolio: Portfolio, proposal_id) -> ProposalVersion | None:
        return (
            portfolio.proposals.filter(id=proposal_id)
            .select_related("profile_version", "portfolio")
            .first()
        )

    @staticmethod
    def is_stale(proposal: ProposalVersion) -> bool:
        """Profile changed or the ledger moved since the proposal was computed."""
        if proposal.status != ProposalVersion.Status.READY or proposal.applied_at is not None:
            return False
        current = ProfileService.current(proposal.portfolio.owner)
        if current is not None and current.id != proposal.profile_version_id:
            return True
        if proposal.portfolio_snapshot_at is None:
            return False
        moved = proposal.portfolio.transactions.filter(
            created_at__gt=proposal.portfolio_snapshot_at
        ).exists()
        return moved or (proposal.expires_at is not None and proposal.expires_at < timezone.now())

    # --- creation ----------------------------------------------------------------

    def create(
        self,
        portfolio: Portfolio,
        user,
        *,
        tilt_strength: float = 1.0,
        extra_tickers: list[str] | None = None,
        drop_tickers: list[str] | None = None,
        as_of: date | None = None,
        method: str = DEFAULT_METHOD,
    ) -> tuple[ProposalVersion | None, str]:
        profile = portfolio.profile_version or ProfileService.current(user)
        if profile is None:
            return None, _("Fill in the risk profile first.")
        if not 0.0 <= tilt_strength <= 2.0:
            return None, _("Filing influence must be between 0 and 2.")
        if method not in ("bl_view_tilt", "bl_zscore_tilt"):
            return None, _("Unknown optimization method.")
        proposal = ProposalVersion.objects.create(
            portfolio=portfolio,
            profile_version=profile,
            created_by=user,
            as_of=as_of or date.today(),
            params={
                "tilt_strength": tilt_strength,
                "extra_tickers": [t.upper() for t in extra_tickers or []],
                "drop_tickers": [t.upper() for t in drop_tickers or []],
                "method": method,
            },
            portfolio_snapshot_at=timezone.now(),
            expires_at=timezone.now() + timedelta(days=7),
        )
        return proposal, ""

    # --- computation -------------------------------------------------------------

    def compute(self, proposal: ProposalVersion) -> tuple[bool, str]:
        if proposal.params.get("allocation_snapshot"):
            return False, _(
                "This proposal has a saved calculation; create a new proposal to recalculate."
            )
        proposal.status = ProposalVersion.Status.RUNNING
        proposal.save(update_fields=["status", "updated_at"])
        try:
            self._compute(proposal)
        except Exception as exc:  # noqa: BLE001 - recorded on the proposal
            logger.exception("proposal %s failed", proposal.id)
            proposal.status = ProposalVersion.Status.FAILED
            proposal.error = f"{type(exc).__name__}: {exc}"[:1000]
            proposal.finished_at = timezone.now()
            proposal.save(update_fields=["status", "error", "finished_at", "updated_at"])
            return False, proposal.error
        return True, ""

    def _compute(self, proposal: ProposalVersion) -> None:
        portfolio, profile = proposal.portfolio, proposal.profile_version
        params = ProfileService.parameters(profile)
        as_of = proposal.as_of
        as_of_dt = datetime.combine(as_of + timedelta(days=1), datetime.min.time(), tzinfo=UTC)

        valuation = ValuationService().valuate(portfolio, as_of)
        # Weights are shares of the WHOLE portfolio (positions + cash) — the same basis the
        # positions table uses. Caps are therefore caps of total value, the cash target is
        # explicit (at least the profile's minimum), and applying a plan makes the next
        # computation find nothing to trade instead of shrinking the invested part again.
        invested_value = float(valuation.market_value)
        total_value = invested_value + float(valuation.cash)
        investable = max(0.0, 1.0 - params.min_cash_weight)
        values = {p.ticker: float(p.value) for p in valuation.positions if p.value is not None}
        base = {
            t: round(v / total_value * 100, 4) if total_value else 0.0 for t, v in values.items()
        }
        tickers = sorted(set(base) | set(proposal.params.get("extra_tickers", [])))
        instruments = {i.ticker: i for i in Instrument.objects.filter(ticker__in=tickers)}
        sectors = {t: instruments[t].sector for t in tickers if t in instruments}
        banned_industries = {
            name for key in params.excluded_industries for name in INDUSTRY_SCREENS.get(key, [])
        }
        # Positions the investor chose to close in this proposal: weight 0, sold in full.
        dropped = {t for t in proposal.params.get("drop_tickers", []) if t in base}
        excluded = {
            t
            for t in tickers
            if t in profile.excluded_tickers
            or sectors.get(t) in params.excluded_sectors
            or (t in instruments and (instruments[t].industry or "") in banned_industries)
        }
        universe = [t for t in tickers if t in instruments and t not in excluded | dropped]
        if len(universe) < 2:
            raise ValueError(_("Optimization needs at least two allowed positions."))

        constraints = PortfolioConstraints(
            max_asset_weight=params.max_position_weight,
            max_sector_weight=params.max_sector_weight,
            excluded_tickers=frozenset(set(profile.excluded_tickers) | excluded | dropped),
            excluded_sectors=frozenset(params.excluded_sectors),
            min_cash=params.min_cash_weight,
            max_cash=1.0,
        )
        infeasible = check_feasibility(constraints, universe, sectors)
        if infeasible:
            raise ValueError(infeasible)

        lookback_days = int(params.covariance_window_months * 21)
        prices = PriceService.close_frame(
            [instruments[t] for t in universe],
            as_of - timedelta(days=int(lookback_days * 1.6) + 30),
            as_of,
        )
        prices = prices.dropna(axis=1, how="all") if not prices.empty else prices
        usable = [
            t
            for t in universe
            if t in prices.columns and prices[t].dropna().shape[0] >= MIN_OBSERVATIONS + 1
        ]
        if len(usable) < 2:
            raise ValueError(
                _("Not enough price history to estimate risk (60+ trading days needed).")
            )
        prices = prices[usable].dropna()
        lookback = min(lookback_days, len(prices) - 1)

        views = {
            v.instrument.ticker: v
            for v in ViewService.latest_per_instrument(
                [instruments[t] for t in usable], as_of=as_of_dt
            )
        }
        view_inputs: list[ViewData] = []
        reasons: dict[str, dict] = {}
        for ticker in usable:
            view = views.get(ticker)
            if view is None:
                reasons[ticker] = {"status": "no_view", "label": _("no fresh report — not lifted")}
                continue
            entry = {
                "view_id": str(view.id),
                "view_bps": view.view_bps,
                "confidence": view.confidence,
                "filing_type": view.filing_type,
                "filing_date": view.filing_date.isoformat(),
            }
            if view.view_bps <= 0:
                reasons[ticker] = {
                    **entry,
                    "status": "negative",
                    "label": _("negative signal — not lifted"),
                }
            elif view.confidence not in USABLE_CONFIDENCE:
                reasons[ticker] = {
                    **entry,
                    "status": "weak",
                    "label": _("weak signal — not lifted"),
                }
            else:
                dispersion = (view.quant or {}).get("dispersion")
                sigma = calibrate_sigma(
                    view.confidence, sigma_scale=params.sigma_scale, analyst_dispersion=dispersion
                )
                view_inputs.append(
                    ViewData(
                        ticker=ticker,
                        view_bps=view.view_bps,
                        confidence=view.confidence,
                        sigma=sigma,
                    )
                )
                reasons[ticker] = {
                    **entry,
                    "status": "used",
                    "label": _("used"),
                    "sigma": round(sigma, 4),
                }

        tilt = float(proposal.params.get("tilt_strength", 1.0))
        method = proposal.params.get("method", DEFAULT_METHOD)
        # Product reading of a view: expected quarterly out-performance vs the asset's
        # equilibrium return (annualised ×4). The research replica keeps raw absolute bps.
        posterior, cov = compute_bl_returns(
            prices,
            view_inputs,
            usable,
            pd.Timestamp(as_of),
            lookback=lookback,
            relative_views=method != "bl_zscore_tilt",
            periods_per_year=1 if method == "bl_zscore_tilt" else 4,
        )
        # Limits are shares of total value; the stages below work on the invested part.
        max_weight = invested_part_limit(params.max_position_weight, params.min_cash_weight)
        max_sector = invested_part_limit(params.max_sector_weight, params.min_cash_weight)
        n = len(usable)
        equal = np.full(n, 1.0 / n)
        # Current invested shares over the same assets (renormalised so excluded or
        # unpriced positions do not distort the comparison).
        # Current shares over the same assets, renormalised (metrics compare allocations
        # of the invested part; excluded or unpriced positions do not distort it).
        current = np.array([base.get(t, 0.0) / 100 for t in usable])
        current = current / current.sum() if current.sum() > 0 else equal.copy()
        if method == "bl_zscore_tilt":  # research replica: z-score of the posterior level
            target = tilt_weights(
                posterior,
                tilt_strength=tilt if view_inputs else 0.0,
                max_weight=max_weight,
                min_weight=MIN_WEIGHT,
                allow_cash=True,
            )
            multipliers = None
        else:  # product default: only assets the views lifted move; others stay equal
            prior = compute_prior(cov, equal)
            used = {v.ticker for v in view_inputs}
            target, multipliers = view_tilt_weights(
                posterior,
                prior,
                tilt_strength=tilt if view_inputs else 0.0,
                max_weight=max_weight,
                min_weight=MIN_WEIGHT,
                allow_cash=True,  # a cap that prevents full investment leaves the rest in cash
                eligible=np.array([t in used for t in usable]),
            )
        for i, ticker in enumerate(usable):
            if multipliers is not None and ticker in reasons:
                reasons[ticker]["multiplier"] = round(float(multipliers[i]), 3)
        # Sector cap from the profile: clip over-cap sectors, hand the excess to the others.
        before_caps = target.copy()
        target = apply_sector_caps(
            target,
            [sectors.get(t, "unknown") for t in usable],
            max_sector,
            max_weight,
        )
        for i, ticker in enumerate(usable):
            if target[i] < before_caps[i] - 1e-9 and ticker in reasons:
                reasons[ticker]["sector_capped"] = True

        # ``target`` is the allocation of the investable part (metrics compare allocations);
        # the stored weights are shares of total value.
        target_total = target * investable
        target_raw = {t: float(w) for t, w in zip(usable, target_total, strict=True)}
        target_rounded, cash_rounded = round_targets_with_cash(target_raw)
        target_weights = {t: round(w * 100, 2) for t, w in target_rounded.items()}
        for ticker in excluded:
            target_weights[ticker] = 0.0
            reasons[ticker] = {"status": "excluded", "label": _("excluded by profile — weight 0")}
        for ticker in dropped:
            target_weights[ticker] = 0.0
            reasons[ticker] = {"status": "dropped", "label": _("removed by you — sell all")}
        for ticker in universe:
            if ticker not in usable and ticker not in target_weights:
                target_weights[ticker] = 0.0
                reasons[ticker] = {
                    "status": "no_prices",
                    "label": _("no price history — not included"),
                }

        cash_pct = round(cash_rounded * 100, 2)
        report = check_constraints(
            {t: w / 100 for t, w in target_weights.items()}, cash_pct / 100, constraints, sectors
        )
        if not report.feasible:
            raise ValueError(
                "Final rounded allocation violates constraints: "
                + "; ".join(violation.message for violation in report.violations)
            )
        # «Рівні частки» of the investable part, each capped like any other position.
        equal_share = min(investable / n, params.max_position_weight) * 100
        equal_weights = {t: round(equal_share, 2) for t in usable}
        reasons_list = [
            {
                "ticker": t,
                "base": base.get(t, 0.0),
                "equal": equal_weights.get(t, 0.0),
                "target": target_weights.get(t, 0.0),
                "delta_pp": round(target_weights.get(t, 0.0) - equal_weights.get(t, 0.0), 2),
                **self._trade(base.get(t, 0.0), target_weights.get(t, 0.0), total_value),
                **reasons.get(t, {}),
            }
            for t in sorted(target_weights, key=lambda x: -target_weights[x])
        ]
        buys = sum(r["trade_amount"] for r in reasons_list if r["action"] == "buy")
        sells = -sum(r["trade_amount"] for r in reasons_list if r["action"] == "sell")

        proposal.params["allocation_snapshot"] = seal_snapshot(
            {
                "schema_version": SNAPSHOT_VERSION,
                "scope": "target_allocation_not_executed_holdings",
                "as_of": as_of.isoformat(),
                "implementation": implementation_fingerprint(),
                "service_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
                "inputs": {
                    "tickers": usable,
                    "sectors": sectors,
                    "covariance": cov.tolist(),
                    "admitted_views": [asdict(view) for view in view_inputs],
                    "zero_weight_tickers": sorted(set(target_weights) - set(usable)),
                    "settings": {
                        "method": method,
                        "tilt_strength": tilt,
                        "delta": DEFAULT_DELTA,
                        "tau": DEFAULT_TAU,
                        "relative_views": method != "bl_zscore_tilt",
                        "periods_per_year": 1 if method == "bl_zscore_tilt" else 4,
                        "min_weight": MIN_WEIGHT,
                        "dead_zone": 0.05,
                    },
                    "constraints": {
                        **asdict(constraints),
                        "excluded_tickers": sorted(constraints.excluded_tickers),
                        "excluded_sectors": sorted(constraints.excluded_sectors),
                    },
                },
                "source_context": {
                    "profile_version_id": str(proposal.profile_version_id),
                    "profile_parameters": asdict(params),
                    "lookback": lookback,
                    "price_history": {
                        "dates": [d.isoformat() for d in prices.index],
                        "tickers": list(prices.columns),
                        "values": prices.values.tolist(),
                    },
                    "views": {
                        ticker: {
                            "id": str(view.id),
                            "filing_id": str(view.filing_id) if view.filing_id else None,
                            "run_id": str(view.run_id) if view.run_id else None,
                            "view_bps": view.view_bps,
                            "confidence": view.confidence,
                            "reasoning": view.reasoning,
                            "architecture_id": view.architecture_id,
                            "model": view.model,
                            "dispersion": (view.quant or {}).get("dispersion"),
                            "filing_date": view.filing_date.isoformat(),
                            "available_at": view.available_at.isoformat()
                            if view.available_at
                            else None,
                            "evidence": [
                                {**item, "id": str(item["id"])}
                                for item in view.evidence.values(
                                    "id", "position", "quote", "grounded", "score", "method"
                                )
                            ],
                        }
                        for ticker, view in views.items()
                    },
                },
                "outputs": {
                    "prior": compute_prior(cov, equal).tolist(),
                    "posterior": posterior.tolist(),
                    "before_sector_caps": before_caps.tolist(),
                    "after_sector_caps": target.tolist(),
                    "raw_total_weights": target_raw,
                    "multipliers": None if multipliers is None else multipliers.tolist(),
                    "target_weights_pct": target_weights,
                    "cash_target_pct": cash_pct,
                },
            }
        )
        proposal.universe = universe
        proposal.base_weights = base
        proposal.target_weights = target_weights
        proposal.reasons = reasons_list
        proposal.constraints = {
            "feasible": report.feasible,
            "violations": [asdict(v) for v in report.violations],
        }
        rf = MacroService.risk_free_rate(as_of)
        proposal.metrics = {
            **self._metrics(
                equal, target, posterior, cov, tilt, len(view_inputs), current, rf[0] if rf else 0.0
            ),
            "risk_free_rate_pct": rf[0] if rf else None,
            "risk_free_date": rf[1].isoformat() if rf else None,
            "cash_target_pct": cash_pct,  # share of total value kept in cash (min cash + caps)
            "invested_value": round(invested_value, 2),
            "total_value": round(total_value, 2),
            "min_cash_pct": round(params.min_cash_weight * 100, 2),
            "cash_value": round(float(portfolio.cash), 2),
            "turnover_pct": round(0.5 * sum(abs(r["target"] - r["base"]) for r in reasons_list), 2),
            "buy_total": round(buys, 2),
            "sell_total": round(sells, 2),
        }
        proposal.status = ProposalVersion.Status.READY
        proposal.error = ""
        proposal.finished_at = timezone.now()
        proposal.save()

    @staticmethod
    def _trade(base_pct: float, target_pct: float, invested_value: float) -> dict:
        """Indicative trade to move a position from its current share to the target one.
        Below 0.25 pp (or $25) nothing is worth doing, so the position is a hold."""
        amount = round((target_pct - base_pct) / 100 * invested_value, 2)
        if abs(target_pct - base_pct) < 0.25 or abs(amount) < 25:
            return {"action": "hold", "trade_amount": 0.0}
        return {"action": "buy" if amount > 0 else "sell", "trade_amount": amount}

    @staticmethod
    def _metrics(
        equal: np.ndarray,
        target: np.ndarray,
        mu: np.ndarray,
        cov: np.ndarray,
        tilt: float,
        views_used: int,
        current: np.ndarray | None = None,
        risk_free_pct: float = 0.0,
    ) -> dict:
        rf = risk_free_pct / 100.0

        def ratio(w: np.ndarray) -> float | None:
            """Return per unit of risk = (expected return − risk-free) / volatility."""
            risk = float(np.sqrt(w @ cov @ w))
            return round((float(w @ mu) - rf) / risk, 3) if risk > 0 else None

        def vol(w: np.ndarray) -> float:
            return round(float(np.sqrt(w @ cov @ w)) * 100, 2)

        current_metrics = (
            {
                "expected_return_current_pct": round(float(current @ mu) * 100, 2),
                "volatility_current_pct": vol(current),
                "return_per_risk_current": ratio(current),
                "active_share_vs_current_pct": round(
                    float(0.5 * np.abs(target - current).sum()) * 100, 2
                ),
            }
            if current is not None
            else {}
        )
        return {
            **current_metrics,
            "volatility_equal_pct": vol(equal),
            "tilt_strength": tilt,
            "tilt_label": _(TILT_WORDS.get(tilt, "cautious" if tilt < 1 else "decisive")),
            "views_used": views_used,
            "return_per_risk_equal": ratio(equal),
            "return_per_risk_target": ratio(target),
            "expected_return_equal_pct": round(float(equal @ mu) * 100, 2),
            "expected_return_target_pct": round(float(target @ mu) * 100, 2),
            "volatility_target_pct": round(float(np.sqrt(target @ cov @ target)) * 100, 2),
            "active_share_pct": round(float(0.5 * np.abs(target - equal).sum()) * 100, 2),
            "basis": _(
                "model estimate based on price covariance and filing views; not a forecast or a guarantee"
            ),
        }

    # --- decisions -------------------------------------------------------------------

    @transaction.atomic
    def decide(
        self, proposal: ProposalVersion, user, action: str, reason: str = ""
    ) -> tuple[Decision | None, str]:
        if action not in Decision.Action.values:
            return None, _("Unknown action.")
        if action in (Decision.Action.ACCEPT, Decision.Action.RESTORE):
            if proposal.status != ProposalVersion.Status.READY:
                return None, _("Only a ready proposal can be accepted.")
            if self.is_stale(proposal):
                return None, _(
                    "The proposal is stale: the profile or portfolio changed. Recompute it."
                )
            if not proposal.constraints.get("feasible", False):
                return None, _(
                    "The proposal violates the profile constraints and cannot be accepted."
                )
            portfolio = proposal.portfolio
            portfolio.active_proposal = proposal
            portfolio.save(update_fields=["active_proposal", "updated_at"])
        decision = Decision.objects.create(
            proposal=proposal, user=user, action=action, reason=reason[:500]
        )
        return decision, ""
