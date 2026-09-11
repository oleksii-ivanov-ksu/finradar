"""Black-Litterman posterior (phase 1).

``ViewData(ticker, view_bps, confidence, sigma)``
``compute_prior(cov, w_prior, delta)``            pi = delta * Sigma * w
``build_view_matrices(views, ticker_to_idx, n)``   -> P, Q, omega
``black_litterman_posterior(cov, prior, P, Q, omega, tau)``
``compute_bl_weights(prices, views, tickers, as_of, delta, tau, lookback)`` -> posterior mu
"""
