<script setup lang="ts">
import { computed } from 'vue'
import { useI18n } from 'vue-i18n'

import type { Outcomes } from '@/api/types'
import ApexChart from '@/components/ApexChart.vue'
import { fmtDate, fmtMoney, fmtPercent } from '@/utils/format'

/**
 * «Що це означає в грошах»: histogram of rolling 12-month outcomes of the capped equal-weight
 * universe. `amount` turns percentages into money (the caller names the source); `range`
 * shades the person's comfortable band. Always an illustration — the footer says so.
 */
const props = defineProps<{
  outcomes: Outcomes | null
  loading?: boolean
  amount?: number | null
  amountSource?: string
  range?: [number, number] | null
  height?: number
}>()
const { t } = useI18n()
const money = (pct: number) =>
  props.amount ? ` (${pct < 0 ? '−' : '+'}${fmtMoney((Math.abs(pct) / 100) * props.amount)})` : ''
const inRange = (bin: { from: number; to: number }) =>
  !!props.range && bin.to > props.range[0] && bin.from < props.range[1]
const series = computed(() => [
  {
    name: t('riskProfile.outcomes.shareOfYears'),
    data: (props.outcomes?.bins ?? []).map((b) => ({
      x: b.open
        ? b.from < 0
          ? `≤ ${b.to}%`
          : `≥ +${b.from}%`
        : `${b.from > 0 ? '+' : ''}${b.from}…${b.to > 0 ? '+' : ''}${b.to}%`,
      y: b.share,
      fillColor: b.to <= 0 ? '#d63939' : inRange(b) ? '#206bc4' : '#a8c5e8',
    })),
  },
])
const options = computed(() => ({
  chart: {
    type: 'bar',
    toolbar: { show: false },
    fontFamily: 'inherit',
    animations: { enabled: false },
  },
  plotOptions: { bar: { columnWidth: '80%', borderRadius: 2, distributed: false } },
  xaxis: {
    labels: {
      rotate: -45,
      rotateAlways: true,
      style: { fontSize: '9px' },
      hideOverlappingLabels: true,
    },
  },
  yaxis: {
    labels: { formatter: (v: number) => `${Math.round(v)}%`, style: { fontSize: '10px' } },
    title: { text: t('riskProfile.outcomes.shareOfYears'), style: { fontSize: '10px' } },
  },
  legend: { show: false },
  dataLabels: { enabled: false },
  grid: { borderColor: '#eef1f5' },
  tooltip: {
    y: { formatter: (v: number) => `${v.toFixed(1)}% ${t('riskProfile.outcomes.ofWindows')}` },
  },
}))
</script>

<template>
  <div>
    <div v-if="loading" class="mut sm" aria-busy="true">{{ t('common.loading') }}</div>
    <div v-else-if="!outcomes" class="empty">{{ t('riskProfile.outcomes.unavailable') }}</div>
    <template v-else>
      <div class="grid g-3 outcomes-kpis">
        <div>
          <div class="subheader">{{ t('riskProfile.outcomes.typical') }}</div>
          <div class="kpi-val" :class="outcomes.p50 >= 0 ? 'up' : 'down'">
            {{ fmtPercent(outcomes.p50, 1, true) }}
          </div>
          <div class="kpi-note">
            {{ t('riskProfile.outcomes.median') }}{{ money(outcomes.p50) }}
          </div>
        </div>
        <div>
          <div class="subheader">{{ t('riskProfile.outcomes.bad') }}</div>
          <div class="kpi-val down">{{ fmtPercent(outcomes.p10, 1, true) }}</div>
          <div class="kpi-note">{{ t('riskProfile.outcomes.p10') }}{{ money(outcomes.p10) }}</div>
        </div>
        <div>
          <div class="subheader">{{ t('riskProfile.outcomes.drawdown') }}</div>
          <div class="kpi-val down">{{ fmtPercent(outcomes.max_drawdown, 1) }}</div>
          <div class="kpi-note">
            {{ t('riskProfile.outcomes.worstYear', { v: fmtPercent(outcomes.worst, 1, true) })
            }}{{ money(outcomes.worst) }}
          </div>
        </div>
      </div>
      <ApexChart type="bar" :series="series" :options="options" :height="height ?? 220" />
      <div class="xs mut">
        {{
          t('riskProfile.outcomes.footer', {
            from: fmtDate(outcomes.start),
            to: fmtDate(outcomes.end),
            n: outcomes.n_windows,
            companies: outcomes.universe_size,
            negative: fmtPercent(outcomes.share_negative, 0),
          })
        }}
        <span v-if="amount && amountSource">
          {{
            t('riskProfile.outcomes.amountSource', {
              source: amountSource,
              amount: fmtMoney(amount),
            })
          }}</span
        >
        <span v-if="range"> {{ t('riskProfile.outcomes.rangeNote') }}</span>
      </div>
      <div class="xs mut mt4">
        <b>{{ t('riskProfile.outcomes.disclaimer') }}</b>
      </div>
    </template>
  </div>
</template>
