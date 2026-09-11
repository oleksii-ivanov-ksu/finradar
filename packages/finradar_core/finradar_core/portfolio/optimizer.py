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
) -> np.ndarray:
    """``w_i = base_i * (1 + gamma * z_i)``, clipped to ``[min, max]`` and renormalised."""
    n = len(expected_returns)
    base = np.full(n, 1.0 / n) if base_weights is None else np.asarray(base_weights, dtype=float)
    spread = expected_returns.std()
    if spread < 1e-10 or tilt_strength == 0:
        return base / base.sum()
    z = (expected_returns - expected_returns.mean()) / spread
    return normalize_with_bounds(base * (1.0 + tilt_strength * z), min_weight, max_weight)


def normalize_with_bounds(
    weights: np.ndarray, min_weight: float, max_weight: float, max_iter: int = 100
) -> np.ndarray:
    """Scale to sum one *and* respect ``[min, max]`` (clip-then-normalise alone breaks caps)."""
    n = len(weights)
    if n * min_weight > 1.0 + 1e-12 or n * max_weight < 1.0 - 1e-12:
        raise ValueError("bounds make the fully-invested constraint infeasible")
    w = np.clip(np.asarray(weights, dtype=float), min_weight, max_weight)
    for _ in range(max_iter):
        w = np.clip(w / w.sum(), min_weight, max_weight)
        if abs(w.sum() - 1.0) < 1e-12:
            break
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
