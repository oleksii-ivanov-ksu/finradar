<script setup lang="ts">
import { useI18n } from 'vue-i18n'

import type { CitationsBlock } from '@/api/assistant'
import { fmtBps, fmtDate } from '@/utils/format'

defineProps<{ block: CitationsBlock }>()
const { t } = useI18n()
</script>

<template>
  <div class="src">
    <div>
      {{ t('sofia.sources') }}:
      {{
        block.data.items
          .map(
            (c, i) => `[${c.n ?? i + 1}] ${c.filing_type} ${c.ticker}, ${fmtDate(c.filing_date)}`,
          )
          .join(' · ')
      }}
      · {{ t('sofia.chain') }}
    </div>
    <div v-for="(c, i) in block.data.items" :key="`${c.view_id}-${c.position}`" class="mt4">
      [{{ c.n ?? i + 1 }}]
      <RouterLink :to="{ name: 'company', params: { ticker: c.ticker } }">{{
        c.ticker
      }}</RouterLink>
      {{ fmtBps(c.view_bps) }} ({{ t(`common.${c.confidence}`) }})<span v-if="c.quote" lang="en">
        — “{{ c.quote }}”</span
      >
      <a v-if="c.edgar_url" :href="c.edgar_url" target="_blank" rel="noopener">EDGAR ↗</a>
    </div>
  </div>
</template>
