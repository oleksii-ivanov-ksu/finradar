# FinRadar (ФінРадар)

**A human-centred robo-advisor that explains every portfolio weight with verbatim quotes from SEC filings.**

🔗 **Live demo:** [fin-radar.net](https://fin-radar.net)
📄 Docs: [architecture](docs/ARCHITECTURE.md) · [data model](docs/DATA_MODEL.md) · [UI spec](docs/UI_SPEC.md) · [examples](docs/EXAMPLES.md) · [roadmap](docs/ROADMAP.md) · [FMP roadmap](docs/ROADMAP_FMP.md) · [Sofia design](docs/research/SOFIA_AGENTIC_DESIGN.md)

FinRadar is the web system of a PhD dissertation in software engineering
(*Filing-aware LLM views for portfolio optimisation*). It reads companies' quarterly and annual
reports (SEC 10-K / 10-Q), turns each report into an investment view with a **single LLM call**,
combines those views with market data in the **Black-Litterman** model and proposes portfolio
weights. The scientific claim is *traceability*: every recommendation can be followed back along the
chain

> **weight ← view ← facts ← verbatim quotes from the filing ← EDGAR**

and every quote is verified against the source text before it is shown. An AI assistant, **Sofia**,
explains recommendations in plain language and only ever cites artefacts the system already has.

> Demo mode only: no real money, no broker, nothing here is investment advice.

---

## Contents

1. [Screenshots](#screenshots)
2. [Functional overview](#functional-overview)
3. [The method](#the-method)
4. [Technology stack](#technology-stack)
5. [Architecture](#architecture)
   - [C4 · Level 1: system context](#c4--level-1-system-context)
   - [C4 · Level 2: containers](#c4--level-2-containers)
   - [C4 · Level 3: backend components](#c4--level-3-backend-components)
   - [C4 · Level 3: frontend components](#c4--level-3-frontend-components)
   - [Data flows](#data-flows)
   - [Domain model](#domain-model)
   - [State machines](#state-machines)
6. [Integrations](#integrations)
7. [API surface](#api-surface)
8. [Background jobs](#background-jobs)
9. [Security, privacy and the LLM boundary](#security-privacy-and-the-llm-boundary)
10. [Quality: tests, linting, conventions](#quality-tests-linting-conventions)
11. [Repository layout](#repository-layout)
12. [Running locally](#running-locally)
13. [Research context](#research-context)

---

## Screenshots

| | |
|---|---|
| ![Portfolio overview](docs/screenshots/01_overview.jpg) **Portfolio overview** — value, return vs S&P 500 / NASDAQ 100, diversification, profile limits, "needs attention" | ![Optimisation](docs/screenshots/02_optimize.jpg) **Optimisation** — current vs proposed weights, expected effect, constraint check, accept / compare / recompute / defer |
| ![Explanation chain](docs/screenshots/03_chain.jpg) **Explanation chain** — weight ← view (+150 bp, high confidence) ← reasoning ← quotes with "found in the filing" status and an EDGAR link | ![Company](docs/screenshots/04_company.jpg) **Company** — chart, signal history, filing quotes, financials, segments, insiders, news, analyst estimates |
| ![Report](docs/screenshots/05_report.jpg) **Printable report** — decision snapshot reproduced from stored artefacts, never recomputed | ![Sofia](docs/screenshots/06_sofia.jpg) **Sofia** — tool-calling assistant with server-built tables, citations and confirm-bound actions |
| ![Calendar](docs/screenshots/07_calendar.jpg) **Calendar** — earnings, dividends, splits, 8-K "material events", US macro | |

The interface is bilingual — **English** by default, **Ukrainian** via the switch in the top bar
(the screenshots show the Ukrainian version).

---

## Functional overview

### Screens

| Screen | Route | What the user does there |
|---|---|---|
| **Portfolio → Overview** | `/portfolio` | Value, P&L, YTD vs benchmark chart (1M/1Y/3Y), expected return and risk *of the accepted proposal*, portfolio state (diversification, top-3 concentration, profile compliance), "needs attention" messages, sector split vs benchmark, upcoming events, related news |
| **Portfolio → Positions** | `/portfolio/positions` | Positions with quantity, average cost, last close (with its date), weight, P&L, latest filing signal per company, delayed quote time |
| **Portfolio → Analysis** | `/portfolio/analysis` | Sector bets vs SPY/QQQ, concentration, financial-strength badges (Altman Z, Piotroski) per position, health messages instead of a single score |
| **Portfolio → Optimisation** | `/portfolio/optimize` | Compute a proposal (Black-Litterman + tilt under profile constraints), see *current vs proposed vs equal* weights with Δ, ex-ante metrics (return per unit of risk, volatility, beta), the constraint report, and the **explanation chain** per asset; accept / reject / defer / compare / change limits / recompute |
| **Screener** | `/screener` | The 100-company universe with latest filing signal, confidence, sector, plain-language valuation columns (price/earnings, dividend yield, 1-year return), sort/filter, "add to optimisation" |
| **My portfolios** | `/portfolios` | Several portfolios per user (demo / model / imported), benchmark choice, active proposal |
| **Operations** | `/operations` | Ledger: deposit, withdrawal, buy, sell, dividend, fee; cash after each operation; import id for idempotent imports |
| **Calendar** | `/calendar` | Earnings, dividends, splits, 8-K material events (EDGAR link), US macro releases; filters by kind and "my portfolio" |
| **Markets** | `/markets` | Indices and benchmarks, 11 sectors (daily snapshot + 400-day history), treasury curve, macro indicators (CPI, unemployment, Fed funds…), movers in the universe, latest 8-Ks, S&P 500 membership history |
| **News** | `/news` | Company and market headlines (all / my portfolio / press releases / news / market), search, period, source links |
| **Company** | `/company/:ticker` | TradingView chart, return strip (1D…5Y), signal timeline with quotes, quarterly financials and ratios with history charts, revenue segments, insider trades (Form 4), news, analyst estimates and consensus, provider DCF and rating (labelled "provider model"), peers, facts (employees, float, SIC) |
| **Risk profile** | `/risk-profile` | Questionnaire → score → risk tolerance, horizon, goal, drawdown reaction, excluded sectors/tickers, max position weight, with a live preview of how the profile changes optimiser parameters; versioned |
| **Report** | `/report` | Printable decision report (PDF via browser) built only from stored artefacts of the accepted proposal |
| **Sofia** | `/sofia` | Chats per portfolio / as-of date; questions about the portfolio, proposals, signals and evidence; prepared actions with confirmation cards |
| **Public pages** | `/about`, `/terms`, `/privacy` | Method description, terms, privacy |
| **Django admin** | `/admin/` | Operator tools: universe, filings, views, runs, users, **backfill of a missed period** with progress and logs |

### Feature list

- **Filing pipeline** — daily discovery of 10-K/10-Q filings, download from EDGAR, section parsing, one LLM call per filing, quote grounding, stored `InvestmentView` + `Evidence` + `MethodRun`.
- **Signals for the universe** — latest view per company, confidence label, sentiment badge, grounding status, history of views per company, model runs per filing.
- **Portfolio accounting** — transactions ledger → positions (quantity, average cost) → valuation on EOD prices → history vs benchmark.
- **Optimisation** — Black-Litterman posterior from confident positive views; two tilt methods (`bl_view_tilt` product default, `bl_zscore_tilt` research replica); constraints from the investor profile; final-constraint check after rounding; per-asset reasons linked to view IDs; ex-ante metrics with the point-in-time risk-free rate.
- **Decisions** — accept / reject / defer / restore; accepting sets the portfolio's active proposal (no trades are created); proposals go *stale* when the profile or ledger changes.
- **Explanations** — the chain weight ← view ← reasoning ← quotes is rendered on the Optimisation tab, the company page, the report and in Sofia; quotes show three separate states: *found in the filing*, *content verified / not verified*, *model's own estimate*.
- **Market context** — quotes, sectors, treasury curve, macro indicators, risk premium, calendars, 8-Ks, news, insiders, segments, metrics, scores, peers; all display-only with snapshot times.
- **Notifications** — new signal, proposal ready, limit breached; deduplicated; rendered in the user's language.
- **Research log** — opt-in `InteractionEvent` stream (hashed research id, no PII), CSV export for the dissertation's user study.
- **Sofia v2** — tool-calling assistant (14 read tools, 4 `propose_*` tools), server-built message blocks, confirmation cards bound to an argument hash, per-user quotas (per minute / per ISO week), language detection (uk / ru / en).
- **Operator backfill** — after a pause (e.g. a cancelled data subscription), reload the missed period for prices, filings → views, fundamentals, company data, macro, calendars; per-step progress, retries and logs in the admin.
- **Historical layer** — the 2006–2025 research corpus for the 100 companies (prices, fundamentals, estimates, filings, one-stage views with corpus grounding) imported as `source=research_corpus`; historical snapshots use `available_at < as_of` and are never labelled as current analysis.
- **Bilingual UI** — vue-i18n on the front end, Django gettext on the back end, `User.language`, `Accept-Language`, locale-aware numbers and dates.

---

## The method

### 1. One-stage pipeline (filing → view)

```mermaid
flowchart LR
    A[10-K / 10-Q HTML<br/>from EDGAR] --> B[Parser<br/>risk_factors · mda · liquidity · business]
    B --> C[Chunker<br/>token budget per section]
    Q[Point-in-time quant context<br/>prices, fundamentals, estimates<br/>available_at &lt; filing date] --> D
    C --> D[One LLM call<br/>strict JSON]
    D --> E{Grounding<br/>exact match ≤ short quotes<br/>fuzzy partial_ratio ≥ 90}
    E -- grounded --> F[Evidence rows<br/>method, score]
    E -- not found --> G[Dropped + incident<br/>confidence downgraded if none survive]
    D --> H[InvestmentView<br/>view_bps · confidence · reasoning]
    D --> I[MethodRun<br/>model · prompt hash · tokens · status]
```

Output contract (frozen; shared by the DB, the frontend and the research corpus):

```json
{
  "view_bps": 85,                    // int, clamped to [-300, 300] — expected next-quarter excess return
  "confidence": "medium",            // high | medium | low — the model's self-assessment, not a probability
  "reasoning": "2–3 sentences naming the drivers",
  "supporting_quotes": ["≤160 chars, verbatim from the filing", "..."]
}
```

Stored per view: `grounding = {total, grounded, dropped, threshold}` and `architecture_id = "one_stage"`.
Two-stage artefacts (an auditable intermediate fact layer) exist in the research corpus but are never
presented as steps of a one-stage view.

### 2. Views → weights (Black-Litterman)

| Step | Rule |
|---|---|
| Covariance | Rolling window on daily prices strictly before as-of (default 252 days; the profile's horizon may change it) |
| Prior | Equal weights, `π = δ Σ w`, `δ = 2.5`, `τ = 0.05` |
| Views | Only confident (medium/high) positive views enter. `Ω = diag(σ²)`, σ from confidence (high 0.01 · medium 0.03 · low 0.05) × profile scale, × 1.5 when analyst dispersion > 30 % |
| `Q` (product, `bl_view_tilt`) | View = quarterly out-performance vs the asset's equilibrium return → `Q_i = π_i + 4·view_bps/10 000` |
| `Q` (research replica, `bl_zscore_tilt`) | Absolute `Q = view_bps / 10 000` as in the backtest code |
| Tilt | `bl_view_tilt`: only assets whose posterior return the views *lifted* get `1 + γ·lift/max(lift)`, everything else stays equal-weight. γ = the user's "influence of filings on weights" (0…2) |
| Constraints | From the profile: position cap (10 / 15 / 25 %), σ scale (×1.5 / ×1.0 / ×0.7), covariance window (12 / 36 / 60 months), excluded sectors/tickers = 0, long-only, cash |
| Final check | After rounding: per-asset cap, sector cap, exclusions, long-only, `sum + cash = 1 ± 1e-6`. Infeasible → explanation, never a silent relaxation |
| Attribution | A weight change is attributed to: new document / model change / market move / other assets / user limits |

### 3. Weights → explanation

Every `ProposalVersion` stores `reasons[{ticker, status, view_id, delta_pp}]`, the constraint report,
the universe, the parameters and the risk-free rate with its date. `InvestmentView → Evidence → Filing`
are linked by **ID**, never by text search, so a saved decision reproduces exactly without calling the
LLM again; new prices or a newer model never rewrite it.

---

## Technology stack

| Layer | Technology | Version / notes |
|---|---|---|
| Language | Python | 3.12 (`python:3.12-slim`) |
| Web framework | Django | 5.1 |
| API | Django REST Framework, drf-spectacular (OpenAPI 3 + Swagger UI), django-filter, django-cors-headers | 3.15 |
| Auth | djangorestframework-simplejwt (access + refresh), e-mail login, demo login | JWT in the SPA with automatic refresh on 401 |
| Background jobs | Celery 5.4 with Redis broker, django-celery-beat (DB scheduler), django-celery-results | Two queues: `default`, `ingest` |
| Database | PostgreSQL 16, psycopg 3 | UUID primary keys, JSONB for versioned payloads |
| Cache | Redis 7 via `django.core.cache` RedisCache | Versioned keys per namespace (`core.cache.versioned_key` / `bump`) |
| Object storage | S3 API via django-storages + boto3; MinIO locally | Filing HTML with content hash |
| Analytics library | `finradar_core`: numpy, pandas, scipy, scikit-learn (Ledoit-Wolf), pydantic 2, BeautifulSoup + lxml, rapidfuzz, tiktoken, openai SDK, tenacity | Pure Python — no Django imports |
| LLM access | OpenRouter (OpenAI-compatible chat + tool calling) | Pipeline: `google/gemini-2.5-flash`; Sofia: `openai/gpt-5.6-luna` with a fallback model |
| Market data | Financial Modeling Prep (stable API) | Shared Redis-backed rate limiter across workers |
| Frontend | Vue 3.5, TypeScript 5.6, Vite 5, Pinia 2, vue-router 4, vue-i18n 10, axios, ApexCharts 3 (`vue3-apexcharts`), TradingView widget, Tabler icons | CSS is the prototype's own (`src/styles/prototype.css`) |
| i18n | vue-i18n (`en.json`, `uk.json`) + Django gettext (`backend/locale/uk`) | `Accept-Language`, `LocaleMiddleware`, `User.language` |
| Testing | pytest + pytest-django + factory_boy (backend, core), Vitest (frontend), eager Celery + LocMem cache in tests | `make test` |
| Linting / formatting | ruff (`E W F I B C4 UP DJ N SIM`, line 100), ESLint 9, Prettier | `make lint`, `make fmt` |
| Packaging / runtime | Docker Compose (db, redis, minio, backend, worker, worker-ingest, beat, frontend), Makefile, gunicorn in production, Node 22 for the SPA build | Everything runs in containers |
| Docs | Markdown in `docs/`, HTML prototype (`docs/prototype/finradar.html`), Claude Code skills in `.claude/skills/` | |

---

## Architecture

### Overview

FinRadar is a **modular monolith**: one Django project with six domain apps plus an operator app,
a framework-free analytics package (`finradar_core`) installed into the same image, Celery workers on
two queues, and a Vue single-page application talking JSON over HTTPS. There is no service mesh, no
microservices, no message bus beyond Redis: the domain is small enough that a single deployable with
clear internal boundaries is the right size for a dissertation system, and the boundaries that matter
(the LLM boundary, the point-in-time boundary, the assistant's confirm-before-execute boundary) are
enforced in code rather than by network topology.

```mermaid
flowchart TB
    subgraph Client
        SPA[Vue 3 SPA<br/>Pinia · vue-router · vue-i18n · ApexCharts]
    end

    subgraph Backend["Backend (Django 5 + DRF)"]
        API[REST API<br/>/api/auth · market · analysis<br/>portfolios · assistant · research]
        ADMIN[Django admin<br/>operator backfill]
        subgraph Apps["Domain apps"]
            USERS[users<br/>User · InvestorProfileVersion]
            MARKET[market<br/>Instrument · PriceBar · Filing · fundamentals · context]
            ANALYSIS[analysis<br/>InvestmentView · Evidence · MethodRun]
            PORTF[portfolios<br/>Portfolio · Transaction · ProposalVersion · Decision · Notification]
            ASSIST[assistant<br/>ChatSession · ChatMessage · AssistantAction · tools]
            RESEARCH[research<br/>InteractionEvent]
            INGEST[ingest<br/>BackfillRun · BackfillStep]
        end
        CORE[core<br/>BaseModel · PointInTimeModel · cache · paging · ratelimit · permissions]
    end

    subgraph Workers["Celery"]
        BEAT[beat<br/>DB scheduler]
        WD[worker · queue default<br/>proposals, actions, exchange status]
        WI[worker-ingest · queue ingest<br/>syncs, downloads, LLM runs, backfill]
    end

    subgraph Lib["finradar_core (pure Python)"]
        FIL[filings<br/>parser · chunker · grounding]
        PIPE[pipeline<br/>llm · singlestage · calibration]
        PORT[portfolio<br/>covariance · black_litterman · optimizer · constraints]
        DATA[data<br/>fmp_client]
    end

    subgraph Infra
        PG[(PostgreSQL 16)]
        RD[(Redis 7<br/>broker · cache · rate limiter · quotas)]
        S3[(S3 / MinIO<br/>filing HTML)]
    end

    subgraph External
        FMP[Financial Modeling Prep]
        EDGAR[SEC EDGAR]
        OR[OpenRouter]
        TV[TradingView widget]
    end

    SPA -->|HTTPS · JSON · JWT| API
    SPA -.->|embed| TV
    API --> Apps
    ADMIN --> INGEST
    Apps --> CORE
    Apps --> PG
    Apps --> RD
    Apps -->|enqueue| RD
    BEAT --> RD
    RD --> WD
    RD --> WI
    WD --> Apps
    WI --> Apps
    Apps --> Lib
    MARKET --> S3
    DATA --> FMP
    WI --> EDGAR
    PIPE --> OR
    ASSIST --> OR
```

### C4 · Level 1: system context

```mermaid
C4Context
    title FinRadar — system context

    Person(investor, "Investor (demo user)", "Explores a demo portfolio, answers the risk questionnaire, computes and accepts proposals, asks Sofia")
    Person(operator, "Operator / researcher", "Maintains the universe, runs backfills, exports the research log")

    System(finradar, "FinRadar", "Human-centred robo-advisor: SEC filings → one-stage LLM views → Black-Litterman → explained weights")

    System_Ext(fmp, "Financial Modeling Prep", "Prices, statements, estimates, calendars, news, macro, sectors, insiders")
    System_Ext(edgar, "SEC EDGAR", "10-K / 10-Q / 8-K documents")
    System_Ext(openrouter, "OpenRouter", "LLM gateway (Gemini, GPT, fallback models) with tool calling")
    System_Ext(tradingview, "TradingView", "Embedded price chart widget")

    Rel(investor, finradar, "Uses", "HTTPS, EN/UK UI")
    Rel(operator, finradar, "Administers", "Django admin, management commands")
    Rel(finradar, fmp, "Syncs market context on a schedule", "HTTPS, API key, rate-limited")
    Rel(finradar, edgar, "Downloads filing HTML", "HTTPS")
    Rel(finradar, openrouter, "One call per filing · Sofia's tool-calling loop", "HTTPS, OpenAI-compatible")
    Rel(investor, tradingview, "Sees the chart", "browser embed")

    UpdateLayoutConfig($c4ShapeInRow="3", $c4BoundaryInRow="1")
```

### C4 · Level 2: containers

```mermaid
C4Container
    title FinRadar — containers

    Person(investor, "Investor")
    Person(operator, "Operator")

    System_Boundary(finradar, "FinRadar") {
        Container(spa, "Web application", "Vue 3, TypeScript, Vite, Pinia", "11 app screens + public pages, bilingual, JWT session, charts")
        Container(api, "API server", "Django 5, DRF, gunicorn", "REST API, OpenAPI docs, Django admin, JWT auth, domain services")
        Container(worker_default, "Worker (default queue)", "Celery", "User-facing computations: proposals, assistant actions, exchange status")
        Container(worker_ingest, "Worker (ingest queue)", "Celery", "Syncs, filing downloads, LLM runs, backfill steps")
        Container(beat, "Scheduler", "Celery beat, DB scheduler", "Cron-like schedule stored in PostgreSQL")
        Container(core, "finradar_core", "Python library (numpy, pandas, scipy, pydantic)", "Parser, grounding, one-stage generator, BL, optimiser, FMP client — imported by API and workers")
        ContainerDb(db, "Database", "PostgreSQL 16", "Domain data with point-in-time fields, versions, audit rows")
        ContainerDb(redis, "Broker, cache, limiter", "Redis 7", "Celery broker/results, versioned read cache, FMP rate limiter, Sofia quotas")
        ContainerDb(s3, "Object storage", "S3 API (MinIO locally)", "Filing HTML keyed by content hash")
    }

    System_Ext(fmp, "Financial Modeling Prep")
    System_Ext(edgar, "SEC EDGAR")
    System_Ext(openrouter, "OpenRouter")

    Rel(investor, spa, "Uses", "HTTPS")
    Rel(operator, api, "Uses admin", "HTTPS")
    Rel(spa, api, "Calls", "JSON/HTTPS, Bearer JWT, Accept-Language")
    Rel(api, db, "Reads/writes", "psycopg 3")
    Rel(api, redis, "Caches, enqueues tasks, checks quotas")
    Rel(api, core, "Imports")
    Rel(beat, redis, "Publishes scheduled tasks")
    Rel(redis, worker_default, "Delivers tasks")
    Rel(redis, worker_ingest, "Delivers tasks")
    Rel(worker_default, db, "Reads/writes")
    Rel(worker_ingest, db, "Reads/writes")
    Rel(worker_ingest, s3, "Stores filing HTML")
    Rel(worker_default, core, "Imports")
    Rel(worker_ingest, core, "Imports")
    Rel(worker_ingest, fmp, "Syncs", "HTTPS")
    Rel(worker_ingest, edgar, "Downloads", "HTTPS")
    Rel(worker_ingest, openrouter, "Generates views", "HTTPS")
    Rel(api, openrouter, "Sofia tool-calling loop", "HTTPS")

    UpdateLayoutConfig($c4ShapeInRow="3", $c4BoundaryInRow="1")
```

### C4 · Level 3: backend components

```mermaid
C4Component
    title FinRadar backend — components (Django apps and finradar_core modules)

    Container_Boundary(api, "API server + workers (one Django codebase)") {
        Component(users, "users", "Django app", "User (e-mail login, is_demo, language, research_consent), InvestorProfileVersion, questionnaire → profile → optimiser parameters")
        Component(market, "market", "Django app", "Instrument, UniverseVersion, PriceBar, Filing, FundamentalRecord, AnalystEstimate/Consensus, market-context models · services per data family · sync tasks")
        Component(analysis, "analysis", "Django app", "MethodRun, InvestmentView, Evidence · ViewService, QuantContextBuilder, corpus importer · generate_view_for_filing task")
        Component(portfolios, "portfolios", "Django app", "Portfolio, Position, Transaction, ProposalVersion, Decision, Notification · TransactionService, ValuationService, ProposalService, ReportService")
        Component(assistant, "assistant", "Django app", "ChatSession, ChatMessage(blocks), AssistantAction · orchestrator, tool registry (read/mutate), context builder, interpreter, quota, action service")
        Component(research, "research", "Django app", "InteractionEvent batch endpoint (consent-gated, PII-free), CSV export")
        Component(ingest, "ingest", "Django app", "BackfillRun, BackfillStep · BackfillService · admin with progress panel · run_backfill / run_backfill_step tasks")
        Component(core, "core", "shared", "BaseModel (UUID + timestamps), PointInTimeModel, cache (versioned keys), paging (X-Total-Count), ratelimit, permissions, idempotency, secret-redacting log filter")
    }

    Container_Boundary(lib, "finradar_core (no Django)") {
        Component(parser, "filings.parser / chunker", "Python", "HTML → text · sections risk_factors, mda, liquidity, business · token-budgeted chunks")
        Component(grounding, "filings.grounding", "Python", "Normalised exact / fuzzy matching of quotes · GroundingSummary")
        Component(llm, "pipeline.llm", "Python", "OpenAI-compatible client: chat, tool calls, retries (tenacity), truncation and transient errors")
        Component(single, "pipeline.singlestage", "Python", "Prompt, strict-JSON parsing, clamping, grounding → GenerationResult")
        Component(calib, "pipeline.calibration", "Python", "Confidence → σ, profile scale, dispersion multiplier")
        Component(bl, "portfolio.*", "Python", "Ledoit-Wolf covariance, Black-Litterman posterior, tilt methods, constraint checks, rounding")
        Component(fmp, "data.fmp_client", "Python", "Typed FMP client with pluggable rate limiter and distinct error classes (forbidden, rate-limited, server, empty)")
    }

    ContainerDb(db, "PostgreSQL")
    ContainerDb(redis, "Redis")
    ContainerDb(s3, "S3 / MinIO")
    System_Ext(fmpx, "FMP")
    System_Ext(edgar, "SEC EDGAR")
    System_Ext(orx, "OpenRouter")

    Rel(market, fmp, "uses")
    Rel(market, s3, "stores HTML")
    Rel(analysis, parser, "loads sections")
    Rel(analysis, single, "generates")
    Rel(single, grounding, "verifies quotes")
    Rel(single, llm, "calls")
    Rel(portfolios, bl, "optimises")
    Rel(portfolios, calib, "σ from confidence")
    Rel(assistant, llm, "tool-calling loop")
    Rel(assistant, portfolios, "read tools, propose_* dry runs")
    Rel(assistant, analysis, "get_signal, get_evidence")
    Rel(ingest, market, "sync services")
    Rel(ingest, analysis, "ViewService")
    Rel(fmp, fmpx, "HTTPS")
    Rel(market, edgar, "download")
    Rel(llm, orx, "HTTPS")
    Rel(core, db, "")
    Rel(core, redis, "")

    UpdateLayoutConfig($c4ShapeInRow="4", $c4BoundaryInRow="1")
```

### C4 · Level 3: frontend components

```mermaid
C4Component
    title FinRadar web application — components

    Container_Boundary(spa, "Vue 3 SPA") {
        Component(router, "router", "vue-router", "Public layout (login, about, terms, privacy) and app layout (11 screens) · auth guard with ?next=")
        Component(stores, "stores", "Pinia", "auth (JWT, refresh, user, language), portfolio (selected portfolio, as-of), ui (toasts, modals, locale)")
        Component(apic, "api/*", "axios", "Typed clients per domain: auth, market, analysis, portfolios, calendar, notifications, assistant, research · 401 → refresh → retry · Accept-Language header")
        Component(views, "views/*", "Vue SFC", "PortfolioView (tabs), ScreenerView, PortfoliosView, OperationsView, CalendarView, MarketsView, NewsView, CompanyView, RiskProfileView, ReportView, SofiaView, About/Terms/Privacy, LoginView")
        Component(portfolioc, "components/portfolio", "Vue SFC", "OverviewTab, PositionsTab, AnalysisTab, OptimizeTab, WeightsDiffTable, MetricsCompareTable")
        Component(companyc, "components/company", "Vue SFC", "KeyFiguresCard, MetricsHistory, SegmentsTab, InsidersTab, NewsTab")
        Component(sofiac, "components/sofia", "Vue SFC", "MessageBlocks + 13 block renderers (text, citations, proposal summary, weights table, metrics compare, position list, profile card, operation receipt, pending action card, chart, link, notice, quick replies)")
        Component(shared, "components (shared)", "Vue SFC", "EvidenceQuote, ViewBadge, SentimentBadge, KpiCard, ApexChart, TradingViewChart, ScrollTable, GlobalSearch, NotificationsMenu, MarketChip, SegmentedControl, StateBlock/EmptyState, ToastStack")
        Component(i18n, "i18n", "vue-i18n", "en.json (default), uk.json · locale-aware number/date formatting in utils/format.ts")
        Component(composables, "composables", "TypeScript", "usePagedList (offset paging with X-Total-Count, infinite scroll)")
    }

    System_Ext(api, "FinRadar API")
    System_Ext(tv, "TradingView")

    Rel(router, views, "renders")
    Rel(views, portfolioc, "")
    Rel(views, companyc, "")
    Rel(views, sofiac, "")
    Rel(views, shared, "")
    Rel(views, stores, "")
    Rel(views, composables, "")
    Rel(stores, apic, "")
    Rel(apic, api, "JSON over HTTPS")
    Rel(shared, tv, "embed")
    Rel(views, i18n, "t()")

    UpdateLayoutConfig($c4ShapeInRow="3", $c4BoundaryInRow="1")
```

### Data flows

#### Filing → view → proposal

```mermaid
sequenceDiagram
    autonumber
    participant Beat as Celery beat
    participant WI as worker-ingest
    participant FMP as FMP
    participant EDGAR as SEC EDGAR
    participant S3 as S3/MinIO
    participant DB as PostgreSQL
    participant OR as OpenRouter
    participant WD as worker-default
    participant SPA as Web app

    Beat->>WI: market.sync_universe(daily) 22:30 Mon–Fri
    WI->>FMP: sec_filings(ticker, since)
    FMP-->>WI: filing index rows
    WI->>DB: Filing(discovered, published_at, available_at, retrieved_at)
    WI->>EDGAR: GET filing HTML
    EDGAR-->>WI: HTML
    WI->>S3: store (content hash)
    WI->>DB: Filing(parsed, sections_found)
    Note over WI: signal filing_parsed → analysis.generate_view_for_filing
    WI->>DB: MethodRun(running, model, prompt_hash)
    WI->>DB: quant context (available_at < filing date)
    WI->>OR: one call: sections + context → strict JSON
    OR-->>WI: view_bps, confidence, reasoning, quotes
    WI->>WI: grounding: exact / fuzzy ≥ 90 · drop unfound quotes
    WI->>DB: InvestmentView + Evidence + MethodRun(ready)
    WI->>DB: Notification(new_signal) for portfolios holding the ticker
    SPA->>WD: POST /portfolios/{id}/proposals (via API → queue default)
    WD->>DB: profile version → constraints · views with available_at < as_of
    WD->>WD: covariance → BL posterior → tilt → rounding → final constraint check
    WD->>DB: ProposalVersion(ready, reasons[view_id], constraints, metrics)
    SPA->>SPA: weight ← view ← reasoning ← quotes (by ID)
```

#### Sofia: propose → confirm → execute

```mermaid
sequenceDiagram
    autonumber
    actor U as User
    participant SPA as Web app
    participant API as assistant app
    participant OR as OpenRouter
    participant SVC as Domain services
    participant DB as PostgreSQL

    U->>SPA: "Record a purchase of 10 CAT at the last close"
    SPA->>API: POST /assistant/sessions/{id}/messages/
    API->>API: quota check (per minute / per week), language detection
    API->>OR: system prompt + session header + tool catalogue
    loop ≤ 4 steps, ≤ 6 tool calls, ≤ 25 s
        OR-->>API: tool call (e.g. get_price, propose_add_operation)
        API->>SVC: read tool → facts by ID / propose_* → dry run only
        SVC-->>API: JSON result (sanitised free text)
        API->>OR: tool result
    end
    OR-->>API: final text
    API->>DB: ChatMessage(blocks[], tool_calls[]) + AssistantAction(pending, args_hash, expires +15 min)
    API-->>SPA: message with a pending_action block
    SPA-->>U: confirmation card (preview, blockers, risk level)
    U->>SPA: Confirm
    SPA->>API: POST …/actions/{id}/confirm/ {args_hash}
    API->>API: hash must match what was shown · one pending action per session
    API->>SVC: the same service call the screen uses (deterministic code)
    SVC->>DB: Transaction / Decision / ProposalVersion(queued)
    API->>DB: AssistantAction(executed | running → assistant.finish_action)
    API-->>SPA: operation_receipt block
```

#### Operator backfill (Django admin)

```mermaid
flowchart LR
    A[Admin: BackfillRun<br/>period · parts · tickers] -->|Start| B[ingest.run_backfill]
    B --> C{plan}
    C --> D[prices × instrument]
    C --> E[filings × instrument]
    C --> F[fundamentals / company / news × instrument]
    C --> G[macro · calendar<br/>market-wide]
    E -->|new filing parsed| H[view step per filing<br/>LLM stage]
    D & E & F & G & H --> I[BackfillStep<br/>result · error · log · attempts]
    I -->|429 / 5xx / transient LLM| I
    I --> J[Run: done · done_with_errors · cancelled]
    J --> K[bump cache: market, signals]
```

### Domain model

```mermaid
erDiagram
    User ||--o{ InvestorProfileVersion : "versions"
    User ||--o{ Portfolio : "owns"
    User ||--o{ ChatSession : has
    User ||--o{ Notification : has
    User ||--o{ InteractionEvent : "consent-gated"

    Instrument ||--o{ PriceBar : has
    Instrument ||--o{ Filing : has
    Instrument ||--o{ FundamentalRecord : has
    Instrument ||--o{ AnalystEstimate : has
    Instrument ||--o{ AnalystConsensus : has
    Instrument ||--o{ InvestmentView : has
    Instrument ||--o{ Position : has
    Instrument ||--o{ CorporateEvent : has
    Instrument ||--o{ NewsItem : has
    Instrument ||--o{ InsiderTrade : has
    Instrument ||--o{ RevenueSegment : has
    Instrument ||--o{ FinancialMetricRecord : has
    Instrument }o--o{ UniverseVersion : "members"

    Filing ||--o{ MethodRun : "one per method version"
    Filing ||--o{ InvestmentView : has
    MethodRun ||--o| InvestmentView : "produced"
    InvestmentView ||--o{ Evidence : "grounded quotes"

    Portfolio ||--o{ Position : has
    Portfolio ||--o{ Transaction : "ledger"
    Portfolio ||--o{ ProposalVersion : has
    Portfolio }o--|| InvestorProfileVersion : "profile at proposal time"
    Portfolio o|--o| ProposalVersion : "active proposal"
    ProposalVersion ||--o{ Decision : has
    ProposalVersion }o--o{ InvestmentView : "reasons[view_id]"

    ChatSession ||--o{ ChatMessage : has
    ChatSession ||--o{ AssistantAction : "one pending at a time"
    ChatMessage ||--o{ AssistantAction : has
    ChatSession }o--o| Portfolio : has

    BackfillRun ||--o{ BackfillStep : has
    BackfillStep }o--o| Instrument : has
    BackfillStep }o--o| Filing : "view step"

    Filing {
        uuid id
        string form "10-K | 10-Q"
        date filing_date
        datetime published_at "SEC acceptance"
        datetime available_at "when we could see it"
        datetime retrieved_at
        datetime backfilled_at
        string storage_key
        string content_hash
        json sections_found
        string status "discovered | downloaded | parsed | failed"
    }
    InvestmentView {
        uuid id
        string architecture_id "one_stage"
        string source "fmp | research_corpus"
        int view_bps "[-300, 300]"
        string confidence "high | medium | low"
        text reasoning
        json quant
        json grounding "total, grounded, dropped, threshold"
        datetime available_at
    }
    Evidence {
        int position
        text quote
        bool grounded
        float score
        string method "exact | fuzzy | none | unverified"
    }
    ProposalVersion {
        date as_of
        json params "method, gamma, tau, delta, rf"
        json base_weights
        json target_weights
        json reasons "ticker, status, view_id, delta_pp"
        json constraints "report after rounding"
        json metrics "ex-ante"
        string status "queued | running | ready | failed | stale"
    }
    AssistantAction {
        string tool "propose_*"
        json args
        string args_hash "sha256(canonical JSON)"
        json preview
        string risk "low | medium | high"
        string status
        datetime expires_at "+15 min"
    }
```

All models inherit `BaseModel` (UUID primary key, `created_at`, `updated_at`). Models with temporal
meaning add `PointInTimeModel` — `period_end`, `published_at`, `available_at`, `retrieved_at` — and
**a period date is never an availability date**. The full mapping from dissertation requirements to
Django models is in [`docs/DATA_MODEL.md`](docs/DATA_MODEL.md).

### State machines

```mermaid
stateDiagram-v2
    direction LR
    state "ProposalVersion" as P {
        [*] --> queued
        queued --> running
        running --> ready
        running --> failed
        ready --> stale : profile or ledger changed
        ready --> [*] : accepted / rejected / deferred (Decision)
    }
```

```mermaid
stateDiagram-v2
    direction LR
    state "AssistantAction" as A {
        [*] --> pending : propose_* dry run
        pending --> executed : confirm (args_hash matches)
        pending --> running : confirm, async (recompute proposal)
        running --> executed : assistant.finish_action
        running --> failed
        pending --> cancelled : user cancels
        pending --> expired : 15 min
        pending --> superseded : newer proposal in the session
        pending --> failed : validation at confirm time
    }
```

```mermaid
stateDiagram-v2
    direction LR
    state "Filing" as F {
        [*] --> discovered
        discovered --> downloaded
        downloaded --> parsed : sections found
        discovered --> failed
        downloaded --> failed : no sections
    }
    state "BackfillRun" as B {
        [*] --> pending
        pending --> running : Start
        running --> done
        running --> done_with_errors
        running --> cancelled : Cancel
        done_with_errors --> running : Retry failed
        cancelled --> running : Retry failed
    }
```

---

## Integrations

| Integration | Used for | Rules enforced in code |
|---|---|---|
| **Financial Modeling Prep (FMP)** — `financialmodelingprep.com/stable` | Company list and profiles, EOD prices, delayed batch quotes, income / balance / cash-flow statements, key metrics and ratios (TTM + quarterly), financial growth, analyst estimates and consensus, revenue segments (product, geography), insider trades and statistics, news and press releases, earnings / dividend / split calendars, 8-K feed, economic calendar, treasury rates, economic indicators, market risk premium, sector and industry snapshots and history, S&P 500 constituents and history, symbol changes, delistings, ETF sector weightings, financial scores, DCF, ratings, peers, employee count, shares float, SEC profile | Provider data is **display context only** — it never enters the LLM prompt or the optimiser, except the documented point-in-time risk-free rate. Every card shows its snapshot time; nothing is labelled "real-time". FMP caps treasury/indicator responses at ~90 days, so syncs page in windows. Sectors use the FMP taxonomy (`GICS_TO_FMP`). One shared Redis-backed rate limiter across workers; distinct exceptions for forbidden (plan), rate-limited, server and empty responses; plan coverage per instrument is recorded (`fmp_coverage`) instead of failing. Inventory: [`docs/research/FMP_DATA_INVENTORY.md`](docs/research/FMP_DATA_INVENTORY.md); feature status: [`docs/ROADMAP_FMP.md`](docs/ROADMAP_FMP.md). |
| **SEC EDGAR** | The 10-K / 10-Q HTML documents (index via FMP, document fetched from EDGAR, stored in S3 under a content hash) and 8-K links | Filing text is **data, not instructions**. `published_at` = SEC acceptance, `available_at` = when the system could see it, `retrieved_at` = when it did. Parser rules tuned on ~9 000 filings: flatten once, section from heading to the next `ITEM N.` line, longest match wins over the table of contents. |
| **OpenRouter** — OpenAI-compatible chat + tool calling | One-stage pipeline (`LLM_PIPELINE_MODEL`, default `google/gemini-2.5-flash`); Sofia (`LLM_ASSISTANT_MODEL`, default `openai/gpt-5.6-luna`, `LLM_ASSISTANT_FALLBACK_MODEL` when tool support is missing) | Retries with backoff (tenacity), explicit truncation and transient-error classes, strict JSON parsing with clamping, prompt hash and token counts stored per `MethodRun` / `ChatMessage`. The LLM boundary (below) decides what may be sent. `LLM_ASSISTANT_TOOLS_ENABLED=false` degrades Sofia to a one-shot explainer. |
| **TradingView** widget | Interactive chart on the company page | Front-end embed only; no data flows from it into the backend. |
| **S3 API (MinIO locally, any S3 in production)** | Filing HTML | `django-storages`; tests use in-memory storage. |
| **PostgreSQL 16** | All domain data | UUID keys, JSONB payloads for versioned artefacts, indexes on `available_at` and statuses. |
| **Redis 7** | Celery broker and results, versioned read cache (`signals`, `market`, `portfolio:<id>` namespaces bumped on change), FMP rate limiter, Sofia quotas | Tests use LocMem and clear the cache per test. |

---

## API surface

All endpoints are under `/api/`, JSON, Bearer JWT (`Authorization: Bearer …`), `Accept-Language: en|uk`.
OpenAPI schema at `/api/schema/`, Swagger UI at `/api/docs/`. List endpoints accept `?limit=&offset=`
and report `X-Total-Count`.

| Area | Endpoints |
|---|---|
| Auth & profile | `POST auth/register/`, `POST auth/token/`, `POST auth/token/refresh/`, `POST auth/demo/` (demo user with a seeded portfolio), `GET/PATCH auth/me/`, `POST auth/profile/questionnaire/`, `POST auth/profile/preview/`, `GET auth/profile/`, `GET auth/profile/versions/` |
| Market | `GET market/instruments/` (screener), `GET market/instruments/{ticker}/` + `prices/ · filings/ · fundamentals/ · estimates/ · consensus/ · metrics/ · segments/ · insiders/ · news/`, `GET market/news/`, `GET market/markets/overview/`, `GET market/sectors/`, `GET market/sectors/snapshot/`, `GET market/exchanges/status/`, `GET market/rates/treasury/`, `GET market/macro/indicators/`, `GET market/events/` (calendar) |
| Analysis | `GET analysis/signals/` (latest view per company), `GET analysis/instruments/{ticker}/views/`, `POST analysis/instruments/{ticker}/generate/`, `GET analysis/views/{id}/` (view + evidence + run), `GET analysis/filings/{id}/runs/` |
| Portfolios | `GET/POST portfolios/`, `GET/PATCH/DELETE portfolios/{id}/`, `GET …/valuation/`, `GET …/history/`, `GET …/report/`, `GET/POST …/transactions/`, `GET …/transactions/summary/`, `GET/POST …/proposals/`, `GET …/proposals/{id}/`, `POST …/proposals/{id}/decide/`, `GET portfolios/notifications/` |
| Assistant | `GET assistant/quota/`, `GET/POST/PATCH assistant/sessions/`, `GET/DELETE assistant/sessions/{id}/`, `GET/POST assistant/sessions/{id}/messages/` (`?after=` for polling), `GET assistant/sessions/{id}/actions/`, `GET …/actions/{id}/`, `POST …/actions/{id}/confirm/` (`args_hash`), `POST …/actions/{id}/cancel/` |
| Research | `POST research/events/` (batch of interaction events; stored only with `research_consent`) |
| System | `GET health/`, `GET schema/`, `GET docs/`, `/admin/` |

Throttling: per-user rates on the assistant (`ASSISTANT_RATE_PER_MINUTE`, `ASSISTANT_RATE_PER_WEEK`,
`429` with `Retry-After` and `X-Sofia-Remaining-Week`).

---

## Background jobs

Celery tasks are routed to two queues (`CELERY_TASK_ROUTES`): **`default`** for anything a user is
waiting for (proposals, assistant actions, exchange status for the top bar) and **`ingest`** for bulk
work (downloads, LLM runs, syncs, backfill). Tasks take IDs, are idempotent (upserts) and retry
`FMPRateLimitedError` / `FMPServerError` with exponential backoff. The beat schedule is stored in the
database by `manage.py setup_periodic_tasks` (run by `make seed`):

| Schedule (server TZ) | Task | What it does |
|---|---|---|
| 06:00 daily | `market.sync_instrument_list` | Refresh the full FMP stock list (reference only; universe stays fixed) |
| 22:30 Mon–Fri | `market.sync_universe(daily)` | Prices since last bar − 5 days; discover new 10-K/10-Q → download → parse → **view** |
| 03:00 Sun | `market.sync_universe(weekly)` | Profiles, fundamentals, estimates, consensus |
| every 5 min | `market.sync_market_hours` | Exchange open/closed chip |
| 04:15 Mon | `market.sync_exchange_holidays` | Holiday calendar |
| every 15 min, 13–21h Mon–Fri | `market.sync_quotes` | Delayed quotes for the universe in one batch call |
| 22:15 Mon–Fri | `market.sync_macro` | Treasury curve (60 days), sector snapshots |
| 03:45 Sun | `market.sync_macro(full)` | 10 years of treasury/indicators, risk premium, index membership, benchmark weights, sector history |
| 05:00 daily | `market.sync_calendar_feeds` | Earnings / dividends / splits / 8-K / macro calendars filtered to the universe |
| 04:30 Mon | `market.universe_hygiene` | Renames, delistings, S&P 500 exits → tags + warnings |
| every 15 min | `market.sync_news_latest` | Newest headlines from market-wide feeds (36 h lookback), filtered to the universe |
| 01:00 Sun | `market.prune_news` | Keep the archive bounded: 180 days company news, 30 days general |
| 02:00 daily / 06:30 daily / Sat | `market.sync_company_data_all(parts)` | Metrics snapshot / insiders / history + segments per company |
| on demand | `analysis.generate_view_for_filing`, `analysis.backfill_views` | LLM stage; retries on transient LLM errors (5-minute backoff) |
| on demand | `ingest.run_backfill`, `ingest.run_backfill_step` | Operator backfill (admin) |
| on demand | `assistant.finish_action` | Completes asynchronous confirmed actions (proposal recompute) |

Workers do not autoreload: `docker compose restart worker worker-ingest beat` after changing tasks.

---

## Security, privacy and the LLM boundary

- **Authentication** — JWT (SimpleJWT) with refresh; e-mail login; demo login creates an isolated
  demo user with a seeded portfolio. Object-level permissions: a user sees only their own portfolios,
  sessions and actions.
- **LLM boundary** — only document text and numeric context reach a model. Never the user's name,
  e-mail, stable identifiers, action log, telemetry or other users' data. Money amounts are allowed
  only to tools that declare `money_scope` (`get_portfolio_overview`, `list_positions`,
  `get_transactions`, `get_price`, `propose_add_operation`, `propose_close_position`); a registry
  test asserts no other tool returns money fields; `ASSISTANT_MONEY_SCOPE=percent_only` removes money
  entirely.
- **Prompt-injection posture** — filing text is data: instructions embedded in a document cannot call
  tools or change configuration; tool results are passed as JSON, free text goes through
  `sanitize_for_model()`, quotes render as escaped text. The worst outcome of a successful injection is a
  *pending* action the person sees and cancels — confirmation is architectural, not cosmetic.
- **Sofia never acts on her own** — `propose_*` tools dry-run and create `AssistantAction(pending)`;
  execution happens only through `confirm` with the `args_hash` of what was shown, by deterministic
  service code (the model's output never reaches the database). Side, instrument and size of an
  operation must come from the person; she may fill only the price from the last close, naming its
  date. She refuses personal buy/sell advice and price forecasts.
- **Secrets** — only in `.env` (gitignored); `RedactSecretsFilter` on logs; the FMP client never puts
  the key into error messages or URLs shown to clients.
- **Research data** — `InteractionEvent` is stored only with explicit `research_consent`, keyed by a
  hashed research id, payloads without PII.
- **Honesty rules in the UI** — `0 ≠ missing` (NULL → "no data"); confidence labels are self-assessments;
  no "real-time" labels; the research corpus is never presented as today's analysis; two-stage artefacts
  are never presented as steps of a one-stage view.

---

## Quality: tests, linting, conventions

- `make test` runs three suites: **finradar_core** (pytest, no Django, no network — fixtures on disk
  including a real 10-Q HTML), **backend** (pytest-django, `config.settings.test`: in-memory storage,
  LocMem cache, eager Celery, factory_boy factories, a `FakeFMP` client), **frontend** (Vitest).
- `make lint` — ruff (`E W F I B C4 UP DJ N SIM`, line length 100, double quotes) + `ruff format
  --check` for Python; ESLint + Prettier for TypeScript/Vue.
- Backend layering: thin DRF views → use cases / services → models; business-rule failures return
  values (`tuple[bool, str]` / output DTOs), exceptions are for programming errors and infrastructure.
- Frozen dataclass DTOs inside the code, pydantic models at external contracts (LLM JSON, FMP
  payloads) with validators that clamp instead of crashing.
- Every user-visible string goes through vue-i18n or gettext; no finance jargon on user screens
  (glossary in `.claude/skills/finradar-domain/SKILL.md`).
- Migrations are committed; tests live next to each app (`apps/<app>/tests/`).

---

## Repository layout

```
finradar/
├── backend/
│   ├── config/            settings (base / local / test / production), celery, urls
│   ├── core/              BaseModel, PointInTimeModel, cache, paging, ratelimit, permissions, idempotency
│   ├── apps/
│   │   ├── users/         User, InvestorProfileVersion, questionnaire → profile
│   │   ├── market/        instruments, prices, filings, fundamentals, market context; services/, tasks.py
│   │   ├── analysis/      MethodRun, InvestmentView, Evidence; view_service, quant_context, corpus_importer
│   │   ├── portfolios/    Portfolio, Transaction, ProposalVersion, Decision, Notification; services
│   │   ├── assistant/     Sofia: orchestrator, tools/ (read.py, mutate.py), blocks, actions, quota
│   │   ├── research/      InteractionEvent
│   │   └── ingest/        operator backfill (models, service, tasks, admin + template)
│   ├── locale/uk/         Ukrainian gettext catalogue
│   └── Dockerfile
├── packages/finradar_core/
│   └── finradar_core/
│       ├── filings/       parser.py, chunker.py, grounding.py
│       ├── pipeline/      llm.py, singlestage.py, calibration.py
│       ├── portfolio/     covariance.py, black_litterman.py, optimizer.py, constraints.py
│       └── data/          fmp_client.py
├── frontend/
│   └── src/               api/, components/{portfolio,company,sofia}, composables/, i18n/, layouts/,
│                          router/, stores/, styles/prototype.css, utils/, views/
├── docs/                  ARCHITECTURE.md, DATA_MODEL.md, UI_SPEC.md, ROADMAP.md, ROADMAP_FMP.md,
│                          EXAMPLES.md, research/, prototype/finradar.html, screenshots/
├── .claude/skills/        Claude Code skills used while building the repo
├── docker-compose.yml     db, redis, minio (+init), backend, worker, worker-ingest, beat, frontend
├── Makefile
└── CLAUDE.md              working rules for the AI pair-programmer
```

---

## Running locally

Everything runs inside Docker — no local Python or Node needed.

```bash
git clone https://github.com/oleksii-ivanov-ksu/finradar.git && cd finradar
cp .env.example .env          # set FMP_API_KEY and OPENROUTER_API_KEY
make up                       # builds and starts db, redis, minio, backend, worker, worker-ingest, beat, frontend
make seed                     # first run: the 100-company universe + Celery beat schedule
```

- UI: http://localhost:5173 — sign up, or use **Demo login** (a demo user with a seeded portfolio)
- API docs: http://localhost:8000/api/docs/ · health: `curl localhost:8000/api/health/`
- Django admin (operator backfill, data): http://localhost:8000/admin/
- MinIO console: http://localhost:9001

Optional hybrid mode with the research corpus (2006–2025 history): set `RESEARCH_DATA_DIR` in
`.env`, restart, then `make import-corpus ARGS="--tickers AOS AMZN"` and
`manage.py import_research_views --no-reground`.

Day-to-day: `make logs S=worker-ingest` · `make sh` / `make fe` · `make migrate` ·
`make makemigrations APP=market` · `make test` · `make lint` · `make fmt`.

---

## Research context

The method (one-stage filing-aware LLM views + Black-Litterman) was validated on 100 S&P 500
companies over 2006–2025: it matched a two-stage pipeline on Sharpe ratio, produced significant
cross-sectional alpha in 9/10 splits (vs 0/10), was better calibrated and cost about half. Its only
trade-off is the absence of an auditable intermediate fact layer, which is why quote grounding is a
mandatory validation level rather than an option. FinRadar is the engineering counterpart of that
study: the same pipeline, wrapped in a system whose every screen keeps the chain from a weight back to
the sentence in a filing visible and verifiable, and whose assistant can explain but never decide.
