---
name: finradar-domain
description: Domain knowledge for FinRadar - the one-stage LLM filing pipeline contract (view_bps, confidence, grounded quotes), the explanation chain weight <- view <- facts <- quotes, point-in-time rules, risk profile -> optimiser mapping, Black-Litterman parameters, the Ukrainian/English glossary and the anti-patterns the dissertation forbids. Read BEFORE designing anything that touches views, evidence, filings, portfolios, proposals, or the assistant Sofia.
---

# FinRadar domain

The system is the practical part of a PhD in software engineering. Its scientific claim is
**traceability**: every recommendation can be followed back to verbatim text in a public
filing. Everything below protects that claim. Sources: `references/sources.md`.

## 1. The one-stage pipeline (the analytical core)

One LLM call per filing: parsed sections (Risk Factors, MD&A, Liquidity, Business) +
point-in-time quantitative context → strict JSON. Full prompts and parameters:
`references/one_stage_pipeline.md`.

```json
{
  "view_bps": 85,                      // int, clamped to [-300, 300]; expected next-quarter excess return
  "confidence": "medium",              // "high" | "medium" | "low" (model self-assessment)
  "reasoning": "2-3 sentences naming the drivers",
  "supporting_quotes": ["<=160 chars, verbatim from the filing", "..."]
}
```

Grounding: each quote is searched in the normalised filing text (exact match for short
quotes, fuzzy `partial_ratio >= 90` otherwise). **Not grounded → does not exist**: the
quote is dropped and an incident is logged; if no quote survives, confidence is
downgraded and the UI says so. Stored per view: `grounding = {total, grounded, dropped,
threshold}`.

Why one-stage: on the research corpus (100 S&P 500 companies, 2006–2025) it matched the
two-stage pipeline on Sharpe, produced significant cross-sectional alpha in 9/10 splits vs
0/10, was better calibrated, and cost about half. The two-stage variant's only advantage
is an auditable intermediate fact layer. `architecture_id = "one_stage"` is stored on every
view; never present facts from a two-stage run as intermediate steps of a one-stage view
(call such data «контекст зі звітності»).

## 2. Explanation chain

```
частка 4,2 %  ←  погляд +85 бп (впевненість: середня)  ←  факти/reasoning  ←  дослівні цитати (10-Q від 05.11.2024)  ←  EDGAR
```

Implementation rules: links are **IDs** (`ProposalVersion → InvestmentView → Evidence →
Filing`), never text search. A saved proposal reproduces without re-calling the LLM.
Verification states (`Evidence.method`, `grounding`) are stored and available via the API,
but the UI shows plain quotes with the EDGAR link only — the owner removed the per-quote
badges and the «N of M verified» counters from all screens (2026-09-12).

## 3. From views to weights (Black-Litterman)

1. Covariance: rolling window on daily prices strictly before as-of (default 252 days;
   horizon from the profile can change it).
2. Prior: equal weights, `π = δ Σ w`, `δ = 2.5`, `τ = 0.05`.
3. Views: `Ω = diag(σ²)` with `σ` from confidence (high 0.01, medium 0.03, low 0.05)
   × profile scale, × 1.5 if analyst dispersion > 30 %. Two readings of `Q`:
   - product (`bl_view_tilt`): the view is quarterly **out-performance vs the asset's
     equilibrium return** → `Q_i = π_i + 4·view_bps/10 000` (annualised);
   - research replica (`bl_zscore_tilt`): absolute `Q = view_bps / 10 000` as in the
     backtest code. Never mix the two when comparing numbers.
4. Posterior `E[R]`; then the tilt. Two methods exist and are stored on the proposal:
   - `bl_view_tilt` (**product default**): only assets whose expected return the views
     *lifted* (`posterior − prior > 0`) get a multiplier `1 + γ·lift/max(lift)`; all other
     assets keep equal weight relative to each other. This is what the UI promises:
     «частка зростає лише за впевненого позитивного сигналу; в інших випадках лишається
     рівною». γ is the user's «вплив звітності на частки» (0…2).
   - `bl_zscore_tilt` (research replica "BL-Filing+"): equal weights × (1 + γ·z-score of
     the posterior *level*). Validated on the 100-asset backtest; on a 5–10 stock portfolio
     the equilibrium returns dominate the z-scores, so it is kept for reproduction only.
   Only confident (medium/high) positive views enter BL in both methods; the research
   backtest used medium only (cross-validated) — say so when quoting its numbers.
   **Basis of every weight = the whole portfolio (positions + cash)**, the same as the
   positions table. The optimiser allocates the investable part (`1 − min_cash`) and the
   stored target weights are scaled to shares of total; the cash target = profile minimum +
   whatever the caps leave. Never go back to «shares of the invested part»: with binding
   caps it makes each applied plan shrink the invested part again (sell → recompute → sell).
5. **Final-constraint check after rounding**: per-asset cap, sector cap, excluded
   tickers/sectors = 0, long-only, cash, `sum + cash = 1 ± 1e-6`. Infeasible → explain,
   never silently relax.
6. Attribution of a weight change must isolate causes: new document / model change /
   market move / other assets / user limits.

## 4. Risk profile → optimiser

Questionnaire v2 (`apps/users/services/questionnaire.py`, `QUESTIONNAIRE_VERSION = "2.0"`):
six blocks — knowledge (experience + three objective checks), financial capacity, attitude to
risk (psychometric, incl. a loss-aversion coin flip), habits, goal (budget/target → required
return), constraints from the live universe. Three sub-scores 0–100; the level is bounded by
capacity: `composite = 0.75·min(tol, cap) + 0.25·min(tol, cap, knowledge + 30)`; five bands.

| band | position cap | sector cap | σ scale | default γ |
|---|---|---|---|---|
| defensive / cautious / balanced / growth / aggressive | 8 / 10 / 15 / 20 / 25 % | 25 / 30 / 35 / 40 / 50 % | 1.5 / 1.25 / 1.0 / 0.85 / 0.7 | 0 / 0.5 / 1 / 1 / 1 |

Default cash buffer per band: 20 / 10 / 5 / 0 / 0 % — the liquidity answer can only raise it
(likely 10 %, maybe 5 %); the person may still choose another minimum (recorded as an override).

Horizon → covariance window (12 / 36 / 60 months) and cadence; band + liquidity → default
minimum cash; excluded sectors / industry screens / tickers → weight 0; the comfortable one-year range
(C3) → stress-test threshold. Explicit limit answers override band defaults (`overrides`,
shown as «ваш вибір»). Consistency flags (`short_horizon_equities` is blocking) must be
accepted to save. The profile is **versioned** (`InvestorProfileVersion`); a new version is
adopted by all the person's portfolios and marks open proposals `stale`. Compliance rows
(`ComplianceService`) and the historical outcomes illustration (`OutcomesService`, always with
the survivorship / not-a-forecast disclosure) are the two derived views; the LLM never
touches the questionnaire. Design: `docs/research/RISK_PROFILE_DESIGN.md`.

## 5. Point-in-time (PIT)

Store separately `period_end`, `published_at`, `available_at`, `retrieved_at`, `as_of`,
`generated_at`. As-of queries use `available_at < as_of`. Analyst estimates without a
confirmed publication history are excluded from historical runs, visibly. Two modes,
never mixed: **current portfolio** vs **historical snapshot**; the research corpus is
never labelled as today's analysis.

## 6. Софія

Contextual *enablement* assistant (v2, 12.09.2026): a tool-calling loop over the existing
services. Read tools (`get_portfolio_overview`, `get_proposal`, `compare_current_vs_proposed`,
`explain_position`, `get_signal`, `get_evidence`, `find_candidates`, `get_calendar`,
`get_profile`, `get_transactions`, `get_price`, `get_news` (headlines only, never an input of
signals), `list_portfolios`, `show_screen`, `list_positions`; about a company: `search_filing`,
`get_performance`, `get_fundamentals`, `get_valuation`, `compare_companies`,
`get_company_report`) return facts **by ID**; `propose_*` tools (`add_operation`,
`close_position`, `compute_proposal`, `decision`) only dry-run and create a pending
`AssistantAction` — the person confirms on a card, the server executes the same service call
the screen would. Output = short text + server-built `blocks` (tables, cards, chart,
citations) with a sources line («Джерело: 10-Q NVDA, 27.08.2026 · ланцюжок: частка ← сигнал ←
факти ← цитати»). Rules: **she never acts on her own**, never chooses a trade (side,
instrument and size must come from the person; she may fill only the price from the last
close, naming its date), never invents quotes, refuses personal buy/sell advice and price
forecasts. Answers from a report's text (`search_filing`) quote it word for word, verified by the
server, and are never presented as the reason for a signal or weight. She asks when «прибрати CAT» is ambiguous (sell vs drop from the next proposal). She
does not receive the user's name, e-mail or action log; money only through declared
`money_scope` tools. Companies outside the 100-company universe are «поза всесвітом системи»: no
signal, no price, no news, no portfolio effect. Overview weights are shares of total value incl.
cash; proposal base/target are shares of invested value — never compare across the two bases.
She answers in the person's language (uk/ru/en) and never says whether to accept a proposal. Vocabulary: «записати операцію» (never «ордер»), «підготувати /
підтвердити» (never «я вже змінила»), «перерахувати пропозицію», «вплив звітності на
частки», «дохідність на одиницю ризику». The system must be fully usable without her
(structured explanations first). Design: `docs/research/SOFIA_AGENTIC_DESIGN.md`.

## 7. Anti-patterns (from the requirements)

- «Очікувана дохідність 9,8 %» next to real figures without basis → label «за звітністю»,
  and never as a forecast guarantee.
- «Здоров'я портфеля» as a single score → concrete messages (ліміт перевищено, немає свіжої
  ціни, з'явився новий звіт).
- Formulas, γ, Ledoit–Wolf, bps on main screens → «Метод і параметри» section.
- Accept/reject only → also «Порівняти», «Змінити обмеження», «Перерахувати», «Відкласти».
  Accepting sets target weights; the demo-ledger trades of a plan are recorded only through
  the explicit batch preview + second confirmation (`ProposalApplyService`, `plan_hash`).
- Hard-coded universe / γ / caps → all from portfolio version + profile + method version.
- Causal slogans («альфа народжується з…») without a matching experiment.
- Treating clicks as understanding; «більша частка прийнятих рекомендацій сама по собі не
  є успіхом».

## 8. Glossary

| uk | en | code |
|---|---|---|
| погляд / сигнал зі звітності | investment view | `InvestmentView.view_bps` |
| впевненість | confidence | `confidence: high/medium/low` |
| дослівна цитата, підстава | supporting quote, evidence | `Evidence.quote`, `grounding_status` |
| файлінг, звіт 10-K/10-Q | filing | `Filing.form` |
| настрій звітності | filing sentiment | derived from view sign / reasoning |
| частка, вага | weight | `ProposalVersion.target_weights` |
| рівні частки | equal-weight prior | `w_prior` |
| вплив звітності на частки | tilt strength γ | `tilt_strength` |
| пропозиція змін | rebalance proposal | `ProposalVersion` |
| рішення | decision | `Decision.action` |
| профіль ризику | investor profile | `InvestorProfileVersion` |
| дані станом на | as-of (point-in-time) | `as_of`, `available_at` |
| універсум | investable universe | `UniverseVersion` |
| дохідність на одиницю ризику | Sharpe ratio | `sharpe` |
| чутливість до ринку | beta | `beta` |
