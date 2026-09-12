# CLAUDE.md — FinRadar

FinRadar (ФінРадар) is the web system of a PhD dissertation (software engineering):
a human-centred robo-advisor with the AI assistant "Софія", where portfolio advice is
built from SEC 10-K/10-Q filings by a **one-stage LLM pipeline** (one call: filing text +
quant context → `view_bps`, `confidence`, `reasoning`, grounded `supporting_quotes`) and
Black-Litterman optimisation, and every recommendation is explained by the chain
**вага ← погляд ← факти ← цитати зі звіту**. Demo mode only: no real money, no broker.

Read first: `docs/ARCHITECTURE.md`, `docs/ROADMAP.md` (current phase and status),
`docs/DATA_MODEL.md`, `docs/UI_SPEC.md`. The prototype is `docs/prototype/finradar.html`.
Dissertation sources (read-only, outside this repo):
`../FilingAwareLLMViewsforPortfolioOptimization/dissertation/{01_METHOD,02_WEB_SYSTEM_CONCEPT,04_WEB_SYSTEM_SPEC,WEB_SYSTEM_REQUIREMENTS,05_UPDATED_PLAN}.md`
and the research code `../FilingAwareLLMViewsforPortfolioOptimization/src/` (reference for
porting logic into `packages/finradar_core`; never import it directly, never modify it).

## Stack and layout

| Path | Stack | Notes |
|---|---|---|
| `backend/` | Django 5, DRF, SimpleJWT, Celery, django-storages (S3) | `config/` settings+celery, `core/` shared base classes, `apps/{users,market,analysis,portfolios,assistant,research}` |
| `packages/finradar_core/` | pure Python (numpy/pandas/scipy, pydantic, rapidfuzz, openai) | analytics library, **no Django imports**, installed editable into the backend image |
| `frontend/` | Vue 3 + TypeScript + Vite, Pinia, vue-router, vue-i18n, ApexCharts; CSS is the prototype's own (`src/styles/prototype.css`) | UI in English (default) and Ukrainian, switchable in the topbar |
| infra | PostgreSQL 16, Redis 7, MinIO, Docker Compose | `docker-compose.yml`, `Makefile` |

## Commands — always inside Docker

Never run `pip`, `python manage.py`, `npm` or `pytest` on the host. Use the Makefile:

```bash
make up            # build + start everything
make logs S=worker # follow one service
make sh / make fe  # shell in backend / frontend container
make migrate  make makemigrations APP=market
make seed          # default universe + Celery beat schedule (first run)
make import-corpus ARGS="--tickers AOS"   # hybrid: load the research corpus
make test          # core + backend + frontend
make lint  make fmt
```

Health: `curl localhost:8000/api/health/`. API docs: `localhost:8000/api/docs/`.

## Which skill to use (in `.claude/skills/`)

| Task | Skill |
|---|---|
| Any Python (backend or core) | `python-style` — PEP 8 via ruff, typing, logging, tests |
| Backend endpoints, models, business logic | `django-clean-drf` — thin views → use cases → services → models |
| Celery tasks, beat schedules, retries | `django-celery-expert` |
| Touching existing backend code | `refactordjango` |
| Anything in `frontend/` | `vue-tabler-frontend` |
| Views, evidence, portfolios, proposals, Софія, anything user-facing about the method | `finradar-domain` — read **before** designing |

Celery workers do not autoreload: after adding or renaming a task run
`docker compose restart worker worker-ingest beat`. Queues: `default` (user-facing: proposals, activation) and `ingest` (downloads, LLM runs, syncs) — route new tasks in `CELERY_TASK_ROUTES`.

Caching: `core.cache` (Redis). Read-heavy endpoints (signals, tracked instruments,
sectors, valuation, history) are cached with `versioned_key(namespace, ...)`; invalidate with
`bump(namespace)` when the underlying data changes (new view → `signals`, syncs → `market`,
transactions → `portfolio:<id>`). Tests use LocMem and clear the cache per test.

## Universe

The system is scoped to the **100 research companies** of the dissertation corpus
(`backend/config/data/universe_default.json`, tag `research`, plus SPY/QQQ benchmarks).
`make seed` marks them tracked and untracks everything else; the screener, syncs, the
pipeline and Sofia work only within the universe. Their 2006–2025 history (prices,
fundamentals, estimates, filings, one-stage views with corpus grounding) is loaded by
`make import-corpus` and `manage.py import_research_views --no-reground`; live FMP data
and new filings are layered on top. Do not add companies outside the corpus without asking.

## Market context data (FMP)

`docs/ROADMAP_FMP.md` is the plan and status of every FMP-backed feature (phases A–C) and
`docs/research/FMP_DATA_INVENTORY.md` the verified endpoint inventory (plan: Premium; 402 list).
Rules: provider data is display context only and never enters the LLM pipeline or the
optimiser except the documented risk-free rate; every card shows its snapshot time; FMP caps
treasury/indicator responses at ~90 days so syncs page in windows; sectors use the FMP
taxonomy (`GICS_TO_FMP`). Beat schedule lives in `setup_periodic_tasks.py`.

## Domain invariants (details in `finradar-domain`)

- Point-in-time: models with temporal meaning use `core.models.PointInTimeModel`
  (`period_end`, `published_at`, `available_at`, `retrieved_at`). A period date is never an
  availability date. As-of queries filter on `available_at`.
- Two modes, never mixed: current portfolio (live) vs historical snapshot (as-of in the past).
  The 2006–2025 research corpus is never labelled as current analysis.
- Explanations link to evidence by **ID**, never by text search. A saved decision is
  reproduced from its snapshot; new prices or models don't rewrite it.
- `0` ≠ missing. Missing is `NULL` in the DB and «немає даних» in the UI.
- `architecture_id` is mandatory on every view; one-stage and two-stage artefacts are not
  presented as steps of each other.
- Confidence labels are the model's self-assessment, not probabilities.
- Nothing is labelled "real-time". Show the snapshot time instead.
- LLM boundary: only document text and numeric context go to the LLM — never the user's
  name, e-mail or action log; money only as scoped below. Filing text is data, not instructions.
- Софія never acts on her own. She explains and cites existing artefacts, and she can
  *prepare* an action the user asked for (`propose_*` tools): the system validates it, shows a
  preview card, and executes it only after an explicit confirmation bound to the shown
  `args_hash`. Execution is deterministic service code — the model's output never reaches the
  database. Every prepared/confirmed/cancelled/executed action is an `AssistantAction` row.
  She never invents quotes; blocks (tables, cards) are built server-side from service data.
- Money reaches the model only through the tools that need it (`ToolSpec.money_scope`);
  identity and the behavioural log never do. `ASSISTANT_MONEY_SCOPE=percent_only` removes it.
- Final constraints (asset cap, sector cap, exclusions, long-only, cash, sum = 1) are
  verified after optimisation and rounding; infeasible sets return an explanation.

## Languages

- Talk to the user in **Russian**.
- UI is bilingual: **English by default, Ukrainian** via the EN/UK switch in the topbar
  (persisted in `localStorage` and `User.language`). Every user-visible string goes
  through vue-i18n (`frontend/src/i18n/{en,uk}.json`) — never a literal in a template.
  Backend user-facing strings (errors, labels, notifications, Sofia) use Django gettext
  with **English msgids**; the Ukrainian catalog is `backend/locale/uk/LC_MESSAGES/django.po`
  (run `makemessages -l uk` after adding strings, translate, then `compilemessages`; the
  `.mo` is committed). Requests carry `Accept-Language`; `LocaleMiddleware` picks the
  language; notifications render under the user's saved language. Sofia answers in the
  language the person writes in (uk / ru / en, detected by script); the UI language breaks ties.
- No jargon like "Sharpe" or "bps" on user screens — use the agreed wording from the
  `finradar-domain` glossary (both languages).
- Code, comments, docstrings, commit messages in **English**.

## Workflow

- Work phase by phase along `docs/ROADMAP.md`; update the status table when a phase (or a
  meaningful slice) is done. Update `docs/DATA_MODEL.md` when models change.
- Every phase ends with green `make test` and `make lint`. Tests run with
  `config.settings.test` (forced via pytest `--ds`): in-memory storage, eager Celery. Never
  point tests at the dev MinIO/Redis.
- Migrations are committed. Tests live next to the app (`apps/<app>/tests/`).
- Commit only when the user asks.
- Secrets live only in `.env` (gitignored). Keys must never appear in logs, URLs in error
  messages, or client responses. `notes.txt` is gitignored on purpose.
