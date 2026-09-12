<script setup lang="ts">
import { computed } from 'vue'
import { useI18n } from 'vue-i18n'

import type { Answers, ProfileDerived } from '@/api/types'
import ApexChart from '@/components/ApexChart.vue'

/** Five dimensions 0–100: knowledge, capacity, attitude, horizon, liquidity (+ previous version). */
const props = defineProps<{
  profile: ProfileDerived
  answers: Answers
  previous?: { profile: ProfileDerived; answers: Answers } | null
  height?: number
}>()
const { t } = useI18n()
const HORIZON: Record<string, number> = { '1': 10, '3': 30, '5': 50, '7': 70, '15': 100 }
const LIQUIDITY: Record<string, number> = { likely: 20, maybe: 60, unlikely: 100 }
function dims(profile: ProfileDerived, answers: Answers) {
  return [
    profile.knowledge_score,
    profile.capacity_score,
    profile.tolerance_score,
    HORIZON[String(answers.horizon ?? '')] ?? Math.min(100, profile.horizon_years * 7),
    LIQUIDITY[String(answers.liquidity_need ?? '')] ?? 60,
  ]
}
const series = computed(() => {
  const out = [{ name: t('riskProfile.radar.current'), data: dims(props.profile, props.answers) }]
  if (props.previous) {
    out.push({
      name: t('riskProfile.radar.previous'),
      data: dims(props.previous.profile, props.previous.answers),
    })
  }
  return out
})
const options = computed(() => ({
  chart: {
    type: 'radar',
    toolbar: { show: false },
    fontFamily: 'inherit',
    animations: { enabled: false },
  },
  xaxis: {
    categories: [
      t('riskProfile.dims.knowledge'),
      t('riskProfile.dims.capacity'),
      t('riskProfile.dims.tolerance'),
      t('riskProfile.dims.horizon'),
      t('riskProfile.dims.liquidity'),
    ],
    labels: { style: { fontSize: '11px', colors: Array(5).fill('#667382') } },
  },
  yaxis: { min: 0, max: 100, tickAmount: 4, labels: { style: { fontSize: '10px' } } },
  colors: ['#206bc4', '#adb5bd'],
  // ApexCharts' radar breaks (NaN points) with per-series dash arrays; keep scalars.
  stroke: { width: 2 },
  fill: { opacity: series.value.length > 1 ? 0.15 : 0.25 },
  markers: { size: 3 },
  legend: { show: series.value.length > 1, position: 'bottom', fontSize: '12px' },
  plotOptions: {
    radar: {
      size: Math.round(((props.height ?? 280) - 80) / 2),
      polygons: { strokeColors: '#e6e7e9', connectorColors: '#e6e7e9' },
    },
  },
  tooltip: { y: { formatter: (v: number) => `${Math.round(v)} / 100` } },
}))
</script>

<template>
  <ApexChart type="radar" :series="series" :options="options" :height="height ?? 280" />
</template>
