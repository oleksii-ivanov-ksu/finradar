"""Final-constraint verification (phase 1, WEB_SYSTEM_REQUIREMENTS §10 A2).

``check_constraints(weights, constraints) -> ConstraintReport`` verifies, *after*
optimisation and after share rounding: per-asset cap, per-sector cap, excluded tickers /
sectors (weight == 0), long-only, cash balance, sum(weights)+cash == 1 +-1e-6.
Clipping + renormalising is not a fix; infeasible sets return an explanation.
"""
