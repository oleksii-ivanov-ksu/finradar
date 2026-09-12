<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'

import { analysisApi } from '@/api/analysis'
import { marketApi } from '@/api/market'
import type { InvestmentView, MarketsOverview, Portfolio, Valuation } from '@/api/types'
import InfoTip from '@/components/InfoTip.vue'
import SegmentedControl from '@/components/SegmentedControl.vue'
import ApexChart from '@/components/ApexChart.vue'
import SentimentBadge from '@/components/SentimentBadge.vue'
import StateBlock from '@/components/StateBlock.vue'
import ViewBadge from '@/components/ViewBadge.vue'
import { useAsync } from '@/composables/useAsync'
import { usePortfolioStore } from '@/stores/portfolio'
import { fmtDate, fmtMoney, fmtNumber, fmtPercent, noData } from '@/utils/format'

const props = defineProps<{ portfolio: Portfolio }>()
const store = usePortfolioStore()
const { t, locale } = useI18n()
const valuation = useAsync<Valuation>(() => store.loadValuation(true) as Promise<Valuation>)
const signals = ref<Record<string, InvestmentView>>({})
const stats = ref<Record<string, { ret: number; vol: number }>>({})

const benchWeights = ref<MarketsOverview['benchmark_weights']>({})
const bench = ref<'SPY' | 'QQQ'>('SPY')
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
    (valuation.data.value?.positions ?? []).map(async (p) => {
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
const v = computed(() => valuation.data.value)
const scatter = computed(() => [
  {
    name: 'positions',
    data: Object.entries(stats.value).map(([tk, s]) => ({
      x: Math.round(s.vol * 10) / 10,
      y: Math.round(s.ret * 10) / 10,
      t: tk,
    })),
  },
])
const scatterOptions = computed(() => ({
  colors: ['#206bc4'],
  markers: { size: 6 },
  dataLabels: {
    enabled: true,
    formatter: (_: number, o: { dataPointIndex: number }) =>
      Object.keys(stats.value)[o.dataPointIndex],
    offsetY: -8,
    style: { fontSize: '10px', colors: ['#667382'] },
    background: { enabled: false },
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
  legend: { show: false },
}))
const sectorCount = computed(
  () => new Set((v.value?.positions ?? []).map((p) => p.sector).filter(Boolean)).size,
)
</script>

<template>
  <div class="grid g-75">
    <div class="card">
      <div class="card-h">
        <div class="card-title">{{ t('analysis.title') }}</div>
        <RouterLink :to="{ name: 'operations' }" class="sm">{{ t('analysis.journal') }}</RouterLink>
      </div>
      <StateBlock
        :loading="valuation.loading.value"
        :error="valuation.error.value"
        :empty="!v?.positions.length"
        :empty-text="t('positions.empty')"
        @retry="load"
      >
        <div style="overflow-x: auto">
          <table class="tbl">
            <thead>
              <tr>
                <th>{{ t('positions.asset') }}</th>
                <th class="num">{{ t('analysis.share') }}</th>
                <th class="num">{{ t('analysis.price') }}</th>
                <th class="num">{{ t('analysis.day') }}</th>
                <th>{{ t('analysis.sentiment') }}</th>
                <th>{{ t('analysis.signal') }}</th>
              </tr>
            </thead>
            <tbody>
              <tr
                v-for="p in v?.positions"
                :key="p.ticker"
                class="rowlink"
                @click="$router.push({ name: 'company', params: { ticker: p.ticker } })"
              >
                <td>
                  <span class="mini-avatar">{{ p.ticker.slice(0, 2) }}</span
                  ><span class="tick"
                    >{{ p.ticker
                    }}<small
                      >{{ p.name }} · {{ p.sector || t('company.sectorUnknown') }}</small
                    ></span
                  >
                </td>
                <td class="num">{{ fmtPercent(p.weight, 1) }}</td>
                <td class="num">{{ p.price ? fmtMoney(Number(p.price), 2) : noData() }}</td>
                <td class="num">
                  <span class="trend" :class="(p.day_change_pct ?? 0) >= 0 ? 'up' : 'down'">{{
                    fmtPercent(p.day_change_pct, 1, true)
                  }}</span>
                </td>
                <td><SentimentBadge :view-bps="signals[p.ticker]?.view_bps ?? null" /></td>
                <td>
                  <ViewBadge
                    v-if="signals[p.ticker]"
                    :view-bps="signals[p.ticker].view_bps"
                    :confidence="signals[p.ticker].confidence"
                    :title="`${signals[p.ticker].filing_type}, ${fmtDate(signals[p.ticker].filing_date)}`"
                  /><span v-else class="mut sm">{{ t('analysis.noReport') }}</span>
                </td>
              </tr>
            </tbody>
          </table>
        </div>
        <div class="card-f">{{ t('analysis.footer') }}</div>
      </StateBlock>
    </div>
    <div class="grid" style="grid-template-columns: 1fr; gap: 16px; align-content: start">
      <div class="card">
        <div class="card-h">
          <div class="card-title">{{ t('analysis.scatter') }}</div>
        </div>
        <div class="card-b">
          <div class="chart-box">
            <ApexChart
              v-if="Object.keys(stats).length"
              type="scatter"
              :series="scatter"
              :options="scatterOptions"
              :height="250"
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
                <td>{{ r.name }}</td>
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
          <div class="empty">{{ noData() }}</div>
        </div>
        <div class="card-f">
          {{ t('analysis.activeSector', { x: fmtPercent(activeSectorShare, 1) }) }}
        </div>
      </div>
      <div class="card">
        <div class="card-h">
          <div class="card-title">{{ t('analysis.metrics') }}</div>
        </div>
        <div class="card-b">
          <div class="row-sb sm">
            <span class="mut">{{ t('analysis.sectorsOf') }}</span
            ><b>{{ sectorCount }} {{ t('analysis.of11') }}</b>
          </div>
          <div class="row-sb sm mt8">
            <span class="mut">{{ t('analysis.withSignal') }}</span
            ><b
              >{{ (v?.positions ?? []).filter((p) => signals[p.ticker]).length }} /
              {{ v?.positions.length ?? 0 }}</b
            >
          </div>
          <div class="row-sb sm mt8">
            <span class="mut">{{ t('analysis.profitable') }}</span
            ><b>{{ (v?.positions ?? []).filter((p) => (p.pnl_pct ?? 0) > 0).length }}</b>
          </div>
          <div class="xs mut mt8">{{ t('analysis.metricsNote') }}</div>
        </div>
      </div>
    </div>
  </div>
</template>
