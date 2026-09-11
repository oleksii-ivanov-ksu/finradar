import numpy as np
import pandas as pd
import pytest

from finradar_core.portfolio import (
    PortfolioConstraints,
    ViewData,
    black_litterman_posterior,
    check_constraints,
    check_feasibility,
    compute_bl_returns,
    compute_prior,
    optimize_portfolio,
    rolling_covariance,
    tilt_weights,
)

TICKERS = ["AAA", "BBB", "CCC", "DDD"]


@pytest.fixture
def prices() -> pd.DataFrame:
    rng = np.random.default_rng(42)
    dates = pd.bdate_range("2023-01-02", periods=400)
    returns = rng.normal(0.0004, 0.012, size=(len(dates), len(TICKERS)))
    levels = 100 * np.cumprod(1 + returns, axis=0)
    return pd.DataFrame(levels, index=dates, columns=TICKERS)


def test_rolling_covariance_is_point_in_time(prices):
    as_of = pd.Timestamp("2024-06-03")
    cov = rolling_covariance(prices, as_of, lookback=252)
    assert cov.shape == (4, 4)
    assert np.allclose(cov, cov.T)
    with pytest.raises(ValueError):
        rolling_covariance(prices, pd.Timestamp("2023-03-01"), lookback=252)


def test_positive_view_raises_posterior_for_that_asset(prices):
    as_of = pd.Timestamp("2024-06-03")
    prior, _ = compute_bl_returns(prices, [], TICKERS, as_of)
    view_bps = 300
    posterior, _ = compute_bl_returns(
        prices, [ViewData("BBB", view_bps, "high", 0.01)], TICKERS, as_of
    )
    target = view_bps / 10_000
    assert abs(posterior[1] - target) < abs(prior[1] - target)
    assert abs(posterior[1] - prior[1]) > max(abs(posterior[i] - prior[i]) for i in (0, 2, 3))


def test_posterior_without_views_equals_prior():
    cov = np.eye(3) * 0.04
    prior = compute_prior(cov, np.full(3, 1 / 3))
    assert np.allclose(
        black_litterman_posterior(cov, prior, np.zeros((0, 3)), np.zeros(0), np.zeros(0)), prior
    )


def test_tilt_weights_respect_bounds_and_sum():
    mu = np.array([0.02, 0.10, 0.05, -0.01])
    w = tilt_weights(mu, tilt_strength=1.0, max_weight=0.4, min_weight=0.05)
    assert np.isclose(w.sum(), 1.0)
    assert w.max() <= 0.4 + 1e-9 and w.min() >= 0.05 - 1e-9
    assert w[1] == w.max()
    assert np.allclose(tilt_weights(mu, tilt_strength=0.0), 0.25)


def test_mean_variance_weights_sum_to_one_within_bounds():
    mu = np.array([0.05, 0.08, 0.03])
    cov = np.diag([0.04, 0.09, 0.02])
    w = optimize_portfolio(mu, cov, max_weight=0.5)
    assert np.isclose(w.sum(), 1.0) and w.max() <= 0.5 + 1e-9
    with pytest.raises(ValueError):
        optimize_portfolio(mu, cov, max_weight=0.2)


def test_constraint_report_lists_every_violation():
    constraints = PortfolioConstraints(
        max_asset_weight=0.15, max_sector_weight=0.5, excluded_sectors=frozenset({"Tobacco"})
    )
    sectors = {"AAA": "Tech", "BBB": "Tech", "CCC": "Tobacco"}
    report = check_constraints({"AAA": 0.4, "BBB": 0.3, "CCC": 0.2}, 0.05, constraints, sectors)
    codes = sorted(v.code for v in report.violations)
    assert not report.feasible
    assert codes == ["asset_cap", "asset_cap", "asset_cap", "excluded_sector", "sector_cap", "sum"]


def test_feasible_portfolio_passes():
    constraints = PortfolioConstraints(max_asset_weight=0.5)
    report = check_constraints(
        {"AAA": 0.5, "BBB": 0.4}, 0.1, constraints, {"AAA": "Tech", "BBB": "Health"}
    )
    assert report.feasible and report.violations == []


def test_infeasible_constraint_set_is_explained():
    constraints = PortfolioConstraints(max_asset_weight=0.1, max_cash=0.0)
    message = check_feasibility(constraints, ["A", "B", "C"], {})
    assert message is not None and "30%" in message
    assert check_feasibility(PortfolioConstraints(), ["A"], {}) is None
