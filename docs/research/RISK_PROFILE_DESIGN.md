# Risk profile v2 — questionnaire, scoring and the profile workspace (design document)

Status: **implemented (2026-09-12)** per `RISK_PROFILE_PLAN.md`; deviations: no separate mandate table (a new version is adopted by all portfolios), `min_cash` is a compliance row only (the optimiser works on the invested part), SPY back-fill and PIT universe for the illustration are pending.
Scope: `backend/apps/users` (questionnaire, profile, drafts, compliance, outcomes),
`backend/apps/portfolios/services/proposal_service.py` (new constraints), `packages/finradar_core`
(historical outcome distributions), `frontend/src/views/RiskProfileView.vue` → a profile workspace
plus a full-page questionnaire, Sofia's `get_profile` tool.

Reading order: §1 (what exists and what is wrong) → §2 (what research and regulation ask for)
→ §3 (principles) → §4 (the questionnaire) → §5 (scoring) → §6 (profile → optimiser) →
§7 (profile workspace: cards and charts) → §8 (data model, API) → §9 (frontend) → §10 (Sofia)
→ §11 (tests, phases) → §12 (decisions for the owner).

---

## 1. Current state

### 1.1 What exists

* `InvestorProfileVersion` (`apps/users/models.py`): `answers` JSON, `score` 0–100,
  `risk_tolerance` low/moderate/high, `goal`, `horizon_years`, `drawdown_reaction`,
  `excluded_sectors`, `excluded_tickers`, `max_position_weight`, `sigma_scale`,
  `covariance_window_months`, `rebalance_frequency`. Versioned per **user**; `Portfolio.profile_version`
  is nullable and, in practice, unused (`ProposalService` falls back to `ProfileService.current(user)`).
* `QUESTIONNAIRE` (`services/questionnaire.py`): 7 questions — experience, goal, horizon,
  −20 % drawdown reaction, liquidity (all 0–20 points), excluded sectors (multi), max position.
  `ProfileMapper.map()` sums the points → `score` → three bands (< 35 / < 70 / ≥ 70) →
  cap 10/15/25 %, σ scale 1.5/1.0/0.7, covariance window 12/36/60 months from the horizon,
  monthly cadence for a ≤ 1 y horizon.
* UI (`RiskProfileView.vue`): a modal wizard (one radio group per step), a preview («Ось як я вас
  зрозуміла» — one sentence + the mapping table), then the page shows two cards (profile fields,
  «Як профіль впливає на оптимізацію»), the optimiser's market inputs, and the research-consent
  toggle. No charts, no history diff, no compliance view.
* Consumers: `ProposalService.compute()` (universe filter, `PortfolioConstraints`, covariance window,
  σ scale), `Portfolio overview` stress card (fixed −20 %), Sofia `get_profile`
  (`profile_card` block), `is_stale()` (profile version changed → proposal stale).

### 1.2 What is wrong or missing

| # | Problem | Evidence |
|---|---|---|
| P1 | **Sector exclusions do not match the data.** Options are `Tobacco`, `Gambling`, `Energy`, `Defense`, `Financial Services`; instruments carry FMP sectors (`Technology`, `Consumer Defensive`, `Industrials`…). Only `Energy` and `Financial Services` ever exclude anything; `Tobacco` and `Aerospace & Defense` exist only as **industries**, `Gambling` not at all in the universe. | `Instrument.sector` distribution, `GICS_TO_FMP` |
| P2 | One additive score mixes *willingness* (drawdown reaction) with *capacity* (liquidity, horizon) and *knowledge* (experience). A wealthy novice with a long horizon and a nervous experienced trader can land on the same number. | `ProfileMapper.map` |
| P3 | No consistency checks. Requirements F1.3: «Суперечності … потребують уточнення. Система може повідомити, що її поточний інструментарій не відповідає меті.» | `WEB_SYSTEM_REQUIREMENTS.md` §5 F1 |
| P4 | No compliance view. Requirements screen «Мої цілі»: **«Обмеження: параметр, значення, поточний стан, відповідність»**. Today a breached cap is visible only as a Sofia alert on the overview. | `WEB_SYSTEM_REQUIREMENTS.md` §9 |
| P5 | Ledger/budget/liquidity fields listed for `InvestorProfileVersion` (`бюджет, ліквідність, досвід, відповіді про ризик`) are not modelled. | `WEB_SYSTEM_REQUIREMENTS.md` §12 |
| P6 | «Довільний ярлик "помірний" не вважається валідованим профілюванням» — the instrument and mapping need their own specification and version. | `WEB_SYSTEM_REQUIREMENTS.md` §15 |
| P7 | The profile is per user but the prototype and the portfolios page say «Кожен портфель має власний профіль ризику й мандат». `Portfolio.target_amount/target_date` exist but never meet the profile. | `docs/prototype/finradar.html` |
| P8 | The −20 % question is the only «risk in money» moment; nothing shows what the chosen level historically meant. | Kaufmann–Weber–Haisley 2013, Glaser et al. 2019 |
| P9 | The modal wizard cannot host branching, section review, drafts or charts. | `RiskProfileView.vue` |

---

## 2. What research and regulation ask for

### 2.1 Three components, not one score

Klement (CFA Institute Research Foundation, *Investor Risk Profiling: An Overview*, 2015) reviews
practice and finds that questionnaire scores typically explain **under 15 %** of the variation in
investors' actual risky-asset shares; he recommends separating

* **risk capacity** (objective ability to absorb losses: wealth share, income stability, horizon,
  liquidity needs) — this is the *binding* component;
* **risk tolerance / willingness** (a stable psychological trait, measured psychometrically, not by
  a single self-label);
* **risk need / required risk** (the return the goal requires) — and flagging the mismatch when the
  goal needs more risk than capacity or willingness allow.

The final profile is not an average: it is bounded by capacity (`min(capacity, tolerance)`), and
the need is compared against it to produce a *fit* verdict, not blended into it.

### 2.2 Psychometrics

Grable & Lytton (1999) 13-item scale is the most-used validated instrument (categories: guaranteed
vs probable gamble, general risk choice, sure loss vs sure gain, risk as experience/knowledge,
comfort level, speculative risk, prospect-theory framing, investment risk). We do not copy the
13 items verbatim (they are dollar-anchored and US-specific), but the *categories* and the
response-scale logic are the template for block C below. Loss aversion (Kahneman–Tversky) is
measured with one lottery item and reported as a coefficient λ with a plain explanation.

### 2.3 Experience sampling

Kaufmann, Weber & Haisley (*Management Science*, 2013) and Glaser, Iliewa, Jung & Weber (2019,
already in the dissertation's literature list, «Towards designing robo-advisors for unexperienced
investors with experience sampling of time-series data») show that letting people *see the
distribution of historical outcomes* — instead of a volatility number — improves risk
comprehension and stabilises the stated risk appetite. We can do this honestly: daily prices of the
universe from 2003 are in the database.

### 2.4 Regulation (MiFID II / ESMA suitability guidelines 2018, revised 2022, applicable 2023; FINRA 2111)

Three information blocks: **knowledge & experience**, **financial situation incl. ability to bear
losses**, **investment objectives incl. risk tolerance**. ESMA specifically: avoid broad yes/no
self-assessments; counterbalance self-assessment with objective criteria (a short knowledge check);
use consistency checks across answers; for robo-advice, tell the client how the algorithm uses the
answers and make it possible to review and correct them. FINRA 2111 adds age, other investments,
liquidity needs, time horizon as explicit factors. FinRadar is a demo, not a regulated firm; we
follow these as *design norms*, and say so on the page («демо-режим; профіль не є юридичною оцінкою
придатності»).

### 2.5 The dissertation's own constraints

* Human-centred: the person always sees and can correct what the system understood (F1 card
  «Ось як я вас зрозуміла»).
* No forecasts: «Питання про допустиму втрату не перетворюється на обіцянку максимального збитку».
  Historical ranges are labelled as illustration, never as expectation.
* Equity-only tool: «Основний реліз — модельний портфель акцій США в USD. Це обмежує придатність
  для короткострокових і малоризикових цілей» — the profile must be able to say *this tool does
  not fit your goal*.
* LLM boundary: money reaches the model only through scoped tools; the questionnaire is
  deterministic and never calls the LLM (the F1 «chat onboarding» of the concept doc was already
  replaced by a form in the requirements; Sofia can *explain* the profile, not fill it).

---

## 3. Design principles for FinRadar

1. **Deterministic instrument, versioned.** `questionnaire_version = "2.0"` is stored on every
   profile version together with the raw answers; the mapping is code, unit-tested, and the
   «Метод і параметри» section on the page shows the rules in words.
2. **Three sub-scores + fit verdict**, not one number. The headline is a *band* (five, §5.3), the
   sub-scores are shown as a radar, the need is a separate marker.
3. **Bounded by capacity.** A confident answer never lifts the profile above what the person can
   afford to lose.
4. **Contradictions stop the wizard, not the user.** A flagged inconsistency shows a plain sentence
   and two buttons: «Уточнити відповідь» (jump back) / «Залишити як є» (recorded as an accepted
   flag on the version).
5. **Risk shown in the person's money.** Every threshold is echoed as an amount of the stated budget
   or the current portfolio value; the source of the amount is always named.
6. **Exclusions come from the data**, with counts: «Тютюн (1 компанія)», «Нафта й газ (5)».
7. **Everything explainable.** Every optimiser parameter on the mapping table links to the answer(s)
   that set it.
8. **Person vs portfolio.** Willingness, capacity and knowledge belong to the *person*; goal,
   horizon, budget and constraints form a *mandate* that a portfolio can override (§8.1, §12 Q1).

---

## 4. The questionnaire v2

Six blocks, 16–19 questions after branching, 5–7 minutes. Every item has `key`, `block`,
`kind` (single / multi / scale / amount / picker), `options` with `points` per sub-score, optional
`show_if`. Text lives in gettext (English msgids, Ukrainian catalogue). Copy below is the Ukrainian
wording; English is the msgid.

### Block A — Знання та досвід (`knowledge`, `experience`)

| key | question | options → knowledge points |
|---|---|---|
| A1 `experience` | Ваш інвестиційний досвід? | ще не інвестував(ла) 0 · депозити / ОВДП 1 · окремі акції або фонди епізодично 2 · регулярно інвестую в акції/фонди понад 2 роки 3 · професійно 4 |
| A2 `instruments` (multi, `show_if experience ≥ 1`) | З чим ви мали справу? | депозити, облігації, індексні фонди, окремі акції, деривативи/крипто — count, capped at 3 |
| A3 `lived_drawdown` (`show_if experience ≥ 2`) | Чи проходили ви через падіння свого портфеля на 20 % і більше? | ні 0 · так, продав(ла) частину 1 · так, тримав(ла) 2 · так, докуповував(ла) 2 |
| A4 `quiz_diversification` (objective) | Який портфель менш ризиковий? | «1 акція» · «10 акцій з різних секторів» ✓ · «однаково» — correct 2, wrong 0 |
| A5 `quiz_volatility` (objective) | Якщо акція впала на 50 %, на скільки вона має зрости, щоб повернутися? | 50 % · 100 % ✓ · 200 % — correct 2 |
| A6 `quiz_filings` (objective, domain) | Що таке звіт 10-K? | квартальний звіт · **річний звіт компанії до SEC** ✓ · прогноз аналітиків — correct 1 |

Objective items are the ESMA «counterbalance». A wrong answer is never shown as a fail; the review
card says «Ми пояснюватимемо докладніше» and the page's «Що варто знати» card links to the About
page glossary.

### Block B — Фінансова спроможність (`capacity`)

| key | question | options → capacity points |
|---|---|---|
| B1 `wealth_share` | Яку частину ваших заощаджень становитиме цей портфель? | понад 50 % 0 · 25–50 % 2 · 10–25 % 4 · менше 10 % 6 |
| B2 `income_stability` | Наскільки стабільний ваш дохід? | нестабільний / немає 0 · частково 2 · стабільний 4 |
| B3 `emergency_fund` | Чи є у вас резерв на непередбачені витрати? | немає 0 · до 3 місяців витрат 2 · 3–6 місяців 4 · понад 6 місяців 6 |
| B4 `liquidity_need` | Чи можуть ці гроші знадобитися раніше строку? | так, ймовірно 0 · можливо, частина 3 · ні 6 |
| B5 `horizon` | На який строк ви інвестуєте? | до 1 року 0 · 1–3 роки 2 · 3–5 років 4 · 5–10 років 6 · понад 10 років 8 |
| B6 `age_band` (optional, skippable) | Вік | до 30 3 · 30–45 3 · 45–60 2 · 60+ 1 (only used to shorten the long-horizon default and for the capacity note; never shown as a rule) |

Capacity max = 34 → normalised 0–100.

### Block C — Ставлення до ризику (`tolerance`, psychometric)

| key | question | options → tolerance points |
|---|---|---|
| C1 `self_word` | Як би вас описав близький друг у грошових питаннях? | дуже обережний(на) 1 · обережний(на) 2 · зважений(на) 3 · готовий(ва) ризикувати 4 |
| C2 `sure_vs_gamble` | Що оберете: гарантовані +$1 000 або 50 % шанс на +$3 000 (інакше 0)? | гарантовано 1 · шанс 4 · важко сказати 2 |
| C3 `range_choice` | Оберіть діапазон річного результату, з яким вам комфортно (на $10 000): | −2 %…+6 % 1 · −8 %…+12 % 2 · −15 %…+20 % 3 · −25 %…+30 % 4 · −40 %…+45 % 5 — the classic «portfolio range» item; the same ranges are echoed in the outcomes chart (§7.3) so the person sees they are not arbitrary |
| C4 `drawdown` (kept) | Портфель упав на 20 % за місяць. Що зробите? | продам усе 1 · продам частину 2 · триматиму 3 · докуплю 4 |
| C5 `regret` | Ви пропустили зростання, бо не купили. Чи це вас турбує більше, ніж втрата такої ж суми? | втрата болючіша 1 · однаково 2 · упущена вигода болючіша 3 |
| C6 `comfort_check` (scale 1–5) | «Мені спокійно, коли вартість портфеля змінюється на кілька відсотків за день» | 1…5 |
| C7 `loss_lottery` (loss aversion) | Підкидаємо монету: при програші ви втрачаєте $100. Який мінімальний виграш зробить гру прийнятною? | $100 · $150 · $200 · $300 · не гратиму за жодних умов → λ = 1.0 / 1.5 / 2.0 / 3.0 / «> 3» ; tolerance points 4 / 3 / 2 / 1 / 0 |

Tolerance max = 29 → 0–100. C7 additionally yields `loss_aversion` (behavioural, §5.4).

### Block D — Поведінка (`behaviour`, no points; drives communication settings)

| key | question | stored as |
|---|---|---|
| D1 `check_frequency` | Як часто ви перевірятимете портфель? | daily / weekly / monthly / rarely → `alert_cadence` |
| D2 `decision_style` | Що для вас важливіше в поясненнях? | «коротко, головне» · «з цифрами й цитатами» · «покроково, як для новачка» → `explanation_depth` (Sofia and report narration hint) |
| D3 `bias_self` (multi, optional) | Що з цього про вас? | «продаю переможців зарано», «тримаю збиткові, поки не відіграються», «купую те, що всі обговорюють», «нічого з переліку» → `bias_flags` |

### Block E — Мета й мандат (`need`)

| key | question | stored as |
|---|---|---|
| E1 `goal` (kept) | Головна мета портфеля | preserve / income / growth / aggressive_growth |
| E2 `budget` (amount, optional, `money`) | Скільки ви плануєте інвестувати в цей портфель? | `budget_amount` (USD; used for amounts in the UI; enters the model only via `money_scope=aggregate`) |
| E3 `target` (`show_if goal ∈ {growth, aggressive_growth}`, optional) | Чи є цільова сума й дата? | `target_amount`, `target_date` (also copied to `Portfolio.target_*` when a portfolio adopts the mandate) |
| E4 `contribution` (optional) | Плануєте регулярні поповнення? | monthly amount → used in the need calculation |

`required_return_pct` = CAGR needed to reach `target_amount` from `budget_amount` (+ contributions)
by `target_date`. Compared to the historical band of the tool (§5.5) it yields `need_fit`.

### Block F — Обмеження (`constraints`)

| key | question | notes |
|---|---|---|
| F1 `excluded_sectors` (multi) | Які сектори виключити? | options = `InstrumentService.sectors()` of the tracked universe with counts, FMP names → i18n labels |
| F2 `excluded_industries` (multi) | Виключити окремі галузі? | curated **value screens** mapped to `Instrument.industry`: Тютюн → `Tobacco`; Оборона → `Aerospace & Defense`; Нафта й газ → `Oil & Gas *`; each shows «(n компаній)»; options with n = 0 are hidden |
| F3 `excluded_tickers` (picker) | Компанії, яких не має бути в портфелі | universe search (reuse `GlobalSearch` list) |
| F4 `max_position` | Максимальна частка однієї компанії | 5 / 8 / 10 / 15 / 20 / 25 % — default pre-selected from the band (§6), editable |
| F5 `max_sector` | Максимальна частка одного сектора | 25 / 35 / 50 / без ліміту — default from band |
| F6 `min_cash` | Мінімальна частка готівки в портфелі | 0 / 5 / 10 / 20 % — default from liquidity need |

### Flow

```
Intro (what you'll get, ~6 min, demo note)
 → A Знання та досвід → B Спроможність → C Ставлення → [Спробуйте на прикладі] → D Поведінка → E Мета → F Обмеження
 → Перевірка узгодженості (flags, jump-back)
 → «Ось як я вас зрозуміла» (editable review card: every derived field with its source answers)
 → Зберегти (new version) → profile workspace with «що змінилось» banner
```

«Спробуйте на прикладі» (experience sampling, after block C): the outcomes chart (§7.3) for the
five C3 ranges, in the person's budget if given (else on $10 000): «За 2003–2025 портфель з
такими обмеженнями закінчував рік у цьому діапазоні у X % випадків; найгірший рік: −Y %, найгірша
просадка: −Z %». The person can move the range selector; the choice overwrites C3 and is recorded
as `range_choice_after_sampling` (both kept — the difference is itself a research observation).

Drafts: answers autosave to the server per block (`ProfileDraft`), resume on return, discard on
submit. The wizard can be left at any time; the profile page shows «Чернетку збережено · продовжити».

---

## 5. Scoring (deterministic, `questionnaire_version = "2.0"`)

### 5.1 Sub-scores (0–100 each)

```
knowledge_score = 100 · (A1 + A2 + A3 + A4 + A5 + A6) / 14
capacity_score  = 100 · (B1 + B2 + B3 + B4 + B5 + B6) / 34
tolerance_score = 100 · (C1 + C2 + C3 + C4 + C5 + C6 + C7) / 29
```

Unanswered optional items contribute their neutral middle value and are listed on the card as
«не вказано». Mandatory items are validated server-side (`ProfileMapper.validate` per block).

### 5.2 Composite

```
bounded   = min(tolerance_score, capacity_score)                # capacity binds
composite = 0.75 · bounded + 0.25 · min(tolerance_score, capacity_score, knowledge_score + 30)
```

Reading: willingness never exceeds capacity; low knowledge pulls the composite down by at most one
band (ESMA: complex products only with adequate knowledge). The formula is shown in «Метод і
параметри» in words: «Підсумковий рівень обмежений вашою фінансовою спроможністю; низький рівень
знань знижує його щонайбільше на один ступінь».

### 5.3 Bands (five)

| band | composite | uk label | en label |
|---|---|---|---|
| `defensive` | 0–19 | дуже обережний | very cautious |
| `cautious` | 20–39 | обережний | cautious |
| `balanced` | 40–59 | зважений | balanced |
| `growth` | 60–79 | орієнтований на зростання | growth-oriented |
| `aggressive` | 80–100 | агресивний | aggressive |

`risk_tolerance` (low/moderate/high) is kept as a derived, backward-compatible field
(defensive+cautious → low, balanced → moderate, growth+aggressive → high) so existing proposals,
Sofia prompts and tests keep working.

### 5.4 Behavioural outputs

`loss_aversion` λ ∈ {1.0, 1.5, 2.0, 3.0, null(«>3»)}; `alert_cadence`, `explanation_depth`,
`bias_flags`. No points; they feed communication defaults (§6) and the behavioural card (§7.5).

### 5.5 Need and fit

`required_return_pct` from block E. The tool's reference band = historical annualised return
distribution of the equal-weight universe under the person's cap (§7.3 data, 2003–2025):
`p10`, `median`, `p90` of rolling 12-month returns and the max drawdown. Then

```
need_fit = "not_needed"   if goal = preserve/income
         = "within"       if required ≤ median
         = "stretch"      if median < required ≤ p90
         = "unrealistic"  if required > p90
```

`unrealistic` triggers the F1.3 sentence: «Щоб дійти до цілі, портфелю потрібно ≈ 14 % на рік.
Історично портфель акцій з вашими обмеженнями давав це менш ніж у 10 % років. Це не прогноз;
ймовірно, варто переглянути суму, строк або поповнення.»

### 5.6 Consistency flags (ESMA-style checks)

| code | rule | sentence |
|---|---|---|
| `short_horizon_equities` | horizon ≤ 1 y | «Інструмент системи — портфель акцій; на строк до року він не підходить. Продовжити можна, але пропозиції будуть позначені як невідповідні строку.» |
| `liquidity_vs_horizon` | liquidity_need = likely and horizon ≥ 5 y | «Ви вказали, що гроші можуть знадобитися раніше, і водночас довгий строк — уточніть, будь ласка.» |
| `tolerance_above_capacity` | tolerance − capacity ≥ 30 | «Ваша готовність до ризику вища за фінансову спроможність; профіль обмежено спроможністю.» (informational, no jump-back) |
| `capacity_above_tolerance` | capacity − tolerance ≥ 40 | informational: the portfolio can be more cautious than the finances require |
| `novice_aggressive` | knowledge < 30 and band ≥ growth | «Профіль агресивний при невеликому досвіді — ми пояснюватимемо докладніше й обмежили рівень на один ступінь.» |
| `goal_vs_band` | goal = aggressive_growth and band ≤ cautious (or preserve and band ≥ growth) | ask to confirm the goal |
| `need_unrealistic` | §5.5 | as above |
| `sell_all_on_drawdown` | C4 = sell_all and band ≥ balanced | «Ви продали б усе при −20 %, але обрали діапазон з більшими коливаннями — що ближче до правди?» |

Each flag: `severity` (block / warn / info), `jump_to` keys, `accepted: bool` if the person chose
«Залишити як є». Flags are stored on the version (`consistency_flags`) and shown on the page.

---

## 6. Profile → optimiser and communication

| band | position cap | sector cap | σ scale | default γ («вплив звітності») | covariance window | cadence |
|---|---|---|---|---|---|---|
| defensive | 8 % | 25 % | 1.5 | 0 (off) | horizon-driven | quarterly |
| cautious | 10 % | 30 % | 1.25 | 0.5 (обережно) | | quarterly |
| balanced | 15 % | 35 % | 1.0 | 1.0 (помірно) | | quarterly |
| growth | 20 % | 40 % | 0.85 | 1.0 | | quarterly |
| aggressive | 25 % | 50 % | 0.7 | 1.0 (the person may choose 2.0) | | quarterly / monthly if horizon ≤ 1 y |

Other mappings: covariance window 12 / 36 / 60 months for horizon ≤ 1 / ≤ 7 / > 7 y (unchanged);
`min_cash` from F6 (default = max(band buffer 20/10/5/0/0 %, liquidity: likely 10 %, maybe 5 %));
`excluded_sectors`, `excluded_industries`, `excluded_tickers` → hard zero; stress-test threshold on
the overview = the C3 range floor (instead of a fixed −20 %) with the λ sentence («втрата $X для
вас відчувається як приблизно $λ·X упущеного прибутку»); `alert_cadence` → notification digest
frequency; `explanation_depth` → hint in Sofia's system prompt («depth: brief|numbers|novice») and
the report narration.

Person's explicit F4/F5/F6 answers override the band defaults; the mapping table shows both
(«ліміт 10 % — ваш вибір; за профілем було б 15 %»).

Implementation touch-points: `PortfolioConstraints.max_sector_weight` and `min_cash` already exist
in `finradar_core` — `ProposalService.compute()` only has to pass them and the optimiser's
`normalize_with_bounds` must respect `min_cash` (today cash is a residual). Industry exclusion needs
`industries: dict[ticker, industry]` next to `sectors` in the universe filter.

---

## 7. The profile workspace (`/risk-profile`)

Layout (top to bottom), all cards from the prototype's CSS; charts via `ApexChart`.

### 7.1 Hero — band gauge and summary

Semi-circular gauge (Apex `radialBar` or a small inline SVG) with five coloured bands and three
markers: **готовність** (tolerance), **спроможність** (capacity), **профіль** (composite; the big
label). A one-paragraph deterministic summary composed from templates per band + flags («Ви готові
до помітних коливань, але понад половину заощаджень у цьому портфелі — тому профіль обмежено
спроможністю: зважений. Ліміт однієї компанії 15 %, сектора 35 %…»). Badges: version, date,
«чинний для N портфелів». Buttons: «Пройти заново», «Редагувати розділ ▾» (opens the wizard at one
block; saving creates a new version), «Історія».

### 7.2 Radar — п'ять вимірів

Apex `radar`, axes: Знання · Спроможність · Ставлення до ризику · Горизонт · Ліквідність
(the last two are B5/B4 rescaled — they are the drivers people recognise). Overlay the previous
version as a dashed polygon when one exists («що змінилось»).

### 7.3 «Що це означає в грошах» — historical outcomes

Data: `GET /api/profile/outcomes/?cap=0.15&sector_cap=0.35&min_cash=0.05[&exclude=…]` →
rolling 12-month returns of a monthly-rebalanced equal-weight portfolio of the tracked universe
under those constraints, 2003–2025 (`finradar_core.portfolio.outcomes.rolling_outcomes(close_frame,
constraints)`, cached in Redis by constraint hash, `market` namespace). Response: histogram bins,
`p10/p50/p90`, `worst_year`, `max_drawdown`, `years_covered`, `universe_note`.

Chart: histogram of 12-month outcomes with the person's C3 range shaded, x-axis in **percent and in
the person's budget** (or current portfolio value; the source is named under the chart). Three KPI
tiles: типовий рік (median), поганий рік (p10), найгірша просадка. Footer (mandatory):
«Історична ілюстрація на сьогоднішньому складі універсуму (упередження виживання), без комісій і
податків. Не є прогнозом і не є обіцянкою максимального збитку.» The same component is the
«Спробуйте на прикладі» step of the wizard.

### 7.4 «Відповідність портфеля профілю» (requirements table)

For the selected portfolio (top-bar selector), rows = constraints; columns **Параметр · Значення ·
Поточний стан · Відповідність**:

| parameter | value | current | fit |
|---|---|---|---|
| Максимальна частка компанії | 15 % | NVDA 18,4 % | ✗ перевищено |
| Максимальна частка сектора | 35 % | Technology 31 % | ✓ |
| Виключені сектори / галузі | Energy, Tobacco | немає | ✓ |
| Виключені компанії | — | — | ✓ |
| Мінімальна готівка | 5 % | 2,1 % | ✗ нижче |
| Строк | 5–10 років | ціль 2032 | ✓ |
| Волатильність за рік | діапазон профілю −15…+20 % | −13…+22 % (реалізовано) | ~ на межі |

Backend: `GET /api/profile/compliance/?portfolio=<id>` → `ComplianceService.check(portfolio,
profile)` reusing `check_constraints` on current weights (valuation) + realised 1-y range from
`value_series`. Row «Відповідність» values: `ok | breached | borderline | no_data`. CTA when any
row is breached: «Перерахувати пропозицію» (→ Optimize tab) and a Sofia chip «Чому перевищено?».
Sofia's overview alert («вага NVDA сягнула 18,4 %») should read from the same service.

### 7.5 Поведінковий профіль

Card: λ with the plain sentence and a tiny bar («втрата $100 ≈ упущені $200»), `bias_flags` with one
line each on how the system counters it («тримаю збиткові» → «у пропозиціях ми показуємо позиції,
які модель виключила, окремо, без емоційних формулювань»), `alert_cadence`, `explanation_depth`.
Footer: «Самооцінка; використовується лише для подання інформації, не для розрахунку ваг».

### 7.6 «Як профіль впливає на оптимізацію» (extended)

Existing table + column «Звідки» (answer keys rendered as chips → click scrolls to the answer in
the review drawer) + the «ваш вибір / за профілем» note for overridden limits. Collapsible «Метод і
параметри»: the §5 formulas in words, `questionnaire_version`, band thresholds.

### 7.7 Перевірка узгодженості

List of flags with severity badges, «Уточнити» (opens the wizard block) or «прийнято» state.

### 7.8 Історія профілю

Timeline of versions: date, band, what changed (diff of derived fields, e.g. «ліміт 15 % → 10 %»,
«+ виключено Energy»), which proposals were built on each version and which went stale. «Порівняти
з попередньою» toggles the dashed radar overlay. Read-only; restoring = «Пройти заново» prefilled
with that version's answers.

### 7.9 Ринкові входи оптимізатора, згода на дослідження — unchanged (moved to the bottom).

Empty state (no profile): the intro card with the value proposition, what will be shown, «~6 хвилин»,
and the outcomes chart in demo mode (equal-weight, cap 15 %, $10 000) as a teaser.

---

## 8. Data model and API

### 8.1 Models (`apps/users`)

`InvestorProfileVersion` — add:

```
questionnaire_version  CharField(8)            "2.0" (old rows: "1.0")
band                   CharField(12)           defensive|cautious|balanced|growth|aggressive
knowledge_score, capacity_score, tolerance_score  PositiveSmallIntegerField (0–100)
required_return_pct    DecimalField null       from block E
need_fit               CharField(12) blank     not_needed|within|stretch|unrealistic
loss_aversion          DecimalField(3,1) null  1.0 / 1.5 / 2.0 / 3.0; null = «>3»
behaviour              JSONField               {alert_cadence, explanation_depth, bias_flags}
excluded_industries    JSONField(list)
max_sector_weight      DecimalField(5,4) default 0.35
min_cash_weight        DecimalField(5,4) default 0
budget_amount          DecimalField(16,2) null  (money: never in LLM prompts except aggregate scope)
contribution_monthly   DecimalField(16,2) null
target_amount / target_date                     (mandate; copied to Portfolio on adoption)
consistency_flags      JSONField(list)          [{code, severity, accepted}]
derived_from           FK self null             when created by «Редагувати розділ»
```

`score` and `risk_tolerance` stay (derived). Migration back-fills `band` from `score`,
`questionnaire_version="1.0"`, sub-scores = `score` (flagged `legacy=true` in `answers`) so old
versions render.

`ProfileDraft(user 1:1, answers JSON, block CharField, updated_at)` — the autosaved wizard state.

Decision Q1 (§12): keep the profile **per user**; a portfolio adopts a *mandate snapshot*
(goal, horizon, budget, target, constraints) through `Portfolio.profile_version` which becomes
meaningful: `ProposalService` prefers `portfolio.profile_version` when set. Phase 2 may add a
`PortfolioMandate` override without re-running blocks A–D.

### 8.2 Endpoints (`/api/auth/profile/…`, all authenticated, owner-scoped)

| method | path | purpose |
|---|---|---|
| GET | `questionnaire/` | blocks, items, options with counts (sectors/industries live), `show_if` rules, version |
| GET/PUT/DELETE | `draft/` | autosave / resume / discard |
| POST | `preview/` | answers → full derived profile + flags (no write) |
| POST | `` (submit) | validate (flags with `severity=block` must be `accepted`) → new version |
| GET | `` | current version (extended serializer) |
| GET | `versions/` | history with diffs (`changes: [{field, from, to}]`, `proposals: {count, stale}`) |
| GET | `compliance/?portfolio=` | §7.4 rows |
| GET | `outcomes/?cap=&sector_cap=&min_cash=&exclude=&budget=` | §7.3 distribution (cached) |

Serializer fields are codes/numbers; labels come from i18n on the client (same rule as Sofia
blocks). `budget_amount` is returned to the owner only.

### 8.3 Core (`finradar_core.portfolio.outcomes`)

Pure function: `rolling_outcomes(closes: DataFrame, constraints: PortfolioConstraints, sectors,
window_days=252, step_days=21) -> Outcomes(bins, p10, p50, p90, worst, max_drawdown, n_windows)`.
Equal weights capped and renormalised via the existing `normalize_with_bounds`; monthly rebalance;
cash earns 0 (stated). Unit-tested on a synthetic frame.

---

## 9. Frontend

* Route `risk-profile` (workspace) + `risk-profile/questionnaire/:block?` (full-page wizard, no
  modal). The wizard reuses `SubNav`-like block tabs, a progress bar, keyboard navigation (1–5 to
  pick, Enter next), autosave indicator, «Зберегти чернетку й вийти».
* New components (`src/components/profile/`): `RiskGauge.vue`, `ProfileRadar.vue`,
  `OutcomesChart.vue` (+ range selector prop for the wizard), `ComplianceTable.vue`,
  `ProfileTimeline.vue`, `BehaviourCard.vue`, `MappingTable.vue`, `FlagList.vue`,
  `QuestionCard.vue` (single/multi/scale/amount/picker kinds), `ReviewCard.vue` (editable derived
  fields with «джерело: A1, C3»).
* `api/auth.ts`: `questionnaire()`, `draft` CRUD, `previewProfile`, `submitProfile`,
  `profileVersions`, `profileCompliance(portfolioId)`, `profileOutcomes(params)`; types in
  `api/types.ts` (`ProfileVersion` extended, `QuestionnaireBlock`, `ProfileFlag`, `ComplianceRow`,
  `Outcomes`).
* i18n: `riskProfile.*` grows (bands, flags, blocks, cards, footers); option labels for sectors map
  FMP names → `sectors.<slug>` keys (already used by the screener? — verify, else add).
* Rules from `UI_SPEC.md`: no jargon (λ is shown as «чутливість до втрат»; «дохідність на одиницю
  ризику», never Sharpe), every chart carries its data window, tables inside `ScrollTable` where
  they can grow (history).

---

## 10. Sofia

* `get_profile` returns the extended payload (band, three scores, flags codes, constraints, need
  fit) and a richer `profile_card` block (gauge mini-bar + three scores); it stays `money_scope=none`
  — `budget_amount` is exposed only through a new `money_scope=aggregate` flag on the tool when the
  question needs amounts (Sofia then says «≈ $1 500 з вашого бюджету $10 000»).
* New read tool `check_profile_fit` (wraps `ComplianceService`) so «чи відповідає портфель моєму
  профілю?» is answered from the same rows as the page, with a `link("risk-profile")`.
* No `propose_update_profile`: profile edits stay in the form (the review card is the human-control
  step; a chat edit would bypass it). Sofia may `show_screen(risk-profile, block=…)`.
* Prompt: `explanation_depth` → one line in the system prompt; `bias_flags` never reach the model
  (behavioural log rule).

---

## 11. Testing, phases

Tests: mapper (every band boundary, capacity binding, knowledge penalty, need fit, each flag),
validation (block-severity flag must be accepted), migration back-fill, outcomes function
(synthetic frame with a known distribution), compliance service (breach / borderline / no data),
API (draft lifecycle, preview vs submit parity, owner scoping), proposal service passing sector cap,
min cash and industry exclusions, frontend specs for `QuestionCard` kinds and `ComplianceTable`
states.

| phase | content | size |
|---|---|---|
| 1 | Questionnaire v2 + scoring + flags + migration; new API (`questionnaire`, `draft`, `preview`, submit, `versions` with diffs); full-page wizard with review card; hero gauge, radar, mapping table, flags, history. Fix P1 (data-driven exclusions). | ~3 days |
| 2 | `outcomes` (core function, endpoint, cache) + `OutcomesChart` in the wizard and the page; compliance service + table + overview alert unification; sector cap / min cash / industries in `ProposalService`. | ~2 days |
| 3 | Behavioural card, communication defaults (alert cadence, explanation depth in Sofia/report), `check_profile_fit` tool, portfolio mandate adoption (`Portfolio.profile_version` used), docs (`UI_SPEC`, `DATA_MODEL`, `ARCHITECTURE`, skill §4). | ~1.5 days |

---

## 12. Decisions for the owner

1. **Per-user profile + per-portfolio mandate snapshot** (recommended, §8.1) vs a full profile per
   portfolio (prototype wording). Recommendation: person-level A–D, portfolio-level E–F override in
   phase 3.
2. **Five bands** (recommended) vs keep three. Five gives the gauge and the cap ladder meaning;
   `risk_tolerance` stays derived for compatibility.
3. **Objective knowledge quiz** (three items, recommended per ESMA) — acceptable for the user
   study, or self-assessment only?
4. **Budget question** (money in the profile). Recommended yes, optional, owner-only in API, model
   sees it only through `aggregate` scope; without it all amounts fall back to the portfolio value
   or $10 000.
5. **Experience-sampling step inside the wizard** (recommended; it is the strongest research
   element and Glaser et al. 2019 is already cited) vs chart on the page only.
6. **Survivorship disclosure** for the outcomes chart is mandatory; alternatively restrict the
   history to a period where the universe composition is known (`UniverseVersion`) — more honest,
   less data. Recommendation: full 2003–2025 with the disclosure now, PIT universe later.
7. SPY history starts 2021 in the DB — backfill to 2003 (`sync prices`) so the outcomes chart can
   show the benchmark line.

Sources: Klement J. *Investor Risk Profiling: An Overview*, CFA Institute Research Foundation
Briefs, 2015; Grable J., Lytton R. «Financial risk tolerance revisited: the development of a risk
assessment instrument», *Financial Services Review*, 1999; Kaufmann C., Weber M., Haisley E. «The
role of experience sampling and graphical displays on one's investment risk appetite», *Management
Science* 59(2), 2013; Glaser F., Iliewa Z., Jung D., Weber M. «Towards designing robo-advisors for
unexperienced investors with experience sampling of time-series data», LNISO 29, 2019; ESMA
«Guidelines on certain aspects of the MiFID II suitability requirements» (2018; revised 2022,
applicable 2023); FINRA Rule 2111; `WEB_SYSTEM_REQUIREMENTS.md` §5, §9, §12, §15;
`04_WEB_SYSTEM_SPEC.md` F1.
