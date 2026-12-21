"""Final-constraint verification — the last word before a proposal is saved.

Optimisers clip and renormalise; that is not a guarantee. This module re-checks the
*final* weights (after any share rounding) against the investor's constraints and
returns every violation with an explanation. An infeasible constraint set is reported,
never silently relaxed.
"""

from dataclasses import dataclass, field
from decimal import ROUND_DOWN, Decimal
from math import isfinite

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
        return "All assets are excluded by the constraints; the portfolio cannot be built."
    max_investable = min(1.0, len(allowed) * constraints.max_asset_weight)
    if max_investable + constraints.max_cash < 1.0 - WEIGHT_SUM_TOLERANCE:
        return (
            f"A {constraints.max_asset_weight:.0%} position cap on {len(allowed)} allowed assets "
            f"invests at most {max_investable:.0%}; the remainder cannot be placed."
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

    if not all(isfinite(value) for value in [cash, *weights.values()]):
        return ConstraintReport(
            feasible=False,
            violations=[Violation("nonfinite", "portfolio", 0.0, 0.0, "Weights must be finite.")],
        )

    total = sum(weights.values()) + cash
    if abs(total - 1.0) > WEIGHT_SUM_TOLERANCE:
        violations.append(
            Violation(
                "sum", "portfolio", total, 1.0, f"Weights plus cash sum to {total:.6f}, not 1."
            )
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
                f"Cash {cash:.2%} is outside [{constraints.min_cash:.0%}, {constraints.max_cash:.0%}].",
            )
        )

    by_sector: dict[str, float] = {}
    for ticker, weight in weights.items():
        sector = sectors.get(ticker, "unknown")
        by_sector[sector] = by_sector.get(sector, 0.0) + weight
        if constraints.long_only and weight < -WEIGHT_SUM_TOLERANCE:
            violations.append(
                Violation(
                    "short", ticker, weight, 0.0, f"{ticker}: negative weight is not allowed."
                )
            )
        if ticker in constraints.excluded_tickers and abs(weight) > WEIGHT_SUM_TOLERANCE:
            violations.append(
                Violation(
                    "excluded_ticker",
                    ticker,
                    weight,
                    0.0,
                    f"{ticker} is excluded but has weight {weight:.2%}.",
                )
            )
        if sector in constraints.excluded_sectors and abs(weight) > WEIGHT_SUM_TOLERANCE:
            violations.append(
                Violation(
                    "excluded_sector",
                    ticker,
                    weight,
                    0.0,
                    f"{ticker}: sector '{sector}' is excluded but has weight {weight:.2%}.",
                )
            )
        if weight > constraints.max_asset_weight + WEIGHT_SUM_TOLERANCE:
            violations.append(
                Violation(
                    "asset_cap",
                    ticker,
                    weight,
                    constraints.max_asset_weight,
                    f"{ticker}: weight {weight:.2%} exceeds the {constraints.max_asset_weight:.0%} cap.",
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
                    f"Sector '{sector}': {weight:.2%} exceeds the {constraints.max_sector_weight:.0%} cap.",
                )
            )

    return ConstraintReport(feasible=not violations, violations=violations)


def invested_part_limit(limit: float, min_cash: float) -> float:
    """A limit on total portfolio value expressed as a limit on the invested part.

    Weights are optimised over the invested part and then scaled by ``1 - min_cash``; a limit
    handed to that stage has to be larger by the same factor.
    """
    investable = 1.0 - min_cash
    return 1.0 if investable <= limit else limit / investable


def round_targets_with_cash(weights: dict[str, float]) -> tuple[dict[str, float], float]:
    """Round long-only fractions down to basis points; retain the remainder as cash.

    Validate the returned distribution: rounding can violate a cash ceiling even
    though it cannot increase an asset or sector exposure.
    """
    if any(not isfinite(value) or value < 0 for value in weights.values()):
        raise ValueError("Expected finite long-only weights")
    unit = Decimal("0.0001")
    # Snap float noise first, so that 0.04999999999999999 stays 5% instead of 4.99%.
    noise = Decimal("1e-10")
    rounded = {
        ticker: Decimal(str(value)).quantize(noise).quantize(unit, rounding=ROUND_DOWN)
        for ticker, value in weights.items()
    }
    cash = Decimal(1) - sum(rounded.values(), Decimal(0))
    return {ticker: float(value) for ticker, value in rounded.items()}, float(cash)
