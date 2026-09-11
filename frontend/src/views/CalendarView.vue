<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'

import { calendarApi, type CalendarEvent } from '@/api/calendar'
import PageHeader from '@/components/PageHeader.vue'
import SegmentedControl from '@/components/SegmentedControl.vue'
import StateBlock from '@/components/StateBlock.vue'
import { useAsync } from '@/composables/useAsync'
import { usePortfolioStore } from '@/stores/portfolio'
import { fmtDate, fmtNumber } from '@/utils/format'

const store = usePortfolioStore()
const filter = ref<'all' | 'portfolio' | 'macro'>('all')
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
const rows = computed(() =>
  (events.data.value ?? []).filter((e) => filter.value !== 'macro' || e.kind === 'macro'),
)
const kindLabel: Record<CalendarEvent['kind'], { text: string; cls: string }> = {
  earnings: { text: 'звіт', cls: 'bg-azure-lt text-azure' },
  dividend: { text: 'дивіденд', cls: 'bg-green-lt text-green' },
  macro: { text: 'макро', cls: 'bg-secondary-lt text-secondary' },
}
const today = new Date().toISOString().slice(0, 10)
function detail(e: CalendarEvent): string {
  if (e.kind === 'earnings')
    return e.payload.epsActual != null
      ? `EPS факт ${e.payload.epsActual} · прогноз ${e.payload.epsEstimated ?? '—'}`
      : `прогноз EPS ${e.payload.epsEstimated ?? 'немає даних'}`
  if (e.kind === 'dividend')
    return `$${fmtNumber(Number(e.payload.dividend ?? 0), 2)} на акцію · виплата ${fmtDate(String(e.payload.paymentDate ?? ''))}`
  return [
    e.payload.estimate != null ? `прогноз ${e.payload.estimate}${e.payload.unit ?? ''}` : '',
    e.payload.previous != null ? `попер. ${e.payload.previous}${e.payload.unit ?? ''}` : '',
  ]
    .filter(Boolean)
    .join(' · ')
}
</script>

<template>
  <PageHeader :pretitle="`${fmtDate(today)} · дані календаря провайдера`" title="Календар" />
  <div class="card">
    <div class="card-header">
      <h3 class="card-title">Події</h3>
      <div class="ms-auto">
        <SegmentedControl
          v-model="filter"
          :options="[
            { value: 'all', label: 'Всі' },
            { value: 'portfolio', label: 'Портфель' },
            { value: 'macro', label: 'Макро' },
          ]"
          aria-label="Фільтр"
        />
      </div>
    </div>
    <StateBlock
      :loading="events.loading.value"
      :error="events.error.value"
      :empty="!rows.length"
      empty-text="Подій у цьому діапазоні немає."
      @retry="events.run()"
    >
      <div class="table-responsive">
        <table class="table table-vcenter card-table">
          <thead>
            <tr>
              <th>Дата</th>
              <th>Подія</th>
              <th>Категорія</th>
              <th>Деталі</th>
              <th />
            </tr>
          </thead>
          <tbody>
            <tr v-for="e in rows" :key="e.id" :class="{ 'text-secondary': e.date < today }">
              <td class="text-nowrap" :class="{ 'fw-bold': e.date === today }">
                {{ fmtDate(e.date) }}
              </td>
              <td>
                {{ e.title
                }}<span v-if="e.country && e.kind === 'macro'" class="text-secondary small">
                  ({{ e.country }})</span
                >
              </td>
              <td>
                <span class="badge" :class="kindLabel[e.kind].cls">{{
                  kindLabel[e.kind].text
                }}</span
                ><span
                  v-if="e.ticker && held.includes(e.ticker)"
                  class="badge bg-primary-lt text-primary ms-1"
                  >портфель</span
                >
              </td>
              <td class="text-secondary small">{{ detail(e) }}</td>
              <td class="text-end">
                <RouterLink v-if="e.ticker" :to="{ name: 'company', params: { ticker: e.ticker } }"
                  >профіль →</RouterLink
                >
              </td>
            </tr>
          </tbody>
        </table>
      </div>
    </StateBlock>
    <div class="card-footer text-secondary small">
      Дати звітів і дивідендів — за даними провайдера; макроподії — США, високий вплив. Це не
      рекомендації.
    </div>
  </div>
</template>
