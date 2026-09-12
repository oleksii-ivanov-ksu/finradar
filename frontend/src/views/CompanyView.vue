<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { useRoute, useRouter } from 'vue-router'

import { analysisApi } from '@/api/analysis'
import { marketApi } from '@/api/market'
import { track } from '@/api/research'
import type {
  Filing,
  FundamentalRecord,
  InstrumentDetail,
  InvestmentView,
  InvestmentViewDetail,
  AnalystEstimate,
  AnalystConsensus,
  FinancialMetricRecord,
  InsiderStat,
  InsiderTrade,
  MetricsSnapshot,
  NewsItem,
  RevenueSegment,
} from '@/api/types'
import ApexChart from '@/components/ApexChart.vue'
import InsidersTab from '@/components/company/InsidersTab.vue'
import KeyFiguresCard from '@/components/company/KeyFiguresCard.vue'
import MetricsHistory from '@/components/company/MetricsHistory.vue'
import NewsTab from '@/components/company/NewsTab.vue'
import SegmentsTab from '@/components/company/SegmentsTab.vue'
import EvidenceQuote from '@/components/EvidenceQuote.vue'
import KpiCard from '@/components/KpiCard.vue'
import PageHeader from '@/components/PageHeader.vue'
import ScrollTable from '@/components/ScrollTable.vue'
import SentimentBadge from '@/components/SentimentBadge.vue'
import StateBlock from '@/components/StateBlock.vue'
import InfoTip from '@/components/InfoTip.vue'
import SegmentedControl from '@/components/SegmentedControl.vue'
import SubNav from '@/components/SubNav.vue'
import TradingViewChart from '@/components/TradingViewChart.vue'
import ViewBadge from '@/components/ViewBadge.vue'
import { useAsync } from '@/composables/useAsync'
import { useChunked } from '@/composables/usePagedList'
import { usePortfolioStore } from '@/stores/portfolio'
import { useUiStore } from '@/stores/ui'
import {
  fmtBps,
  fmtDate,
  fmtDateShort,
  fmtMoney,
  fmtNumber,
  fmtPercent,
  noData,
} from '@/utils/format'

const route = useRoute()
const router = useRouter()
const store = usePortfolioStore()
const ui = useUiStore()
const { t, locale } = useI18n()
const TABS = computed(() =>
  ['overview', 'reports', 'financials', 'segments', 'insiders', 'news', 'analysts'].map((v) => ({
    value: v,
    label: t(`company.tabs.${v}`),
  })),
)
const tab = ref('overview')
const search = ref('')
const ticker = computed(() => String(route.params.ticker ?? '').toUpperCase())
const instrument = useAsync<InstrumentDetail>(() => marketApi.instrument(ticker.value))
const views = ref<InvestmentView[]>([])
/** The full signal history scrolls inside a viewport-bound box, 30 rows a chunk. */
const viewsChunked = useChunked(() => views.value, 30)
const filings = ref<Filing[]>([])
const fundamentals = ref<FundamentalRecord[]>([])
const estimates = ref<AnalystEstimate[]>([])
const consensus = ref<AnalystConsensus | null>(null)
const metrics = ref<{ snapshot: MetricsSnapshot | null; history: FinancialMetricRecord[] } | null>(
  null,
)
const segments = ref<RevenueSegment[] | null>(null)
const insiders = ref<{ trades: InsiderTrade[]; stats: InsiderStat[] } | null>(null)
const news = ref<NewsItem[] | null>(null)
async function loadTabData(which: string, attempt = 0) {
  const symbol = ticker.value
  if (!symbol) return
  try {
    if (['financials', 'overview', 'analysts'].includes(which) && metrics.value === null)
      metrics.value = await marketApi.metrics(symbol)
    if (which === 'segments' && segments.value === null)
      segments.value = await marketApi.segments(symbol)
    if (which === 'insiders' && insiders.value === null)
      insiders.value = await marketApi.insiders(symbol)
    if (which === 'news' && news.value === null) news.value = await marketApi.news(symbol)
  } catch {
    // transient failure (e.g. backend reloading): retry once before showing the empty state
    if (attempt < 2) window.setTimeout(() => loadTabData(which, attempt + 1), 2500)
  }
}
watch(tab, (v) => loadTabData(v))
const estPeriod = ref<'quarter' | 'annual'>('quarter')
const latestDetail = ref<InvestmentViewDetail | null>(null)
const expanded = ref<string | null>(null)
const details = ref<Record<string, InvestmentViewDetail>>({})
const generating = ref(false)
async function load() {
  if (!ticker.value) return
  latestDetail.value = null
  metrics.value = null
  segments.value = null
  insiders.value = null
  news.value = null
  await instrument.run()
  loadTabData(tab.value)
  if (!instrument.data.value) return
  ;[views.value, filings.value, fundamentals.value, estimates.value, consensus.value] =
    await Promise.all([
      analysisApi.instrumentViews(ticker.value, store.asOfDate),
      marketApi.filings(ticker.value),
      marketApi.fundamentals(ticker.value),
      marketApi.estimates(ticker.value, estPeriod.value),
      marketApi.consensus(ticker.value),
    ])
  if (views.value[0]) latestDetail.value = await analysisApi.view(views.value[0].id)
  await store.loadValuation()
}
onMounted(load)
watch([ticker, locale], load)
watch(estPeriod, async () => {
  estimates.value = await marketApi.estimates(ticker.value, estPeriod.value)
})
/** Sell-side consensus buckets: buy = strong buy + buy, sell = sell + strong sell. */
const buckets = computed(() => {
  const c = consensus.value
  if (!c || !c.total) return null
  const buy = c.strong_buy + c.buy
  const sell = c.sell + c.strong_sell
  const pct = (n: number) => (n / c.total) * 100
  const verdict: 'buy' | 'sell' | 'hold' =
    buy > c.total / 2 ? 'buy' : sell > c.total / 2 ? 'sell' : 'hold'
  return { buy, hold: c.hold, sell, total: c.total, pct, verdict }
})
const ratingSeries = computed(() => {
  const h = consensus.value?.rating_history ?? []
  return [
    { name: t('company.buy'), data: h.map((r) => r.strong_buy + r.buy) },
    { name: t('company.holdWord'), data: h.map((r) => r.hold) },
    { name: t('company.sellWord'), data: h.map((r) => r.sell + r.strong_sell) },
  ]
})
const ratingOptions = computed(() => ({
  chart: { type: 'bar', stacked: true, toolbar: { show: false }, fontFamily: 'inherit' },
  colors: ['#2fb344', '#f59f00', '#d63939'],
  plotOptions: { bar: { columnWidth: '55%', borderRadius: 3 } },
  xaxis: {
    categories: (consensus.value?.rating_history ?? []).map((r) => fmtDateShort(r.date)),
    labels: { style: { fontSize: '11px' } },
  },
  yaxis: { labels: { style: { fontSize: '11px' } } },
  legend: { position: 'top', fontSize: '12px' },
  dataLabels: { enabled: false },
  grid: { borderColor: '#eef1f5' },
}))
const actionCls: Record<string, string> = {
  upgrade: 'b-green',
  downgrade: 'b-red',
  initiate: 'b-azure',
  initialise: 'b-azure',
  initialize: 'b-azure',
  maintain: 'b-gray',
  reiterate: 'b-gray',
}
const quote = computed(() => instrument.data.value?.quote ?? null)
const quoteTime = computed(() => {
  const iso = quote.value?.quote_at
  if (!iso) return ''
  return (
    new Intl.DateTimeFormat(locale.value === 'uk' ? 'uk-UA' : 'en-US', {
      month: '2-digit',
      day: '2-digit',
      hour: '2-digit',
      minute: '2-digit',
      timeZone: 'America/New_York',
      hour12: false,
    }).format(new Date(iso)) + ' ET'
  )
})
const PERF_KEYS = ['1D', '5D', '1M', '3M', '6M', 'YTD', '1Y', '3Y', '5Y'] as const
const performance = computed(() => {
  const perf = instrument.data.value?.performance ?? {}
  return PERF_KEYS.map((k) => ({ key: k, value: perf[k] as number | null | undefined }))
})
const sectorCtx = computed(() => instrument.data.value?.sector_context ?? null)
const scores = computed(() => {
  const sc = metrics.value?.snapshot?.scores
  if (!sc || sc.altmanZScore == null) return null
  return {
    altman: Number(sc.altmanZScore),
    piotroski: Number(sc.piotroskiScore ?? 0),
    workingCapital: Number(sc.workingCapital ?? 0),
    retainedEarnings: Number(sc.retainedEarnings ?? 0),
    totalLiabilities: Number(sc.totalLiabilities ?? 0),
  }
})
const dcf = computed(() => {
  const d = metrics.value?.snapshot?.dcf
  return d && d.dcf != null
    ? { value: Number(d.dcf), price: Number(d.price ?? 0), date: String(d.date ?? '') }
    : null
})
const rating = computed(() => {
  const r = metrics.value?.snapshot?.rating
  return r && r.rating ? r : null
})
const RATING_KEYS = [
  'discountedCashFlowScore',
  'returnOnEquityScore',
  'returnOnAssetsScore',
  'debtToEquityScore',
  'priceToEarningsScore',
  'priceToBookScore',
]
const facts = computed(() => metrics.value?.snapshot ?? null)
const heldTickers = computed(() => new Set((store.valuation?.positions ?? []).map((p) => p.ticker)))
const lastActual = computed(() => {
  const q = quarters.value[0]
  return q
    ? {
        period: q.period_end,
        eps: Number(q.values.epsDiluted ?? q.values.eps ?? 0),
        revenue: Number(q.values.revenue ?? 0),
      }
    : null
})
const held = computed(() =>
  (store.valuation?.positions ?? []).find((p) => p.ticker === ticker.value),
)
const profile = computed(
  () =>
    (instrument.data.value?.profile ?? {}) as Record<string, string | number | null | undefined>,
)
const exchangeCode = computed(() => {
  const ex = instrument.data.value?.exchange ?? ''
  return ex.startsWith('NASDAQ') ? 'NASDAQ' : ex.startsWith('NYSE') ? 'NYSE' : ex || 'NASDAQ'
})
const latest = computed(() => views.value[0] ?? null)
const timelineSeries = computed(() => [
  {
    name: `View, ${t('common.bps')}`,
    data: [...views.value]
      .slice(0, 8)
      .reverse()
      .map((v) => v.view_bps),
  },
])
const timelineOptions = computed(() => ({
  colors: ['#206bc4'],
  plotOptions: {
    bar: {
      columnWidth: '50%',
      borderRadius: 3,
      colors: { ranges: [{ from: -500, to: 0, color: '#d63939' }] },
    },
  },
  xaxis: {
    categories: [...views.value]
      .slice(0, 8)
      .reverse()
      .map((v) => `${v.filing_type} ${fmtDate(v.filing_date)}`),
    labels: { style: { colors: '#667382', fontSize: '10.5px' } },
  },
  yaxis: { labels: { formatter: (x: number) => x.toFixed(0), style: { colors: '#667382' } } },
}))
const quarters = computed(() =>
  [...fundamentals.value]
    .filter((f) => f.period_end)
    .sort((a, b) => (a.period_end! < b.period_end! ? -1 : 1))
    .slice(-8),
)
const finSeries = computed(() => [
  {
    name: t('company.revenue'),
    type: 'column',
    data: quarters.value.map((q) => Math.round((Number(q.values.revenue ?? 0) / 1e9) * 100) / 100),
  },
  {
    name: t('company.eps'),
    type: 'line',
    data: quarters.value.map((q) => Number(q.values.epsDiluted ?? q.values.eps ?? 0)),
  },
])
const finOptions = computed(() => ({
  colors: ['#206bc4', '#f59f00'],
  stroke: { width: [0, 2.4] },
  plotOptions: { bar: { columnWidth: '48%', borderRadius: 3 } },
  xaxis: {
    categories: quarters.value.map((q) => `${q.fiscal_period} ${q.fiscal_year}`),
    labels: { style: { colors: '#667382', fontSize: '11px' } },
  },
  yaxis: [
    { labels: { formatter: (x: number) => x.toFixed(0), style: { colors: '#667382' } } },
    {
      opposite: true,
      labels: { formatter: (x: number) => x.toFixed(2), style: { colors: '#667382' } },
    },
  ],
  legend: { position: 'top', horizontalAlign: 'left', markers: { radius: 2 } },
}))
async function toggle(v: InvestmentView) {
  expanded.value = expanded.value === v.id ? null : v.id
  if (expanded.value)
    track('evidence.opened', { ticker: ticker.value, view_id: v.id, place: 'company' })
  if (!details.value[v.id]) details.value[v.id] = await analysisApi.view(v.id)
}
async function generate() {
  generating.value = true
  try {
    const r = await analysisApi.generate(ticker.value)
    ui.toast(r.status === 'ready' ? t('company.toastReady') : t('company.toastQueued'), 'info')
  } finally {
    generating.value = false
  }
}
function go() {
  if (search.value.trim())
    router.push({ name: 'company', params: { ticker: search.value.trim().toUpperCase() } })
}
const q = (k: string) => latestDetail.value?.quant?.[k] as number | null | undefined
</script>

<template>
  <div v-if="!ticker" class="card">
    <div class="card-h">
      <div class="card-title">{{ t('company.title') }}</div>
    </div>
    <div class="card-b">
      <form class="search" style="max-width: 420px" @submit.prevent="go">
        <input
          v-model="search"
          :placeholder="t('company.enterTicker')"
          :aria-label="t('company.enterTicker')"
        /><button class="btn btn-primary btn-sm" type="submit">{{ t('company.openBtn') }}</button>
      </form>
      <div class="sm mut mt8">
        {{ t('company.orScreener') }}
        <RouterLink :to="{ name: 'screener' }">{{ t('company.screener') }}</RouterLink
        >.
      </div>
    </div>
  </div>

  <StateBlock
    v-else
    :loading="instrument.loading.value"
    :error="instrument.error.value"
    :empty="!instrument.data.value"
    :empty-text="t('company.notFound')"
    @retry="load"
  >
    <PageHeader
      :pretitle="`${instrument.data.value?.sector || t('company.sectorUnknown')} · ${instrument.data.value?.industry || ''}${held ? ` · ${t('company.inPortfolio', { w: fmtPercent(held.weight, 1) })}` : ''}`"
      :title="instrument.data.value?.name ?? ''"
    >
      <template #title
        >{{ instrument.data.value?.name }}
        <span class="mut" style="font-weight: 400">{{ ticker }}</span></template
      >
      <template #actions>
        <template v-if="quote?.price">
          <span class="kpi-val">{{ fmtMoney(Number(quote.price), 2) }}</span>
          <span
            v-if="quote.change_pct != null"
            class="trend"
            :class="quote.change_pct >= 0 ? 'up' : 'down'"
            >{{ fmtPercent(quote.change_pct, 2, true) }}</span
          >
          <span class="xs mut"
            >{{ t('company.quoteAsOf') }} {{ quoteTime
            }}<InfoTip :text="t('company.tips.quote')" align="right"
          /></span>
        </template>
        <template v-else-if="instrument.data.value?.last_price">
          <span class="kpi-val">{{
            fmtMoney(Number(instrument.data.value.last_price.close), 2)
          }}</span>
          <span class="xs mut"
            >{{ t('company.asOf') }} {{ fmtDate(instrument.data.value.last_price.date) }}</span
          >
        </template>
        <button type="button" class="btn btn-sm" @click="ui.openOperation({ kind: 'buy', ticker })">
          {{ t('common.buy') }}
        </button>
      </template>
    </PageHeader>

    <div class="grid g-4" style="margin-bottom: 16px">
      <KpiCard
        :label="t('company.marketCap')"
        :value="
          profile.marketCap
            ? `${fmtMoney(Number(profile.marketCap) / 1e9, 1)} ${t('company.bn')}`
            : noData()
        "
        :note="profile.exchangeFullName ? String(profile.exchangeFullName) : undefined"
      />
      <KpiCard
        :label="t('company.beta')"
        :value="profile.beta != null ? fmtNumber(Number(profile.beta), 2) : noData()"
        :note="t('company.byProvider')"
      />
      <KpiCard
        :label="t('company.dividend')"
        :value="profile.lastDividend != null ? fmtMoney(Number(profile.lastDividend), 2) : noData()"
        :note="t('company.perShare')"
      />
      <KpiCard
        :label="t('company.signal')"
        :value="latest ? fmtBps(latest.view_bps) : noData()"
        :value-class="
          latest ? (latest.view_bps > 0 ? 'up' : latest.view_bps < 0 ? 'down' : '') : ''
        "
        :badge="
          latest ? `${t('common.confidence')}: ${t(`common.${latest.confidence}`)}` : undefined
        "
        :badge-class="
          latest?.confidence === 'high'
            ? 'b-green'
            : latest?.confidence === 'medium'
              ? 'b-yellow'
              : 'b-gray'
        "
        :note="
          latest
            ? `${latest.filing_type} · ${fmtDate(latest.filing_date)}`
            : t('company.notAnalysed')
        "
      />
    </div>

    <div class="grid g-2" style="margin-bottom: 16px">
      <div class="card">
        <div class="card-h">
          <div class="card-title">{{ t('company.performance') }}</div>
          <span class="xs mut"
            >{{ t('company.asOf') }}
            {{ fmtDate(String(instrument.data.value?.performance?.as_of ?? '')) }} ·
            {{ t('company.perfNote') }}</span
          >
        </div>
        <div class="card-b perf-strip">
          <div v-for="x in performance" :key="x.key" class="perf-cell">
            <div class="xs mut">{{ t(`company.perf.${x.key}`) }}</div>
            <b v-if="x.value != null" :class="x.value > 0 ? 'up' : x.value < 0 ? 'down' : ''">{{
              fmtPercent(x.value, 1, true)
            }}</b>
            <span v-else class="mut">—</span>
          </div>
        </div>
      </div>
      <div class="card">
        <div class="card-h">
          <div class="card-title">{{ t('company.sectorContext') }}</div>
          <InfoTip :text="t('company.tips.sectorContext')" align="right" />
        </div>
        <div class="card-b">
          <template v-if="sectorCtx && (sectorCtx.sector || sectorCtx.industry)">
            <div class="row-sb sm">
              <span class="mut">{{
                t('company.sectorDay', { name: sectorCtx.sector?.name ?? '—' })
              }}</span>
              <b
                v-if="sectorCtx.sector?.average_change != null"
                :class="sectorCtx.sector.average_change >= 0 ? 'up' : 'down'"
                >{{ fmtPercent(sectorCtx.sector.average_change, 2, true) }}</b
              ><span v-else class="mut">{{ noData() }}</span>
            </div>
            <div class="row-sb sm mt8">
              <span class="mut">{{
                t('company.industryDay', { name: sectorCtx.industry?.name ?? '—' })
              }}</span>
              <b
                v-if="sectorCtx.industry?.average_change != null"
                :class="sectorCtx.industry.average_change >= 0 ? 'up' : 'down'"
                >{{ fmtPercent(sectorCtx.industry.average_change, 2, true) }}</b
              ><span v-else class="mut">{{ noData() }}</span>
            </div>
            <hr class="hr" />
            <div class="row-sb sm">
              <span class="mut">{{ t('company.sectorPe') }}</span>
              <b>{{
                sectorCtx.sector?.pe != null ? fmtNumber(sectorCtx.sector.pe, 1) + '×' : noData()
              }}</b>
            </div>
            <div class="row-sb sm mt8">
              <span class="mut">{{ t('company.industryPe') }}</span>
              <b>{{
                sectorCtx.industry?.pe != null
                  ? fmtNumber(sectorCtx.industry.pe, 1) + '×'
                  : noData()
              }}</b>
            </div>
            <div class="xs mut mt8">
              {{ t('company.sectorAsOf', { date: fmtDate(sectorCtx.date) }) }}
            </div>
          </template>
          <div v-else class="empty">{{ noData() }}</div>
        </div>
      </div>
    </div>

    <SubNav v-model="tab" :tabs="TABS" />

    <div v-if="tab === 'overview'">
      <div class="card" style="margin-bottom: 16px">
        <div class="card-h">
          <div class="card-title">{{ t('company.priceChart') }}</div>
          <span class="xs mut">{{ t('company.tvHint') }}</span>
        </div>
        <div class="card-b tv-wrap" style="padding: 8px">
          <TradingViewChart :symbol="`${exchangeCode}:${ticker}`" :height="430" :locale="locale" />
        </div>
      </div>
      <div class="grid g-75">
        <div class="card">
          <div class="card-h">
            <div class="card-title">
              {{ t('company.latestReport')
              }}{{ latest ? ` — ${latest.filing_type} ${fmtDate(latest.filing_date)}` : '' }}
            </div>
            <span class="badge b-teal">{{ t('company.autoAnalysis') }}</span>
          </div>
          <div class="card-b">
            <template v-if="latestDetail">
              <div class="row-sb">
                <div class="row">
                  <span class="subheader">{{ t('company.sentiment') }}</span
                  ><SentimentBadge :view-bps="latestDetail.view_bps" />
                </div>
                <a :href="latestDetail.edgar_url" target="_blank" rel="noopener" class="sm">{{
                  t('common.edgar')
                }}</a>
              </div>
              <hr class="hr" />
              <div class="subheader">{{ t('company.reasoning') }}</div>
              <div class="sm mt4">{{ latestDetail.reasoning }}</div>
              <hr class="hr" />
              <div class="subheader">{{ t('company.keyFacts') }}</div>
              <EvidenceQuote
                v-for="e in latestDetail.evidence"
                :key="e.position"
                :evidence="e"
                :edgar-url="latestDetail.edgar_url"
              />
              <hr class="hr" />
              <div class="subheader">{{ t('company.signalForReport') }}</div>
              <div class="row mt4">
                <span
                  class="kpi-val"
                  :class="latestDetail.view_bps > 0 ? 'up' : 'down'"
                  style="font-size: 19px"
                  >{{ fmtBps(latestDetail.view_bps) }}</span
                ><span class="badge b-yellow"
                  >{{ t('common.confidence') }}: {{ t(`common.${latestDetail.confidence}`) }}</span
                ><span v-if="held" class="badge b-green">{{ t('company.affects') }}</span>
              </div>
              <div class="xs mut mt4">
                {{ t('company.quotesVerified') }} {{ latestDetail.grounding.grounded }}/{{
                  latestDetail.grounding.total_quotes
                }}
                · {{ t('company.model') }} {{ latestDetail.model }}
              </div>
            </template>
            <div v-else class="sm mut">
              {{ t('company.notAnalysedText') }}
              <button type="button" class="btn btn-sm" :disabled="generating" @click="generate">
                {{ t('company.analyse') }}
              </button>
            </div>
          </div>
          <div class="card-f">{{ t('company.factsFooter') }}</div>
        </div>
        <div class="grid" style="grid-template-columns: 1fr; gap: 16px; align-content: start">
          <div class="card">
            <div class="card-h">
              <div class="card-title">{{ t('company.history') }}</div>
              <span class="xs mut">{{ t('company.last8') }}</span>
            </div>
            <div class="card-b">
              <div class="chart-box">
                <ApexChart
                  v-if="views.length"
                  type="bar"
                  :series="timelineSeries"
                  :options="timelineOptions"
                  :height="210"
                />
                <div v-else class="empty">{{ noData() }}</div>
              </div>
            </div>
            <div class="card-f">{{ t('company.historyFooter') }}</div>
          </div>
          <div class="card">
            <div class="card-h">
              <div class="card-title">{{ t('company.context') }}</div>
            </div>
            <div class="card-b">
              <div class="row-sb sm">
                <span class="mut">{{ t('company.epsVsConsensus') }}</span
                ><b>{{
                  q('eps_surprise_pct') != null
                    ? fmtPercent(Number(q('eps_surprise_pct')), 1, true)
                    : noData()
                }}</b>
              </div>
              <div class="row-sb sm mt8">
                <span class="mut">{{ t('company.revVsConsensus') }}</span
                ><b>{{
                  q('revenue_surprise_pct') != null
                    ? fmtPercent(Number(q('revenue_surprise_pct')), 1, true)
                    : noData()
                }}</b>
              </div>
              <div v-if="String(q('surprise_source')) === 'calendar'" class="xs mut mt4">
                {{
                  t('company.surpriseFromCalendar', { date: fmtDate(String(q('surprise_date'))) })
                }}
              </div>
              <div class="row-sb sm mt8">
                <span class="mut">{{ t('company.ret13') }}</span
                ><b
                  >{{ fmtPercent(q('price_return_1m'), 1, true) }} /
                  {{ fmtPercent(q('price_return_3m'), 1, true) }}</b
                >
              </div>
              <div class="row-sb sm mt8">
                <span class="mut">{{ t('company.vol60') }}</span
                ><b>{{ fmtPercent(q('price_volatility_60d'), 1) }}</b>
              </div>
              <div class="xs mut mt8">{{ t('company.contextNote') }}</div>
            </div>
          </div>
        </div>
      </div>
      <div class="grid g-2 mt16">
        <div class="card">
          <div class="card-h">
            <div class="card-title">{{ t('company.facts') }}</div>
            <span class="xs mut">{{ t('company.factsSource') }}</span>
          </div>
          <div v-if="facts" class="card-b">
            <div v-if="facts.employees[0]" class="row-sb sm">
              <span class="mut">{{ t('company.employees') }}</span>
              <b>
                {{ fmtNumber(facts.employees[0].count, 0) }}
                <a :href="facts.employees[0].source" target="_blank" rel="noopener" class="xs"
                  >{{ facts.employees[0].form }} {{ fmtDate(facts.employees[0].filing_date) }} ↗</a
                >
              </b>
            </div>
            <div v-if="facts.employees.length > 1" class="row-sb sm mt4">
              <span class="mut">{{ t('company.employeesChange') }}</span>
              <b :class="facts.employees[0].count >= facts.employees[1].count ? 'up' : 'down'">{{
                fmtPercent((facts.employees[0].count / facts.employees[1].count - 1) * 100, 1, true)
              }}</b>
            </div>
            <div v-if="facts.shares.outstanding_shares" class="row-sb sm mt4">
              <span class="mut">{{ t('company.sharesOutstanding') }}</span>
              <b
                >{{ fmtNumber(Number(facts.shares.outstanding_shares) / 1e6, 0) }}
                {{ t('company.mln') }}</b
              >
            </div>
            <div v-if="facts.shares.free_float_pct" class="row-sb sm mt4">
              <span class="mut"
                >{{ t('company.freeFloat') }}<InfoTip :text="t('company.tips.freeFloat')"
              /></span>
              <b>{{ fmtPercent(Number(facts.shares.free_float_pct), 1) }}</b>
            </div>
            <div v-if="facts.sec_profile.sicCode" class="row-sb sm mt4">
              <span class="mut">{{ t('company.sic') }}</span>
              <b>{{ facts.sec_profile.sicCode }} · {{ facts.sec_profile.sicDescription }}</b>
            </div>
            <div v-if="facts.sec_profile.city" class="row-sb sm mt4">
              <span class="mut">{{ t('company.hq') }}</span>
              <b>{{ facts.sec_profile.city }}, {{ facts.sec_profile.state }}</b>
            </div>
          </div>
          <div v-else class="card-b">
            <div class="empty">{{ noData() }}</div>
          </div>
        </div>
        <div class="card">
          <div class="card-h">
            <div class="card-title">
              {{ t('company.peers') }}<InfoTip :text="t('company.tips.peers')" align="right" />
            </div>
          </div>
          <div v-if="facts?.peers.length" style="overflow-x: auto">
            <table class="tbl">
              <thead>
                <tr>
                  <th>{{ t('company.company') }}</th>
                  <th class="num">{{ t('company.priceCol') }}</th>
                  <th class="num">{{ t('company.marketCap') }}</th>
                </tr>
              </thead>
              <tbody>
                <tr
                  v-for="p in facts.peers"
                  :key="p.symbol"
                  class="rowlink"
                  @click="$router.push({ name: 'company', params: { ticker: p.symbol } })"
                >
                  <td>
                    <span class="tick"
                      >{{ p.symbol }}<small>{{ p.name }}</small></span
                    >
                    <span
                      v-if="heldTickers.has(p.symbol)"
                      class="badge b-azure"
                      style="margin-left: 6px"
                      >{{ t('common.inPortfolio') }}</span
                    >
                  </td>
                  <td class="num">{{ p.price != null ? fmtMoney(p.price, 2) : '—' }}</td>
                  <td class="num">
                    {{
                      p.market_cap != null
                        ? `${fmtMoney(p.market_cap / 1e9, 1)} ${t('company.bn')}`
                        : '—'
                    }}
                  </td>
                </tr>
              </tbody>
            </table>
          </div>
          <div v-else class="card-b">
            <div class="empty">{{ noData() }}</div>
          </div>
        </div>
      </div>
    </div>

    <div v-else-if="tab === 'reports'" class="card">
      <div class="card-h">
        <div class="card-title">{{ t('company.allReports') }}</div>
        <span class="xs mut">{{ t('company.clickRow') }}</span>
      </div>
      <ScrollTable
        :shown="viewsChunked.items.value.length"
        :total="viewsChunked.total.value"
        :has-more="viewsChunked.hasMore.value"
        max-height="calc(100vh - 280px)"
        @more="viewsChunked.more"
      >
        <table class="tbl">
          <thead>
            <tr>
              <th></th>
              <th>{{ t('company.form') }}</th>
              <th>{{ t('company.period') }}</th>
              <th>{{ t('company.filed') }}</th>
              <th>{{ t('company.sentiment') }}</th>
              <th>{{ t('company.signalCol') }}</th>
              <th>{{ t('company.quotesVerified') }}</th>
              <th>{{ t('company.sourceCol') }}</th>
            </tr>
          </thead>
          <tbody>
            <template v-for="v in viewsChunked.items.value" :key="v.id">
              <tr class="rowlink" @click="toggle(v)">
                <td>
                  <span class="xs mut">{{ expanded === v.id ? '▾' : '▸' }}</span>
                </td>
                <td>
                  <b>{{ v.filing_type }}</b>
                </td>
                <td>{{ v.fiscal_period || '—' }}</td>
                <td>{{ fmtDate(v.filing_date) }}</td>
                <td><SentimentBadge :view-bps="v.view_bps" /></td>
                <td><ViewBadge :view-bps="v.view_bps" :confidence="v.confidence" /></td>
                <td>{{ v.grounding.grounded ?? 0 }}/{{ v.grounding.total_quotes ?? 0 }}</td>
                <td>
                  <span class="badge b-gray">{{
                    v.source === 'research_corpus' ? t('company.corpus') : t('company.live')
                  }}</span>
                </td>
              </tr>
              <tr v-if="expanded === v.id">
                <td></td>
                <td colspan="7" style="padding-top: 0">
                  <template v-if="details[v.id]"
                    ><div class="sm mt8">{{ details[v.id].reasoning }}</div>
                    <EvidenceQuote
                      v-for="e in details[v.id].evidence"
                      :key="e.position"
                      :evidence="e"
                      :edgar-url="details[v.id].edgar_url"
                  /></template>
                  <span v-else class="xs mut">{{ t('common.loading') }}</span>
                </td>
              </tr>
            </template>
            <tr v-if="!views.length">
              <td colspan="8">
                <div class="empty">{{ t('company.noReports', { n: filings.length }) }}</div>
              </td>
            </tr>
          </tbody>
        </table>
      </ScrollTable>
      <div class="card-f">{{ t('company.factsFooter') }}</div>
    </div>

    <div v-else-if="tab === 'financials'">
      <div class="grid g-75" style="margin-bottom: 16px">
        <div class="card">
          <div class="card-h">
            <div class="card-title">{{ t('company.revenueEps') }}</div>
            <span class="xs mut">{{ t('company.last8q') }}</span>
          </div>
          <div class="card-b">
            <div class="chart-box">
              <ApexChart
                v-if="quarters.length"
                type="line"
                :series="finSeries"
                :options="finOptions"
                :height="300"
              />
              <div v-else class="empty">{{ noData() }}</div>
            </div>
          </div>
        </div>
        <div class="card">
          <div class="card-h">
            <div class="card-title">{{ t('company.tabs.financials') }}</div>
          </div>
          <div style="overflow-x: auto">
            <table class="tbl">
              <thead>
                <tr>
                  <th>{{ t('company.quarter') }}</th>
                  <th class="num">{{ t('company.revenue') }}</th>
                  <th class="num">{{ t('company.eps') }}</th>
                  <th class="num">{{ t('company.grossMargin') }}</th>
                  <th>{{ t('company.published') }}</th>
                </tr>
              </thead>
              <tbody>
                <tr v-for="qq in [...quarters].reverse()" :key="qq.id">
                  <td>{{ qq.fiscal_period }} {{ qq.fiscal_year }}</td>
                  <td class="num">
                    {{
                      qq.values.revenue != null
                        ? fmtNumber(Number(qq.values.revenue) / 1e9, 2)
                        : noData()
                    }}
                  </td>
                  <td class="num">{{ qq.values.epsDiluted ?? qq.values.eps ?? noData() }}</td>
                  <td class="num">
                    {{
                      qq.values.grossProfit != null && Number(qq.values.revenue)
                        ? fmtNumber(
                            (Number(qq.values.grossProfit) / Number(qq.values.revenue)) * 100,
                            1,
                          )
                        : noData()
                    }}
                  </td>
                  <td class="sm mut">{{ fmtDate(qq.published_at) }}</td>
                </tr>
                <tr v-if="!quarters.length">
                  <td colspan="5">
                    <div class="empty">{{ noData() }}</div>
                  </td>
                </tr>
              </tbody>
            </table>
          </div>
          <div class="card-f">
            {{ t('company.finFooter', { ccy: quarters[0]?.currency ?? 'USD' }) }}
          </div>
        </div>
      </div>
      <div class="grid g-2" style="margin-bottom: 16px">
        <KeyFiguresCard
          :snapshot="metrics?.snapshot ?? null"
          :sector-pe="sectorCtx?.sector?.pe ?? null"
        />
        <div class="card">
          <div class="card-h">
            <div class="card-title">
              {{ t('company.scoresTitle') }}<InfoTip :text="t('company.tips.scores')" />
            </div>
            <span class="xs mut">{{ t('company.providerScores') }}</span>
          </div>
          <div v-if="scores" class="card-b">
            <div class="row-sb sm">
              <span class="mut"
                >{{ t('company.altman') }}<InfoTip :text="t('company.tips.altman')"
              /></span>
              <b>
                {{ fmtNumber(scores.altman, 2) }}
                <span
                  class="badge"
                  :class="
                    scores.altman > 2.99 ? 'b-green' : scores.altman > 1.81 ? 'b-yellow' : 'b-red'
                  "
                  >{{
                    scores.altman > 2.99
                      ? t('company.zoneSafe')
                      : scores.altman > 1.81
                        ? t('company.zoneGrey')
                        : t('company.zoneDistress')
                  }}</span
                >
              </b>
            </div>
            <div class="row-sb sm mt8">
              <span class="mut"
                >{{ t('company.piotroski') }}<InfoTip :text="t('company.tips.piotroski')"
              /></span>
              <b>
                {{ scores.piotroski }} / 9
                <span
                  class="badge"
                  :class="
                    scores.piotroski >= 7 ? 'b-green' : scores.piotroski >= 4 ? 'b-yellow' : 'b-red'
                  "
                  >{{
                    scores.piotroski >= 7
                      ? t('company.strong')
                      : scores.piotroski >= 4
                        ? t('company.average')
                        : t('company.weak')
                  }}</span
                >
              </b>
            </div>
            <hr class="hr" />
            <div class="row-sb sm">
              <span class="mut">{{ t('company.workingCapital') }}</span
              ><b>{{ fmtMoney(scores.workingCapital / 1e9, 1) }} {{ t('company.bn') }}</b>
            </div>
            <div class="row-sb sm mt4">
              <span class="mut">{{ t('company.retainedEarnings') }}</span
              ><b>{{ fmtMoney(scores.retainedEarnings / 1e9, 1) }} {{ t('company.bn') }}</b>
            </div>
            <div class="row-sb sm mt4">
              <span class="mut">{{ t('company.totalLiabilities') }}</span
              ><b>{{ fmtMoney(scores.totalLiabilities / 1e9, 1) }} {{ t('company.bn') }}</b>
            </div>
            <div class="xs mut mt8">{{ t('company.scoresNote') }}</div>
          </div>
          <div v-else class="card-b">
            <div class="empty">{{ noData() }}</div>
          </div>
        </div>
      </div>
      <MetricsHistory :history="metrics?.history ?? []" />
    </div>

    <div v-else-if="tab === 'segments'">
      <SegmentsTab :segments="segments ?? []" />
    </div>

    <div v-else-if="tab === 'insiders'">
      <InsidersTab :trades="insiders?.trades ?? []" :stats="insiders?.stats ?? []" />
    </div>

    <div v-else-if="tab === 'news'">
      <NewsTab :items="news ?? []" />
    </div>

    <div v-else>
      <div class="grid g-3" style="margin-bottom: 16px">
        <div class="card">
          <div class="card-h">
            <div class="card-title">{{ t('company.consensusTitle') }}</div>
            <InfoTip :text="t('company.tips.consensus')" align="right" />
          </div>
          <div class="card-b">
            <template v-if="buckets">
              <div class="kpi-row">
                <span
                  class="kpi-val"
                  :class="
                    buckets.verdict === 'buy' ? 'up' : buckets.verdict === 'sell' ? 'down' : ''
                  "
                  >{{ t(`company.verdict.${buckets.verdict}`) }}</span
                >
                <span
                  class="badge"
                  :class="
                    buckets.verdict === 'buy'
                      ? 'b-green'
                      : buckets.verdict === 'sell'
                        ? 'b-red'
                        : 'b-yellow'
                  "
                  >{{ fmtPercent(buckets.pct(buckets[buckets.verdict]), 0) }}</span
                >
              </div>
              <div class="kpi-note">
                {{
                  t('company.consensusNote', {
                    n: buckets[buckets.verdict],
                    total: buckets.total,
                    verdict: t(`company.verdictLower.${buckets.verdict}`),
                  })
                }}
              </div>
              <div class="xs mut mt8">
                {{ t('company.providerLabel') }} {{ consensus?.consensus }} ·
                {{ t('company.asOf') }} {{ fmtDate(consensus?.retrieved_at) }}
              </div>
            </template>
            <div v-else class="empty">{{ t('company.noConsensus') }}</div>
          </div>
        </div>
        <div class="card">
          <div class="card-h">
            <div class="card-title">{{ t('company.distribution') }}</div>
            <InfoTip :text="t('company.tips.distribution')" align="right" />
          </div>
          <div class="card-b">
            <template v-if="buckets">
              <div class="row-sb sm">
                <span>{{ t('company.buy') }}</span
                ><b>{{ buckets.buy }}</b>
              </div>
              <div class="progress mt4">
                <i
                  :style="{ width: buckets.pct(buckets.buy) + '%', background: 'var(--green)' }"
                ></i>
              </div>
              <div class="row-sb sm mt8">
                <span>{{ t('company.holdWord') }}</span
                ><b>{{ buckets.hold }}</b>
              </div>
              <div class="progress mt4">
                <i
                  :style="{ width: buckets.pct(buckets.hold) + '%', background: 'var(--yellow)' }"
                ></i>
              </div>
              <div class="row-sb sm mt8">
                <span>{{ t('company.sellWord') }}</span
                ><b>{{ buckets.sell }}</b>
              </div>
              <div class="progress mt4">
                <i
                  :style="{ width: buckets.pct(buckets.sell) + '%', background: 'var(--red)' }"
                ></i>
              </div>
              <div class="xs mut mt8">
                {{
                  t('company.strongNote', {
                    sb: consensus?.strong_buy ?? 0,
                    ss: consensus?.strong_sell ?? 0,
                  })
                }}
              </div>
            </template>
            <div v-else class="empty">{{ noData() }}</div>
          </div>
        </div>
        <div class="card">
          <div class="card-h">
            <div class="card-title">{{ t('company.priceTarget') }}</div>
            <InfoTip :text="t('company.tips.target')" align="right" />
          </div>
          <div class="card-b">
            <template v-if="consensus?.target_consensus">
              <div class="kpi-row">
                <span class="kpi-val">{{ fmtMoney(consensus.target_consensus, 0) }}</span>
                <span
                  v-if="consensus.upside_pct != null"
                  class="trend"
                  :class="consensus.upside_pct >= 0 ? 'up' : 'down'"
                  >{{ t('company.upside') }} {{ fmtPercent(consensus.upside_pct, 1, true) }}</span
                >
              </div>
              <div class="kpi-note">
                {{ t('company.targetNote') }} · {{ t('company.range') }}
                {{ fmtMoney(consensus.target_low ?? 0, 0) }}–{{
                  fmtMoney(consensus.target_high ?? 0, 0)
                }}
              </div>
              <div class="xs mut mt8">
                {{ t('company.median') }} {{ fmtMoney(consensus.target_median ?? 0, 0) }} ·
                {{ t('company.lastQuarter') }}
                {{ fmtMoney(consensus.target_last_quarter_avg ?? 0, 0) }} ({{
                  consensus.target_last_quarter_count ?? 0
                }}) · {{ t('company.lastYear') }}
                {{ fmtMoney(consensus.target_last_year_avg ?? 0, 0) }} ({{
                  consensus.target_last_year_count ?? 0
                }})
              </div>
            </template>
            <div v-else class="empty">{{ noData() }}</div>
          </div>
        </div>
      </div>

      <div v-if="dcf || rating" class="grid g-2" style="margin-bottom: 16px">
        <div class="card">
          <div class="card-h">
            <div class="card-title">
              {{ t('company.providerDcf') }}<InfoTip :text="t('company.tips.dcf')" align="right" />
            </div>
            <span class="badge b-gray">{{ t('company.providerModel') }}</span>
          </div>
          <div v-if="dcf" class="card-b">
            <div class="kpi-row">
              <span class="kpi-val">{{ fmtMoney(dcf.value, 0) }}</span>
              <span v-if="dcf.price" class="trend" :class="dcf.value >= dcf.price ? 'up' : 'down'"
                >{{ fmtPercent((dcf.value / dcf.price - 1) * 100, 1, true) }}
                {{ t('company.vsPrice') }}</span
              >
            </div>
            <div class="kpi-note">
              {{ t('company.dcfNote', { price: fmtMoney(dcf.price, 2), date: fmtDate(dcf.date) }) }}
            </div>
          </div>
          <div v-else class="card-b">
            <div class="empty">{{ noData() }}</div>
          </div>
        </div>
        <div class="card">
          <div class="card-h">
            <div class="card-title">
              {{ t('company.providerRating')
              }}<InfoTip :text="t('company.tips.rating')" align="right" />
            </div>
            <span class="badge b-gray">{{ t('company.providerModel') }}</span>
          </div>
          <div v-if="rating" class="card-b">
            <div class="kpi-row">
              <span class="kpi-val">{{ rating.rating }}</span>
              <span class="mut sm"
                >{{ t('company.overallScore') }} {{ rating.overallScore }} / 5</span
              >
            </div>
            <div class="rating-grid mt8">
              <div v-for="k in RATING_KEYS" :key="k" class="row-sb sm">
                <span class="mut">{{ t(`company.ratingKeys.${k}`) }}</span>
                <span class="score-dots" :aria-label="String(rating[k])"
                  ><i v-for="n in 5" :key="n" :class="{ on: n <= Number(rating[k] ?? 0) }"></i
                ></span>
              </div>
            </div>
          </div>
          <div v-else class="card-b">
            <div class="empty">{{ noData() }}</div>
          </div>
        </div>
      </div>
      <div
        v-if="consensus?.rating_history.length || consensus?.recent_grades.length"
        class="grid g-2"
        style="margin-bottom: 16px"
      >
        <div class="card">
          <div class="card-h">
            <div class="card-title">{{ t('company.ratingTrend') }}</div>
            <span class="xs mut">{{ t('company.monthly') }}</span>
          </div>
          <div class="card-b">
            <div class="chart-box">
              <ApexChart
                v-if="consensus?.rating_history.length"
                type="bar"
                :series="ratingSeries"
                :options="ratingOptions"
                :height="240"
              />
              <div v-else class="empty">{{ noData() }}</div>
            </div>
          </div>
        </div>
        <div class="card">
          <div class="card-h">
            <div class="card-title">{{ t('company.recentGrades') }}</div>
            <span class="xs mut">{{ t('company.byFirm') }}</span>
          </div>
          <ScrollTable
            :shown="consensus?.recent_grades?.length ?? 0"
            :total="consensus?.recent_grades?.length ?? 0"
            :has-more="false"
            max-height="300px"
            min-height="0"
          >
            <table class="tbl">
              <thead>
                <tr>
                  <th>{{ t('company.date') }}</th>
                  <th>{{ t('company.firm') }}</th>
                  <th>{{ t('company.gradeChange') }}</th>
                  <th>{{ t('company.actionCol') }}</th>
                </tr>
              </thead>
              <tbody>
                <tr v-for="(g, i) in consensus?.recent_grades ?? []" :key="i">
                  <td class="sm">{{ fmtDate(g.date) }}</td>
                  <td class="sm">{{ g.firm }}</td>
                  <td class="sm">
                    <span v-if="g.previous && g.previous !== g.new" class="mut"
                      >{{ g.previous }} → </span
                    >{{ g.new }}
                  </td>
                  <td>
                    <span class="badge" :class="actionCls[g.action] ?? 'b-gray'">{{
                      t(`company.actions.${g.action}`, g.action)
                    }}</span>
                  </td>
                </tr>
                <tr v-if="!consensus?.recent_grades.length">
                  <td colspan="4">
                    <div class="empty">{{ noData() }}</div>
                  </td>
                </tr>
              </tbody>
            </table>
          </ScrollTable>
        </div>
      </div>

      <div class="card">
        <div class="card-h">
          <div class="card-title">{{ t('company.analystsTitle') }}</div>
          <SegmentedControl
            v-model="estPeriod"
            :options="[
              { value: 'quarter', label: t('company.estQuarterly') },
              { value: 'annual', label: t('company.estAnnual') },
            ]"
          />
        </div>
        <div style="overflow-x: auto">
          <table class="tbl">
            <thead>
              <tr>
                <th>{{ t('company.period') }}</th>
                <th class="num">{{ t('company.epsLow') }}</th>
                <th class="num">{{ t('company.epsAvg') }}</th>
                <th class="num">{{ t('company.epsHigh') }}</th>
                <th class="num">{{ t('company.revenueAvg') }}</th>
                <th class="num">{{ t('company.revenueRange') }}</th>
                <th class="num">{{ t('company.analystsCount') }}</th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="e in estimates" :key="e.id">
                <td>
                  <b>{{ fmtDate(e.period_end) }}</b>
                  <span v-if="new Date(e.period_end) < new Date()" class="xs mut">
                    · {{ t('company.reported') }}</span
                  >
                </td>
                <td class="num mut">{{ e.eps_low != null ? fmtNumber(e.eps_low, 2) : '—' }}</td>
                <td class="num">
                  <b>{{ e.eps_avg != null ? fmtNumber(e.eps_avg, 2) : '—' }}</b>
                </td>
                <td class="num mut">{{ e.eps_high != null ? fmtNumber(e.eps_high, 2) : '—' }}</td>
                <td class="num">
                  <b>{{ e.revenue_avg != null ? fmtNumber(e.revenue_avg / 1e9, 1) : '—' }}</b>
                </td>
                <td class="num mut">
                  {{ e.revenue_low != null ? fmtNumber(e.revenue_low / 1e9, 1) : '—' }} –
                  {{ e.revenue_high != null ? fmtNumber(e.revenue_high / 1e9, 1) : '—' }}
                </td>
                <td class="num mut">
                  {{ e.num_analysts_eps ?? '—' }} / {{ e.num_analysts_revenue ?? '—' }}
                </td>
              </tr>
              <tr v-if="!estimates.length">
                <td colspan="7">
                  <div class="empty">{{ t('company.noEstimates') }}</div>
                </td>
              </tr>
            </tbody>
          </table>
        </div>
        <div class="card-f">
          <span v-if="lastActual"
            >{{ t('company.lastReported', { period: fmtDate(lastActual.period) }) }}: EPS
            {{ fmtNumber(lastActual.eps, 2) }} · {{ t('company.revenue') }}
            {{ fmtNumber(lastActual.revenue / 1e9, 1) }} {{ t('company.bn') }} ·
          </span>
          {{ t('company.analystsText') }}
        </div>
      </div>
      <div class="card mt16">
        <div class="card-f" style="border-top: 0">{{ t('company.externalNote') }}</div>
      </div>
    </div>
  </StateBlock>
</template>
