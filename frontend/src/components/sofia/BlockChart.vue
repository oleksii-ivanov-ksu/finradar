<script setup lang="ts">
import { computed } from 'vue'
import { useI18n } from 'vue-i18n'

import type { ChartBlock } from '@/api/assistant'
import ApexChart from '@/components/ApexChart.vue'
import { fmtBps, fmtDate } from '@/utils/format'

/** Restricted chart spec → ApexCharts options. Colours and units are resolved here. */
const props = defineProps<{ block: ChartBlock }>()
const { t, te } = useI18n()
const series = computed(() =>
  props.block.data.series.map((s) => ({
    name: te(s.name_key) ? t(s.name_key) : s.name_key,
    data: s.data.map((p) => ({ x: fmtDate(p.x), y: p.y })),
  })),
)
const options = computed(() => ({
  xaxis: { type: 'category' },
  yaxis: {
    labels: {
      formatter: (v: number) => (props.block.data.options.y_unit === 'bps' ? fmtBps(v) : String(v)),
    },
  },
  plotOptions: { bar: { columnWidth: '45%', borderRadius: 3 } },
  annotations: props.block.data.options.zero_line
    ? { yaxis: [{ y: 0, borderColor: '#667382', strokeDashArray: 2 }] }
    : {},
}))
const caption = computed(() => {
  const key = `sofia.chart.${props.block.data.caption.code}`
  return te(key) ? t(key, props.block.data.caption.params) : ''
})
const summary = computed(() =>
  props.block.data.series[0]?.data.map((p) => `${fmtDate(p.x)}: ${fmtBps(p.y)}`).join(' · '),
)
</script>

<template>
  <figure class="mt8" style="margin: 8px 0 0">
    <ApexChart
      :type="block.data.chart_type"
      :series="series"
      :options="options"
      :height="block.data.height"
    />
    <figcaption class="xs mut">{{ caption }} — {{ summary }}</figcaption>
  </figure>
</template>
