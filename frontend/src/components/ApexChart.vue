<script setup lang="ts">
import { computed } from 'vue'

/** ApexCharts with the prototype's base options (Inter, no toolbar, dashed grid). */
const TBL = { primary: '#206bc4', muted: '#667382', grid: '#e6e7e9' }
const props = defineProps<{
  type: 'area' | 'line' | 'bar' | 'donut' | 'scatter' | 'radar' | 'radialBar'
  series: unknown[]
  options?: Record<string, unknown>
  height?: number
}>()
const merged = computed(() => ({
  chart: {
    fontFamily: 'Inter,system-ui,sans-serif',
    toolbar: { show: false },
    animations: { enabled: false },
    parentHeightOffset: 0,
  },
  grid: { borderColor: TBL.grid, strokeDashArray: 3 },
  tooltip: { theme: 'light' },
  colors: [TBL.primary, TBL.muted],
  dataLabels: { enabled: false },
  ...(props.options ?? {}),
}))
</script>

<template>
  <apexchart :type="type" :height="height ?? 290" :options="merged" :series="series" />
</template>
