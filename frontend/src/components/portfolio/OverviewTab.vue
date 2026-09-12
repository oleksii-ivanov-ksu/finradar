<script setup lang="ts">
import { IconAlertTriangle, IconCircleCheck, IconSparkles } from '@tabler/icons-vue'
import { computed, onMounted, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'

import { analysisApi } from '@/api/analysis'
import { authApi } from '@/api/auth'
import { calendarApi, type CalendarEvent } from '@/api/calendar'
import { marketApi } from '@/api/market'
import { portfoliosApi } from '@/api/portfolios'
import type {
  NewsItem,
  SectorSnapshot,
  History,
  InvestmentView,
  Portfolio,
  ProfileVersion,
  Proposal,
  Valuation,
} from '@/api/types'
import ApexChart from '@/components/ApexChart.vue'
import AllocationBar from '@/components/AllocationBar.vue'
import KpiCard from '@/components/KpiCard.vue'
import NewsCard from '@/components/NewsCard.vue'
import SegmentedControl from '@/components/SegmentedControl.vue'
import StateBlock from '@/components/StateBlock.vue'
import { useAsync } from '@/composables/useAsync'
import { usePortfolioStore } from '@/stores/portfolio'
import { fmtDate, fmtDateShort, fmtMoney, fmtNumber, fmtPercent } from '@/utils/format'

const props = defineProps<{ portfolio: Portfolio }>()
const store = usePortfolioStore()
const { t, locale } = useI18n()
const bench = ref<'SPY' | 'QQQ'>('SPY')
const period = ref<'1m' | '1y' | '3y'>('1y')
const benchOptions = [
  { value: 'SPY', label: 'S&P 500' },
  { value: 'QQQ', label: 'NASDAQ 100' },
]
const periodOptions = computed(() => [
  { value: '1m', label: t('portfolio.chart.p1m') },
  { value: '1y', label: t('portfolio.chart.p1y') },
  { value: '3y', label: t('portfolio.chart.p3y') },
])

const valuation = useAsync<Valuation>(() => store.loadValuation(true) as Promise<Valuation>)
const history = useAsync<History>(() =>
  portfoliosApi.history(props.portfolio.id, period.value, bench.value),
)
const ytd = useAsync<History>(() => portfoliosApi.history(props.portfolio.id, 'ytd', 'SPY'))
const year = useAsync<History>(() => portfoliosApi.history(props.portfolio.id, '1y', 'SPY'))
const profile = ref<ProfileVersion | null>(null)
const proposal = ref<Proposal | null>(null)
/** Latest computed-but-not-accepted proposal: shown as a preview when nothing is active. */
const latestProposal = ref<Proposal | null>(null)
const signals = ref<InvestmentView[]>([])
const events = ref<CalendarEvent[]>([])
const relatedNews = ref<NewsItem[]>([])
const sectorMoves = ref<{ date: string | null; rows: SectorSnapshot[] }>({ date: null, rows: [] })

async function loadAll() {
  await Promise.all([valuation.run(), history.run(), ytd.run(), year.run()])
  try {
    profile.value = await authApi.profile()
  } catch {
    profile.value = null
  }
  proposal.value = props.portfolio.active_proposal_id
    ? await portfoliosApi.proposal(props.portfolio.id, props.portfolio.active_proposal_id)
    : null
  latestProposal.value = proposal.value
    ? null
    : ((await portfoliosApi.proposals(props.portfolio.id)).find((p) => p.status === 'ready') ??
      null)
  signals.value = await analysisApi.signals(store.asOfDate)
  try {
    sectorMoves.value = await marketApi.sectorSnapshot('sector', 1)
  } catch {
    sectorMoves.value = { date: null, rows: [] }
  }
  const today = new Date().toISOString().slice(0, 10)
  const tickers = (valuation.data.value?.positions ?? []).map((p) => p.ticker).join(',')
  try {
    relatedNews.value = tickers
      ? (await marketApi.newsFeed({ tickers, days: 7, limit: 4 })).results
      : []
  } catch {
    relatedNews.value = []
  }
  const all = await calendarApi.events({ from: today, tickers })
  events.value = [...all.filter((e) => e.ticker), ...all.filter((e) => !e.ticker)]
    .sort((a, b) => (a.date < b.date ? -1 : 1))
    .slice(0, 6)
}
onMounted(loadAll)
watch([bench, period], () => history.run())
watch(() => [props.portfolio.id, locale.value], loadAll)

const v = computed(() => valuation.data.value)
const dayPct = computed(() =>
  v.value
    ? (Number(v.value.day_pnl) /
        Math.max(Number(v.value.total_value) - Number(v.value.day_pnl), 1)) *
      100
    : null,
)
/** Realised risk from the last year of daily values: volatility, return/risk, beta. */
const realised = computed(() => {
  const h = year.data.value
  if (!h || h.portfolio.length < 60) return null
  const byDate = new Map(h.benchmark.series.map((x) => [x.date, x.pct]))
  const rp: number[] = []
  const rb: number[] = []
  for (let i = 1; i < h.portfolio.length; i++) {
    const a = h.portfolio[i - 1]
    const b = h.portfolio[i]
    const ba = byDate.get(a.date)
    const bb = byDate.get(b.date)
    if (ba === undefined || bb === undefined || a.pct === undefined || b.pct === undefined) continue
    rp.push((100 + b.pct) / (100 + a.pct) - 1)
    rb.push((100 + bb) / (100 + ba) - 1)
  }
  if (rp.length < 40) return null
  const mean = (x: number[]) => x.reduce((s, v) => s + v, 0) / x.length
  const mp = mean(rp)
  const mb = mean(rb)
  const varP = mean(rp.map((x) => (x - mp) ** 2))
  const varB = mean(rb.map((x) => (x - mb) ** 2))
  const cov = mean(rp.map((x, i) => (x - mp) * (rb[i] - mb)))
  const vol = Math.sqrt(varP * 252) * 100
  const annual = mp * 252 * 100
  return {
    vol,
    annual,
    returnPerRisk: vol > 0 ? annual / vol : null,
    beta: varB > 0 ? cov / varB : null,
  }
})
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
const top3 = computed(() =>
  (v.value?.positions ?? [])
    .map((p) => p.weight ?? 0)
    .sort((a, b) => b - a)
    .slice(0, 3)
    .reduce((s, x) => s + x, 0),
)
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
const healthy = computed(() => !breaches.value.length && (v.value?.complete ?? true))
const stress = computed(() => {
  const mv = Number(v.value?.market_value ?? 0)
  return {
    loss: mv * 0.2,
    pct:
      v.value && Number(v.value.total_value) ? ((mv * 0.2) / Number(v.value.total_value)) * 100 : 0,
    after: Number(v.value?.total_value ?? 0) - mv * 0.2,
  }
})
const cls = (x: number | null | undefined) =>
  x == null ? 'flat' : x > 0.005 ? 'up' : x < -0.005 ? 'down' : 'flat'

const chartSeries = computed(() => [
  {
    name: t('portfolio.chart.portfolio'),
    data: (history.data.value?.portfolio ?? []).map((p) => [
      new Date(p.date).getTime(),
      p.pct ?? 0,
    ]),
  },
  {
    name: bench.value === 'QQQ' ? 'NASDAQ 100' : 'S&P 500',
    data: (history.data.value?.benchmark.series ?? []).map((p) => [
      new Date(p.date).getTime(),
      p.pct ?? 0,
    ]),
  },
])
const chartOptions = computed(() => ({
  colors: ['#206bc4', '#667382'],
  stroke: { width: [2.2, 1.6], curve: 'straight', dashArray: [0, 4] },
  fill: {
    type: ['gradient', 'solid'],
    gradient: { opacityFrom: 0.18, opacityTo: 0 },
    opacity: [1, 0],
  },
  xaxis: {
    type: 'datetime',
    labels: { show: false },
    axisBorder: { show: false },
    axisTicks: { show: false },
  },
  yaxis: { labels: { formatter: (x: number) => `${x.toFixed(0)}%`, style: { colors: '#667382' } } },
  tooltip: { x: { format: 'dd.MM.yyyy' }, y: { formatter: (x: number) => fmtPercent(x, 1, true) } },
  legend: { position: 'top', horizontalAlign: 'left', markers: { radius: 2 } },
}))
const heldSectors = computed(() => new Set(sectors.value.map(([name]) => name)))
const sectorBars = computed(() =>
  [...sectorMoves.value.rows]
    .filter((r) => r.average_change != null)
    .sort((a, b) => (b.average_change ?? 0) - (a.average_change ?? 0)),
)
const sectorBarSeries = computed(() => [
  {
    name: t('portfolio.sectorMoves.dayChange'),
    data: sectorBars.value.map((r) => Math.round((r.average_change ?? 0) * 100) / 100),
  },
])
const sectorBarOptions = computed(() => ({
  chart: { type: 'bar', toolbar: { show: false }, fontFamily: 'inherit' },
  plotOptions: { bar: { horizontal: true, barHeight: '62%', borderRadius: 3, distributed: true } },
  colors: sectorBars.value.map((r) =>
    heldSectors.value.has(r.name)
      ? (r.average_change ?? 0) >= 0
        ? '#2fb344'
        : '#d63939'
      : '#c9d3df',
  ),
  legend: { show: false },
  dataLabels: { enabled: false },
  xaxis: {
    categories: sectorBars.value.map((r) => r.name),
    labels: { formatter: (v: number) => `${v}%`, style: { fontSize: '11px' } },
  },
  yaxis: { labels: { style: { fontSize: '11px' } } },
  tooltip: { y: { formatter: (v: number) => fmtPercent(v, 2, true) } },
  grid: { borderColor: '#eef1f5' },
}))
/** Structure of the whole portfolio: sectors plus the cash slice. */
const cashShare = computed(() =>
  v.value && Number(v.value.total_value)
    ? (Number(v.value.cash) / Number(v.value.total_value)) * 100
    : 0,
)
const donutSeries = computed(() => [
  ...sectors.value.map(([, w]) => Math.round(w * 10) / 10),
  ...(cashShare.value >= 0.05 ? [Math.round(cashShare.value * 10) / 10] : []),
])
const donutOptions = computed(() => ({
  labels: [
    ...sectors.value.map(([s]) => s),
    ...(cashShare.value >= 0.05 ? [t('portfolio.kpi.cash')] : []),
  ],
  colors: [
    ...[
      '#206bc4',
      '#4299e1',
      '#0ca678',
      '#f59f00',
      '#ae3ec9',
      '#667382',
      '#f76707',
      '#2fb344',
    ].slice(0, sectors.value.length),
    ...(cashShare.value >= 0.05 ? ['#b0b8c4'] : []),
  ],
  legend: { position: 'bottom', fontSize: '12px' },
  plotOptions: { pie: { donut: { size: '72%' } } },
  stroke: { width: 2, colors: ['#fff'] },
  tooltip: { y: { formatter: (x: number) => fmtPercent(x, 1) } },
}))
</script>

<template>
  <div class="grid g-4">
    <KpiCard
      :label="t('portfolio.kpi.value')"
      :value="fmtMoney(v ? Number(v.total_value) : null)"
      :trend="cls(dayPct)"
      :trend-text="
        dayPct == null
          ? undefined
          : `${fmtPercent(dayPct, 1, true)} ${t('portfolio.kpi.todaySuffix')}`
      "
    >
      <template #note
        ><span v-if="v"
          >{{ t('portfolio.kpi.pnl') }}
          <b :class="cls(Number(v.pnl))"
            >{{ Number(v.pnl) >= 0 ? '+' : '' }}{{ fmtMoney(Number(v.pnl)) }} ({{
              fmtPercent(v.pnl_pct, 1, true)
            }})</b
          ></span
        ></template
      >
      <AllocationBar
        v-if="v"
        class="mt8"
        compact
        :invested="Number(v.market_value)"
        :cash="Number(v.cash)"
        :invested-label="t('portfolio.kpi.inPositions')"
        :cash-label="t('portfolio.kpi.cash')"
        :min-cash-pct="profile ? Number(profile.min_cash_weight) * 100 : null"
        :min-cash-label="t('portfolio.kpi.minCash')"
      />
    </KpiCard>
    <KpiCard
      :label="t('portfolio.kpi.ytd')"
      :value="fmtPercent(ytdPortfolio, 1, true)"
      :value-class="cls(ytdPortfolio)"
      :trend="ytdPortfolio !== null && ytdBench !== null ? cls(ytdPortfolio - ytdBench) : 'flat'"
      :trend-text="
        ytdPortfolio !== null && ytdBench !== null
          ? `${t('portfolio.kpi.vsSp')} ${ytdPortfolio - ytdBench >= 0 ? '+' : ''}${fmtNumber(ytdPortfolio - ytdBench, 1)} ${t('common.pp')}`
          : undefined
      "
      :note="`${t('portfolio.kpi.benchmark')}: ${fmtPercent(ytdBench, 1, true)} YTD`"
    />
    <KpiCard
      :label="t('portfolio.kpi.expected')"
      :value="
        proposal?.metrics.expected_return_target_pct != null
          ? fmtPercent(proposal.metrics.expected_return_target_pct, 1)
          : latestProposal?.metrics.expected_return_target_pct != null
            ? fmtPercent(latestProposal.metrics.expected_return_target_pct, 1)
            : realised
              ? fmtPercent(realised.annual, 1, true)
              : t('common.noData')
      "
      :unit="proposal || latestProposal || realised ? t('portfolio.kpi.annual') : undefined"
      :badge="
        proposal || latestProposal ? t('portfolio.kpi.byReports') : t('portfolio.kpi.realised')
      "
      :badge-class="proposal || latestProposal ? 'b-purple' : 'b-gray'"
      :note="
        proposal
          ? t('common.modelEstimate')
          : latestProposal
            ? t('portfolio.kpi.expectedPreview')
            : realised
              ? t('portfolio.kpi.expectedRealised')
              : t('portfolio.kpi.expectedNote')
      "
    />
    <KpiCard
      :label="t('portfolio.kpi.risk')"
      :value="
        proposal?.metrics.volatility_target_pct != null
          ? fmtPercent(proposal.metrics.volatility_target_pct, 1)
          : realised
            ? fmtPercent(realised.vol, 1)
            : t('common.noData')
      "
      :unit="proposal || realised ? t('portfolio.kpi.volatility') : undefined"
      :badge="profile?.label"
      badge-class="b-azure"
    >
      <template #note
        ><span v-if="proposal?.metrics.return_per_risk_target != null"
          >{{ t('portfolio.kpi.returnPerRisk') }}
          <b>{{ fmtNumber(proposal.metrics.return_per_risk_target, 2) }}</b
          ><template v-if="realised?.beta != null">
            · {{ t('portfolio.kpi.marketSensitivity') }}
            <b>{{ fmtNumber(realised.beta, 2) }}</b></template
          ></span
        ><span v-else-if="realised"
          >{{ t('portfolio.kpi.returnPerRisk') }}
          <b>{{ realised.returnPerRisk != null ? fmtNumber(realised.returnPerRisk, 2) : '—' }}</b>
          · {{ t('portfolio.kpi.marketSensitivity') }}
          <b>{{ realised.beta != null ? fmtNumber(realised.beta, 2) : '—' }}</b></span
        ><span v-else>{{ t('portfolio.kpi.riskNote') }}</span></template
      >
    </KpiCard>
  </div>

  <div class="grid g-83 mt16">
    <div class="card">
      <div class="card-h">
        <div class="card-title">{{ t('portfolio.chart.title') }}</div>
        <div class="row">
          <SegmentedControl v-model="bench" :options="benchOptions" /><SegmentedControl
            v-model="period"
            :options="periodOptions"
          />
        </div>
      </div>
      <StateBlock
        :loading="history.loading.value"
        :error="history.error.value"
        :empty="!history.data.value?.portfolio.length"
        :empty-text="t('portfolio.chart.empty')"
        @retry="history.run()"
      >
        <div class="card-b">
          <div class="row-sb sm">
            <span class="mut">{{ t('portfolio.chart.subtitle') }}</span
            ><span v-if="lead !== null" class="trend" :class="cls(lead)"
              >{{ lead >= 0 ? t('portfolio.chart.lead') : t('portfolio.chart.lag') }}:
              {{ lead >= 0 ? '+' : '' }}{{ fmtNumber(lead, 1) }} {{ t('common.pp') }}</span
            >
          </div>
          <div class="chart-box">
            <ApexChart type="area" :series="chartSeries" :options="chartOptions" :height="290" />
          </div>
        </div>
      </StateBlock>
    </div>
    <div class="grid" style="grid-template-columns: 1fr; gap: 16px; align-content: start">
      <div class="card">
        <div class="card-h">
          <div class="card-title">{{ t('portfolio.health.title') }}</div>
          <span class="badge" :class="healthy ? 'b-green' : 'b-yellow'"
            ><span class="status-dot" :class="healthy ? 'sd-g' : 'sd-y'"></span
            >{{ healthy ? t('portfolio.health.good') : t('portfolio.health.attention') }}</span
          >
        </div>
        <div class="card-b">
          <div class="row-sb sm">
            <span>{{ t('portfolio.health.diversification') }}</span
            ><span class="badge b-green"
              >{{ v?.positions.length ?? 0 }} {{ t('portfolio.health.assets') }} ·
              {{ sectors.length }} {{ t('portfolio.health.sectors') }}</span
            >
          </div>
          <div class="progress mt4">
            <i
              :style="{
                width: `${Math.min(100, (v?.positions.length ?? 0) * 10)}%`,
                background: 'var(--green)',
              }"
            ></i>
          </div>
          <div class="row-sb sm mt12">
            <span>{{ t('portfolio.health.concentration') }}</span
            ><span class="badge" :class="top3 > 50 ? 'b-yellow' : 'b-green'">{{
              fmtPercent(top3, 1)
            }}</span>
          </div>
          <div class="progress mt4">
            <i
              :style="{
                width: `${Math.min(100, top3)}%`,
                background: top3 > 50 ? 'var(--yellow)' : 'var(--green)',
              }"
            ></i>
          </div>
          <div class="row-sb sm mt12">
            <span>{{ t('portfolio.health.profileFit') }}</span
            ><span
              class="badge"
              :class="maxWeight === null ? 'b-gray' : breaches.length ? 'b-red' : 'b-green'"
              >{{
                maxWeight === null
                  ? t('portfolio.health.notFilled')
                  : breaches.length
                    ? t('portfolio.health.limitExceeded', { limit: fmtPercent(maxWeight, 0) })
                    : `${profile?.label} ✓`
              }}</span
            >
          </div>
          <div class="progress mt4">
            <i
              :style="{
                width: breaches.length ? '40%' : '90%',
                background: breaches.length ? 'var(--red)' : 'var(--green)',
              }"
            ></i>
          </div>
        </div>
      </div>
      <div class="card">
        <div class="card-h">
          <div class="card-title">{{ t('portfolio.attention.title') }}</div>
        </div>
        <div class="card-b" style="display: flex; flex-direction: column; gap: 10px">
          <div v-if="v && !v.complete" class="alert warn">
            <IconAlertTriangle class="ic" :size="18" />
            <div class="sm">
              {{ t('portfolio.attention.missingPrice', { tickers: v.missing.join(', ') }) }}
            </div>
          </div>
          <div v-if="recentSignals.length" class="alert warn">
            <IconAlertTriangle class="ic" :size="18" />
            <div class="sm">
              <b>{{ t('portfolio.attention.newReports', { n: recentSignals.length }) }}</b>
              {{
                t('portfolio.attention.newReportsText', {
                  tickers: recentSignals.map((s) => s.ticker).join(', '),
                })
              }}
              <RouterLink :to="{ name: 'portfolio', params: { tab: 'optimize' } }">{{
                t('portfolio.attention.review')
              }}</RouterLink>
            </div>
          </div>
          <div v-for="p in breaches" :key="p.ticker" class="alert">
            <IconSparkles class="ic" :size="18" />
            <div class="sm">
              <b>{{ t('sofia.name') }}:</b>
              {{
                t('portfolio.attention.sofiaWeight', {
                  ticker: p.ticker,
                  weight: fmtPercent(p.weight, 1),
                  limit: fmtPercent(maxWeight, 0),
                })
              }}
              <RouterLink
                :to="{ name: 'sofia', query: { q: t('sofia.q.weight', { ticker: p.ticker }) } }"
                >{{ t('portfolio.attention.why') }}</RouterLink
              >
            </div>
          </div>
          <div v-if="healthy && !recentSignals.length" class="alert good">
            <IconCircleCheck class="ic" :size="18" />
            <div class="sm">{{ t('portfolio.attention.allGood') }}</div>
          </div>
        </div>
      </div>
    </div>
  </div>

  <div class="grid g-3 mt16">
    <div class="card">
      <div class="card-h">
        <div class="card-title">{{ t('portfolio.sectorMoves.title') }}</div>
        <span class="xs mut">{{
          sectorMoves.date
            ? t('portfolio.sectorMoves.asOf', { date: fmtDate(sectorMoves.date) })
            : ''
        }}</span>
      </div>
      <div class="card-b">
        <div class="chart-box">
          <ApexChart
            v-if="sectorBars.length"
            type="bar"
            :series="sectorBarSeries"
            :options="sectorBarOptions"
            :height="270"
          />
          <div v-else class="empty">{{ t('common.noData') }}</div>
        </div>
        <div class="xs mut mt4">{{ t('portfolio.sectorMoves.note') }}</div>
      </div>
    </div>
    <div class="card">
      <div class="card-h">
        <div class="card-title">{{ t('portfolio.sectors') }}</div>
      </div>
      <div class="card-b">
        <div class="chart-box">
          <ApexChart
            v-if="donutSeries.length"
            type="donut"
            :series="donutSeries"
            :options="donutOptions"
            :height="270"
          />
          <div v-else class="empty">{{ t('common.noData') }}</div>
        </div>
      </div>
    </div>
    <div class="card">
      <div class="card-h">
        <div class="card-title">{{ t('portfolio.stress.title') }}</div>
        <span class="xs mut">{{ t('portfolio.stress.market') }}</span>
      </div>
      <div class="card-b">
        <div class="kpi-row">
          <span class="kpi-val down">−{{ fmtMoney(stress.loss) }}</span
          ><span class="mut sm">−{{ fmtPercent(stress.pct, 1) }}</span>
        </div>
        <div class="kpi-note">
          {{ t('portfolio.stress.note', { value: fmtMoney(stress.after) }) }}
        </div>
        <hr class="hr" />
        <div class="row-sb sm">
          <span class="mut">{{ t('portfolio.stress.dayMove') }}</span
          ><b :class="cls(v ? Number(v.day_pnl) : null)"
            >{{ v && Number(v.day_pnl) >= 0 ? '+' : ''
            }}{{ fmtMoney(v ? Number(v.day_pnl) : null) }}</b
          >
        </div>
        <div class="row-sb sm mt8">
          <span class="mut">{{ t('portfolio.stress.cash') }}</span
          ><b>{{ fmtMoney(v ? Number(v.cash) : null) }}</b>
        </div>
        <div class="row-sb sm mt8">
          <span class="mut">{{ t('portfolio.stress.invested') }}</span
          ><b>{{ fmtMoney(v ? Number(v.market_value) : null) }}</b>
        </div>
        <div class="row-sb sm mt8">
          <span class="mut">{{ t('portfolio.stress.positions') }}</span
          ><b>{{ v?.positions.length ?? 0 }}</b>
        </div>
      </div>
    </div>
  </div>

  <div class="grid g-83 mt16">
    <div class="card">
      <div class="card-h">
        <div class="card-title">{{ t('news.related') }}</div>
        <RouterLink :to="{ name: 'news', query: { scope: 'portfolio' } }" class="sm">{{
          t('news.allRelated')
        }}</RouterLink>
      </div>
      <div v-if="relatedNews.length" class="card-b news-grid">
        <NewsCard v-for="n in relatedNews" :key="n.url" :item="n" show-ticker />
      </div>
      <div v-else class="card-b">
        <div class="empty">{{ t('news.noneRelated') }}</div>
      </div>
      <div class="card-f">{{ t('news.relatedFooter') }}</div>
    </div>
    <div class="card">
      <div class="card-h">
        <div class="card-title">{{ t('portfolio.events.title') }}</div>
        <RouterLink :to="{ name: 'calendar' }" class="sm">{{
          t('portfolio.events.calendar')
        }}</RouterLink>
      </div>
      <div class="card-b" style="padding: 0">
        <table class="tbl">
          <tr
            v-for="e in events"
            :key="e.id"
            :class="{ rowlink: !!e.ticker }"
            @click="e.ticker && $router.push({ name: 'company', params: { ticker: e.ticker } })"
          >
            <td class="sm">{{ fmtDateShort(e.date) }}</td>
            <td>
              <b v-if="e.ticker">{{ e.ticker }}</b
              ><span v-if="e.ticker"> · </span
              >{{
                e.kind === 'earnings'
                  ? t('portfolio.events.earnings')
                  : e.kind === 'dividend'
                    ? t('portfolio.events.exDiv')
                    : e.title
              }}
            </td>
            <td>
              <span
                class="badge"
                :class="
                  e.kind === 'macro' ? (e.impact === 'High' ? 'b-orange' : 'b-gray') : 'b-azure'
                "
                >{{
                  e.kind === 'macro'
                    ? e.impact === 'High'
                      ? t('common.important')
                      : t('common.macro')
                    : t('common.portfolio')
                }}</span
              >
            </td>
          </tr>
          <tr v-if="!events.length">
            <td colspan="3" class="mut sm">{{ t('portfolio.events.none') }}</td>
          </tr>
        </table>
      </div>
    </div>
  </div>
</template>
