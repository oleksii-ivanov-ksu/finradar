---
name: vue-tabler-frontend
description: Frontend conventions for FinRadar's Vue 3 + TypeScript app - Composition API with <script setup>, Pinia stores, typed API layer, the prototype's own CSS classes (prototype.css) and Tabler icons, ApexCharts/TradingView wrappers, vue-i18n (EN default + UK) with locale-aware number/date formatting, mandatory loading/empty/error states, accessibility, and the plain-language wording rules that replace finance jargon. Use for ANY file under frontend/.
---

# Vue 3 frontend (prototype CSS)

Stack: Vue 3.5, TypeScript, Vite, Pinia, vue-router 4, vue-i18n, `@tabler/icons-vue`,
`vue3-apexcharts`, axios. Styling is the prototype's CSS copied verbatim into
`src/styles/prototype.css` (no Tabler CSS). UI languages: **English (default) and
Ukrainian**, switched in the topbar. Reference UI:
`docs/prototype/finradar.html` and `docs/UI_SPEC.md`. Component inventory:
`references/components.md`. API conventions: `references/api-conventions.md`.

## Code rules

1. **SFC shape**: `<script setup lang="ts">` first, then `<template>`, then optional
   `<style scoped>`. Composition API only; no `Options API`, no mixins.
2. **Types everywhere**: props via `defineProps<{...}>()`, emits via
   `defineEmits<{...}>()`, API DTOs in `src/api/types.ts` (keep in sync with backend
   serializers). No `any`; use `unknown` + narrowing.
3. **State**: page-local `ref/computed`; cross-page state in Pinia (`src/stores/*`,
   setup-store style). Server data is fetched through `src/api/*` modules that return
   typed DTOs - components never call axios directly.
4. **Routing**: routes in `src/router/index.ts`, lazy `component: () => import(...)`,
   `meta.requiresAuth`. Deep links must work (`/company/NVDA`, `/portfolio/optimize`).
5. **Styling**: the prototype's classes from `src/styles/prototype.css` — `.topbar`,
   `.mainnav .nav-link`, `.page .page-head .pretitle .page-title`, `.subnav`, `.seg`,
   `.card .card-h .card-b .card-f`, `.grid .g-2/.g-3/.g-4/.g-83/.g-38`, `.kpi .kpi-row
   .kpi-val .kpi-note`, `.tbl .num .tick`, `.badge .b-green/.b-red/.b-azure/...`,
   `.trend .up/.down`, `.btn .btn-primary .btn-sm .btn-sofia`, `.alert .warn/.good`,
   `.quote`, `.sofia*`, `.modal*`, `.toast`. Markup must match the prototype block for
   the same screen (open `docs/prototype/finradar.html` and copy its structure). Small
   additions only in `src/styles/app.css`; colours from the CSS variables in
   `prototype.css` (`--blue`, `--green`, `--muted`, …), never hard-coded hex.
6. **Icons**: `@tabler/icons-vue` (`<IconSparkles :size="16" />`). No inline SVG.
7. **Charts**: `vue3-apexcharts` through a thin wrapper component; series typed; every
   chart has a text summary next to it and, where it matters, a table view. TradingView
   Advanced Chart via `TradingViewChart.vue` that injects the embed script per symbol
   (`locale` from the current i18n locale, `timezone: "Europe/Kiev"`).
8. **i18n**: every visible string is `t('ns.key')` from `src/i18n/{en,uk}.json`
   (namespaces per screen: `portfolio`, `screener`, `optimize`, `sofia`, …). Add the
   key to BOTH files in the same change. Backend strings arrive already localised
   (axios sends `Accept-Language`); re-fetch on locale change when the payload contains
   text (`watch(locale, load)`).
9. **Formatting**: only `src/utils/format.ts` (`fmtNumber`, `fmtMoney`, `fmtPercent`,
   `fmtBps`, `fmtPp`, `fmtDate`, `noData`) — locale-aware: `uk` → decimal comma,
   NBSP thousands, `DD.MM.YYYY`, `$ 48 250`, `+85 бп`; `en` → `$48,250`, `+85 bps`,
   `MM/DD/YYYY`. Missing value → `noData()`, never `0`.
10. **Tables**: sortable columns, units in headers («Ціна, $», «Δ, п.п.»), `tfoot` totals
   where the prototype has them, and three explicit states: loading (skeleton),
   empty («Нічого не знайдено — послабте фільтри.»), error (message + retry).
   Row click → detail; on narrow screens keep company + weight + status.
   **Every data table lives in `ScrollTable.vue`**: a viewport-bound scroll box with a sticky
   header and a footer line («Показано 50 із 1 240 — прокрутіть далі» / «Кінець списку ·
   всього N»). Unbounded lists (ledger, sessions) page from the server with
   `usePagedList()` over `?limit=&offset=` + `X-Total-Count` (`core/paging.py`); bounded lists
   (100-company universe, calendar window) render in chunks with `useChunked()`. Never mount
   thousands of rows at once and never paginate with numbered pages.
10. **Accessibility**: labels on every input, `aria-label` on icon buttons, visible
    `:focus-visible`, dialogs with `role="dialog" aria-modal`, colour always paired with
    a word or icon, tooltips never hover-only (also on focus / click).
11. **Honest UI**: no "real-time" wording; show the snapshot time («Дані станом на …»).
    Forward-looking numbers carry their basis («за звітністю», «історична симуляція»).
12. **Tests**: `vitest` for utils/stores; `@vue/test-utils` for components with logic.
    `npm run lint` (eslint + prettier) and `vue-tsc` must pass (`make lint`, `make test-fe`).

## Wording (jargon → what the user sees)

| Concept / code | UI text (uk) |
|---|---|
| view / `view_bps` | «погляд» / «сигнал зі звітності», «+85 бп» |
| confidence high/medium/low | «впевненість: висока / середня / низька» |
| Sharpe ratio | «дохідність на одиницю ризику» |
| beta | «чутливість до ринку» |
| volatility | «волатильність» (з поясненням «ризик») |
| active share | «відхилення від рівних часток» |
| prior / equal weights | «рівні частки» |
| tilt strength γ | «вплив звітності на частки» (вимкнено / обережно / помірно / рішуче) |
| max position weight | «захист від концентрації» / «ліміт частки позиції» |
| sentiment | «настрій звітності» (позитивний / нейтральний / негативний) |
| filing 10-K / 10-Q | «річний звіт 10-K» / «квартальний звіт 10-Q» |
| source_quote / evidence | «дослівна цитата зі звіту», «Першоджерело EDGAR ↗» |
| rebalance proposal | «пропозиція змін» / «Як зміняться частки» |
| basis points | «бп» |

Quotes from filings stay in English (verbatim); an optional translation is labelled as such.

## Component skeleton

```vue
<script setup lang="ts">
import { computed } from 'vue'

import ViewBadge from '@/components/ViewBadge.vue'
import type { InvestmentView } from '@/api/types'
import { fmtDate } from '@/utils/format'

const props = defineProps<{ view: InvestmentView | null; loading?: boolean }>()
const emit = defineEmits<{ open: [ticker: string] }>()

const filingLabel = computed(() =>
  props.view ? `${props.view.filing_type} від ${fmtDate(props.view.filing_date)}` : null,
)
</script>

<template>
  <div class="card">
    <div class="card-header"><h3 class="card-title">Сигнал за цим звітом</h3></div>
    <div v-if="loading" class="card-body placeholder-glow"><span class="placeholder col-6" /></div>
    <div v-else-if="!view" class="card-body text-secondary">немає свіжого файлінгу</div>
    <div v-else class="card-body">
      <ViewBadge :view-bps="view.view_bps" :confidence="view.confidence" :title="filingLabel ?? ''" />
      <button type="button" class="btn btn-link" @click="emit('open', view.ticker)">Відкрити компанію</button>
    </div>
  </div>
</template>
```
