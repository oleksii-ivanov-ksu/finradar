<script setup lang="ts">
import { computed } from 'vue'

import type { Confidence } from '@/api/types'
import { fmtBps } from '@/utils/format'

const props = defineProps<{ viewBps: number | null; confidence?: Confidence; title?: string }>()

const confidenceLabel: Record<Confidence, string> = {
  high: 'висока',
  medium: 'середня',
  low: 'низька',
}
const color = computed(() => {
  if (props.viewBps === null) return 'secondary'
  if (props.viewBps > 0) return 'green'
  if (props.viewBps < 0) return 'red'
  return 'secondary'
})
</script>

<template>
  <span class="d-inline-flex align-items-center gap-1" :title="title">
    <span class="num" :class="`text-${color}`">{{ fmtBps(viewBps) }}</span>
    <span v-if="confidence" class="badge bg-secondary-lt text-secondary">
      {{ confidenceLabel[confidence] }}
    </span>
  </span>
</template>
