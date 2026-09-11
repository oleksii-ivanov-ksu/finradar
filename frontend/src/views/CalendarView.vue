<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'

import { analysisApi } from '@/api/analysis'
import type { InvestmentView } from '@/api/types'
import PageHeader from '@/components/PageHeader.vue'
import SegmentedControl from '@/components/SegmentedControl.vue'
import { usePortfolioStore } from '@/stores/portfolio'
import { fmtDate } from '@/utils/format'

const store = usePortfolioStore()
const filter = ref<'all' | 'portfolio'>('all')
const signals = ref<InvestmentView[]>([])
onMounted(async () => {
  await store.load()
  await store.loadValuation()
  signals.value = await analysisApi.signals(store.asOfDate)
})
const held = computed(() => new Set((store.valuation?.positions ?? []).map((p) => p.ticker)))
const rows = computed(() => {
  const list = signals.value.filter((s) => filter.value === 'all' || held.value.has(s.ticker))
  return [...list]
    .sort((a, b) => (a.filing_date < b.filing_date ? 1 : -1))
    .slice(0, 40)
    .map((s) => ({
      ...s,
      expected: new Date(new Date(s.filing_date).getTime() + 91 * 86400000),
    }))
})
</script>

<template>
  <PageHeader pretitle="Звіти компаній" title="Календар" />
  <div class="card">
    <div class="card-header">
      <h3 class="card-title">Останні та очікувані звіти</h3>
      <div class="ms-auto">
        <SegmentedControl
          v-model="filter"
          :options="[
            { value: 'all', label: 'Всі' },
            { value: 'portfolio', label: 'Портфель' },
          ]"
          aria-label="Фільтр"
        />
      </div>
    </div>
    <div class="table-responsive">
      <table class="table table-vcenter card-table">
        <thead>
          <tr>
            <th>Подано</th>
            <th>Компанія</th>
            <th>Звіт</th>
            <th>Наступний звіт (орієнтовно)</th>
            <th />
          </tr>
        </thead>
        <tbody>
          <tr v-for="s in rows" :key="s.id">
            <td class="text-secondary">{{ fmtDate(s.filing_date) }}</td>
            <td>
              <RouterLink :to="{ name: 'company', params: { ticker: s.ticker } }">{{
                s.ticker
              }}</RouterLink>
              <span v-if="held.has(s.ticker)" class="badge bg-primary-lt text-primary ms-1"
                >портфель</span
              >
            </td>
            <td>{{ s.filing_type }}</td>
            <td class="text-secondary">≈ {{ fmtDate(s.expected) }}</td>
            <td class="text-end">
              <a :href="s.edgar_url" target="_blank" rel="noopener">EDGAR ↗</a>
            </td>
          </tr>
          <tr v-if="!rows.length">
            <td colspan="5" class="text-secondary">немає даних</td>
          </tr>
        </tbody>
      </table>
    </div>
    <div class="card-footer text-secondary small">
      Дата наступного звіту — орієнтовна (попередній + 91 день); макроподії та дивіденди з’являться
      на етапі 8 дорожньої карти.
    </div>
  </div>
</template>
