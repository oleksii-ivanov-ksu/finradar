<script setup lang="ts">
import { useI18n } from 'vue-i18n'

import type { Evidence } from '@/api/types'

defineProps<{ evidence: Evidence; edgarUrl?: string }>()
const { t, locale } = useI18n()
const label = (m: Evidence['method']) => {
  const uk = locale.value === 'uk'
  const map: Record<Evidence['method'], [string, string, string]> = {
    exact: ['b-green', 'цитату знайдено дослівно', 'quote found verbatim'],
    fuzzy: ['b-teal', 'цитату знайдено (незначні розбіжності)', 'quote found (minor differences)'],
    none: ['b-red', 'цитату не знайдено у звіті', 'quote not found in the filing'],
    empty: ['b-gray', 'порожня цитата', 'empty quote'],
    corpus: [
      'b-teal',
      'цитату перевірено в дослідженні',
      'quote verified by the research pipeline',
    ],
    unverified: [
      'b-yellow',
      'не перевірено (документ недоступний)',
      'not verified (document unavailable)',
    ],
  }
  const [cls, ukText, enText] = map[m]
  return { cls, text: uk ? ukText : enText }
}
</script>

<template>
  <div class="mt8">
    <div class="quote" lang="en">“{{ evidence.quote }}”</div>
    <div class="row mt4 xs">
      <span class="badge" :class="label(evidence.method).cls">{{
        label(evidence.method).text
      }}</span>
      <a v-if="edgarUrl" :href="edgarUrl" target="_blank" rel="noopener">{{ t('common.edgar') }}</a>
    </div>
  </div>
</template>
