import numpy as np
import pandas as pd
import pytest

from finradar_core.portfolio import apply_sector_caps, portfolio_index, rolling_outcomes

TICKERS = ["A1", "A2", "A3", "B1", "B2", "C1"]
SECTORS = {"A1": "Tech", "A2": "Tech", "A3": "Tech", "B1": "Health", "B2": "Health", "C1": "Energy"}


@pytest.fixture
def closes() -> pd.DataFrame:
    rng = np.random.default_rng(7)
    dates = pd.bdate_range("2015-01-02", periods=1300)
    rets = rng.normal(0.0003, 0.011, size=(len(dates), len(TICKERS)))
    return pd.DataFrame(100 * np.cumprod(1 + rets, axis=0), index=dates, columns=TICKERS)


def test_sector_caps_clip_and_redistribute():
    w = np.full(6, 1 / 6)
    out = apply_sector_caps(w, [SECTORS[t] for t in TICKERS], 0.35, max_weight=0.30)
    # Tech 0.50 → 0.35; Health absorbs, hits 0.35 too; Energy takes the rest (0.30).
    assert out[:3].sum() == pytest.approx(0.35, abs=1e-9)
    assert out[3:5].sum() == pytest.approx(0.35, abs=1e-9)
    assert out.sum() == pytest.approx(1.0, abs=1e-9)
    assert out.max() <= 0.30 + 1e-9
    # A binding asset cap leaves the unplaceable part as cash.
    tight = apply_sector_caps(w, [SECTORS[t] for t in TICKERS], 0.35, max_weight=0.25)
    assert tight.sum() == pytest.approx(0.95, abs=1e-9)
    # untouched with a non-binding cap
    assert np.allclose(apply_sector_caps(w, [SECTORS[t] for t in TICKERS], 1.0), w)


def test_sector_caps_leave_cash_when_nothing_can_absorb():
    w = np.array([0.5, 0.5])
    out = apply_sector_caps(w, ["Tech", "Tech"], 0.4)
    assert out.sum() == pytest.approx(0.4)


def test_portfolio_index_starts_at_one_and_respects_min_cash(closes):
    idx = portfolio_index(closes, SECTORS, min_cash=1.0)
    assert idx.iloc[0] == 1.0 and np.allclose(idx.to_numpy(), 1.0)  # all cash → flat
    invested = portfolio_index(closes, SECTORS, max_asset_weight=0.25)
    assert invested.iloc[-1] != 1.0 and len(invested) == len(closes)


def test_rolling_outcomes_shape(closes):
    out = rolling_outcomes(closes, SECTORS, max_asset_weight=0.25, max_sector_weight=0.5)
    assert out.n_windows > 40
    assert out.p10 <= out.p50 <= out.p90
    assert out.worst <= out.p10 and out.best >= out.p90
    assert out.max_drawdown <= 0
    assert sum(b["count"] for b in out.bins) == out.n_windows
    assert out.start == "2015-01-02"
    with pytest.raises(ValueError):
        rolling_outcomes(closes.iloc[:100], SECTORS)
