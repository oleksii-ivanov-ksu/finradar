# How the saved portfolio weights are calculated

The data is in `/work/calculation.json`. All weights and limits there are fractions (0.25 = 25%).

## Data fields

- `tickers`: ordered list of N companies; all vectors and the matrix use this order.
- `sectors`: ticker → sector (a missing ticker has sector `"unknown"`).
- `covariance`: N × N matrix Σ.
- `admitted_views`: filing signals used in the weights: `ticker`, `view_bps`, `confidence`, `sigma`.
- `views`: every saved filing signal by ticker, used or not: `view_bps`, `confidence`, `dispersion` (may be null).
- `sigma_scale`: multiplier of the investor profile.
- `zero_weight_tickers`: companies outside the calculation (not listed in `tickers`); their weight is 0.
- `settings`: `delta`, `tau`, `periods_per_year`, `relative_views`, `tilt_strength`, `min_weight`, `dead_zone`.
- `constraints`: `max_asset_weight`, `max_sector_weight`, `min_cash`, `max_cash`.
- `saved_result`: the saved calculation: `prior`, `posterior`, `multipliers`, `before_sector_caps`, `after_sector_caps`, `raw_total_weights` (lists or ticker → fraction), `target_weights_pct`, `cash_target_pct` (percent).

## Steps

1. **Prior.** π = delta · Σ · e, where e is the equal-weight vector (1/N each).
2. **Signals.** For each admitted view i of company c: row i of P has 1 in column c; Q_i = view_bps / 10000 · periods_per_year, plus π_c when `relative_views` is true; Ω is diagonal with Ω_ii = sigma².
3. **Posterior.** μ = [(τΣ)⁻¹ + PᵀΩ⁻¹P]⁻¹ [(τΣ)⁻¹π + PᵀΩ⁻¹Q]. With no admitted views μ = π.
4. **Tilt.** lift_c = max(μ_c − π_c, 0) for companies with an admitted view and 0 for all others. top = largest lift. γ = `tilt_strength`, or 0 when there are no admitted views. If top ≤ 1e-12 or γ = 0, every multiplier is 1. Otherwise multiplier_c = 1 + γ · s_c, where s_c = lift_c / top if lift_c ≥ dead_zone · top, else 0. The starting weights are (1/N) · multiplier.
5. **Company limit.** Limits are shares of the total portfolio value, while steps 4–6 work on the invested part, so first convert both limits: with inv = 1 − `min_cash`, L′ = 1 if inv ≤ L, else L / inv. Let max = `max_asset_weight`′ and min = `min_weight`. If N · max < 1 − 1e-12, every weight equals max (the rest stays as cash) and step 5 ends. Otherwise: clip negatives to 0 and divide by the sum. Then repeat at most 100 times: find not-yet-fixed weights above max + 1e-12 or below min − 1e-12; stop if there are none; set them to max or min and mark them fixed; remaining = 1 − sum of fixed weights; stop if nothing is free or remaining ≤ 0; rescale the free weights proportionally so that they sum to remaining. Finally divide all weights by their sum.
6. **Sector limit** (cap = `max_sector_weight`′, max = `max_asset_weight`′, both converted as in step 5). If cap ≥ 1 − 1e-12, change nothing. Otherwise keep a pool of excess weight that is not placed yet (starts at 0) and repeat at most 500 times: find sectors whose weight sum exceeds cap + 1e-12; stop if there are none and the pool is ≤ 1e-12; for each such sector add (sector sum − cap) to the pool, multiply every weight in it by cap / sector sum and remember the sector as capped for the rest of this step. Receivers are companies whose sector was never capped and whose weight is below max − 1e-12; stop if there are none. Give the pool to the receivers in proportion to their current weights (equally if those are all 0), limit each receiver to max, and subtract from the pool what the receivers actually gained. Weight that cannot be placed stays as cash.
7. **Cash.** Multiply every weight by inv = 1 − `min_cash`.
8. **Rounding.** Take each weight's shortest decimal representation (Python `str(float)`), round it to 10 decimal places (this removes floating-point noise), then truncate it to 4 decimal places (round down). cash = 1 − sum of the truncated weights. Companies in `zero_weight_tickers` get 0.
9. **Output.** Weights and cash in percent, rounded to 2 decimals. Weights are shares of total portfolio value including cash.

Company and sector limits and the minimum cash are therefore all shares of the total portfolio value. Cash is at least the minimum; it is higher when the limits leave weight that cannot be placed.

## Changes ("what if")

Apply the change to a copy of the data, then run steps 1–9. Several changes can be applied together; each company is changed at most once.

| Change | Effect on the data |
|---|---|
| New limit per company | `constraints.max_asset_weight` |
| New limit per sector | `constraints.max_sector_weight` |
| New minimum cash reserve | `constraints.min_cash` |
| New influence of filings (0 none, 1 default, 2 double) | `settings.tilt_strength` |
| Ignore a company's filing signal | remove the company from `admitted_views` |
| New confidence of a company's signal | see below |

**New confidence (low, medium or high).** If the company has no entry in `views`, or its `view_bps` there is 0 or negative, nothing changes. If the new confidence is low, remove the company from `admitted_views`. If it is medium or high, the company is in `admitted_views` with the saved `view_bps`, the new confidence and sigma = base · `sigma_scale`, where base is 0.03 for medium and 0.01 for high; multiply sigma by 1.5 when `dispersion` is not null and greater than 0.30.
