<script setup lang="ts">
import { computed } from 'vue'

import { fmtMoney, fmtPercent } from '@/utils/format'

/**
 * Stacked «positions vs cash» bar with amounts and shares; an optional marker shows the
 * profile's minimum cash so the person sees at a glance whether the buffer holds.
 */
const props = defineProps<{
  invested: number
  cash: number
  investedLabel: string
  cashLabel: string
  minCashPct?: number | null
  minCashLabel?: string
  compact?: boolean
}>()
const total = computed(() => props.invested + props.cash)
const cashPct = computed(() => (total.value > 0 ? (props.cash / total.value) * 100 : 0))
const investedPct = computed(() => (total.value > 0 ? 100 - cashPct.value : 0))
const belowMin = computed(
  () => props.minCashPct != null && props.minCashPct > 0 && cashPct.value < props.minCashPct - 0.05,
)
</script>

<template>
  <div class="alloc" :class="{ compact }">
    <div
      class="alloc-bar"
      role="img"
      :aria-label="`${investedLabel} ${fmtPercent(investedPct, 1)}, ${cashLabel} ${fmtPercent(cashPct, 1)}`"
    >
      <i class="alloc-inv" :style="{ width: `${investedPct}%` }"></i>
      <i class="alloc-cash" :class="{ low: belowMin }" :style="{ width: `${cashPct}%` }"></i>
      <b
        v-if="minCashPct != null && minCashPct > 0"
        class="alloc-min"
        :style="{ right: `${minCashPct}%` }"
        :title="minCashLabel"
      ></b>
    </div>
    <div class="alloc-legend">
      <span class="alloc-item">
        <i class="dot alloc-inv"></i>
        <span class="alloc-name">{{ investedLabel }}</span>
        <b>{{ fmtMoney(invested) }}</b>
        <span class="mut">{{ fmtPercent(investedPct, 1) }}</span>
      </span>
      <span class="alloc-item">
        <i class="dot alloc-cash" :class="{ low: belowMin }"></i>
        <span class="alloc-name">{{ cashLabel }}</span>
        <b>{{ fmtMoney(cash) }}</b>
        <span class="mut">{{ fmtPercent(cashPct, 1) }}</span>
        <span
          v-if="minCashPct != null && minCashPct > 0"
          class="xs"
          :class="belowMin ? 'down' : 'mut'"
        >
          · {{ minCashLabel }} {{ fmtPercent(minCashPct, 0) }}</span
        >
      </span>
    </div>
  </div>
</template>
