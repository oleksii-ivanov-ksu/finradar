<script setup lang="ts">
import { computed } from 'vue'
import { useI18n } from 'vue-i18n'

import type { Band } from '@/api/types'

/**
 * Semicircular gauge with the five bands and three markers: willingness (tolerance),
 * financial capacity and the resulting level. Pure SVG, no library.
 */
const props = defineProps<{
  score: number
  tolerance: number
  capacity: number
  band: Band
  compact?: boolean
}>()
const { t } = useI18n()
const BANDS: { key: Band; from: number; to: number; color: string }[] = [
  { key: 'defensive', from: 0, to: 20, color: '#79a6dc' },
  { key: 'cautious', from: 20, to: 40, color: '#4299e1' },
  { key: 'balanced', from: 40, to: 60, color: '#206bc4' },
  { key: 'growth', from: 60, to: 80, color: '#f59f00' },
  { key: 'aggressive', from: 80, to: 100, color: '#d63939' },
]
const CX = 150
const CY = 150
const R = 120
const W = 22

function point(score: number, radius: number) {
  const angle = Math.PI - (Math.min(100, Math.max(0, score)) / 100) * Math.PI
  return { x: CX + radius * Math.cos(angle), y: CY - radius * Math.sin(angle) }
}
function arc(from: number, to: number) {
  const outer0 = point(from, R)
  const outer1 = point(to, R)
  const inner0 = point(to, R - W)
  const inner1 = point(from, R - W)
  return [
    `M ${outer0.x} ${outer0.y}`,
    `A ${R} ${R} 0 0 1 ${outer1.x} ${outer1.y}`,
    `L ${inner0.x} ${inner0.y}`,
    `A ${R - W} ${R - W} 0 0 0 ${inner1.x} ${inner1.y}`,
    'Z',
  ].join(' ')
}
const arcs = computed(() => BANDS.map((b) => ({ ...b, d: arc(b.from + 0.4, b.to - 0.4) })))
const needle = computed(() => {
  const tip = point(props.score, R - W - 8)
  return `M ${CX - 4} ${CY} L ${tip.x} ${tip.y} L ${CX + 4} ${CY} Z`
})
const markers = computed(() => [
  { key: 'tolerance', value: props.tolerance, ...point(props.tolerance, R + 10), color: '#206bc4' },
  { key: 'capacity', value: props.capacity, ...point(props.capacity, R + 10), color: '#2fb344' },
])
const bandColor = computed(() => BANDS.find((b) => b.key === props.band)?.color ?? '#206bc4')
</script>

<template>
  <div class="gauge" :class="{ compact }">
    <svg viewBox="0 0 300 175" role="img" :aria-label="t('riskProfile.gauge.aria', { score })">
      <path v-for="a in arcs" :key="a.key" :d="a.d" :fill="a.color" opacity="0.85" />
      <g v-for="m in markers" :key="m.key">
        <circle :cx="m.x" :cy="m.y" r="6" :fill="m.color" stroke="#fff" stroke-width="2" />
      </g>
      <path :d="needle" fill="#1d273b" />
      <circle :cx="CX" :cy="CY" r="7" fill="#1d273b" />
      <text :x="CX" :y="CY - 28" text-anchor="middle" class="gauge-score">{{ score }}</text>
    </svg>
    <div class="gauge-label" :style="{ color: bandColor }">
      {{ t(`riskProfile.bands.${band}`) }}
    </div>
    <div v-if="!compact" class="gauge-legend xs mut">
      <span
        ><i style="background: #206bc4"></i>{{ t('riskProfile.dims.tolerance') }}
        {{ tolerance }}</span
      >
      <span
        ><i style="background: #2fb344"></i>{{ t('riskProfile.dims.capacity') }}
        {{ capacity }}</span
      >
      <span><i style="background: #1d273b"></i>{{ t('riskProfile.dims.level') }} {{ score }}</span>
    </div>
  </div>
</template>
