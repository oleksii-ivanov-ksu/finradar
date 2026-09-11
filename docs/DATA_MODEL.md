# Модель даних

Джерело вимог: `WEB_SYSTEM_REQUIREMENTS.md` §9 (дисертація). Тут — відповідність
сутностей Django-застосункам. Усі моделі успадковують `core.models.BaseModel`
(UUID, `created_at`, `updated_at`); моделі з часовою семантикою — ще й
`core.models.PointInTimeModel` (`period_end`, `published_at`, `available_at`,
`retrieved_at`).

| Сутність (вимоги) | Django-модель | Застосунок | Етап |
|---|---|---|---|
| User | `User` (email-login, `is_demo`, `research_consent`) | `users` | 0 ✅ |
| InvestorProfileVersion | `InvestorProfileVersion` (версія, відповіді анкети, обмеження, маппінг у параметри оптимізатора) | `users` | 4 |
| Instrument / UniverseVersion | `Instrument` (ticker, CIK, sector), `UniverseVersion`, `UniverseMembership` | `market` | 2 |
| MarketSnapshot / FundamentalRecord | `PriceBar` (PIT), `FundamentalRecord` (PIT, unit, period, quality_status, source) | `market` | 2 |
| Filing / Evidence | `Filing` (accession, CIK, form, url, hash, parser_version, S3-ключ, PIT) | `market` | 2 |
| InvestmentView | `InvestmentView` (instrument, filing, `architecture_id="one_stage"`, run, view_bps, confidence, reasoning, view_date) | `analysis` | 3 |
| Evidence | `Evidence` (view, quote, grounding_status, score, locator) | `analysis` | 3 |
| MethodRun | `MethodRun` (method_version, model, prompt_hash, config_hash, cost, status, started/finished) | `analysis` | 3 |
| Portfolio / PositionSnapshot | `Portfolio` (owner, type demo/model/imported, currency, cash), `Position` | `portfolios` | 4 |
| Transaction | `Transaction` (type buy/sell/dividend/deposit/fee, qty, price, fee, at) | `portfolios` | 4 |
| ProposalVersion | `ProposalVersion` (portfolio, profile_version, run, base/target weights, reasons, status, expires_at) | `portfolios` | 5 |
| Decision | `Decision` (proposal, action accept/reject/defer/restore, reason) | `portfolios` | 5 |
| ChatSession / ChatMessage | `ChatSession` (user, portfolio, as_of), `ChatMessage` (role, text, citations JSON з ID) | `assistant` | 7 |
| InteractionEvent | `InteractionEvent` (user/research_id, action, payload, condition_id) — лише за згодою | `research` | 8 |

## Інваріанти

- Пояснення → цитата → обчислення пов'язуються **явними ID**, не пошуком за текстом.
- Збережене рішення відтворюється з його snapshot; нові ціни й нова модель його не
  переписують.
- `0` ≠ «немає даних»: відсутнє значення зберігається як `NULL` і показується як
  «немає даних».
- Кожне число має валюту, одиницю, період, статус якості, джерело.
- Одностадійні та двостадійні артефакти не змішуються: `architecture_id` обов'язковий.
