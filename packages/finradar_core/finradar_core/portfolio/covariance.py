"""Rolling annualised covariance from daily prices (phase 1).

``rolling_covariance(prices: pd.DataFrame, as_of: pd.Timestamp, lookback: int = 252)
-> np.ndarray`` using only rows strictly before ``as_of`` (point-in-time).
"""
