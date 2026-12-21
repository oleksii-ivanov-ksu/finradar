"""Annualised covariance from daily prices, point-in-time safe.

Ledoit-Wolf shrinkage is the default (it keeps 50-100 asset matrices well-conditioned
on a one-year window); the sample estimator is available for comparison.
"""

import numpy as np
import pandas as pd
from sklearn.covariance import LedoitWolf

TRADING_DAYS = 252
MIN_OBSERVATIONS = 60


def estimate_covariance(
    returns: pd.DataFrame, method: str = "ledoit_wolf", annualize: bool = True
) -> np.ndarray:
    """Covariance of a ``T x N`` returns frame (rows with any NaN are dropped)."""
    clean = returns.dropna()
    if len(clean) < MIN_OBSERVATIONS:
        raise ValueError(f"Not enough observations: {len(clean)} (need >= {MIN_OBSERVATIONS})")
    if method == "ledoit_wolf":
        cov = LedoitWolf().fit(clean.values).covariance_
    elif method == "sample":
        cov = clean.cov().values
    else:
        raise ValueError(f"Unknown covariance method: {method}")
    return cov * TRADING_DAYS if annualize else cov


def rolling_covariance(
    prices: pd.DataFrame,
    as_of: pd.Timestamp,
    lookback: int = TRADING_DAYS,
    method: str = "ledoit_wolf",
) -> np.ndarray:
    """Annualised covariance from the ``lookback`` trading days ending at ``as_of``.

    Only rows dated **on or before** ``as_of`` are used, so a historical run never sees
    the future.
    """
    available = prices[prices.index <= as_of]
    if len(available) < lookback + 1:
        raise ValueError(
            f"Not enough price history before {as_of.date()}: {len(available)} days (need {lookback + 1})"
        )
    window = available.iloc[-(lookback + 1) :]
    returns = window.pct_change().dropna()
    return estimate_covariance(returns, method=method, annualize=True)
