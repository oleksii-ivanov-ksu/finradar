<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'

import { calendarApi, type CalendarEvent } from '@/api/calendar'
import PageHeader from '@/components/PageHeader.vue'
import SegmentedControl from '@/components/SegmentedControl.vue'
import ScrollTable from '@/components/ScrollTable.vue'
import StateBlock from '@/components/StateBlock.vue'
import { useAsync } from '@/composables/useAsync'
import { useChunked } from '@/composables/usePagedList'
import { usePortfolioStore } from '@/stores/portfolio'
import { fmtDate, fmtNumber } from '@/utils/format'

const store = usePortfolioStore()
const { t } = useI18n()
const filter = ref('all')
const held = computed(() => (store.valuation?.positions ?? []).map((p) => p.ticker))
const events = useAsync<CalendarEvent[]>(() =>
  calendarApi.events({
    tickers: held.value.join(','),
    macro: filter.value === 'portfolio' ? '0' : '1',
  }),
)
onMounted(async () => {
  await store.load()
  await store.loadValuation()
  await events.run()
})
watch(filter, () => events.run())
const KIND_FILTERS: Record<string, string[]> = {
  earnings: ['earnings'],
  dividend: ['dividend', 'split'],
  filing_8k: ['filing_8k'],
  macro: ['macro'],
}
const rows = computed(() =>
  (events.data.value ?? []).filter((e) => {
    const kinds = KIND_FILTERS[filter.value]
    return !kinds || kinds.includes(e.kind)
  }),
)
/** Rows mount in chunks of 50 as the table scrolls; the filter resets the window. */
const chunked = useChunked(() => rows.value, 50)
watch(filter, chunked.reset)
const today = new Date().toISOString().slice(0, 10)
function detail(e: CalendarEvent): string {
  if (e.kind === 'earnings')
    return e.payload.epsActual != null
      ? t('calendar.epsActual', { a: e.payload.epsActual, e: e.payload.epsEstimated ?? '—' })
      : t('calendar.epsEstimate', { e: e.payload.epsEstimated ?? t('common.noData') })
  if (e.kind === 'dividend')
    return `$${fmtNumber(Number(e.payload.dividend ?? 0), 2)} ${t('calendar.perShare')} · ${t('calendar.payment')} ${fmtDate(String(e.payload.paymentDate ?? ''))}`
  if (e.kind === 'split')
    return `${e.payload.numerator ?? '?'}:${e.payload.denominator ?? '?'}${e.payload.splitType ? ` · ${e.payload.splitType}` : ''}`
  if (e.kind === 'filing_8k')
    return `${t('calendar.form')} ${e.payload.form ?? '8-K'} · ${t('calendar.accepted')} ${fmtDate(String(e.payload.accepted ?? ''))}`
  return [
    e.payload.estimate != null
      ? `${t('calendar.estimate')} ${e.payload.estimate}${e.payload.unit ?? ''}`
      : '',
    e.payload.previous != null
      ? `${t('calendar.previous')} ${e.payload.previous}${e.payload.unit ?? ''}`
      : '',
  ]
    .filter(Boolean)
    .join(' · ')
}
const badge = (e: CalendarEvent) =>
  e.kind === 'macro'
    ? {
        cls: e.impact === 'High' ? 'b-orange' : 'b-gray',
        text:
          e.impact === 'High'
            ? `${t('common.macro')} · ${t('common.important')}`
            : t('common.macro'),
      }
    : e.kind === 'filing_8k'
      ? { cls: 'b-purple', text: t('calendar.filing8kBadge') }
      : {
          cls: 'b-azure',
          text:
            e.ticker && held.value.includes(e.ticker)
              ? t('common.portfolio')
              : t(`calendar.${e.kind}`),
        }
</script>

<template>
  <PageHeader
    :pretitle="`${fmtDate(today)} · ${t('calendar.pretitle')}`"
    :title="t('calendar.title')"
    :sub="t('calendar.sub')"
  >
    <template #actions
      ><SegmentedControl
        v-model="filter"
        :options="[
          { value: 'all', label: t('common.all') },
          { value: 'portfolio', label: t('nav.portfolio') },
          { value: 'earnings', label: t('calendar.reports') },
          { value: 'dividend', label: t('calendar.dividendsSplits') },
          { value: 'filing_8k', label: t('calendar.filing8kShort') },
          { value: 'macro', label: t('common.macro') },
        ]"
    /></template>
  </PageHeader>
  <div class="card">
    <StateBlock
      :loading="events.loading.value"
      :error="events.error.value"
      :empty="!rows.length"
      :empty-text="t('calendar.empty')"
      @retry="events.run()"
    >
      <ScrollTable
        :shown="chunked.items.value.length"
        :total="chunked.total.value"
        :has-more="chunked.hasMore.value"
        @more="chunked.more"
      >
        <table class="tbl">
          <thead>
            <tr>
              <th>{{ t('calendar.date') }}</th>
              <th>{{ t('calendar.event') }}</th>
              <th>{{ t('calendar.category') }}</th>
              <th>{{ t('calendar.details') }}</th>
              <th></th>
            </tr>
          </thead>
          <tr
            v-for="e in chunked.items.value"
            :key="e.id"
            :class="{ rowlink: !!e.ticker, mut: e.date < today }"
            @click="e.ticker && $router.push({ name: 'company', params: { ticker: e.ticker } })"
          >
            <td :style="e.date === today ? 'font-weight:600' : ''">{{ fmtDate(e.date) }}</td>
            <td>
              <b v-if="e.ticker">{{ e.ticker }}</b
              ><span v-if="e.ticker"> · </span
              >{{
                e.kind === 'earnings'
                  ? t('portfolio.events.earnings')
                  : e.kind === 'dividend'
                    ? t('portfolio.events.exDiv')
                    : e.kind === 'split'
                      ? t('calendar.split')
                      : e.kind === 'filing_8k'
                        ? t('calendar.filing8k')
                        : e.title
              }}<span v-if="e.country && e.kind === 'macro'" class="mut"> ({{ e.country }})</span>
            </td>
            <td>
              <span class="badge" :class="badge(e).cls">{{ badge(e).text }}</span>
            </td>
            <td class="sm mut">{{ detail(e) }}</td>
            <td>
              <a
                v-if="e.kind === 'filing_8k' && (e.payload.final_link || e.payload.link)"
                :href="String(e.payload.final_link || e.payload.link)"
                target="_blank"
                rel="noopener"
                @click.stop
                >EDGAR ↗</a
              >
              <RouterLink
                v-else-if="e.ticker"
                :to="{ name: 'company', params: { ticker: e.ticker } }"
                @click.stop
                >{{ t('calendar.profile') }}</RouterLink
              >
            </td>
          </tr>
        </table>
      </ScrollTable>
    </StateBlock>
    <div class="card-f">{{ t('calendar.footer') }}</div>
  </div>
</template>
