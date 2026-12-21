"""Weight construction from posterior expected returns.

``tilt_weights`` is the "BL-Filing+" strategy validated in the research backtest:
start from equal weights and tilt multiplicatively by the z-scored posterior return,
so the portfolio stays diversified. ``optimize_portfolio`` is the classic long-only
mean-variance alternative. Both return weights summing to one; the final constraint
check in :mod:`finradar_core.portfolio.constraints` is still mandatory afterwards.
"""

import numpy as np
from scipy.optimize import minimize


def tilt_weights(
    expected_returns: np.ndarray,
    base_weights: np.ndarray | None = None,
    *,
    tilt_strength: float = 1.0,
    max_weight: float = 0.10,
    min_weight: float = 0.005,
    allow_cash: bool = False,
) -> np.ndarray:
    """``w_i = base_i * (1 + gamma * z_i)``, clipped to ``[min, max]`` and renormalised.

    With ``allow_cash`` a cap that prevents full investment leaves the remainder in cash
    instead of raising (see :func:`normalize_with_bounds`).
    """
    n = len(expected_returns)
    base = np.full(n, 1.0 / n) if base_weights is None else np.asarray(base_weights, dtype=float)
    spread = expected_returns.std()
    if spread < 1e-10 or tilt_strength == 0:
        return normalize_with_bounds(base, min_weight, max_weight, allow_cash=allow_cash)
    z = (expected_returns - expected_returns.mean()) / spread
    return normalize_with_bounds(
        base * (1.0 + tilt_strength * z), min_weight, max_weight, allow_cash=allow_cash
    )


def view_tilt_weights(
    posterior: np.ndarray,
    prior: np.ndarray,
    base_weights: np.ndarray | None = None,
    *,
    tilt_strength: float = 1.0,
    max_weight: float = 0.10,
    min_weight: float = 0.005,
    allow_cash: bool = False,
    dead_zone: float = 0.05,
    eligible: np.ndarray | None = None,
) -> tuple[np.ndarray, np.ndarray]:
    """Tilt only where the views moved expected returns *up*; everything else stays equal.

    ``lift_i = max(posterior_i - prior_i, 0)`` is the information the views added
    (confidence-weighted through Omega, spilling over via the covariance). The multiplier
    is ``1 + gamma * lift_i / max(lift)``; lifts below ``dead_zone`` of the maximum count
    as zero, so assets without a usable view keep the base weight relative to each other.
    ``eligible`` (boolean mask) restricts the tilt to assets that actually carry a usable
    view, so covariance spill-over never moves an asset the UI labels «без змін».
    Returns ``(weights, multipliers)``; multipliers are what the UI explains.
    """
    n = len(posterior)
    base = np.full(n, 1.0 / n) if base_weights is None else np.asarray(base_weights, dtype=float)
    lift = np.maximum(np.asarray(posterior, dtype=float) - np.asarray(prior, dtype=float), 0.0)
    if eligible is not None:
        lift = np.where(np.asarray(eligible, dtype=bool), lift, 0.0)
    top = lift.max()
    if top <= 1e-12 or tilt_strength == 0:
        return normalize_with_bounds(base, min_weight, max_weight, allow_cash=allow_cash), np.ones(
            n
        )
    scaled = np.where(lift >= dead_zone * top, lift / top, 0.0)
    multipliers = 1.0 + tilt_strength * scaled
    weights = normalize_with_bounds(
        base * multipliers, min_weight, max_weight, allow_cash=allow_cash
    )
    return weights, multipliers


def normalize_with_bounds(
    weights: np.ndarray,
    min_weight: float,
    max_weight: float,
    max_iter: int = 100,
    allow_cash: bool = False,
) -> np.ndarray:
    """Scale to sum one while respecting ``[min, max]`` without flattening the ranking.

    Capped assets are pinned at ``max_weight`` and their excess is redistributed
    *proportionally among the uncapped assets* (water-filling), so an asset the views
    lifted more never ends up equal to one lifted less unless both hit the cap.
    Clip-then-renormalise would re-inflate capped names and erase the ranking.

    When ``n * max_weight < 1`` the portfolio cannot be fully invested; with
    ``allow_cash`` every asset gets at most ``max_weight`` and the remainder is cash
    (``1 - sum``); otherwise a ``ValueError`` is raised.
    """
    n = len(weights)
    if n * min_weight > 1.0 + 1e-12:
        raise ValueError("bounds make the fully-invested constraint infeasible")
    if n * max_weight < 1.0 - 1e-12:
        if not allow_cash:
            raise ValueError("bounds make the fully-invested constraint infeasible")
        return np.full(n, max_weight)
    w = np.maximum(np.asarray(weights, dtype=float), 0.0)
    w = w / w.sum() if w.sum() > 0 else np.full(n, 1.0 / n)
    fixed = np.zeros(n, dtype=bool)
    for _ in range(max_iter):
        over = (w > max_weight + 1e-12) & ~fixed
        under = (w < min_weight - 1e-12) & ~fixed
        if not over.any() and not under.any():
            break
        w[over] = max_weight
        w[under] = min_weight
        fixed |= over | under
        free = ~fixed
        remaining = 1.0 - w[fixed].sum()
        if not free.any() or remaining <= 0:
            break
        free_sum = w[free].sum()
        w[free] = w[free] / free_sum * remaining if free_sum > 0 else remaining / free.sum()
    return w / w.sum()


def optimize_portfolio(
    expected_returns: np.ndarray,
    cov: np.ndarray,
    *,
    risk_aversion: float = 2.5,
    max_weight: float = 0.10,
    min_weight: float = 0.0,
) -> np.ndarray:
    """``max w'mu - lambda/2 w'Sigma w`` s.t. bounds and ``sum w = 1``; equal weights on failure."""
    n = len(expected_returns)
    if n * min_weight > 1.0 or n * max_weight < 1.0:
        raise ValueError("bounds make the fully-invested constraint infeasible")

    def neg_utility(w: np.ndarray) -> float:
        return -(w @ expected_returns - risk_aversion / 2 * w @ cov @ w)

    def neg_utility_jac(w: np.ndarray) -> np.ndarray:
        return -(expected_returns - risk_aversion * cov @ w)

    result = minimize(
        neg_utility,
        np.full(n, 1.0 / n),
        jac=neg_utility_jac,
        method="SLSQP",
        bounds=[(min_weight, max_weight)] * n,
        constraints=[{"type": "eq", "fun": lambda w: np.sum(w) - 1.0}],
        options={"maxiter": 1000, "ftol": 1e-12},
    )
    if not result.success:
        return np.full(n, 1.0 / n)
    weights = np.maximum(result.x, 0.0)
    return weights / weights.sum()


def apply_sector_caps(
    weights: np.ndarray,
    sectors: list[str],
    max_sector_weight: float,
    max_weight: float = 1.0,
    max_iter: int = 500,
) -> np.ndarray:
    """Clip sector sums to ``max_sector_weight`` and hand the excess to the other sectors.

    Assets inside an over-cap sector are scaled down proportionally (their ranking within
    the sector is kept); the freed weight is redistributed proportionally among assets of
    sectors that still have room, never above ``max_weight`` per asset. Whatever cannot be
    placed stays as cash (the sum may end below one), which the final constraint check
    reports as such. A cap of ``1.0`` (or more) returns the input unchanged.
    """
    w = np.maximum(np.asarray(weights, dtype=float), 0.0).copy()
    if max_sector_weight >= 1.0 - 1e-12 or len(w) == 0:
        return w
    labels = np.asarray(sectors, dtype=object)
    capped: set[str] = set()
    excess = 0.0  # freed weight that is not placed yet
    for _ in range(max_iter):
        sums = {s: float(w[labels == s].sum()) for s in sorted(set(labels))}
        over = [s for s, total in sums.items() if total > max_sector_weight + 1e-12]
        if not over and excess <= 1e-12:
            break
        for s in over:
            mask = labels == s
            excess += sums[s] - max_sector_weight
            w[mask] *= max_sector_weight / sums[s]
            capped.add(s)
        room = np.array(
            [(labels[i] not in capped) and (w[i] < max_weight - 1e-12) for i in range(len(w))]
        )
        if not room.any():
            break
        base = w[room]
        share = base / base.sum() if base.sum() > 0 else np.full(room.sum(), 1.0 / room.sum())
        w[room] = np.minimum(base + excess * share, max_weight)
        # What an asset could not take because of its own limit goes to the others next round.
        excess -= float((w[room] - base).sum())
    return w
