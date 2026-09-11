<script setup lang="ts">
import { computed, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'

import EmptyState from '@/components/EmptyState.vue'
import PageHeader from '@/components/PageHeader.vue'
import SubNav from '@/components/SubNav.vue'
import AnalysisTab from '@/components/portfolio/AnalysisTab.vue'
import OptimizeTab from '@/components/portfolio/OptimizeTab.vue'
import OverviewTab from '@/components/portfolio/OverviewTab.vue'
import PositionsTab from '@/components/portfolio/PositionsTab.vue'
import { usePortfolioStore } from '@/stores/portfolio'
import { fmtDate } from '@/utils/format'

const TABS = [
  { value: 'overview', label: 'Огляд' },
  { value: 'positions', label: 'Позиції' },
  { value: 'analysis', label: 'Аналіз' },
  { value: 'optimize', label: 'Оптимізація' },
]

const route = useRoute()
const router = useRouter()
const store = usePortfolioStore()

const tab = computed({
  get: () =>
    TABS.some((t) => t.value === route.params.tab) ? (route.params.tab as string) : 'overview',
  set: (value: string) => router.replace({ name: 'portfolio', params: { tab: value } }),
})

watch(
  () => store.selected?.id,
  () => store.loadValuation(true),
)
</script>

<template>
  <PageHeader
    :pretitle="
      store.selected ? `${store.selected.name} · оновлено ${fmtDate(store.valuation?.as_of)}` : ''
    "
    title="Портфель"
  >
    <template #actions>
      <div class="btn-list">
        <RouterLink :to="{ name: 'report' }" class="btn">Звіт</RouterLink>
        <RouterLink :to="{ name: 'operations' }" class="btn">Додати операцію</RouterLink>
        <button type="button" class="btn btn-primary" @click="tab = 'optimize'">
          Оптимізувати
        </button>
      </div>
    </template>
  </PageHeader>

  <EmptyState
    v-if="store.loaded && !store.selected"
    title="Портфелів ще немає"
    text="Створіть перший портфель, щоб бачити позиції, сигнали зі звітності та пропозиції."
  >
    <RouterLink :to="{ name: 'portfolios' }" class="btn btn-primary">Створити портфель</RouterLink>
  </EmptyState>

  <template v-else-if="store.selected">
    <SubNav v-model="tab" :tabs="TABS" />
    <OverviewTab v-if="tab === 'overview'" :portfolio="store.selected" />
    <PositionsTab v-else-if="tab === 'positions'" :portfolio="store.selected" />
    <AnalysisTab v-else-if="tab === 'analysis'" :portfolio="store.selected" />
    <OptimizeTab v-else :portfolio="store.selected" />
  </template>
</template>
