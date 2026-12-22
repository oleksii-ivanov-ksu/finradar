<script setup lang="ts">
import { computed, ref } from 'vue'
import { useI18n } from 'vue-i18n'

import type { FilingQuote, FilingQuotesBlock } from '@/api/assistant'
import FilingReader from '@/components/sofia/FilingReader.vue'
import { fmtDate } from '@/utils/format'

/** Quotes behind an answer about a report's text; each opens the report at its place. */
const props = defineProps<{ block: FilingQuotesBlock }>()
const { t } = useI18n()
const opened = ref<FilingQuote | null>(null)
const groups = computed(() => {
  const byReport = new Map<string, FilingQuote[]>()
  for (const item of props.block.data.items)
    byReport.set(item.filing_id, [...(byReport.get(item.filing_id) ?? []), item])
  return [...byReport.values()]
})
</script>

<template>
  <div class="card mt8 sofia-card">
    <template v-for="items in groups" :key="items[0].filing_id">
      <div class="card-h">
        <div class="card-title">
          {{ items[0].ticker }} · {{ items[0].filing_type }} · {{ fmtDate(items[0].filing_date) }}
        </div>
        <a :href="items[0].edgar_url" target="_blank" rel="noopener" class="xs">{{
          t('common.edgar')
        }}</a>
      </div>
      <div class="card-b filing-quotes">
        <button
          v-for="q in items"
          :key="q.n"
          type="button"
          class="filing-quote"
          :aria-label="t('sofia.blocks.filing.openQuote', { n: q.n })"
          @click="opened = q"
        >
          <span class="filing-quote-n">[{{ q.n }}]</span>
          <span>
            <span class="quote" lang="en">“{{ q.quote }}”</span>
            <span class="xs mut filing-quote-section">
              <span v-if="q.section" lang="en">{{ q.section }} · </span
              >{{ t('sofia.blocks.filing.show') }}
            </span>
          </span>
        </button>
      </div>
    </template>
    <div class="card-f xs mut">{{ t('sofia.blocks.filing.footer') }}</div>
    <FilingReader :quote="opened" @close="opened = null" />
  </div>
</template>
