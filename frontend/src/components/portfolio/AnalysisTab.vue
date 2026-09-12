<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'

import { analysisApi } from '@/api/analysis'
import { marketApi } from '@/api/market'
import type { InvestmentView, MarketsOverview, Portfolio, Valuation } from '@/api/types'
import ApexChart from '@/components/ApexChart.vue'
import InfoTip from '@/components/InfoTip.vue'
import KpiCard from '@/components/KpiCard.vue'
import type { PositionContext } from '@/components/portfolio/PositionDetailModal.vue'
import PositionDetailModal from '@/components/portfolio/PositionDetailModal.vue'
import SegmentedControl from '@/components/SegmentedControl.vue'
import SentimentBadge from '@/components/SentimentBadge.vue'
import StateBlock from '@/components/StateBlock.vue'
import ViewBadge from '@/components/ViewBadge.vue'
import { useAsync } from '@/composables/useAsync'
import { usePortfolioStore } from '@/stores/portfolio'
import { fmtBps, fmtDate, fmtMoney, fmtNumber, fmtPercent, noData } from '@/utils/format'

/**
 * Analysis: every held company with its latest filing signal, price behaviour this year and
 * the sector bets against a benchmark. A row opens the position modal (report, reasoning,
 * quotes) — the same one the Optimisation tab uses.
 */
const props = defineProps<{ portfolio: Portfolio }>()
const store = usePortfolioStore()
const { t, locale } = useI18n()
const valuation = useAsync<Valuation>(() => store.loadValuation(true) as Promise<Valuation>)
const signals = ref<Record<string, InvestmentView>>({})
const stats = ref<Record<string, { ret: number; vol: number }>>({})
const selected = ref<PositionContext | null>(null)

const benchWeights = ref<MarketsOverview['benchmark_weights']>({})
const bench = ref<'SPY' | 'QQQ'>('SPY')
const v = computed(() => valuation.data.value)
const positions = computed(() =>
  [...(v.value?.positions ?? [])].sort((a, b) => Number(b.value ?? 0) - Number(a.value ?? 0)),
)
const n = (x: string | number | null | undefined) => (x == null ? null : Number(x))
const signed = (x: number | null, d = 0) =>
  x == null ? noData() : `${x >= 0 ? '+' : '−'}${fmtMoney(Math.abs(x), d)}`
const maxWeight = computed(() => Math.max(...positions.value.map((p) => p.weight ?? 0), 1))

const betRows = computed(() => {
  const mine = v.value?.by_sector ?? {}
  const theirs = benchWeights.value[bench.value] ?? []
  const names = new Set([...Object.keys(mine), ...theirs.map((x) => x.sector)])
  return [...names]
    .map((name) => {
      const p = mine[name] ?? 0
      const b = theirs.find((x) => x.sector === name)?.weight_pct ?? 0
      return { name, portfolio: p, benchmark: b, diff: p - b }
    })
    .filter((r) => r.portfolio > 0 || r.benchmark > 0.5)
    .sort((a, b) => Math.abs(b.diff) - Math.abs(a.diff))
})
const activeSectorShare = computed(
  () => betRows.value.reduce((s, r) => s + Math.abs(r.diff), 0) / 2,
)
const withSignal = computed(() => positions.value.filter((p) => signals.value[p.ticker]))
const positive = computed(
  () => withSignal.value.filter((p) => signals.value[p.ticker].view_bps > 0).length,
)
const negative = computed(
  () => withSignal.value.filter((p) => signals.value[p.ticker].view_bps < 0).length,
)
/** Weight-averaged filing signal of the invested part (positions with a view only). */
const weightedSignal = computed(() => {
  let w = 0
  let acc = 0
  for (const p of withSignal.value) {
    if (p.weight == null) continue
    w += p.weight
    acc += p.weight * signals.value[p.ticker].view_bps
  }
  return w > 0 ? acc / w : null
})
const sectorCount = computed(
  () => new Set(positions.value.map((p) => p.sector).filter(Boolean)).size,
)
const freshest = computed(() => {
  const dates = withSignal.value.map((p) => signals.value[p.ticker].filing_date).sort()
  return dates.length ? dates[dates.length - 1] : null
})

async function load() {
  try {
    benchWeights.value = (await marketApi.marketsOverview()).benchmark_weights
  } catch {
    benchWeights.value = {}
  }
  await valuation.run()
  const list = await analysisApi.signals(store.asOfDate)
  signals.value = Object.fromEntries(list.map((s) => [s.ticker, s]))
  const start = new Date(new Date().getFullYear(), 0, 1).toISOString().slice(0, 10)
  const results = await Promise.all(
    positions.value.map(async (p) => {
      try {
        const closes = (await marketApi.prices(p.ticker, start)).map((b) => Number(b.close))
        if (closes.length < 20) return [p.ticker, null] as const
        const rets = closes.slice(1).map((c, i) => c / closes[i] - 1)
        const mean = rets.reduce((s, r) => s + r, 0) / rets.length
        const vol =
          Math.sqrt(rets.reduce((s, r) => s + (r - mean) ** 2, 0) / (rets.length - 1)) *
          Math.sqrt(252) *
          100
        return [p.ticker, { ret: (closes.at(-1)! / closes[0] - 1) * 100, vol }] as const
      } catch {
        return [p.ticker, null] as const
      }
    }),
  )
  stats.value = Object.fromEntries(
    results.filter((r): r is readonly [string, { ret: number; vol: number }] => r[1] !== null),
  )
}
onMounted(load)
watch(() => [props.portfolio.id, locale.value], load)

function open(p: Valuation['positions'][number]) {
  selected.value = {
    ticker: p.ticker,
    name: p.name,
    sector: p.sector,
    weight: p.weight,
    price: p.price != null ? Number(p.price) : null,
    day_change_pct: p.day_change_pct,
    pnl_pct: p.pnl_pct,
    pnl: n(p.pnl),
    day_pnl: n(p.day_pnl),
    quantity: Number(p.quantity),
    avg_cost: Number(p.avg_cost),
    invested: Number(p.invested),
    value: n(p.value),
    ret_ytd: stats.value[p.ticker]?.ret ?? null,
    vol: stats.value[p.ticker]?.vol ?? null,
  }
}
const pctCls = (x: number | null | undefined) =>
  x == null ? '' : x > 0.005 ? 'up' : x < -0.005 ? 'down' : ''

const scatter = computed(() => [
  {
    name: t('analysis.scatterSeries'),
    data: Object.entries(stats.value).map(([tk, s]) => ({
      x: Math.round(s.vol * 10) / 10,
      y: Math.round(s.ret * 10) / 10,
      t: tk,
    })),
  },
])
const scatterOptions = computed(() => ({
  colors: ['#206bc4'],
  markers: { size: 7, strokeWidth: 2, strokeColors: '#fff' },
  dataLabels: {
    enabled: true,
    formatter: (_: number, o: { dataPointIndex: number }) =>
      Object.keys(stats.value)[o.dataPointIndex],
    offsetY: -10,
    style: { fontSize: '10px', fontWeight: 500, colors: ['#1d273b'] },
    background: {
      enabled: true,
      foreColor: '#fff',
      borderColor: '#e6e7e9',
      borderWidth: 1,
      opacity: 0.95,
      padding: 3,
    },
  },
  xaxis: {
    title: { text: t('analysis.volAxis'), style: { color: '#667382', fontWeight: 400 } },
    tickAmount: 5,
    labels: { formatter: (x: number) => Number(x).toFixed(0) },
  },
  yaxis: {
    title: { text: t('analysis.retAxis'), style: { color: '#667382', fontWeight: 400 } },
    labels: { formatter: (x: number) => x.toFixed(0) },
  },
  annotations: {
    yaxis: [{ y: 0, borderColor: '#adb5bd', strokeDashArray: 4 }],
  },
  tooltip: {
    custom: ({ dataPointIndex }: { dataPointIndex: number }) => {
      const tk = Object.keys(stats.value)[dataPointIndex]
      const s = stats.value[tk]
      return `<div style="padding:6px 10px;font-size:12px"><b>${tk}</b><br>${t('analysis.retAxis')}: ${s.ret.toFixed(1)}%<br>${t('analysis.volAxis')}: ${s.vol.toFixed(1)}%</div>`
    },
  },
  legend: { show: false },
}))
</script>

<template>
  <div class="grid g-4" style="margin-bottom: 16px">
    <KpiCard
      :label="t('analysis.kpi.positionsValue')"
      :value="fmtMoney(n(v?.market_value))"
      :trend="pctCls(n(v?.day_pnl)) || 'flat'"
      :trend-text="v ? `${signed(n(v.day_pnl))} ${t('portfolio.kpi.todaySuffix')}` : undefined"
      :note="t('analysis.kpi.positionsNote', { n: positions.length, cash: fmtMoney(n(v?.cash)) })"
    />
    <KpiCard
      :label="t('analysis.kpi.pnl')"
      :value="v ? signed(n(v.pnl)) : noData()"
      :value-class="pctCls(n(v?.pnl))"
      :note="
        t('analysis.kpi.pnlNote', {
          pct: fmtPercent(v?.pnl_pct, 1, true),
          invested: fmtMoney(n(v?.invested)),
        })
      "
    />
    <KpiCard
      :label="t('analysis.kpi.signal')"
      :value="weightedSignal == null ? noData() : fmtBps(Math.round(weightedSignal))"
      :value-class="pctCls(weightedSignal)"
      :note="t('analysis.kpi.signalNote')"
    />
    <KpiCard
      :label="t('analysis.kpi.coverage')"
      :value="`${withSignal.length} / ${positions.length}`"
      :note="
        t('analysis.kpi.coverageNote', {
          pos: positive,
          neg: negative,
          none: positions.length - withSignal.length,
        }) + (freshest ? ` · ${t('analysis.kpi.freshestShort', { d: fmtDate(freshest) })}` : '')
      "
    />
  </div>

  <div class="card">
    <div class="card-h">
      <div class="card-title">{{ t('analysis.title') }}</div>
      <span class="xs mut">{{ t('analysis.hint') }}</span>
    </div>
    <StateBlock
      :loading="valuation.loading.value"
      :error="valuation.error.value"
      :empty="!positions.length"
      :empty-text="t('positions.empty')"
      @retry="load"
    >
      <div style="overflow-x: auto">
        <table class="tbl wtbl wtbl-compact assets-tbl">
          <thead>
            <tr>
              <th>{{ t('positions.asset') }}</th>
              <th class="num">{{ t('positions.qty') }}</th>
              <th class="num">{{ t('positions.avg') }}</th>
              <th class="num">{{ t('positions.price') }}</th>
              <th class="num">{{ t('positions.value') }}</th>
              <th>{{ t('analysis.share') }}</th>
              <th class="num">{{ t('positions.dayPnl') }}</th>
              <th class="num">{{ t('positions.pnl') }}</th>
              <th class="num">{{ t('positions.pnlPct') }}</th>
              <th class="num">{{ t('analysis.ytd') }}</th>
              <th>{{ t('analysis.report') }}</th>
              <th>{{ t('analysis.signal') }}</th>
              <th>{{ t('analysis.sentiment') }}</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="p in positions" :key="p.ticker" class="rowlink" @click="open(p)">
              <td class="nowrap">
                <span class="tick"
                  >{{ p.ticker }}<small>{{ p.name }}</small></span
                >
              </td>
              <td class="num nowrap">
                {{ fmtNumber(n(p.quantity), Number(p.quantity) % 1 ? 2 : 0) }}
              </td>
              <td class="num nowrap mut">{{ fmtMoney(n(p.avg_cost), 2) }}</td>
              <td class="num nowrap">
                {{ p.price ? fmtMoney(n(p.price), 2) : noData() }}
                <small class="trend" :class="pctCls(p.day_change_pct)" style="display: block">{{
                  fmtPercent(p.day_change_pct, 1, true)
                }}</small>
              </td>
              <td class="num nowrap">
                <b>{{ p.value ? fmtMoney(n(p.value), 0) : noData() }}</b>
              </td>
              <td class="nowrap">
                <div class="share-cell">
                  <span>{{ fmtPercent(p.weight, 1) }}</span>
                  <i><b :style="{ width: `${((p.weight ?? 0) / maxWeight) * 100}%` }"></b></i>
                </div>
              </td>
              <td class="num nowrap">
                <span class="trend" :class="pctCls(n(p.day_pnl))">{{ signed(n(p.day_pnl)) }}</span>
              </td>
              <td class="num nowrap">
                <span class="trend" :class="pctCls(n(p.pnl))">{{ signed(n(p.pnl)) }}</span>
              </td>
              <td class="num nowrap">
                <span class="trend" :class="pctCls(p.pnl_pct)">{{
                  fmtPercent(p.pnl_pct, 1, true)
                }}</span>
              </td>
              <td class="num nowrap">
                <span :class="pctCls(stats[p.ticker]?.ret)">{{
                  stats[p.ticker] ? fmtPercent(stats[p.ticker].ret, 1, true) : '—'
                }}</span>
              </td>
              <td class="nowrap sm">
                <template v-if="signals[p.ticker]"
                  >{{ signals[p.ticker].filing_type }}
                  <span class="mut">· {{ fmtDate(signals[p.ticker].filing_date) }}</span></template
                ><span v-else class="mut">{{ t('analysis.noReport') }}</span>
              </td>
              <td class="nowrap">
                <ViewBadge
                  v-if="signals[p.ticker]"
                  :view-bps="signals[p.ticker].view_bps"
                  :confidence="signals[p.ticker].confidence"
                /><span v-else class="mut sm">—</span>
              </td>
              <td class="nowrap">
                <SentimentBadge :view-bps="signals[p.ticker]?.view_bps ?? null" />
              </td>
            </tr>
          </tbody>
          <tfoot v-if="v">
            <tr>
              <td>
                <b>{{ t('positions.total') }}</b>
              </td>
              <td></td>
              <td></td>
              <td></td>
              <td class="num nowrap">
                <b>{{ fmtMoney(n(v.market_value), 0) }}</b>
              </td>
              <td class="nowrap">
                {{
                  fmtPercent(
                    positions.reduce((s, p) => s + (p.weight ?? 0), 0),
                    1,
                  )
                }}
              </td>
              <td class="num nowrap">
                <span class="trend" :class="pctCls(n(v.day_pnl))">{{ signed(n(v.day_pnl)) }}</span>
              </td>
              <td class="num nowrap">
                <span class="trend" :class="pctCls(n(v.pnl))">{{ signed(n(v.pnl)) }}</span>
              </td>
              <td class="num nowrap">
                <span class="trend" :class="pctCls(v.pnl_pct)">{{
                  fmtPercent(v.pnl_pct, 1, true)
                }}</span>
              </td>
              <td colspan="4" class="xs mut">
                {{ t('positions.cash') }}: {{ fmtMoney(n(v.cash)) }}
              </td>
            </tr>
          </tfoot>
        </table>
      </div>
      <div class="card-f xs mut">
        {{ t('positions.footer') }} {{ t('analysis.footer') }}
        <span v-if="v && !v.complete">
          {{ t('portfolio.attention.missingPrice', { tickers: v.missing.join(', ') }) }}</span
        >
      </div>
    </StateBlock>
  </div>

  <div class="grid g-2 mt16">
    <div class="card">
      <div class="card-h">
        <div class="card-title">
          {{ t('analysis.scatter') }}<InfoTip :text="t('analysis.scatterTip')" />
        </div>
        <span class="xs mut">{{ t('analysis.ytdShort') }}</span>
      </div>
      <div class="card-b">
        <div class="chart-box">
          <ApexChart
            v-if="Object.keys(stats).length"
            type="scatter"
            :series="scatter"
            :options="scatterOptions"
            :height="320"
          />
          <div v-else class="empty">{{ t('analysis.scatterEmpty') }}</div>
        </div>
      </div>
    </div>
    <div class="card">
      <div class="card-h">
        <div class="card-title">
          {{ t('market.sectorBets') }}<InfoTip :text="t('market.tips.sectorBets')" />
        </div>
        <SegmentedControl
          v-model="bench"
          :options="[
            { value: 'SPY', label: 'S&P 500' },
            { value: 'QQQ', label: 'NASDAQ 100' },
          ]"
        />
      </div>
      <div v-if="betRows.length" style="overflow-x: auto">
        <table class="tbl wtbl-compact">
          <thead>
            <tr>
              <th>{{ t('market.sector') }}</th>
              <th class="num">{{ t('market.myPortfolio') }}</th>
              <th class="num">{{ bench }}</th>
              <th class="num">{{ t('market.bet') }}</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="r in betRows" :key="r.name">
              <td>{{ $te(`sectors.${r.name}`) ? t(`sectors.${r.name}`) : r.name }}</td>
              <td class="num">{{ fmtPercent(r.portfolio, 1) }}</td>
              <td class="num mut">{{ fmtPercent(r.benchmark, 1) }}</td>
              <td class="num nowrap">
                <span class="trend" :class="r.diff > 0.5 ? 'up' : r.diff < -0.5 ? 'down' : 'flat'"
                  >{{ fmtNumber(r.diff, 1, true) }} {{ t('common.pp') }}</span
                >
              </td>
            </tr>
          </tbody>
        </table>
      </div>
      <div v-else class="card-b">
        <div class="empty">{{ noData() }}</div>
      </div>
      <div class="card-f xs mut">
        {{ t('analysis.kpi.sectors') }}: {{ sectorCount }} {{ t('analysis.of11') }} ·
        {{ t('analysis.activeSector', { x: fmtPercent(activeSectorShare, 1) }) }}
      </div>
    </div>
  </div>

  <PositionDetailModal
    :position="selected"
    :view="selected ? (signals[selected.ticker] ?? null) : null"
    :portfolio-id="portfolio.id"
    :open="!!selected"
    @close="selected = null"
  />
</template>
