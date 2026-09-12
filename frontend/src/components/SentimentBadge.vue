<script setup lang="ts">
import { computed } from 'vue'
import { useI18n } from 'vue-i18n'

/** 5-level tone derived from the view sign (the one-stage pipeline has no separate sentiment). */
const props = defineProps<{ viewBps: number | null | undefined; short?: boolean }>()
const { locale } = useI18n()
const tone = computed(() => {
  const v = props.viewBps
  const uk = locale.value === 'uk'
  if (v == null) return { cls: 'b-gray', label: uk ? 'немає даних' : 'no data' }
  if (v >= 100) return { cls: 'b-green', label: uk ? '+2 · дуже позитивний' : '+2 · very positive' }
  if (v > 0) return { cls: 'b-teal', label: uk ? '+1 · позитивний' : '+1 · positive' }
  if (v === 0) return { cls: 'b-gray', label: uk ? '0 · нейтральний' : '0 · neutral' }
  if (v > -100) return { cls: 'b-orange', label: uk ? '−1 · негативний' : '−1 · negative' }
  return { cls: 'b-red', label: uk ? '−2 · дуже негативний' : '−2 · very negative' }
})
</script>

<template>
  <span class="badge" :class="tone.cls">{{ tone.label }}</span>
</template>
