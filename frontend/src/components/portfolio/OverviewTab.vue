<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'

import {
  IconAlertTriangle,
  IconCalendarEvent,
  IconCircleCheck,
  IconSparkles,
} from '@tabler/icons-vue'

import { analysisApi } from '@/api/analysis'
import { calendarApi, type CalendarEvent } from '@/api/calendar'
import { authApi } from '@/api/auth'
import { portfoliosApi } from '@/api/portfolios'
import type {
  History,
  InvestmentView,
  Portfolio,
  ProfileVersion,
  Proposal,
  Valuation,
} from '@/api/types'
import ApexChart from '@/components/ApexChart.vue'
import KpiCard from '@/components/KpiCard.vue'
import SegmentedControl from '@/components/SegmentedControl.vue'
import StateBlock from '@/components/StateBlock.vue'
import { useAsync } from '@/composables/useAsync'
import { usePortfolioStore } from '@/stores/portfolio'
import { useUiStore } from '@/stores/ui'
import { fmtDate, fmtMoney, fmtNumber, fmtPercent } from '@/utils/format'

const props = defineProps<{ portfolio: Portfolio }>()
const store = usePortfolioStore()
const ui = useUiStore()

const bench = ref<'SPY' | 'QQQ'>('SPY')
const period = ref<'1m' | '1y' | '3y'>('1y')
const benchOptions = [
  { value: 'SPY', label: 'S&P 500' },
  { value: 'QQQ', label: 'NASDAQ 100' },
]
const periodOptions = [
  { value: '1m', label: '1М' },
  { value: '1y', label: '1Р' },
  { value: '3y', label: '3Р' },
]

const valuation = useAsync<Valuation>(() => store.loadValuation(true) as Promise<Valuation>)
const history = useAsync<History>(() =>
  portfoliosApi.history(props.portfolio.id, period.value, bench.value),
)
const ytd = useAsync<History>(() => portfoliosApi.history(props.portfolio.id, 'ytd', 'SPY'))
const profile = ref<ProfileVersion | null>(null)
const proposal = ref<Proposal | null>(null)
const signals = ref<InvestmentView[]>([])
const events = ref<CalendarEvent[]>([])

async function loadAll() {
  await Promise.all([valuation.run(), history.run(), ytd.run()])
  try {
    profile.value = await authApi.profile()
  } catch {
    profile.value = null
  }
  proposal.value = props.portfolio.active_proposal_id
    ? await portfoliosApi.proposal(props.portfolio.id, props.portfolio.active_proposal_id)
    : null
  signals.value = await analysisApi.signals(store.asOfDate)
  const today = new Date().toISOString().slice(0, 10)
  const tickers = (valuation.data.value?.positions ?? []).map((p) => p.ticker).join(',')
  events.value = (await calendarApi.events({ from: today, tickers })).slice(0, 6)
}
onMounted(loadAll)
watch([bench, period], () => history.run())
watch(() => props.portfolio.id, loadAll)

const v = computed(() => valuation.data.value)
const ytdPortfolio = computed(() => ytd.data.value?.portfolio.at(-1)?.pct ?? null)
const ytdBench = computed(() => ytd.data.value?.benchmark.series.at(-1)?.pct ?? null)
const lead = computed(() => {
  const p = history.data.value?.portfolio.at(-1)?.pct
  const b = history.data.value?.benchmark.series.at(-1)?.pct
  return p !== undefined && b !== undefined ? p - b : null
})
const maxWeight = computed(() =>
  profile.value ? Number(profile.value.max_position_weight) * 100 : null,
)
const top3 = computed(() => {
  const w = (v.value?.positions ?? []).map((p) => p.weight ?? 0).sort((a, b) => b - a)
  return w.slice(0, 3).reduce((s, x) => s + x, 0)
})
const sectors = computed(() => Object.entries(v.value?.by_sector ?? {}).sort((a, b) => b[1] - a[1]))
const breaches = computed(() =>
  (v.value?.positions ?? []).filter(
    (p) => maxWeight.value !== null && (p.weight ?? 0) > maxWeight.value,
  ),
)
const heldTickers = computed(() => new Set((v.value?.positions ?? []).map((p) => p.ticker)))
const recentSignals = computed(() => {
  const cutoff = Date.now() - 21 * 86400000
  return signals.value.filter(
    (s) => heldTickers.value.has(s.ticker) && new Date(s.view_date).getTime() >= cutoff,
  )
})
const stress = computed(() => {
  const mv = Number(v.value?.market_value ?? 0)
  return { loss: mv * 0.2, after: Number(v.value?.total_value ?? 0) - mv * 0.2 }
})

const chartSeries = computed(() => [
  {
    name: 'Портфель',
    data: (history.data.value?.portfolio ?? []).map((p) => [
      new Date(p.date).getTime(),
      p.pct ?? 0,
    ]),
  },
  {
    name: history.data.value?.benchmark.ticker === 'QQQ' ? 'NASDAQ 100' : 'S&P 500',
    data: (history.data.value?.benchmark.series ?? []).map((p) => [
      new Date(p.date).getTime(),
      p.pct ?? 0,
    ]),
  },
])
const chartOptions = {
  colors: ['#206bc4', '#8a97ab'],
  stroke: { width: [2, 2], dashArray: [0, 5], curve: 'straight' },
  xaxis: { type: 'datetime', labels: { datetimeUTC: false } },
  yaxis: { labels: { formatter: (x: number) => `${fmtNumber(x, 0)} %` } },
  tooltip: { y: { formatter: (x: number) => fmtPercent(x, 1, true) } },
  fill: {
    type: ['gradient', 'solid'],
    gradient: { opacityFrom: 0.25, opacityTo: 0.02 },
    opacity: [1, 0],
  },
  legend: { show: true, position: 'top' },
}
const donutSeries = computed(() => sectors.value.map(([, w]) => Math.round(w * 10) / 10))
const donutOptions = computed(() => ({
  labels: sectors.value.map(([s]) => s),
  tooltip: { y: { formatter: (x: number) => fmtPercent(x, 1) } },
}))
</script>

<template>
  <div class="row row-cards mb-3">
    <div class="col-sm-6 col-lg-3">
      <KpiCard
        label="Вартість портфеля"
        :value="fmtMoney(v ? Number(v.total_value) : null)"
        :badge="
          v
            ? fmtPercent(
                (Number(v.day_pnl) / Math.max(Number(v.total_value) - Number(v.day_pnl), 1)) * 100,
                1,
                true,
              ) + ' сьогодні'
            : undefined
        "
        :badge-class="v && Number(v.day_pnl) >= 0 ? 'bg-green-lt text-green' : 'bg-red-lt text-red'"
        :note="
          v
            ? `Вкладено ${fmtMoney(Number(v.invested))} · P&L ${fmtMoney(Number(v.pnl))} (${fmtPercent(v.pnl_pct, 1, true)})`
            : undefined
        "
      />
    </div>
    <div class="col-sm-6 col-lg-3">
      <KpiCard
        label="Дохідність YTD"
        :value="fmtPercent(ytdPortfolio, 1, true)"
        :badge="
          ytdPortfolio !== null && ytdBench !== null
            ? `vs S&P 500 ${fmtNumber(ytdPortfolio - ytdBench, 1)} п.п.`
            : undefined
        "
        :badge-class="
          ytdPortfolio !== null && ytdBench !== null && ytdPortfolio >= ytdBench
            ? 'bg-green-lt text-green'
            : 'bg-orange-lt text-orange'
        "
        :note="
          ytdBench !== null ? `S&P 500: ${fmtPercent(ytdBench, 1, true)}` : 'немає даних бенчмарка'
        "
      />
    </div>
    <div class="col-sm-6 col-lg-3">
      <KpiCard
        label="Очікувана дохідність"
        :value="
          proposal?.metrics.expected_return_target_pct !== undefined
            ? fmtPercent(proposal.metrics.expected_return_target_pct, 1)
            : 'немає даних'
        "
        badge="за звітністю"
        badge-class="bg-azure-lt text-azure"
        :note="
          proposal
            ? 'Модельна оцінка з прийнятої пропозиції; не прогноз і не гарантія'
            : 'З’явиться після прийняття пропозиції в розділі «Оптимізація»'
        "
      />
    </div>
    <div class="col-sm-6 col-lg-3">
      <KpiCard
        label="Ризик"
        :value="
          proposal?.metrics.volatility_target_pct !== undefined
            ? fmtPercent(proposal.metrics.volatility_target_pct, 1)
            : 'немає даних'
        "
        badge="волатильність"
        :note="
          proposal?.metrics.return_per_risk_target != null
            ? `Дохідність на одиницю ризику ${fmtNumber(proposal.metrics.return_per_risk_target, 2)}`
            : 'Оцінка ризику з’явиться після оптимізації'
        "
      />
    </div>
  </div>

  <div class="row row-cards mb-3">
    <div class="col-lg-8">
      <div class="card h-100">
        <div class="card-header flex-wrap gap-2">
          <div>
            <h3 class="card-title mb-0">Портфель проти бенчмарка</h3>
            <div class="text-secondary small">
              Кумулятивна дохідність, нормалізовано до 0 % на початок періоду
            </div>
          </div>
          <div class="ms-auto d-flex gap-2 align-items-center">
            <span
              v-if="lead !== null"
              class="badge"
              :class="lead >= 0 ? 'bg-green-lt text-green' : 'bg-red-lt text-red'"
            >
              {{ lead >= 0 ? 'Випередження' : 'Відставання' }}: {{ fmtNumber(lead, 1) }} п.п.
            </span>
            <SegmentedControl v-model="bench" :options="benchOptions" aria-label="Бенчмарк" />
            <SegmentedControl v-model="period" :options="periodOptions" aria-label="Період" />
          </div>
        </div>
        <StateBlock
          :loading="history.loading.value"
          :error="history.error.value"
          :empty="!history.data.value?.portfolio.length"
          empty-text="Ще немає історії вартості — додайте операції."
          @retry="history.run()"
        >
          <div class="card-body">
            <ApexChart type="area" :series="chartSeries" :options="chartOptions" :height="300" />
          </div>
        </StateBlock>
      </div>
    </div>
    <div class="col-lg-4">
      <div class="card mb-3">
        <div class="card-header">
          <h3 class="card-title">Стан портфеля</h3>
          <span
            class="ms-auto badge"
            :class="
              breaches.length || (v && !v.complete)
                ? 'bg-yellow-lt text-yellow'
                : 'bg-green-lt text-green'
            "
            >{{ breaches.length || (v && !v.complete) ? 'потребує уваги' : 'добре' }}</span
          >
        </div>
        <div class="card-body">
          <div class="mb-3">
            <div class="d-flex justify-content-between align-items-center mb-1 small">
              <span>Диверсифікація</span
              ><span class="badge bg-green-lt text-green"
                >{{ v?.positions.length ?? 0 }} активів · {{ sectors.length }} секторів</span
              >
            </div>
            <div class="progress progress-sm">
              <div
                class="progress-bar bg-green"
                :style="{ width: `${Math.min(100, (v?.positions.length ?? 0) * 10)}%` }"
              />
            </div>
          </div>
          <div class="mb-3">
            <div class="d-flex justify-content-between align-items-center mb-1 small">
              <span>Концентрація (топ-3)</span
              ><span
                class="badge num"
                :class="top3 > 50 ? 'bg-yellow-lt text-yellow' : 'bg-green-lt text-green'"
                >{{ fmtPercent(top3, 1) }}</span
              >
            </div>
            <div class="progress progress-sm">
              <div
                class="progress-bar"
                :class="top3 > 50 ? 'bg-yellow' : 'bg-orange'"
                :style="{ width: `${Math.min(100, top3)}%` }"
              />
            </div>
          </div>
          <div>
            <div class="d-flex justify-content-between align-items-center mb-1 small">
              <span>Відповідність профілю</span
              ><span
                class="badge"
                :class="
                  maxWeight === null
                    ? 'bg-secondary-lt text-secondary'
                    : breaches.length
                      ? 'bg-red-lt text-red'
                      : 'bg-green-lt text-green'
                "
                >{{
                  maxWeight === null
                    ? 'профіль не заповнено'
                    : breaches.length
                      ? `ліміт ${fmtPercent(maxWeight, 0)} перевищено`
                      : `${profile?.label} ✓`
                }}</span
              >
            </div>
            <div class="progress progress-sm">
              <div
                class="progress-bar"
                :class="breaches.length ? 'bg-red' : 'bg-green'"
                :style="{ width: breaches.length ? '40%' : '90%' }"
              />
            </div>
          </div>
        </div>
      </div>
      <div class="card">
        <div class="card-header"><h3 class="card-title">Потребує уваги</h3></div>
        <div class="card-body d-flex flex-column gap-2">
          <div v-if="v && !v.complete" class="alert-row warn">
            <IconAlertTriangle :size="18" class="text-orange flex-shrink-0" />
            <div>Немає свіжої ціни для: {{ v.missing.join(', ') }} — оцінка неповна.</div>
          </div>
          <div v-for="p in breaches" :key="p.ticker" class="alert-row sofia">
            <IconSparkles :size="18" class="text-purple flex-shrink-0" />
            <div>
              <strong>Софія:</strong> вага {{ p.ticker }} сягнула {{ fmtPercent(p.weight, 1) }} — це
              вище ліміту {{ fmtPercent(maxWeight, 0) }} для вашого профілю.
              <button
                type="button"
                class="btn btn-link btn-sm p-0 align-baseline"
                @click="ui.openSofia(`Чому ${p.ticker} має таку вагу?`)"
              >
                Чому? →
              </button>
            </div>
          </div>
          <div v-if="recentSignals.length" class="alert-row info">
            <IconAlertTriangle :size="18" class="text-primary flex-shrink-0" />
            <div>
              <strong>Нові звіти по {{ recentSignals.length }} компаніях.</strong>
              {{ recentSignals.map((s) => s.ticker).join(', ') }} — погляди оновлено, є пропозиція
              змін.
              <RouterLink :to="{ name: 'portfolio', params: { tab: 'optimize' } }"
                >Переглянути →</RouterLink
              >
            </div>
          </div>
          <div
            v-if="v?.complete && !breaches.length && !recentSignals.length"
            class="alert-row good"
          >
            <IconCircleCheck :size="18" class="text-green flex-shrink-0" />
            <div>Наразі все гаразд: ціни свіжі, ліміти дотримано, нових звітів немає.</div>
          </div>
        </div>
      </div>
    </div>
  </div>

  <div class="row row-cards">
    <div class="col-lg-4">
      <div class="card h-100">
        <div class="card-header"><h3 class="card-title">Структура активів</h3></div>
        <div class="card-body">
          <ApexChart
            v-if="sectors.length"
            type="donut"
            :series="donutSeries"
            :options="donutOptions"
            :height="260"
          />
          <p v-else class="text-secondary mb-0">немає даних</p>
          <ul class="list-unstyled small mt-2 mb-0">
            <li v-for="[s, w] in sectors" :key="s" class="d-flex justify-content-between">
              <span>{{ s }}</span
              ><span class="num">{{ fmtPercent(w, 1) }}</span>
            </li>
          </ul>
        </div>
      </div>
    </div>
    <div class="col-lg-4">
      <div class="card h-100">
        <div class="card-header">
          <h3 class="card-title">Стрес-тест</h3>
          <span class="ms-2 text-secondary small">ринок −20 %</span>
        </div>
        <div class="card-body">
          <div class="h2 text-red num mb-1">−{{ fmtMoney(stress.loss) }}</div>
          <p class="text-secondary small">
            Спрощена симуляція: усі позиції падають на 20 % разом із ринком; готівка не змінюється.
            Вартість після просадки ≈ {{ fmtMoney(stress.after) }}. Це не прогноз і не межа втрат.
          </p>
          <div class="d-flex justify-content-between small">
            <span>Рух за сьогодні</span
            ><span class="num">{{ fmtMoney(v ? Number(v.day_pnl) : null) }}</span>
          </div>
          <div class="d-flex justify-content-between small">
            <span>Готівка</span><span class="num">{{ fmtMoney(v ? Number(v.cash) : null) }}</span>
          </div>
        </div>
      </div>
    </div>
    <div class="col-lg-4">
      <div class="card h-100">
        <div class="card-header">
          <h3 class="card-title">Найближчі події</h3>
          <RouterLink :to="{ name: 'calendar' }" class="ms-auto small">Календар →</RouterLink>
        </div>
        <div class="table-responsive">
          <table class="table table-sm table-vcenter mb-0">
            <tbody>
              <tr v-for="e in events" :key="e.id">
                <td class="text-secondary text-nowrap">{{ fmtDate(e.date) }}</td>
                <td>
                  <RouterLink
                    v-if="e.ticker"
                    :to="{ name: 'company', params: { ticker: e.ticker } }"
                    ><strong>{{ e.ticker }}</strong></RouterLink
                  >
                  <span v-if="e.ticker"> · </span
                  >{{
                    e.kind === 'earnings'
                      ? 'звіт про прибутки'
                      : e.kind === 'dividend'
                        ? 'екс-дивідендна дата'
                        : e.title
                  }}
                </td>
                <td class="text-end">
                  <span
                    class="badge"
                    :class="
                      e.kind === 'macro'
                        ? e.impact === 'High'
                          ? 'bg-orange-lt text-orange'
                          : 'bg-secondary-lt text-secondary'
                        : 'bg-primary-lt text-primary'
                    "
                    >{{
                      e.kind === 'macro' ? (e.impact === 'High' ? 'важливо' : 'макро') : 'портфель'
                    }}</span
                  >
                </td>
              </tr>
              <tr v-if="!events.length">
                <td colspan="3" class="text-secondary">
                  <IconCalendarEvent :size="16" class="me-1" />подій найближчим часом немає
                </td>
              </tr>
            </tbody>
          </table>
        </div>
      </div>
    </div>
  </div>
</template>
