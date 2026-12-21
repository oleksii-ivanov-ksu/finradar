"""«Відповідність портфеля профілю»: parameter · limit · current state · fit.

Whole-portfolio shares (positions + cash) are compared with the profile's limits; the
realised one-year range comes from the ledger-based value series. Rows carry codes and
numbers only — labels are rendered by the client. The same rows feed Sofia's
``check_profile_fit`` tool and the overview alert, so the three never disagree.
"""

from dataclasses import asdict, dataclass
from datetime import date, timedelta
from typing import Any

from apps.portfolios.models import Portfolio
from apps.portfolios.services.valuation_service import ValuationService
from apps.users.models import InvestorProfileVersion
from apps.users.services.profile_service import ProfileService
from apps.users.services.questionnaire import INDUSTRY_SCREENS

MIN_HISTORY_DAYS = 200


@dataclass(frozen=True, slots=True)
class ComplianceRow:
    code: str  # position_cap | sector_cap | excluded | min_cash | horizon | realised_range
    limit: float | str | None
    actual: float | str | None
    subject: str  # ticker / sector / — (what the actual refers to)
    status: str  # ok | breached | borderline | no_data
    detail: dict[str, Any] | None = None


class ComplianceService:
    @staticmethod
    def rows(
        portfolio: Portfolio, profile: InvestorProfileVersion, as_of: date | None = None
    ) -> list[ComplianceRow]:
        """Check the portfolio against the profile, today or on a past date ``as_of``."""
        as_of = as_of or date.today()
        params = ProfileService.parameters(profile)
        valuation = ValuationService().valuate(portfolio, as_of)
        total = float(valuation.total_value) if valuation.total_value else 0.0
        rows: list[ComplianceRow] = []

        weights = {
            p.ticker: float(p.value) / total * 100
            for p in valuation.positions
            if p.value is not None and total > 0
        }
        cap = params.max_position_weight * 100
        if weights:
            top = max(weights, key=lambda t: weights[t])
            rows.append(
                ComplianceRow(
                    "position_cap",
                    round(cap, 1),
                    round(weights[top], 1),
                    top,
                    _status(weights[top], cap),
                )
            )
        else:
            rows.append(ComplianceRow("position_cap", round(cap, 1), None, "", "no_data"))

        by_sector: dict[str, float] = {}
        for p in valuation.positions:
            if p.value is not None and total > 0:
                by_sector[p.sector or "—"] = (
                    by_sector.get(p.sector or "—", 0.0) + float(p.value) / total * 100
                )
        if params.max_sector_weight < 1 and by_sector:
            sector_cap = params.max_sector_weight * 100
            top_sector = max(by_sector, key=lambda s: by_sector[s])
            rows.append(
                ComplianceRow(
                    "sector_cap",
                    round(sector_cap, 1),
                    round(by_sector[top_sector], 1),
                    top_sector,
                    _status(by_sector[top_sector], sector_cap),
                )
            )
        elif params.max_sector_weight < 1:
            rows.append(
                ComplianceRow(
                    "sector_cap", round(params.max_sector_weight * 100, 1), None, "", "no_data"
                )
            )

        industries = {
            ind for key in params.excluded_industries for ind in INDUSTRY_SCREENS.get(key, [])
        }
        offenders = [
            p.ticker
            for p in valuation.positions
            if p.ticker in params.excluded_tickers
            or p.sector in params.excluded_sectors
            or (p.industry or "") in industries
        ]
        has_rules = bool(
            params.excluded_sectors or params.excluded_industries or params.excluded_tickers
        )
        rows.append(
            ComplianceRow(
                "excluded",
                len(params.excluded_sectors)
                + len(params.excluded_industries)
                + len(params.excluded_tickers),
                len(offenders),
                ", ".join(offenders),
                "breached" if offenders else ("ok" if has_rules else "no_data"),
            )
        )

        cash_pct = float(valuation.cash) / total * 100 if total > 0 else None
        min_cash = params.min_cash_weight * 100
        rows.append(
            ComplianceRow(
                "min_cash",
                round(min_cash, 1),
                None if cash_pct is None else round(cash_pct, 1),
                "",
                "no_data"
                if cash_pct is None
                else ("breached" if cash_pct < min_cash - 0.05 else "ok"),
            )
        )

        target_date = portfolio.target_date or profile.target_date
        if target_date:
            years_left = (target_date - as_of).days / 365.25
            rows.append(
                ComplianceRow(
                    "horizon",
                    params.horizon_years,
                    round(years_left, 1),
                    target_date.isoformat(),
                    "borderline" if years_left < 1 else "ok",
                )
            )
        else:
            rows.append(ComplianceRow("horizon", params.horizon_years, None, "", "no_data"))

        floor, ceiling = ProfileService.range_for(profile)
        series = ValuationService.value_series(portfolio, as_of - timedelta(days=380), as_of)
        if len(series) >= MIN_HISTORY_DAYS:
            values = [s["value"] for s in series]
            base = values[0]
            if base > 0:
                worst = (min(values) / base - 1) * 100
                best = (max(values) / base - 1) * 100
                status = (
                    "breached" if worst < floor - 5 else "borderline" if worst < floor else "ok"
                )
                rows.append(
                    ComplianceRow(
                        "realised_range",
                        f"{floor:+.0f}…{ceiling:+.0f}",
                        f"{worst:+.1f}…{best:+.1f}",
                        "",
                        status,
                        {"worst": round(worst, 1), "best": round(best, 1)},
                    )
                )
            else:
                rows.append(
                    ComplianceRow(
                        "realised_range", f"{floor:+.0f}…{ceiling:+.0f}", None, "", "no_data"
                    )
                )
        else:
            rows.append(
                ComplianceRow("realised_range", f"{floor:+.0f}…{ceiling:+.0f}", None, "", "no_data")
            )
        return rows

    @staticmethod
    def as_dicts(rows: list[ComplianceRow]) -> list[dict[str, Any]]:
        return [asdict(r) for r in rows]

    @staticmethod
    def breaches(rows: list[ComplianceRow]) -> list[ComplianceRow]:
        return [r for r in rows if r.status == "breached"]


def _status(actual: float, limit: float) -> str:
    if actual > limit + 0.05:
        return "breached"
    if actual > limit - 1.0:
        return "borderline"
    return "ok"
