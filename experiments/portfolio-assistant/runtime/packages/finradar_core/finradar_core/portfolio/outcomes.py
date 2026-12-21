"""Historical outcome distributions for a constraint set («що це означає в грошах»).

Given daily closes of the universe, build a monthly-rebalanced equal-weight portfolio under
the investor's caps and exclusions, and summarise the rolling 12-month results. This is an
*illustration* of what the constraints meant in the past — never a forecast — and the
caller is expected to say so (survivorship of today's universe, no fees, cash earns 0).
"""

from dataclasses import dataclass, field

import numpy as np
import pandas as pd

from finradar_core.portfolio.optimizer import apply_sector_caps, normalize_with_bounds

TRADING_DAYS = 252
BIN_WIDTH_PCT = 5.0
BIN_FLOOR_PCT = -50.0  # tails beyond these are pooled into open-ended edge bins
BIN_CEILING_PCT = 60.0


@dataclass(frozen=True, slots=True)
class Outcomes:
    n_windows: int
    start: str
    end: str
    p10: float
    p50: float
    p90: float
    worst: float
    best: float
    max_drawdown: float
    annualised_return: float
    annualised_volatility: float
    bins: list[dict] = field(default_factory=list)  # {from, to, count, share}
    share_negative: float = 0.0


def _weights(
    tickers: list[str],
    sectors: dict[str, str],
    *,
    max_asset_weight: float,
    max_sector_weight: float,
    min_cash: float,
) -> np.ndarray:
    n = len(tickers)
    if n == 0:
        return np.array([])
    equal = np.full(n, 1.0 / n)
    w = normalize_with_bounds(equal, 0.0, max_asset_weight, allow_cash=True)
    w = apply_sector_caps(
        w, [sectors.get(t, "unknown") for t in tickers], max_sector_weight, max_asset_weight
    )
    invest = min(1.0, max(0.0, 1.0 - min_cash))
    if w.sum() > invest:
        w = w / w.sum() * invest
    return w


def portfolio_index(
    closes: pd.DataFrame,
    sectors: dict[str, str],
    *,
    max_asset_weight: float = 1.0,
    max_sector_weight: float = 1.0,
    min_cash: float = 0.0,
    rebalance_days: int = 21,
) -> pd.Series:
    """Daily value of the capped equal-weight portfolio, rebalanced every ``rebalance_days``.

    Assets enter when they have a price and leave when they stop having one (the
    universe is whatever the frame contains that day); cash earns nothing.
    """
    closes = closes.sort_index()
    returns = closes.pct_change(fill_method=None)
    values = [1.0]
    weights: np.ndarray | None = None
    current: list[str] = []
    for day in range(1, len(closes)):
        if weights is None or (day - 1) % rebalance_days == 0:
            row = closes.iloc[day - 1]
            current = [t for t in closes.columns if pd.notna(row[t])]
            weights = _weights(
                current,
                sectors,
                max_asset_weight=max_asset_weight,
                max_sector_weight=max_sector_weight,
                min_cash=min_cash,
            )
        r = np.nan_to_num(returns.iloc[day][current].to_numpy(dtype=float), nan=0.0)
        growth = 1.0 + float(np.dot(weights, r))
        values.append(values[-1] * growth)
        # Weights drift with the returns until the next rebalance; cash is the remainder.
        weights = weights * (1.0 + r) / growth if growth > 0 else weights
    return pd.Series(values, index=closes.index, name="portfolio")


def rolling_outcomes(
    closes: pd.DataFrame,
    sectors: dict[str, str],
    *,
    max_asset_weight: float = 1.0,
    max_sector_weight: float = 1.0,
    min_cash: float = 0.0,
    window_days: int = TRADING_DAYS,
    step_days: int = 21,
    rebalance_days: int = 21,
) -> Outcomes:
    """Distribution of rolling ``window_days`` returns of the capped equal-weight portfolio."""
    if closes.shape[1] == 0 or len(closes) <= window_days:
        raise ValueError("not enough price history for a rolling window")
    index = portfolio_index(
        closes,
        sectors,
        max_asset_weight=max_asset_weight,
        max_sector_weight=max_sector_weight,
        min_cash=min_cash,
        rebalance_days=rebalance_days,
    )
    values = index.to_numpy()
    starts = np.arange(0, len(values) - window_days, step_days)
    rets = values[starts + window_days] / values[starts] - 1.0
    pct = rets * 100.0
    running_max = np.maximum.accumulate(values)
    drawdown = float((values / running_max - 1.0).min() * 100.0)
    years = (len(values) - 1) / TRADING_DAYS
    cagr = float((values[-1] / values[0]) ** (1.0 / years) - 1.0) * 100.0 if years > 0 else 0.0
    daily = np.diff(values) / values[:-1]
    vol = float(daily.std(ddof=1) * np.sqrt(TRADING_DAYS) * 100.0) if len(daily) > 1 else 0.0
    clipped = np.clip(pct, BIN_FLOOR_PCT + 1e-6, BIN_CEILING_PCT - 1e-6)
    lo = max(BIN_FLOOR_PCT, np.floor(clipped.min() / BIN_WIDTH_PCT) * BIN_WIDTH_PCT)
    hi = min(
        BIN_CEILING_PCT, np.ceil(clipped.max() / BIN_WIDTH_PCT) * BIN_WIDTH_PCT + BIN_WIDTH_PCT
    )
    edges = np.arange(lo, hi + 1e-9, BIN_WIDTH_PCT)
    counts, _ = np.histogram(clipped, bins=edges)
    bins = [
        {
            "from": round(float(edges[i]), 1),
            "to": round(float(edges[i + 1]), 1),
            "count": int(c),
            "share": round(float(c) / len(pct) * 100.0, 1),
            "open": (i == 0 and pct.min() < BIN_FLOOR_PCT)
            or (i == len(counts) - 1 and pct.max() > BIN_CEILING_PCT),
        }
        for i, c in enumerate(counts)
    ]
    return Outcomes(
        n_windows=int(len(pct)),
        start=str(closes.index[0].date()),
        end=str(closes.index[-1].date()),
        p10=round(float(np.percentile(pct, 10)), 1),
        p50=round(float(np.percentile(pct, 50)), 1),
        p90=round(float(np.percentile(pct, 90)), 1),
        worst=round(float(pct.min()), 1),
        best=round(float(pct.max()), 1),
        max_drawdown=round(drawdown, 1),
        annualised_return=round(cagr, 1),
        annualised_volatility=round(vol, 1),
        bins=bins,
        share_negative=round(float((pct < 0).mean() * 100.0), 1),
    )
