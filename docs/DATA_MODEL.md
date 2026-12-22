# Модель даних

Джерело вимог: `WEB_SYSTEM_REQUIREMENTS.md` §9 (дисертація). Тут — відповідність
сутностей Django-застосункам. Усі моделі успадковують `core.models.BaseModel`
(UUID, `created_at`, `updated_at`); моделі з часовою семантикою — ще й
`core.models.PointInTimeModel` (`period_end`, `published_at`, `available_at`,
`retrieved_at`).

| Сутність (вимоги) | Django-модель | Застосунок | Етап |
|---|---|---|---|
| User | `User` (email-login, `is_demo`, `research_consent`) | `users` | 0 ✅ |
| InvestorProfileVersion | `InvestorProfileVersion` (version, `questionnaire_version` 1.0/2.0, answers, три підшкали `knowledge/capacity/tolerance_score` 0–100, композит `score`, `band` defensive/cautious/balanced/growth/aggressive (+ похідний `risk_tolerance`), goal, horizon, drawdown_reaction, excluded_sectors/industries/tickers, max_position_weight, max_sector_weight, min_cash_weight, sigma_scale, covariance_window_months, rebalance_frequency, default_tilt, loss_aversion λ, behaviour {alert_cadence, explanation_depth, bias_flags}, гроші лише для власника: budget_amount, contribution_monthly, target_amount/date, required_return_pct, need_fit, range_floor/ceiling_pct, overrides, consistency_flags [{code, severity, accepted}], derived_from). Нова версія → усі портфелі власника переходять на неї. `ProfileDraft` (user 1:1, answers, block) — автозбереження анкети | `users` | 4 ✅ / 10 ✅ |
| Instrument / UniverseVersion | `Instrument` (усі акції FMP: ticker, CIK, sector, industry, exchange, country, market_cap, `is_tracked`, `fmp_coverage`), `UniverseVersion` (M2M) | `market` | 2 ✅ |
| MarketSnapshot / FundamentalRecord | `PriceBar` (date, OHLCV, source, retrieved_at), `FundamentalRecord` (PIT, unit, period, quality_status, source) | `market` | 2 ✅ |
| Filing / Evidence | `Filing` (accession, CIK, form, url, hash, parser_version, storage_key, sections_found, status, PIT) | `market` | 2 ✅ |
| InvestmentView | `InvestmentView` (instrument, filing, run, `architecture_id`, `source` fmp/research_corpus, filing_type/date, view_date, view_bps, confidence, reasoning, quant, grounding; PIT: `available_at` = дата доступності файлінгу) | `analysis` | 3 ✅ |
| Evidence | `Evidence` (view, position, quote, grounded, score, method exact/fuzzy/none/unverified) | `analysis` | 3 ✅ |
| MethodRun | `MethodRun` (filing, method_version, model, prompt_version, prompt_hash, config, status queued/running/ready/failed, tokens, error) | `analysis` | 3 ✅ |
| AnalystEstimate | `AnalystEstimate` (instrument, period_end, eps/revenue avg-high-low, num_analysts, `retrieved_at` — єдина чесна мітка доступності) | `market` | 3 ✅ |
| Portfolio / PositionSnapshot | `Portfolio` (owner, kind demo/model/imported, currency, cash, profile_version, benchmark, target), `Position` (quantity, avg_cost — веде `TransactionService`) | `portfolios` | 4 ✅ |
| Transaction | `Transaction` (kind buy/sell/dividend/deposit/withdrawal/fee, quantity, price, amount = вплив на готівку, fee, cash_after, executed_at, import_id) | `portfolios` | 4 ✅ |
| ProposalVersion | `ProposalVersion` (portfolio, profile_version, as_of, params, universe, base/target weights %, reasons[{ticker, status, view_id, delta_pp}], constraints report, metrics, status queued/running/ready/failed/stale, portfolio_snapshot_at, expires_at; `applied_at`, `applied_import_id` = `proposal:<id>` на рядках журналу, `applied_summary` — коли план застосовано пакетом операцій після подвійного підтвердження) | `portfolios` | 5 ✅ / 10 ✅ |
| Decision | `Decision` (proposal, user, action accept/reject/defer/restore, reason); accept встановлює `Portfolio.active_proposal`, угод не створює | `portfolios` | 5 ✅ |
| ChatSession / ChatMessage | `ChatSession` (user, portfolio, as_of, title), `ChatMessage` (role, text — може бути порожнім, blocks [{type, id, data, meta}] — упорядкований список для рендеру: text/citations/proposal_summary/weights_table/metrics_compare/position_list/profile_card/operation_receipt/pending_action/chart/link/notice/quick_replies/filing_quotes/performance/fundamentals/valuation/company_compare, citations [{view_id, ticker, filing, quote, position}] (сумісність), tool_calls [{name, ms, ok, error?}] — аудит, model, tokens, context_digest) | `assistant` | 7 ✅ / 9 ✅ |
| AssistantAction | `AssistantAction` (session, message, user, portfolio, tool `propose_*`, args — нормалізовані, args_hash = sha256(canonical JSON), preview {title_key, params, preview, blockers, raw_args, language}, risk low/medium/high, status pending/running/executed/cancelled/expired/failed/superseded, result, error, idempotency_key, expires_at = +15 хв, confirmed_at, finished_at) — операційний аудит «хто, що, з якими аргументами підтвердив і що зробила система»; одна pending-дія на сесію | `assistant` | 9 ✅ |
| InteractionEvent | `InteractionEvent` (research_id = хеш, action, payload без PII, experiment/condition/scenario, ui_version, client_time) — зберігається лише за `research_consent` | `research` | 8 ✅ |
| CorporateEvent | `CorporateEvent` (instrument?, kind earnings/dividend/macro, date, title, impact, payload) | `market` | 8 ✅ |
| Notification | `Notification` (user, portfolio, kind new_signal/proposal_ready/…, title, text, payload, dedupe_key, read_at) | `portfolios` | 8 ✅ |

## Інваріанти

- Пояснення → цитата → обчислення пов'язуються **явними ID**, не пошуком за текстом.
- Збережене рішення відтворюється з його snapshot; нові ціни й нова модель його не
  переписують.
- `0` ≠ «немає даних»: відсутнє значення зберігається як `NULL` і показується як
  «немає даних».
- Кожне число має валюту, одиницю, період, статус якості, джерело.
- Одностадійні та двостадійні артефакти не змішуються: `architecture_id` обов'язковий.

## Джерела даних і режим оновлення (етап 2)

- **Список інструментів**: щодня `market.sync_instrument_list` перебирає FMP company-screener
  по біржах (тариф покриває US-біржі: NYSE, NASDAQ, AMEX, CBOE; інші пропускаються з
  попередженням). Інструменти, що зникли зі списку, стають `is_active=False`; tracked не
  чіпаються.
- **Глибокий синк** (ціни, файлінги, фінанси, профіль) — лише для `is_tracked` інструментів:
  curated universe (`config/data/universe_default.json`, 141 тікер) + усе, що
  активовано через `market.activate_instrument` (перший перегляд/додавання у портфель).
- **Гібрид**: `manage.py import_research_corpus` завантажує ціни, звітність і файлінги
  (HTML → MinIO) з корпусу дослідження з `source=research_corpus`.
- **Backfill після паузи** (`apps/ingest`, Django admin → *Data ingest → Backfill runs*):
  оператор задає пропущений період, частини даних (`prices, filings, fundamentals,
  company, macro, calendar, news`) і тікери; `BackfillRun` розкладається на
  `BackfillStep` (інструмент × частина, ринкові частини, і по одному кроку `view` на кожен
  новий файлінг — LLM-стадія). Кроки — це і прогрес, і лог (`result`, `error`, `log`,
  спроби, тривалість); адмін-сторінка оновлюється сама. PIT-правило: файлінги, знайдені
  backfill-ом, отримують `available_at = started_at` запуску і `Filing.backfilled_at`
  (SEC-дата лишається у `published_at`), тому історичний знімок за період паузи їх не
  показує — система їх тоді справді не бачила. Новини провайдер не архівує: частина `news`
  завжди часткова.

## Конвеєр аналізу (етап 3)

`market.download_filing` → сигнал `filing_parsed` → `analysis.generate_view_for_filing`
(ідемпотентно за (instrument, form, filing_date, architecture, source)). Quant-контекст
будується лише з даних, опублікованих до `view_date = filing_date + 1`: EPS/виручка
проти консенсусу за той самий період (±5 днів), |сюрприз| > 200 % → «немає даних»,
1М/3М дохідність і 60-денна волатильність. Кожна цитата зберігається як `Evidence`
з результатом grounding; корпусні views перевіряються повторно проти збереженого
файлінгу, інакше позначаються `unverified`.

## Облік портфеля (етап 4)

Леджер append-only: кожна операція валідується (продаж ≤ позиції, купівля/виведення ≤
готівки), змінює `cash` і `Position` в одній транзакції та фіксує `cash_after`.
Оцінка (`ValuationService`) — mark-to-market на дату: відсутня ціна робить оцінку
`complete=false` зі списком `missing`, ніколи не нулем. Історія вартості
відновлюється з леджера по днях. Профіль ризику: 7 питань → детермінований бал →
параметри оптимізатора (таблиця «Як профіль впливає на оптимізацію» будується з
того самого маппера).

## Пропозиції (етап 5)

Методи (`params.method`): `bl_view_tilt` — продуктовий (погляд читається як квартальне
перевищення над рівноважною дохідністю активу: `Q = π + 4·view`; нахил лише там, де
погляди підняли очікувану дохідність: `posterior − prior`, решта активів лишаються
рівними між собою); `bl_zscore_tilt` — репліка дослідницької «BL-Filing+» (z-score рівня posterior),
для відтворення. Спільне: універсум = позиції ∪ обрані тікери − виключення профілю;
коваріація (Ledoit–Wolf) за вікном профілю строго до as-of; у Блека–Літтермана входять
лише впевнені (medium/high) позитивні погляди, доступні до as-of; рівні частки
нахиляються на posterior (`tilt_strength` — «вплив звітності»), ліміт частки з
профілю; якщо ліміт не дає інвестувати все — залишок стає готівкою
(`metrics.cash_target_pct`). Після обчислення — остаточна перевірка обмежень;
пропозицію з порушеннями прийняти неможливо. Кожен рядок `reasons` містить
`view_id`, тож ланцюжок «частка ← погляд ← цитати» будується за ID.

## Софія (етап 7)

Контекст будує `ContextBuilder`: профіль (ярлик, ліміти), позиції (частки та результат у
%, без абсолютних сум), активна/остання пропозиція з причинами, останні погляди по
позиціях і згаданих тікерах з обґрунтуванням та лише підтвердженими цитатами. Імені,
email, балансів і журналу дій у контексті немає. Модель цитує маркерами `[view:ID]` /
`[quote:ID#n]`; сервіс перетворює їх на нумеровані посилання й структуровані `citations`
(перевірені за ID; невідомі маркери видаляються). Відповідь не змінює портфель.


### AnalystConsensus (market)
Один рядок на інструмент: лічильники рейтингів (strong_buy/buy/hold/sell/strong_sell), вердикт провайдера, цільові ціни (high/low/consensus/median, середні за квартал і рік з кількістю), `recent_grades` (останні 30 дій аналітиків) і `rating_history` (щомісячні зрізи), `retrieved_at`. Зовнішні дані лише для порівняння; не є входом сигналу чи оптимізатора.
