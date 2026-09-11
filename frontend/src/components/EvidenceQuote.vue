<script setup lang="ts">
import type { Evidence } from '@/api/types'

defineProps<{ evidence: Evidence; edgarUrl?: string }>()

const methodLabel: Record<Evidence['method'], { text: string; cls: string }> = {
  exact: { text: 'цитату знайдено дослівно', cls: 'bg-green-lt text-green' },
  fuzzy: { text: 'цитату знайдено (незначні розбіжності)', cls: 'bg-teal-lt text-teal' },
  none: { text: 'цитату не знайдено у звіті', cls: 'bg-red-lt text-red' },
  empty: { text: 'порожня цитата', cls: 'bg-secondary-lt text-secondary' },
  unverified: { text: 'не перевірено (документ недоступний)', cls: 'bg-yellow-lt text-yellow' },
}
</script>

<template>
  <div
    class="mb-3 ps-3 border-start border-2"
    :class="evidence.grounded ? 'border-green' : 'border-red'"
  >
    <p class="mb-1 font-monospace small" lang="en">“{{ evidence.quote }}”</p>
    <div class="d-flex flex-wrap gap-2 align-items-center small">
      <span class="badge" :class="methodLabel[evidence.method].cls">{{
        methodLabel[evidence.method].text
      }}</span>
      <a v-if="edgarUrl" :href="edgarUrl" target="_blank" rel="noopener">Першоджерело EDGAR ↗</a>
    </div>
  </div>
</template>
