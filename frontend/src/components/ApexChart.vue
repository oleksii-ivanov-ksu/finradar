<script setup lang="ts">
import { computed } from 'vue'

/** Thin wrapper: Tabler colours, sane defaults, one place to change chart styling. */
const TBL_COLORS = [
  '#206bc4',
  '#2fb344',
  '#f76707',
  '#ae3ec9',
  '#0ca678',
  '#f59f00',
  '#d63939',
  '#4299e1',
]

const props = defineProps<{
  type: 'area' | 'line' | 'bar' | 'donut' | 'scatter'
  series: unknown[]
  options?: Record<string, unknown>
  height?: number
}>()

const merged = computed(() => ({
  chart: { toolbar: { show: false }, animations: { enabled: false }, fontFamily: 'inherit' },
  colors: TBL_COLORS,
  dataLabels: { enabled: false },
  stroke: { width: 2, curve: 'smooth' },
  grid: { strokeDashArray: 4 },
  legend: { show: props.type !== 'donut' ? false : true, position: 'bottom' },
  ...(props.options ?? {}),
}))
</script>

<template>
  <apexchart :type="type" :height="height ?? 300" :options="merged" :series="series" />
</template>
