# FinRadar — дорожня карта

Статуси: ✅ готово · 🔨 в роботі · ⬜ не розпочато

| Етап | Зміст | Результат | Статус |
|---|---|---|---|
| 0 | Каркас monorepo, Docker, `CLAUDE.md`, skills, документація | `make up` піднімає весь стек, `/api/health/` = ok, фронт показує layout з навігацією та порожніми сторінками | ✅ |
| 1 | `finradar_core`: parser/chunker/grounding, одностадійний генератор (OpenRouter), covariance/BL/optimizer/constraints, calibration, FMP-клієнт; unit-тести на фікстурах (один реальний 10-Q HTML) | пакет з тестами, без Django | ✅ |
| 2 | `market`: повний список акцій FMP (щоденно), curated universe, ingest цін/фінансів/файлінгів через FMP (Celery beat), HTML → MinIO, `Filing` з PIT-полями, імпорт корпусу дослідження | скринер і сторінка компанії отримують дані | ✅ |
| 3 | `analysis`: задача «новий файлінг → одностадійний view + Evidence + MethodRun»; management-команда імпорту `views_singlestage` з корпусу дослідження (гібрид) | таймлайн сигналів, сигнали для скринера | ✅ |
| 4 | `users`/`portfolios`: реєстрація, JWT, демо-вхід; анкета ризику → `InvestorProfileVersion` → обмеження; портфелі, позиції, операції, оцінка вартості | API: реєстрація, JWT, демо-вхід, анкета → версії профілю, портфелі, леджер операцій, оцінка вартості, історія vs бенчмарк | ✅ |
| 5 | Оптимізація: BL + tilt/MVO з обмеженнями профілю → `ProposalVersion` (було/стане/Δ/причина), прийняття/відхилення, stale при зміні профілю | API: `ProposalVersion` (BL + tilt з обмеженнями профілю, причини за ID views, перевірка обмежень, ex-ante метрики), рішення accept/reject/defer, stale при зміні профілю/леджера | ✅ |
| 6 | Frontend: усі 7 екранів за прототипом (ApexCharts, TradingView, таблиці з сортуванням) | UI як у `docs/prototype/finradar.html`, але на живих даних: Огляд/Позиції/Аналіз/Оптимізація (ланцюжок «частка ← погляд ← цитати»), Скринер з відбором в оптимізацію, Мої портфелі, Операції, Календар (звіти), Компанія (TradingView, цитати, історія сигналів, фінанси), Профіль ризику (анкета з прев’ю), демо-вхід/реєстрація | ✅ |
| 7 | Софія: `assistant` — контекст (портфель, views, evidence), OpenRouter, відповіді з цитатами за ID, SSE-стрімінг, не змінює портфель | права панель Софії працює: сесія на портфель/as-of, PII-free контекст (частки, P&L у %, профіль, пропозиція, останні погляди з підтвердженими цитатами), маркери `[view:ID]`/`[quote:ID#n]` → структуровані джерела з посиланнями | ✅ (без SSE-стрімінгу: відповідь ≈ 3–6 с) |
| 9 | Софія v2 (enablement): tool calling, структуровані блоки, дії з підтвердженням | `finradar_core.pipeline.llm`: `ToolCall`, `complete_tools()`; `apps/assistant/tools` (14 read-інструментів R1–R14, `set_session_context`, `propose_add_operation / close_position / compute_proposal / decision`), оркестратор з бюджетами (4 кроки, 6 викликів, 25 с), `ChatMessage.blocks/tool_calls`, `AssistantAction` (pending → confirm з `args_hash` → executed/running/failed, cancel, expiry 15 хв, supersede), `assistant.finish_action`, ендпоїнти `actions/`, `?after=`, `PATCH session`, throttles, `check_llm_tools`; фронт: `components/sofia/*` (13 блоків, картка підтвердження зі станами й ack для high-risk), `WeightsDiffTable`/`MetricsCompareTable` винесені з `OptimizeTab`; i18n EN/UK; тести core/backend/frontend | ✅ (без W6/W7, без SSE, без A/B; дизайн: `docs/research/SOFIA_AGENTIC_DESIGN.md`) |
| 10 | Профіль ризику v2: анкета за трьома вимірами, флаги узгодженості, історична ілюстрація, відповідність портфеля | `apps/users/services/questionnaire.py` (6 блоків, 30 пунктів, версія 2.0, детермінований скоринг: `composite = 0.75·min(tol, cap) + 0.25·min(tol, cap, knowledge+30)`, 5 ступенів → ліміти позиції/сектора, σ, стартовий γ), 8 перевірок узгодженості, `ProfileDraft`, `ComplianceService` (параметр · ліміт · стан · відповідність), `OutcomesService` + `finradar_core.portfolio.outcomes` (ковзні 12-місячні результати універсуму 2003–2025 під лімітами, з оговоркою про упередження виживання), `apply_sector_caps` і виключення галузей у `ProposalService`, ендпоїнти `profile/{questionnaire,draft,preview,versions,compliance,outcomes}/`, Sofia: розширений `get_profile`, `check_profile_fit`, глибина пояснень у промпті; фронт: `/risk-profile/questionnaire` (повноекранний майстер, автозбереження, крок «Спробуйте на прикладі», картка «Ось як я вас зрозуміла»), робочий простір профілю (шкала з трьома маркерами, радар, «Що це означає в грошах», «Портфель проти профілю», звички, історія з диффами) | ✅ (дизайн: `docs/research/RISK_PROFILE_DESIGN.md`, план: `RISK_PROFILE_PLAN.md`; без SPY-бекфілу і PIT-універсуму для ілюстрації). Також: застосування пропозиції пакетом операцій у демо-журналі (`ProposalApplyService`, `GET/POST proposals/<id>/apply/`, `plan_hash`, подвійне підтвердження в UI) |
| 8 | Календар/сповіщення про нові файлінги, research-лог, експорт звіту, e2e-тести, матеріали для дисертації (скріншоти, приклади) | календар подій (звіти, дивіденди, макро США з FMP), сповіщення про нові сигнали/пропозиції, research-лог за згодою (`InteractionEvent`, експорт CSV), друкований звіт (`/report` → PDF через браузер), e2e API-тест сценарію F1+F2, скріншоти в `docs/screenshots/`, приклади в `docs/EXAMPLES.md` | ✅ (frontend e2e на Playwright — не робили) |

### Після етапу 8

- **UI 1:1 з прототипом**: Tabler замінено на CSS прототипу (`frontend/src/styles/prototype.css`), усі екрани переверстано за розміткою `finradar.html`.
- **Двомовність**: EN (за замовчуванням) / UK, перемикач у топбарі, vue-i18n на фронті, Django gettext на бекенді (`backend/locale/uk`), `User.language`, Софія відповідає мовою інтерфейсу.
- **Кешування Redis** для скринера/сигналів/оцінки портфеля/історії (`core/cache.py`).
- **Софія як окрема сторінка** `/sofia` (чати, новий чат, очищення, видалення, підказки) замість бічної панелі.
- **Всесвіт = 100 компаній корпусу дослідження** (12.09.2026): `universe_default.json` перебудовано з `constituents.csv`, решта інструментів не відстежуються; історія 2006–2025 (ціни, фінанси, оцінки, звіти, погляди) імпортована з корпусу, демо-портфель — з 8 компаній корпусу.
- **Backfill через Django admin** (12.09.2026): `apps/ingest` — `BackfillRun`/`BackfillStep`,
  задачі `ingest.run_backfill` / `ingest.run_backfill_step` (черга `ingest`, ретраї 429/5xx і
  transient LLM), кнопки Start/Cancel/Retry failed, прогрес і лог кроків на сторінці запуску.
- **Аудит порожніх даних** (12.09.2026): синхронізовано фінанси й консенсус-оцінки для всіх відстежуваних компаній, додано вкладку оцінок аналітиків, fallback-и для карток «Очікувана дохідність», «Ризик», «Контекст».

## Правила ведення

- Після завершення етапу (або значущої частини) оновити статус тут і, за потреби, `DATA_MODEL.md`.
- Кожен етап закривається тестами (`make test`) і зеленим `make lint`.
- Етап 3 залежить від етапу 1 (генератор) і 2 (файлінги в S3). Етап 7 — від 3 і 5 (є що пояснювати).
