"""Weight construction (phase 1).

``tilt_weights(mu, base_weights, tilt_strength, max_weight, min_weight)`` - the
"BL-Filing+" strategy: equal-weight prior tilted by z-scored posterior returns.
``optimize_portfolio(mu, cov, risk_aversion, max_weight, min_weight)`` - long-only
mean-variance via SLSQP with equal-weight fallback.
"""
