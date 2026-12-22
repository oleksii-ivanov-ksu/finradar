<script setup lang="ts">
import { computed, nextTick, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'

import type { FilingQuote } from '@/api/assistant'
import { errorMessage } from '@/api/errors'
import { marketApi } from '@/api/market'
import type { FilingPassage } from '@/api/types'
import AppModal from '@/components/AppModal.vue'
import StateBlock from '@/components/StateBlock.vue'
import { fmtDate } from '@/utils/format'
import { splitAt } from '@/utils/highlight'

/** The report's text around a quote, with the quote highlighted; more text on request. */
const props = defineProps<{ quote: FilingQuote | null }>()
const emit = defineEmits<{ close: [] }>()
const { t } = useI18n()
const NEAR = 2
const PAGE = 8

const passages = ref<FilingPassage[]>([])
const total = ref(0)
const loading = ref(false)
const error = ref<string | null>(null)
const body = ref<HTMLDivElement | null>(null)
/** The stored document changed since the answer: positions no longer apply. */
const outdated = ref(false)

const first = computed(() => passages.value[0]?.index ?? 0)
const last = computed(() => passages.value[passages.value.length - 1]?.index ?? 0)
const title = computed(() =>
  props.quote
    ? `${props.quote.ticker} · ${props.quote.filing_type} · ${fmtDate(props.quote.filing_date)}`
    : '',
)

async function load(from: number, to: number, where: 'replace' | 'before' | 'after') {
  const quote = props.quote
  if (!quote) return
  loading.value = where === 'replace'
  error.value = null
  try {
    const page = await marketApi.filingPassages(quote.filing_id, Math.max(0, from), to)
    if (props.quote !== quote) return // another quote was opened meanwhile
    total.value = page.total
    outdated.value = page.version !== quote.version
    if (where === 'before') passages.value = [...page.passages, ...passages.value]
    else if (where === 'after') passages.value = [...passages.value, ...page.passages]
    else passages.value = page.passages
  } catch (e) {
    if (props.quote === quote) error.value = errorMessage(e)
  } finally {
    if (props.quote === quote) loading.value = false
  }
}
async function openQuote() {
  passages.value = []
  outdated.value = false
  if (!props.quote) return
  const at = props.quote.passage
  await load(at - NEAR, at + NEAR, 'replace')
  await nextTick()
  body.value?.querySelector('mark')?.scrollIntoView?.({ block: 'center' })
}
watch(() => props.quote, openQuote, { immediate: true })

const parts = (p: FilingPassage): [string, string, string] =>
  props.quote && p.index === props.quote.passage && !outdated.value
    ? splitAt(p.text, props.quote.start, props.quote.end)
    : [p.text, '', '']
</script>

<template>
  <AppModal :title="title" :open="quote !== null" wide @close="emit('close')">
    <StateBlock :loading="loading" :error="error" :empty="!passages.length" @retry="openQuote">
      <div ref="body" class="filing-reader">
        <div v-if="outdated" class="alert warn mb8">
          <div class="sm">
            {{ t('sofia.blocks.filing.outdated') }}
            <div class="quote mt4" lang="en">“{{ quote?.quote }}”</div>
          </div>
        </div>
        <button
          v-if="first > 0"
          type="button"
          class="lnk xs"
          @click="load(first - PAGE, first - 1, 'before')"
        >
          {{ t('sofia.blocks.filing.earlier') }}
        </button>
        <template v-for="(p, i) in passages" :key="p.index">
          <div v-if="p.section && p.section !== passages[i - 1]?.section" class="subheader mt8">
            {{ p.section }}
          </div>
          <p lang="en">
            {{ parts(p)[0] }}<mark v-if="parts(p)[1]">{{ parts(p)[1] }}</mark
            >{{ parts(p)[2] }}
          </p>
        </template>
        <button
          v-if="last < total - 1"
          type="button"
          class="lnk xs"
          @click="load(last + 1, last + PAGE, 'after')"
        >
          {{ t('sofia.blocks.filing.later') }}
        </button>
      </div>
    </StateBlock>
    <template #footer>
      <a v-if="quote" :href="quote.edgar_url" target="_blank" rel="noopener" class="sm">{{
        t('common.edgar')
      }}</a>
    </template>
  </AppModal>
</template>
