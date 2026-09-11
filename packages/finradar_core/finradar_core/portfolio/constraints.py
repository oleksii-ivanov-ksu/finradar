"""Final-constraint verification — the last word before a proposal is saved.

Optimisers clip and renormalise; that is not a guarantee. This module re-checks the
*final* weights (after any share rounding) against the investor's constraints and
returns every violation with an explanation. An infeasible constraint set is reported,
never silently relaxed.
"""

from dataclasses import dataclass, field

WEIGHT_SUM_TOLERANCE = 1e-6


@dataclass(frozen=True, slots=True)
class PortfolioConstraints:
    max_asset_weight: float = 1.0
    max_sector_weight: float = 1.0
    excluded_tickers: frozenset[str] = frozenset()
    excluded_sectors: frozenset[str] = frozenset()
    long_only: bool = True
    min_cash: float = 0.0
    max_cash: float = 1.0


@dataclass(frozen=True, slots=True)
class Violation:
    code: str  # asset_cap | sector_cap | excluded_ticker | excluded_sector | short | cash | sum
    subject: str
    actual: float
    limit: float
    message: str


@dataclass(frozen=True, slots=True)
class ConstraintReport:
    feasible: bool
    violations: list[Violation] = field(default_factory=list)


def check_feasibility(
    constraints: PortfolioConstraints, tickers: list[str], sectors: dict[str, str]
) -> str | None:
    """Explain why a constraint set cannot produce a fully invested portfolio, or ``None``."""
    allowed = [
        t
        for t in tickers
        if t not in constraints.excluded_tickers
        and sectors.get(t) not in constraints.excluded_sectors
    ]
    if not allowed:
        return "Усі активи виключено обмеженнями — портфель неможливо побудувати."
    max_investable = min(1.0, len(allowed) * constraints.max_asset_weight)
    if max_investable + constraints.max_cash < 1.0 - WEIGHT_SUM_TOLERANCE:
        return (
            f"Ліміт частки {constraints.max_asset_weight:.0%} на {len(allowed)} дозволених активів "
            f"дає щонайбільше {max_investable:.0%} інвестицій; решту неможливо розмістити."
        )
    return None


def check_constraints(
    weights: dict[str, float],
    cash: float,
    constraints: PortfolioConstraints,
    sectors: dict[str, str],
) -> ConstraintReport:
    """Verify final weights and cash; returns all violations found (not just the first)."""
    violations: list[Violation] = []

    total = sum(weights.values()) + cash
    if abs(total - 1.0) > WEIGHT_SUM_TOLERANCE:
        violations.append(
            Violation("sum", "portfolio", total, 1.0, f"Сума часток і готівки {total:.6f} ≠ 1.")
        )

    if (
        not constraints.min_cash - WEIGHT_SUM_TOLERANCE
        <= cash
        <= constraints.max_cash + WEIGHT_SUM_TOLERANCE
    ):
        violations.append(
            Violation(
                "cash",
                "cash",
                cash,
                constraints.max_cash,
                f"Готівка {cash:.2%} поза межами [{constraints.min_cash:.0%}, {constraints.max_cash:.0%}].",
            )
        )

    by_sector: dict[str, float] = {}
    for ticker, weight in weights.items():
        sector = sectors.get(ticker, "unknown")
        by_sector[sector] = by_sector.get(sector, 0.0) + weight
        if constraints.long_only and weight < -WEIGHT_SUM_TOLERANCE:
            violations.append(
                Violation("short", ticker, weight, 0.0, f"{ticker}: від'ємна частка не дозволена.")
            )
        if ticker in constraints.excluded_tickers and abs(weight) > WEIGHT_SUM_TOLERANCE:
            violations.append(
                Violation(
                    "excluded_ticker",
                    ticker,
                    weight,
                    0.0,
                    f"{ticker} виключено з портфеля, але частка {weight:.2%}.",
                )
            )
        if sector in constraints.excluded_sectors and abs(weight) > WEIGHT_SUM_TOLERANCE:
            violations.append(
                Violation(
                    "excluded_sector",
                    ticker,
                    weight,
                    0.0,
                    f"{ticker}: сектор «{sector}» виключено, але частка {weight:.2%}.",
                )
            )
        if weight > constraints.max_asset_weight + WEIGHT_SUM_TOLERANCE:
            violations.append(
                Violation(
                    "asset_cap",
                    ticker,
                    weight,
                    constraints.max_asset_weight,
                    f"{ticker}: частка {weight:.2%} перевищує ліміт {constraints.max_asset_weight:.0%}.",
                )
            )

    for sector, weight in by_sector.items():
        if weight > constraints.max_sector_weight + WEIGHT_SUM_TOLERANCE:
            violations.append(
                Violation(
                    "sector_cap",
                    sector,
                    weight,
                    constraints.max_sector_weight,
                    f"Сектор «{sector}»: {weight:.2%} перевищує ліміт {constraints.max_sector_weight:.0%}.",
                )
            )

    return ConstraintReport(feasible=not violations, violations=violations)
