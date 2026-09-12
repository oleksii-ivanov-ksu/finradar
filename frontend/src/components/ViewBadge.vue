<script setup lang="ts">
import { computed } from 'vue'
import { useI18n } from 'vue-i18n'

import type { Confidence } from '@/api/types'
import { fmtBps, noData } from '@/utils/format'

const props = defineProps<{
  viewBps: number | null | undefined
  confidence?: Confidence
  title?: string
}>()
const { t } = useI18n()
const cls = computed(() =>
  props.viewBps == null ? 'flat' : props.viewBps > 0 ? 'up' : props.viewBps < 0 ? 'down' : 'flat',
)
const arrow = computed(() =>
  props.viewBps == null ? '' : props.viewBps > 0 ? '↑' : props.viewBps < 0 ? '↓' : '→',
)
const confCls: Record<Confidence, string> = { high: 'b-green', medium: 'b-yellow', low: 'b-gray' }
</script>

<template>
  <span class="trend" :class="cls" :title="title"
    >{{ arrow }} {{ viewBps == null ? noData() : fmtBps(viewBps) }}</span
  >
  <span v-if="confidence && viewBps != null" class="badge ms-1" :class="confCls[confidence]">{{
    t(`common.${confidence}`)
  }}</span>
</template>
