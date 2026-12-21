"""Independent reimplementation of the weight calculation, written from calculation_rules.md only.

Comments marked "GAP" show places where the description leaves a choice open.
"""

import copy
from decimal import ROUND_DOWN, ROUND_HALF_EVEN, Decimal

import numpy as np

EPS = 1e-12

# change name -> (section, field, factor applied to the given number)
_SCALAR_CHANGES = {
    "max_position_pct": ("constraints", "max_asset_weight", 0.01),
    "max_sector_pct": ("constraints", "max_sector_weight", 0.01),
    "min_cash_pct": ("constraints", "min_cash", 0.01),
    "filing_influence": ("settings", "tilt_strength", 1.0),
}


def _remove_view(data, ticker):
    data["admitted_views"] = [v for v in data["admitted_views"] if v["ticker"] != ticker]


def _set_confidence(data, ticker, level):
    if level not in ("low", "medium", "high"):
        raise ValueError("unknown confidence: %r" % level)

    saved = data["views"].get(ticker)
    # GAP: a null view_bps is not mentioned; treated like "no signal".
    if saved is None or saved.get("view_bps") is None or saved["view_bps"] <= 0:
        return

    if level == "low":
        _remove_view(data, ticker)
        return

    sigma = (0.03 if level == "medium" else 0.01) * data["sigma_scale"]
    dispersion = saved.get("dispersion")
    if dispersion is not None and dispersion > 0.30:
        sigma *= 1.5

    _remove_view(data, ticker)
    data["admitted_views"].append(
        {
            "ticker": ticker,
            "view_bps": saved["view_bps"],
            "confidence": level,
            "sigma": sigma,
        }
    )


def _apply_change(data, change):
    # Each company is changed at most once, so list order does not matter.
    if change.startswith("ignore_signal:"):
        _remove_view(data, change[len("ignore_signal:"):])
        return

    if change.startswith("confidence:"):
        ticker, level = change[len("confidence:"):].rsplit("=", 1)
        _set_confidence(data, ticker, level)
        return

    name, value = change.split("=", 1)
    if name not in _SCALAR_CHANGES:
        raise ValueError("unknown change: %r" % change)
    section, field, factor = _SCALAR_CHANGES[name]
    number = float(value)
    data[section][field] = number / 100.0 if factor == 0.01 else number


def _posterior(data):
    """Steps 1-3. Returns (prior, posterior, indices of companies with a view)."""
    tickers = data["tickers"]
    settings = data["settings"]
    n = len(tickers)
    sigma_matrix = np.array(data["covariance"], dtype=float)

    prior = settings["delta"] * sigma_matrix.dot(np.full(n, 1.0 / n))

    # GAP: a view for a company that is not in `tickers` has no column in P;
    # it is left out of the calculation.
    index = {t: i for i, t in enumerate(tickers)}
    views = [v for v in data["admitted_views"] if v["ticker"] in index]
    if not views:
        return prior, prior.copy(), []

    k = len(views)
    p = np.zeros((k, n))
    q = np.zeros(k)
    omega_inv = np.zeros((k, k))
    columns = []
    for row, view in enumerate(views):
        c = index[view["ticker"]]
        columns.append(c)
        p[row, c] = 1.0
        q[row] = view["view_bps"] / 10000.0 * settings["periods_per_year"]
        if settings["relative_views"]:
            q[row] += prior[c]
        omega_inv[row, row] = 1.0 / view["sigma"] ** 2

    tau_inv = np.linalg.inv(settings["tau"] * sigma_matrix)
    precision = tau_inv + p.T.dot(omega_inv).dot(p)
    rhs = tau_inv.dot(prior) + p.T.dot(omega_inv).dot(q)
    return prior, np.linalg.solve(precision, rhs), columns


def _tilt(data, prior, posterior, columns):
    """Step 4."""
    settings = data["settings"]
    n = len(data["tickers"])
    lift = [0.0] * n
    for c in columns:
        lift[c] = max(float(posterior[c] - prior[c]), 0.0)
    top = max(lift)
    gamma = settings["tilt_strength"] if columns else 0.0

    multipliers = [1.0] * n
    if not (top <= EPS or gamma == 0):
        for c in range(n):
            share = lift[c] / top if lift[c] >= settings["dead_zone"] * top else 0.0
            multipliers[c] = 1.0 + gamma * share
    return [m / n for m in multipliers]


def _invested_limit(limit, invested):
    """A limit given as a share of total value, as a share of the invested part."""
    return 1.0 if invested <= limit else limit / invested


def _company_limit(weights, maximum, minimum):
    """Step 5."""
    n = len(weights)
    if n * maximum < 1 - EPS:
        return [maximum] * n

    w = [max(x, 0.0) for x in weights]
    total = sum(w)
    # GAP: an all-zero vector cannot be divided by its sum; left as it is.
    if total > 0:
        w = [x / total for x in w]

    fixed = set()
    for _ in range(100):
        above = [i for i in range(n) if i not in fixed and w[i] > maximum + EPS]
        below = [i for i in range(n) if i not in fixed and w[i] < minimum - EPS]
        if not above and not below:
            break
        for i in above:
            w[i] = maximum
            fixed.add(i)
        for i in below:
            w[i] = minimum
            fixed.add(i)
        remaining = 1 - sum(w[i] for i in fixed)
        free = [i for i in range(n) if i not in fixed]
        if not free or remaining <= 0:
            break
        free_total = sum(w[i] for i in free)
        # GAP: free weights summing to 0 cannot be rescaled proportionally;
        # they are left at 0.
        if free_total > 0:
            for i in free:
                w[i] = w[i] / free_total * remaining

    total = sum(w)
    if total > 0:
        w = [x / total for x in w]
    return w


def _sector_limit(weights, sectors, cap, maximum):
    """Step 6. `sectors` is a list aligned with `weights`."""
    w = list(weights)
    if cap >= 1 - EPS:
        return w

    n = len(w)
    capped = set()
    pool = 0.0  # excess weight not placed yet
    for _ in range(500):
        sums = {}
        for i in range(n):
            sums[sectors[i]] = sums.get(sectors[i], 0.0) + w[i]
        over = {s: total for s, total in sums.items() if total > cap + EPS}
        if not over and pool <= EPS:
            break
        for total in over.values():
            pool += total - cap
        for i in range(n):
            if sectors[i] in over:
                w[i] *= cap / over[sectors[i]]
        capped.update(over)

        receivers = [
            i for i in range(n) if sectors[i] not in capped and w[i] < maximum - EPS
        ]
        if not receivers:
            break
        base = sum(w[i] for i in receivers)
        gained = 0.0
        for i in receivers:
            share = w[i] / base if base > 0 else 1.0 / len(receivers)
            new = min(w[i] + pool * share, maximum)
            gained += new - w[i]
            w[i] = new
        pool -= gained
    return w


def recalculate(data, changes):
    data = copy.deepcopy(data)
    for change in changes:
        _apply_change(data, change)

    tickers = data["tickers"]
    constraints = data["constraints"]
    invested = 1 - constraints["min_cash"]
    # "Both limits" = company and sector maximum; min_weight is used as it is.
    maximum = _invested_limit(constraints["max_asset_weight"], invested)
    sector_cap = _invested_limit(constraints["max_sector_weight"], invested)

    prior, posterior, columns = _posterior(data)
    weights = _tilt(data, prior, posterior, columns)
    weights = _company_limit(weights, maximum, data["settings"]["min_weight"])
    sectors = [data["sectors"].get(t, "unknown") for t in tickers]
    weights = _sector_limit(weights, sectors, sector_cap, maximum)
    weights = [x * invested for x in weights]

    # Step 8: drop floating-point noise at 10 places, then truncate to 4.
    truncated = [
        Decimal(str(float(x)))
        .quantize(Decimal("1e-10"), rounding=ROUND_HALF_EVEN)
        .quantize(Decimal("1e-4"), rounding=ROUND_DOWN)
        for x in weights
    ]
    cash = Decimal(1) - sum(truncated, Decimal(0))

    result = {t: round(float(x * 100), 2) for t, x in zip(tickers, truncated)}
    # Zero-weight companies are not listed in `tickers`.
    for ticker in data["zero_weight_tickers"]:
        result[ticker] = 0.0

    return {
        "target_weights_pct": result,
        "cash_target_pct": round(float(cash * 100), 2),
    }
