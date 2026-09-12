<script setup lang="ts">
import { computed, ref } from 'vue'
import { useI18n } from 'vue-i18n'

import type { FinancialMetricRecord } from '@/api/types'
import ApexChart from '@/components/ApexChart.vue'
import InfoTip from '@/components/InfoTip.vue'
import SegmentedControl from '@/components/SegmentedControl.vue'
import { fmtNumber, fmtPercent, noData } from '@/utils/format'

const props = defineProps<{ history: FinancialMetricRecord[] }>()
const { t } = useI18n()
const view = ref<'margins' | 'returns' | 'growth' | 'leverage' | 'valuation'>('margins')

const VIEWS: Record<
  string,
  { kind: FinancialMetricRecord['kind']; series: { key: string; field: string }[]; pct: boolean }
> = {
  margins: {
    kind: 'ratios',
    pct: true,
    series: [
      { key: 'gross_margin', field: 'grossProfitMargin' },
      { key: 'operating_margin', field: 'operatingProfitMargin' },
      { key: 'net_margin', field: 'netProfitMargin' },
    ],
  },
  returns: {
    kind: 'key_metrics',
    pct: true,
    series: [
      { key: 'roe', field: 'returnOnEquity' },
      { key: 'roic', field: 'returnOnInvestedCapital' },
    ],
  },
  growth: {
    kind: 'growth',
    pct: true,
    series: [
      { key: 'revenue_growth', field: 'revenueGrowth' },
      { key: 'net_income_growth', field: 'netIncomeGrowth' },
      { key: 'eps_growth', field: 'epsgrowth' },
    ],
  },
  leverage: {
    kind: 'ratios',
    pct: false,
    series: [
      { key: 'debt_to_equity', field: 'debtToEquityRatio' },
      { key: 'current_ratio', field: 'currentRatio' },
      { key: 'interest_coverage', field: 'interestCoverageRatio' },
    ],
  },
  valuation: {
    kind: 'ratios',
    pct: false,
    series: [
      { key: 'pe', field: 'priceToEarningsRatio' },
      { key: 'ps', field: 'priceToSalesRatio' },
      { key: 'pb', field: 'priceToBookRatio' },
    ],
  },
}
const rows = computed(() => {
  const spec = VIEWS[view.value]
  return props.history.filter((r) => r.kind === spec.kind).slice(-24)
})
const series = computed(() => {
  const spec = VIEWS[view.value]
  return spec.series.map((s) => ({
    name: t(`company.kf.${s.key}`),
    data: rows.value.map((r) => {
      const v = r.values[s.field]
      if (v == null) return null
      const n = spec.pct ? v * 100 : v
      return Math.round(n * 100) / 100
    }),
  }))
})
const options = computed(() => {
  const spec = VIEWS[view.value]
  return {
    chart: { type: 'line', toolbar: { show: false }, fontFamily: 'inherit' },
    stroke: { width: 2, curve: 'straight' },
    colors: ['#206bc4', '#2fb344', '#f59f00'],
    markers: { size: 3 },
    xaxis: {
      categories: rows.value.map((r) => `${r.fiscal_period} ${r.fiscal_year ?? ''}`.trim()),
      labels: { style: { fontSize: '11px' }, rotate: -45 },
    },
    yaxis: {
      labels: {
        formatter: (v: number) => (spec.pct ? fmtPercent(v, 0) : fmtNumber(v, 1)),
        style: { fontSize: '11px' },
      },
    },
    legend: { position: 'top', fontSize: '12px' },
    dataLabels: { enabled: false },
    grid: { borderColor: '#eef1f5' },
    tooltip: { y: { formatter: (v: number) => (spec.pct ? fmtPercent(v, 1) : fmtNumber(v, 2)) } },
  }
})
</script>

<template>
  <div class="card">
    <div class="card-h">
      <div class="card-title">
        {{ t('company.metricsHistory') }}<InfoTip :text="t('company.tips.metricsHistory')" />
      </div>
      <SegmentedControl
        v-model="view"
        :options="Object.keys(VIEWS).map((k) => ({ value: k, label: t(`company.mhViews.${k}`) }))"
      />
    </div>
    <div class="card-b">
      <div class="chart-box">
        <ApexChart
          v-if="rows.length"
          type="line"
          :series="series"
          :options="options"
          :height="300"
        />
        <div v-else class="empty">{{ noData() }}</div>
      </div>
      <div class="xs mut mt4">{{ t('company.metricsHistoryNote') }}</div>
    </div>
  </div>
</template>
