<script setup lang="ts">
import { computed } from 'vue'

/** Tone derived from the view sign: the one-stage pipeline has no separate sentiment. */
const props = defineProps<{ viewBps: number | null | undefined }>()
const tone = computed(() => {
  const v = props.viewBps
  if (v === null || v === undefined)
    return { label: 'немає даних', cls: 'bg-secondary-lt text-secondary' }
  if (v >= 100) return { label: 'дуже позитивний', cls: 'bg-green-lt text-green' }
  if (v > 0) return { label: 'позитивний', cls: 'bg-teal-lt text-teal' }
  if (v === 0) return { label: 'нейтральний', cls: 'bg-secondary-lt text-secondary' }
  if (v > -100) return { label: 'негативний', cls: 'bg-orange-lt text-orange' }
  return { label: 'дуже негативний', cls: 'bg-red-lt text-red' }
})
</script>

<template>
  <span class="badge" :class="tone.cls">{{ tone.label }}</span>
</template>
