<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'

import { marketApi } from '@/api/market'
import type { MacroResponse, MarketsOverview, SectorSnapshot, TreasuryResponse } from '@/api/types'
import ApexChart from '@/components/ApexChart.vue'
import InfoTip from '@/components/InfoTip.vue'
import PageHeader from '@/components/PageHeader.vue'
import SegmentedControl from '@/components/SegmentedControl.vue'
import StateBlock from '@/components/StateBlock.vue'
import { useAsync } from '@/composables/useAsync'
import { usePortfolioStore } from '@/stores/portfolio'
import { fmtDate, fmtDateShort, fmtMoney, fmtNumber, fmtPercent, noData } from '@/utils/format'

const { t, locale } = useI18n()
const store = usePortfolioStore()
const overview = useAsync<MarketsOverview>(() => marketApi.marketsOverview())
const sectorsToday = ref<{ date: string | null; rows: SectorSnapshot[] }>({ date: null, rows: [] })
const sectorHistory = ref<SectorSnapshot[]>([])
const industries = ref<SectorSnapshot[]>([])
const treasury = ref<TreasuryResponse | null>(null)
const macro = ref<MacroResponse | null>(null)
const sectorPick = ref('')
const sectorRange = ref<'3M' | '1Y'>('1Y')

async function loadAll() {
  await overview.run()
  await store.load()
  if (store.selected) await store.loadValuation()
  ;[sectorsToday.value, treasury.value, macro.value] = await Promise.all([
    marketApi.sectorSnapshot('sector', 1),
    marketApi.treasury(3650),
    marketApi.macro(['CPI', 'inflationRate', 'unemploymentRate', 'federalFunds'], 3650),
  ])
  const ind = await marketApi.sectorSnapshot('industry', 1)
  industries.value = ind.rows
  const hist = await marketApi.sectorSnapshot('sector', 400)
  sectorHistory.value = hist.rows
  if (!sectorPick.value) sectorPick.value = sectorsToday.value.rows[0]?.name ?? ''
}
onMounted(loadAll)
watch(locale, loadAll)

const snapshotTime = computed(() => {
  const iso = overview.data.value?.quote_at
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

// --- sectors -----------------------------------------------------------------
const heldSectors = computed(() => new Set(Object.keys(store.valuation?.by_sector ?? {})))
const sectorBars = computed(() =>
  [...sectorsToday.value.rows]
    .filter((r) => r.average_change != null)
    .sort((a, b) => (b.average_change ?? 0) - (a.average_change ?? 0)),
)
const sectorBarSeries = computed(() => [
  {
    name: t('market.dayChange'),
    data: sectorBars.value.map((r) => Math.round((r.average_change ?? 0) * 100) / 100),
  },
])
const sectorBarOptions = computed(() => ({
  chart: { type: 'bar', toolbar: { show: false }, fontFamily: 'inherit' },
  plotOptions: { bar: { horizontal: true, barHeight: '60%', borderRadius: 3, distributed: true } },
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
const sectorNames = computed(() => sectorsToday.value.rows.map((r) => r.name).sort())
const sectorSeriesRows = computed(() => {
  const days = sectorRange.value === '3M' ? 66 : 260
  const rows = sectorHistory.value
    .filter((r) => r.name === sectorPick.value)
    .sort((a, b) => (a.date < b.date ? -1 : 1))
  return rows.slice(-days)
})
const sectorCumSeries = computed(() => {
  let level = 100
  const data = sectorSeriesRows.value.map((r) => {
    level *= 1 + (r.average_change ?? 0) / 100
    return { x: r.date, y: Math.round((level - 100) * 100) / 100 }
  })
  return [{ name: t('market.cumChange', { sector: sectorPick.value }), data }]
})
const sectorPeSeries = computed(() => [
  {
    name: t('market.sectorPeLabel'),
    data: sectorSeriesRows.value
      .filter((r) => r.pe != null)
      .map((r) => ({ x: r.date, y: Math.round((r.pe ?? 0) * 10) / 10 })),
  },
])
const lineOptions = (fmt: (v: number) => string, color = '#206bc4') => ({
  chart: {
    type: 'line',
    toolbar: { show: false },
    fontFamily: 'inherit',
    zoom: { enabled: false },
  },
  stroke: { width: 2, curve: 'straight' },
  colors: [color],
  xaxis: { type: 'datetime', labels: { style: { fontSize: '11px' }, datetimeUTC: false } },
  yaxis: { labels: { formatter: fmt, style: { fontSize: '11px' } } },
  dataLabels: { enabled: false },
  legend: { show: false },
  grid: { borderColor: '#eef1f5' },
  tooltip: { x: { format: 'dd MMM yyyy' }, y: { formatter: fmt } },
})
const sectorPeTable = computed(() =>
  [...sectorsToday.value.rows]
    .filter((r) => r.pe != null)
    .sort((a, b) => (a.pe ?? 0) - (b.pe ?? 0)),
)

// --- rates & macro -------------------------------------------------------------
const TENORS: { key: keyof NonNullable<TreasuryResponse['rows'][number]>; label: string }[] = [
  { key: 'month1', label: '1M' },
  { key: 'month3', label: '3M' },
  { key: 'month6', label: '6M' },
  { key: 'year1', label: '1Y' },
  { key: 'year2', label: '2Y' },
  { key: 'year5', label: '5Y' },
  { key: 'year10', label: '10Y' },
  { key: 'year20', label: '20Y' },
  { key: 'year30', label: '30Y' },
]
const latestCurve = computed(() => treasury.value?.rows[0] ?? null)
const yearAgoCurve = computed(() => {
  const rows = treasury.value?.rows ?? []
  if (!rows.length) return null
  const target = new Date(rows[0].date)
  target.setFullYear(target.getFullYear() - 1)
  const iso = target.toISOString().slice(0, 10)
  return rows.find((r) => r.date <= iso) ?? null
})
const curveSeries = computed(() => {
  const out = []
  if (latestCurve.value)
    out.push({
      name: fmtDate(latestCurve.value.date),
      data: TENORS.map((x) => latestCurve.value?.[x.key] ?? null),
    })
  if (yearAgoCurve.value)
    out.push({
      name: fmtDate(yearAgoCurve.value.date),
      data: TENORS.map((x) => yearAgoCurve.value?.[x.key] ?? null),
    })
  return out
})
const curveOptions = computed(() => ({
  chart: { type: 'line', toolbar: { show: false }, fontFamily: 'inherit' },
  stroke: { width: [3, 2], curve: 'smooth', dashArray: [0, 5] },
  colors: ['#206bc4', '#9aa6b5'],
  markers: { size: 4 },
  xaxis: { categories: TENORS.map((x) => x.label), labels: { style: { fontSize: '11px' } } },
  yaxis: { labels: { formatter: (v: number) => fmtPercent(v, 1), style: { fontSize: '11px' } } },
  legend: { position: 'top', fontSize: '12px' },
  dataLabels: { enabled: false },
  grid: { borderColor: '#eef1f5' },
  tooltip: { y: { formatter: (v: number) => fmtPercent(v, 2) } },
}))
const tenYearSeries = computed(() => [
  {
    name: '10Y',
    data: [...(treasury.value?.rows ?? [])]
      .reverse()
      .filter((r) => r.year10 != null)
      .map((r) => ({ x: r.date, y: r.year10 })),
  },
  {
    name: '3M',
    data: [...(treasury.value?.rows ?? [])]
      .reverse()
      .filter((r) => r.month3 != null)
      .map((r) => ({ x: r.date, y: r.month3 })),
  },
])
const tenYearOptions = computed(() => ({
  ...lineOptions((v: number) => fmtPercent(v, 1)),
  colors: ['#206bc4', '#f59f00'],
  legend: { show: true, position: 'top', fontSize: '12px' },
}))
const INDICATORS = [
  { key: 'CPI', fmt: (v: number) => fmtNumber(v, 1), unit: 'index' },
  { key: 'inflationRate', fmt: (v: number) => fmtPercent(v, 1), unit: 'pct' },
  { key: 'unemploymentRate', fmt: (v: number) => fmtPercent(v, 1), unit: 'pct' },
  { key: 'federalFunds', fmt: (v: number) => fmtPercent(v, 2), unit: 'pct' },
]
function indicator(key: string) {
  const series = macro.value?.series[key] ?? []
  const last = series.at(-1)
  const prev = series.at(-2)
  const yearAgo = series.length
    ? series.find(
        (p) =>
          p.date >=
          new Date(new Date(last?.date ?? '').getTime() - 365 * 86400000)
            .toISOString()
            .slice(0, 10),
      )
    : undefined
  return { series, last, prev, yearAgo }
}
const sparkOptions = (color: string) => ({
  chart: { type: 'area', sparkline: { enabled: true }, fontFamily: 'inherit' },
  stroke: { width: 2, curve: 'smooth' },
  colors: [color],
  fill: { type: 'gradient', gradient: { opacityFrom: 0.35, opacityTo: 0.02 } },
  tooltip: { x: { format: 'dd MMM yyyy' }, y: { formatter: (v: number) => fmtNumber(v, 2) } },
  xaxis: { type: 'datetime' },
})

// --- benchmark comparison ------------------------------------------------------
const bench = ref<'SPY' | 'QQQ'>('SPY')
const betRows = computed(() => {
  const mine = store.valuation?.by_sector ?? {}
  const theirs = overview.data.value?.benchmark_weights[bench.value] ?? []
  const names = new Set([...Object.keys(mine), ...theirs.map((x) => x.sector)])
  return [...names]
    .map((name) => {
      const p = mine[name] ?? 0
      const b = theirs.find((x) => x.sector === name)?.weight_pct ?? 0
      return { name, portfolio: p, benchmark: b, diff: p - b }
    })
    .sort((a, b) => Math.abs(b.diff) - Math.abs(a.diff))
})
</script>

<template>
  <PageHeader
    :pretitle="t('market.pretitle', { time: snapshotTime || '—' })"
    :title="t('market.title')"
    :sub="t('market.sub')"
  />
  <StateBlock
    :loading="overview.loading.value"
    :error="overview.error.value"
    :empty="false"
    @retry="loadAll"
  >
    <div class="grid g-4" style="margin-bottom: 16px">
      <div v-for="b in overview.data.value?.benchmarks ?? []" :key="b.ticker" class="card kpi">
        <div class="card-b">
          <div class="row-sb">
            <span class="subheader">{{ b.ticker }} · {{ b.name }}</span>
            <span
              v-if="b.change_pct != null"
              class="trend"
              :class="b.change_pct >= 0 ? 'up' : 'down'"
              >{{ fmtPercent(b.change_pct, 2, true) }}</span
            >
          </div>
          <div class="kpi-row">
            <span class="kpi-val">{{ b.price ? fmtMoney(Number(b.price), 2) : noData() }}</span>
          </div>
          <div v-if="b.year_low && b.year_high" class="kpi-note">
            {{ t('market.range52') }} {{ fmtMoney(Number(b.year_low), 0) }}–{{
              fmtMoney(Number(b.year_high), 0)
            }}
            · {{ t('market.avg200') }}
            {{ b.price_avg_200 ? fmtMoney(Number(b.price_avg_200), 0) : '—' }}
          </div>
        </div>
      </div>
      <div class="card kpi">
        <div class="card-b">
          <div class="row-sb">
            <span class="subheader">{{ t('market.riskFreeCard') }}</span>
            <InfoTip :text="t('market.tips.riskFree')" align="right" />
          </div>
          <div class="kpi-row">
            <span class="kpi-val">{{
              treasury?.risk_free ? fmtPercent(treasury.risk_free.rate_pct, 2) : noData()
            }}</span>
            <span class="mut sm">{{ t('market.tbill3m') }}</span>
          </div>
          <div class="kpi-note">
            10Y {{ latestCurve?.year10 != null ? fmtPercent(latestCurve.year10, 2) : '—' }} ·
            {{ t('market.spread') }}
            <b
              v-if="latestCurve?.year10 != null && latestCurve?.year2 != null"
              :class="latestCurve.year10 - latestCurve.year2 >= 0 ? 'up' : 'down'"
              >{{ fmtNumber((latestCurve.year10 - latestCurve.year2) * 100, 0) }}
              {{ t('common.bps') }}</b
            >
          </div>
        </div>
      </div>
      <div class="card kpi">
        <div class="card-b">
          <div class="row-sb">
            <span class="subheader">{{ t('market.riskPremium') }}</span>
            <InfoTip :text="t('market.tips.riskPremium')" align="right" />
          </div>
          <div class="kpi-row">
            <span class="kpi-val">{{
              macro?.risk_premium?.total_equity_risk_premium != null
                ? fmtPercent(macro.risk_premium.total_equity_risk_premium, 2)
                : noData()
            }}</span>
            <span class="mut sm">{{ t('market.us') }}</span>
          </div>
          <div class="kpi-note">{{ t('market.riskPremiumNote') }}</div>
        </div>
      </div>
    </div>

    <div class="grid g-2" style="margin-bottom: 16px">
      <div class="card">
        <div class="card-h">
          <div class="card-title">
            {{ t('market.sectorsToday') }}<InfoTip :text="t('market.tips.sectors')" />
          </div>
          <span class="xs mut">{{
            sectorsToday.date ? t('market.asOfDate', { date: fmtDate(sectorsToday.date) }) : ''
          }}</span>
        </div>
        <div class="card-b">
          <div class="chart-box">
            <ApexChart
              v-if="sectorBars.length"
              type="bar"
              :series="sectorBarSeries"
              :options="sectorBarOptions"
              :height="330"
            />
            <div v-else class="empty">{{ noData() }}</div>
          </div>
          <div class="xs mut mt4">{{ t('market.sectorsNote') }}</div>
        </div>
      </div>
      <div class="card">
        <div class="card-h">
          <div class="card-title">{{ t('market.sectorHistory') }}</div>
          <div class="row" style="gap: 8px">
            <select v-model="sectorPick" class="select" style="max-width: 200px">
              <option v-for="n in sectorNames" :key="n" :value="n">{{ n }}</option>
            </select>
            <SegmentedControl
              v-model="sectorRange"
              :options="[
                { value: '3M', label: '3M' },
                { value: '1Y', label: '1Y' },
              ]"
            />
          </div>
        </div>
        <div class="card-b">
          <div class="chart-box">
            <ApexChart
              v-if="sectorSeriesRows.length"
              type="line"
              :series="sectorCumSeries"
              :options="lineOptions((v) => fmtPercent(v, 1, true))"
              :height="180"
            />
            <div v-else class="empty">{{ noData() }}</div>
          </div>
          <div class="chart-box mt8">
            <ApexChart
              v-if="sectorSeriesRows.some((r) => r.pe != null)"
              type="line"
              :series="sectorPeSeries"
              :options="lineOptions((v) => `${fmtNumber(v, 1)}×`, '#ae3ec9')"
              :height="150"
            />
          </div>
          <div class="xs mut mt4">{{ t('market.sectorHistoryNote') }}</div>
        </div>
      </div>
    </div>

    <div class="grid g-2" style="margin-bottom: 16px">
      <div class="card">
        <div class="card-h">
          <div class="card-title">
            {{ t('market.curve') }}<InfoTip :text="t('market.tips.curve')" />
          </div>
          <span class="xs mut">{{
            latestCurve ? t('market.asOfDate', { date: fmtDate(latestCurve.date) }) : ''
          }}</span>
        </div>
        <div class="card-b">
          <div class="chart-box">
            <ApexChart
              v-if="curveSeries.length"
              type="line"
              :series="curveSeries"
              :options="curveOptions"
              :height="240"
            />
            <div v-else class="empty">{{ noData() }}</div>
          </div>
        </div>
      </div>
      <div class="card">
        <div class="card-h">
          <div class="card-title">{{ t('market.ratesHistory') }}</div>
          <span class="xs mut">{{ t('market.tenYears') }}</span>
        </div>
        <div class="card-b">
          <div class="chart-box">
            <ApexChart
              v-if="tenYearSeries[0].data.length"
              type="line"
              :series="tenYearSeries"
              :options="tenYearOptions"
              :height="240"
            />
            <div v-else class="empty">{{ noData() }}</div>
          </div>
        </div>
      </div>
    </div>

    <div class="grid g-4" style="margin-bottom: 16px">
      <div v-for="ind in INDICATORS" :key="ind.key" class="card kpi">
        <div class="card-b">
          <div class="row-sb">
            <span class="subheader">{{ t(`market.ind.${ind.key}`) }}</span>
            <InfoTip :text="t(`market.tips.${ind.key}`)" align="right" />
          </div>
          <div class="kpi-row">
            <span class="kpi-val">{{
              indicator(ind.key).last ? ind.fmt(indicator(ind.key).last!.value) : noData()
            }}</span>
            <span
              v-if="indicator(ind.key).prev"
              class="trend"
              :class="
                (indicator(ind.key).last?.value ?? 0) >= (indicator(ind.key).prev?.value ?? 0)
                  ? 'up'
                  : 'down'
              "
            >
              {{
                fmtNumber(
                  (indicator(ind.key).last?.value ?? 0) - (indicator(ind.key).prev?.value ?? 0),
                  2,
                  true,
                )
              }}
            </span>
          </div>
          <div class="kpi-note">
            {{
              indicator(ind.key).last
                ? t('market.asOfDate', { date: fmtDate(indicator(ind.key).last!.date) })
                : ''
            }}
          </div>
          <div v-if="indicator(ind.key).series.length > 2" class="mt4">
            <ApexChart
              type="area"
              :series="[
                {
                  name: ind.key,
                  data: indicator(ind.key).series.map((p) => ({ x: p.date, y: p.value })),
                },
              ]"
              :options="sparkOptions('#206bc4')"
              :height="48"
            />
          </div>
        </div>
      </div>
    </div>

    <div class="grid g-2" style="margin-bottom: 16px">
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
          <table class="tbl">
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
                <td>
                  <b>{{ r.name }}</b>
                </td>
                <td class="num">{{ fmtPercent(r.portfolio, 1) }}</td>
                <td class="num mut">{{ fmtPercent(r.benchmark, 1) }}</td>
                <td class="num">
                  <span class="trend" :class="r.diff > 0.5 ? 'up' : r.diff < -0.5 ? 'down' : 'flat'"
                    >{{ fmtNumber(r.diff, 1, true) }} {{ t('common.pp') }}</span
                  >
                </td>
              </tr>
            </tbody>
          </table>
        </div>
        <div v-else class="card-b">
          <div class="empty">{{ t('market.noPortfolio') }}</div>
        </div>
        <div class="card-f">{{ t('market.sectorBetsFooter') }}</div>
      </div>
      <div class="card">
        <div class="card-h">
          <div class="card-title">
            {{ t('market.movers') }}<InfoTip :text="t('market.tips.movers')" />
          </div>
          <span class="xs mut">{{ t('market.universeOnly') }}</span>
        </div>
        <div class="grid g-2" style="gap: 0">
          <table class="tbl">
            <thead>
              <tr>
                <th>{{ t('market.gainers') }}</th>
                <th class="num">%</th>
              </tr>
            </thead>
            <tbody>
              <tr
                v-for="m in overview.data.value?.gainers ?? []"
                :key="m.ticker"
                class="rowlink"
                @click="$router.push({ name: 'company', params: { ticker: m.ticker } })"
              >
                <td>
                  <span class="tick"
                    >{{ m.ticker }}<small>{{ m.name }}</small></span
                  >
                </td>
                <td class="num">
                  <span class="trend up">{{ fmtPercent(m.change_pct ?? 0, 2, true) }}</span>
                </td>
              </tr>
            </tbody>
          </table>
          <table class="tbl">
            <thead>
              <tr>
                <th>{{ t('market.losers') }}</th>
                <th class="num">%</th>
              </tr>
            </thead>
            <tbody>
              <tr
                v-for="m in overview.data.value?.losers ?? []"
                :key="m.ticker"
                class="rowlink"
                @click="$router.push({ name: 'company', params: { ticker: m.ticker } })"
              >
                <td>
                  <span class="tick"
                    >{{ m.ticker }}<small>{{ m.name }}</small></span
                  >
                </td>
                <td class="num">
                  <span class="trend down">{{ fmtPercent(m.change_pct ?? 0, 2, true) }}</span>
                </td>
              </tr>
            </tbody>
          </table>
        </div>
        <div class="card-f">{{ t('market.moversFooter', { time: snapshotTime || '—' }) }}</div>
      </div>
    </div>

    <div class="grid g-2" style="margin-bottom: 16px">
      <div class="card">
        <div class="card-h">
          <div class="card-title">
            {{ t('market.recent8k') }}<InfoTip :text="t('market.tips.recent8k')" />
          </div>
          <RouterLink :to="{ name: 'calendar' }" class="sm">{{
            t('portfolio.events.calendar')
          }}</RouterLink>
        </div>
        <table class="tbl">
          <tbody>
            <tr v-for="e in overview.data.value?.recent_8k ?? []" :key="e.id">
              <td class="sm">{{ fmtDateShort(e.date) }}</td>
              <td>
                <b>{{ e.ticker }}</b> · {{ t('calendar.filing8k') }}
              </td>
              <td>
                <a
                  v-if="e.payload.final_link || e.payload.link"
                  :href="String(e.payload.final_link || e.payload.link)"
                  target="_blank"
                  rel="noopener"
                  class="sm"
                  >EDGAR ↗</a
                >
              </td>
            </tr>
            <tr v-if="!overview.data.value?.recent_8k?.length">
              <td colspan="3">
                <div class="empty">{{ noData() }}</div>
              </td>
            </tr>
          </tbody>
        </table>
      </div>
      <div class="card">
        <div class="card-h">
          <div class="card-title">
            {{ t('market.universeIntegrity')
            }}<InfoTip :text="t('market.tips.universeIntegrity')" />
          </div>
          <span class="xs mut">{{ t('market.sp500Changes') }}</span>
        </div>
        <div style="max-height: 360px; overflow-y: auto">
          <table class="tbl">
            <tbody>
              <tr v-for="(m, i) in overview.data.value?.membership_changes ?? []" :key="i">
                <td class="sm">{{ fmtDate(m.date) }}</td>
                <td class="sm">
                  <span v-if="m.removed_ticker" class="badge b-red"
                    >{{ t('market.removed') }} {{ m.removed_ticker }}</span
                  >
                  <span
                    v-if="m.symbol"
                    class="badge b-green"
                    :style="m.removed_ticker ? 'margin-left:6px' : ''"
                    >{{ t('market.added') }} {{ m.symbol }}</span
                  >
                  <small class="mut" style="display: block">{{ m.reason }}</small>
                </td>
              </tr>
              <tr v-if="!overview.data.value?.membership_changes?.length">
                <td colspan="2">
                  <div class="empty">{{ noData() }}</div>
                </td>
              </tr>
            </tbody>
          </table>
        </div>
        <div class="card-f">{{ t('market.universeIntegrityFooter') }}</div>
      </div>
    </div>

    <div class="card">
      <div class="card-h">
        <div class="card-title">{{ t('market.sectorPeTable') }}</div>
        <span class="xs mut">{{
          sectorsToday.date ? t('market.asOfDate', { date: fmtDate(sectorsToday.date) }) : ''
        }}</span>
      </div>
      <div style="overflow-x: auto">
        <table class="tbl">
          <thead>
            <tr>
              <th>{{ t('market.sector') }}</th>
              <th class="num">{{ t('market.dayChange') }}</th>
              <th class="num">{{ t('market.sectorPeLabel') }}</th>
              <th class="num">{{ t('market.inPortfolioCol') }}</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="r in sectorPeTable" :key="r.name">
              <td>
                <b>{{ r.name }}</b>
              </td>
              <td class="num">
                <span class="trend" :class="(r.average_change ?? 0) >= 0 ? 'up' : 'down'">{{
                  fmtPercent(r.average_change ?? 0, 2, true)
                }}</span>
              </td>
              <td class="num">{{ r.pe != null ? `${fmtNumber(r.pe, 1)}×` : '—' }}</td>
              <td class="num">
                {{
                  store.valuation?.by_sector?.[r.name] != null
                    ? fmtPercent(store.valuation.by_sector[r.name], 1)
                    : '—'
                }}
              </td>
            </tr>
          </tbody>
        </table>
      </div>
      <div class="card-f">{{ t('market.footer') }}</div>
    </div>
  </StateBlock>
</template>
