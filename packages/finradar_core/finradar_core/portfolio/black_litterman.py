"""Black-Litterman posterior expected returns.

Prior: implied equilibrium returns ``pi = delta * Sigma * w_prior`` with an equal-weight
prior (the demo has no market-cap benchmark). Views are absolute, one per ticker:
``P`` picks the asset, ``Q`` is the view in decimals, ``Omega = diag(sigma^2)`` with sigma
from :mod:`finradar_core.pipeline.calibration`.
"""

from dataclasses import dataclass

import numpy as np
import pandas as pd

from finradar_core.portfolio.covariance import rolling_covariance

DEFAULT_DELTA = 2.5
DEFAULT_TAU = 0.05


@dataclass(frozen=True, slots=True)
class ViewData:
    ticker: str
    view_bps: float
    confidence: str
    sigma: float


def compute_prior(cov: np.ndarray, w_prior: np.ndarray, delta: float = DEFAULT_DELTA) -> np.ndarray:
    """Implied equilibrium excess returns ``pi = delta * Sigma * w``."""
    return delta * cov @ w_prior


def build_view_matrices(
    views: list[ViewData],
    ticker_to_idx: dict[str, int],
    n_assets: int,
    *,
    prior: np.ndarray | None = None,
    periods_per_year: int = 1,
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Return ``(P, Q, omega)`` — pick matrix, view returns (decimal), view variances.

    By default a view is an *absolute* expected return (the research convention, raw
    bps). With ``prior`` given, the view is read as expected out-/under-performance
    **relative to the equilibrium return** of that asset: ``Q_i = pi_i + view``, and
    ``periods_per_year`` annualises a quarterly view so it lives on the prior's scale.
    """
    k = len(views)
    p = np.zeros((k, n_assets))
    q = np.zeros(k)
    omega = np.zeros(k)
    for i, view in enumerate(views):
        idx = ticker_to_idx[view.ticker]
        p[i, idx] = 1.0
        q[i] = view.view_bps / 10_000.0 * periods_per_year
        if prior is not None:
            q[i] += prior[idx]
        omega[i] = view.sigma**2
    return p, q, omega


def black_litterman_posterior(
    cov: np.ndarray,
    prior: np.ndarray,
    p: np.ndarray,
    q: np.ndarray,
    omega: np.ndarray,
    tau: float = DEFAULT_TAU,
) -> np.ndarray:
    """``E[R] = [(tau Sigma)^-1 + P' Omega^-1 P]^-1 [(tau Sigma)^-1 pi + P' Omega^-1 Q]``."""
    if len(q) == 0:
        return prior.copy()
    tau_cov_inv = np.linalg.inv(tau * cov)
    omega_inv = np.diag(1.0 / omega)
    precision = tau_cov_inv + p.T @ omega_inv @ p
    return np.linalg.solve(precision, tau_cov_inv @ prior + p.T @ omega_inv @ q)


def compute_bl_returns(
    prices: pd.DataFrame,
    views: list[ViewData],
    tickers: list[str],
    as_of: pd.Timestamp,
    *,
    delta: float = DEFAULT_DELTA,
    tau: float = DEFAULT_TAU,
    lookback: int = 252,
    relative_views: bool = False,
    periods_per_year: int = 1,
) -> tuple[np.ndarray, np.ndarray]:
    """Full pipeline prices + views → ``(posterior_returns, covariance)`` in ``tickers`` order.

    ``relative_views`` switches to the "outperformance vs equilibrium" reading of the
    view (see :func:`build_view_matrices`).
    """
    n = len(tickers)
    ticker_to_idx = {t: i for i, t in enumerate(tickers)}
    cov = rolling_covariance(prices[tickers], as_of, lookback=lookback)
    prior = compute_prior(cov, np.full(n, 1.0 / n), delta=delta)
    valid = [v for v in views if v.ticker in ticker_to_idx]
    if not valid:
        return prior, cov
    p, q, omega = build_view_matrices(
        valid,
        ticker_to_idx,
        n,
        prior=prior if relative_views else None,
        periods_per_year=periods_per_year,
    )
    return black_litterman_posterior(cov, prior, p, q, omega, tau=tau), cov
