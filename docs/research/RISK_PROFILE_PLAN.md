# Risk profile v2 — implementation plan

Companion to `RISK_PROFILE_DESIGN.md` (the *what and why*). This document is the *how*: the
decisions taken, the exact files, the order of work, and the acceptance checks. Status is tracked
in the table at the end and mirrored in `docs/ROADMAP.md`.

## 0. Decisions taken (owner: «describe the plan and implement» — recommendations adopted)

| # | decision |
|---|---|
| D1 | Profile stays **per user**; `Portfolio.profile_version` becomes the *adopted* version for that portfolio (used by `ProposalService` when set, else the user's current). No separate mandate table in this iteration. |
| D2 | **Five bands** (`defensive, cautious, balanced, growth, aggressive`); `risk_tolerance` low/moderate/high stays as a derived compatibility field. |
| D3 | Three **objective knowledge items** are included (diversification, recovery from −50 %, what a 10-K is). |
| D4 | **Budget is asked** (optional, USD). It is returned only to the owner and never appears in Sofia prompts unless a tool with `money_scope=aggregate` requests it. |
| D5 | **Experience sampling** («Спробуйте на прикладі») is a wizard step after block C *and* a card on the page. |
| D6 | Outcomes use the tracked universe 2003–2025 with a survivorship disclosure in the footer; a PIT universe is a later improvement. |
| D7 | SPY back-fill is out of scope here (the outcomes chart shows no benchmark line until the data is there; the endpoint already returns `benchmark: null`). |
| D8 | The questionnaire is a **full-page route** (`/risk-profile/questionnaire/:block?`), not a modal. |
| D9 | No LLM anywhere in the questionnaire, scoring or summary text; the page summary is templated on the client from codes. |

## 1. Backend

### 1.1 `apps/users/services/questionnaire.py` (rewrite, keep module name)

* `QUESTIONNAIRE_VERSION = "2.0"`.
* Data: `BLOCKS: list[Block]` — `Block(key, title, items)`; `Item(key, kind, question, options,
  points: dict[scale, int] | None, show_if, optional, dynamic)`. Kinds: `single`, `multi`, `scale`,
  `amount`, `date`, `tickers`. `dynamic="sectors" | "industries"` marks options filled at request
  time from the universe with counts.
* `INDUSTRY_SCREENS = {"tobacco": ["Tobacco"], "defense": ["Aerospace & Defense"],
  "oil_gas": ["Oil & Gas Exploration & Production", "Oil & Gas Integrated", "Oil & Gas Refining & Marketing"],
  "gambling": ["Gambling", "Resorts & Casinos"], "alcohol": ["Beverages - Alcoholic", "Beverages - Brewers", "Beverages - Wineries & Distilleries"]}`
  — options with zero companies are hidden by the view.
* `ProfileMapper`:
  * `validate(answers) -> list[str]` per visible item (`show_if` evaluated), returns error messages.
  * `map(answers) -> ProfileParameters` (extended dataclass: `band, knowledge_score,
    capacity_score, tolerance_score, score(composite), risk_tolerance, goal, horizon_years,
    drawdown_reaction, excluded_sectors, excluded_industries, excluded_tickers,
    max_position_weight, max_sector_weight, min_cash_weight, sigma_scale,
    covariance_window_months, rebalance_frequency, default_tilt, loss_aversion, behaviour,
    budget_amount, contribution_monthly, target_amount, target_date, required_return_pct,
    need_fit, range_floor_pct, range_ceiling_pct, overrides`).
  * `flags(answers, params) -> list[Flag]` (`code, severity, jump_to`).
  * `explain(params) -> rows` with `sources: [item keys]` per row and `override` info.
  * `legacy_map(answers)` — v1 answers (used only by tests of old fixtures? no: dropped; old rows are
    back-filled by the migration from stored columns).
* Pure functions `composite_score(...)`, `band_for(score)`, `required_return(...)` for unit tests.

### 1.2 `apps/users/models.py` + migration `0005_profile_v2`

New fields on `InvestorProfileVersion` (see design §8.1) with defaults; `ProfileDraft` model.
Data migration: `questionnaire_version="1.0"`, `band` from `score`, sub-scores = `score`.
`docs/DATA_MODEL.md` updated.

### 1.3 `apps/users/services/profile_service.py`

* `create_version(user, answers, accepted_flags: list[str])` — recomputes, refuses when a
  `block`-severity flag is not accepted (`ValueError` with the message), stores flags with
  `accepted`, copies budget/target fields, `excluded_tickers` validated against the universe.
* `parameters(profile)` builds the extended dataclass from stored columns.
* `diff(prev, curr) -> list[{field, from, to}]` for the history.
* `ProfileDraftService`: `get/put/delete`.

### 1.4 New services

* `apps/users/services/compliance_service.py` — `ComplianceService.rows(portfolio, profile) ->
  list[Row(code, limit, actual, subject, status)]` using `ValuationService.valuate()` weights of the
  **whole portfolio** (positions + cash), sector sums, exclusions, `min_cash`, horizon vs
  `target_date`, realised 12-month range from `value_series` (status `no_data` when < 200 days).
* `apps/users/services/outcomes_service.py` — loads the tracked universe close frame from
  2003-01-01 (cached DataFrame pickle in Redis, `market` namespace, 24 h), calls
  `finradar_core.portfolio.outcomes.rolling_outcomes()`, caches the result per constraint hash.

### 1.5 `finradar_core.portfolio.outcomes` (new) + `optimizer.apply_sector_caps`

* `rolling_outcomes(closes, *, max_asset_weight, max_sector_weight, sectors, excluded, min_cash,
  window_days=252, step_days=21, rebalance_days=21) -> Outcomes` — monthly-rebalanced equal weight
  under caps (sector caps via `apply_sector_caps`), cash earns 0; returns bins (5 pp), `p10/p50/p90`,
  `worst`, `best`, `max_drawdown`, `n_windows`, `start`, `end`.
* `apply_sector_caps(weights, sectors, max_sector_weight, max_asset_weight)` — iterative:
  scale an over-cap sector down to the cap, redistribute the excess to under-cap sectors
  proportionally (respecting the asset cap), leave the rest as cash if nothing can absorb it.
* Tests in `packages/finradar_core/tests/test_outcomes.py`.

### 1.6 `apps/portfolios/services/proposal_service.py`

* Profile choice: `portfolio.profile_version or ProfileService.current(user)` already; add
  `industries` map; exclusion by `params.excluded_industries`; `PortfolioConstraints(
  max_sector_weight=params.max_sector_weight, …)`; after tilt: `apply_sector_caps`; reasons status
  `sector_cap` when clipped. `min_cash` is **not** applied to the invested-part optimisation (weights
  are shares of the invested value) — it is a compliance row and an explanation in the Optimize tab.
* `is_stale()` unchanged (version id compare).

### 1.7 API (`apps/users/views.py`, `serializers.py`, `urls.py`)

| method | path | view |
|---|---|---|
| GET | `profile/questionnaire/` | blocks + items, dynamic options resolved with counts, `version` |
| GET / PUT / DELETE | `profile/draft/` | `ProfileDraftView` |
| POST | `profile/preview/` | `{answers}` → `{params…, flags, explanation}` |
| POST | `profile/` | `{answers, accepted_flags}` → 201 version; 400 with `{error, flags}` when a blocking flag is not accepted |
| GET | `profile/` | current (extended serializer, `budget_amount` included for the owner) |
| GET | `profile/versions/` | list with `changes` and `proposals: {total, stale}` |
| GET | `profile/compliance/?portfolio=` | rows |
| GET | `profile/outcomes/?cap=&sector_cap=&min_cash=&exclude_sectors=&exclude_industries=` | distribution |

Gettext strings → `makemessages -l uk`, translate, `compilemessages`.

### 1.8 Sofia

* `get_profile` payload: `band, scores{knowledge,capacity,tolerance}, need_fit, flags[]`,
  `max_sector_weight`, `min_cash_weight`, `excluded_industries`; `profile_card` block data extended.
* New read tool `check_profile_fit(portfolio)` → `position_list`-like block variant `compliance`
  (rows) + `link("risk-profile")`.
* System prompt: one line from `behaviour.explanation_depth`.

### 1.9 Tests (backend)

`apps/users/tests/test_questionnaire.py` (mapper: bands at boundaries, capacity binding, knowledge
penalty, need fit, every flag, overrides, validation with `show_if`), `test_profile.py` (versions,
diff, draft, blocking flag), `test_api.py` (questionnaire shape, draft lifecycle, preview/submit
parity, compliance, outcomes shape), `apps/portfolios/tests/test_proposals.py` (sector cap and
industry exclusion honoured), assistant tests for the tool. `DEMO_ANSWERS` migrates to v2 keys.

## 2. Frontend

### 2.1 API and types

`api/types.ts`: `QuestionnaireBlock`, `QuestionnaireItem`, `ItemOption`, `ProfileVersion`
(extended), `ProfileFlag`, `ProfilePreview`, `ProfileDraft`, `ComplianceRow`, `Outcomes`.
`api/auth.ts`: `questionnaire()`, `getDraft/putDraft/deleteDraft`, `previewProfile(answers)`,
`submitProfile(answers, acceptedFlags)`, `profileVersions()`, `profileCompliance(portfolioId)`,
`profileOutcomes(params)`.

### 2.2 Routes

`risk-profile` (workspace) and `risk-profile/questionnaire/:block?` (`RiskQuestionnaireView.vue`).

### 2.3 Components (`src/components/profile/`)

| component | role |
|---|---|
| `QuestionCard.vue` | one item; kinds single / multi / scale / amount / date / tickers; keyboard 1–9 |
| `OutcomesChart.vue` | histogram + KPI tiles + footer; optional range selector (`v-model:range`) |
| `ReviewCard.vue` | «Ось як я вас зрозуміла»: derived fields with source chips, flags with actions |
| `RiskGauge.vue` | inline SVG semicircle, five bands, three markers |
| `ProfileRadar.vue` | Apex radar (5 axes), optional previous-version overlay |
| `MappingTable.vue` | parameter → value → effect → sources; «ваш вибір / за профілем» |
| `ComplianceTable.vue` | parameter · value · current · fit; CTA |
| `FlagList.vue` | flags with severity badges and «Уточнити» links |
| `BehaviourCard.vue` | λ bar, tendencies, communication defaults |
| `ProfileTimeline.vue` | versions with diffs (inside `ScrollTable`) |

### 2.4 Views

* `RiskQuestionnaireView.vue`: block tabs (SubNav-like, locked ahead), progress, autosave (debounced
  PUT draft), «Спробуйте на прикладі» step after C, consistency step, review, submit → toast →
  `/risk-profile`.
* `RiskProfileView.vue`: empty state (intro + demo outcomes), hero, radar, outcomes card,
  compliance (selected portfolio), mapping, flags, behaviour, history, market inputs, consent.

### 2.5 i18n

`riskProfile.*` new keys (blocks, bands, flags, cards, footers, kinds), `sectors.*` labels for the
11 FMP sectors, `industries.*` for the screens. Question texts come from the backend (gettext).

### 2.6 Tests

`components/profile/__tests__/`: `QuestionCard` kinds, `ComplianceTable` statuses, `RiskGauge`
marker positions.

## 3. Order of work

1. Core: `apply_sector_caps`, `outcomes.py`, tests. ✅ when `make test-core` green.
2. Backend questionnaire v2 + mapper + flags + models + migration + services + API + tests +
   locale. ✅ when backend tests green and `manage.py makemigrations --check` clean.
3. Proposal service: sector cap + industries; tests.
4. Sofia tool changes.
5. Frontend types/API → wizard → workspace → i18n → tests → lint.
6. Docs: `UI_SPEC.md`, `DATA_MODEL.md`, `ARCHITECTURE.md` (profile section), `ROADMAP.md`,
   `finradar-domain` skill §4, design doc status line.
7. Browser pass on the dev stack: fill the questionnaire end-to-end, check every card with the
   demo portfolio, redo one block, check history diff and stale proposal banner.

## 4. Acceptance checks

* Submitting v1-style answers is rejected with a readable error; old versions still render on the
  page and in history (`questionnaire_version = "1.0"`).
* A user whose capacity < tolerance gets `band` from capacity and the `tolerance_above_capacity`
  flag; the gauge shows three distinct markers.
* Choosing «Energy» + «Тютюн» excludes exactly the 5 + 1 tracked companies in a proposal.
* A proposal for a `balanced` profile never has a sector above 35 % after rounding
  (`constraints.feasible = true`).
* Compliance rows for the demo portfolio show the NVDA-style breach when a cap is exceeded and
  `no_data` for realised range when the history is short.
* Outcomes endpoint answers in < 300 ms warm (cache) and carries the disclosure fields.
* `make test` and `make lint` green; `npm run lint` 0 warnings.

## 5. Status

| step | state |
|---|---|
| 1 core | done |
| 2 backend | done |
| 3 proposals | done |
| 4 Sofia | done |
| 5 frontend | done |
| 6 docs | done |
| 7 browser pass | done |
