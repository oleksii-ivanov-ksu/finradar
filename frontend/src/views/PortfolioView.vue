<script setup lang="ts">
import { IconPlus, IconSparkles } from '@tabler/icons-vue'
import { computed, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { useRoute, useRouter } from 'vue-router'

import EmptyState from '@/components/EmptyState.vue'
import PageHeader from '@/components/PageHeader.vue'
import SubNav from '@/components/SubNav.vue'
import AnalysisTab from '@/components/portfolio/AnalysisTab.vue'
import OptimizeTab from '@/components/portfolio/OptimizeTab.vue'
import OverviewTab from '@/components/portfolio/OverviewTab.vue'
import PositionsTab from '@/components/portfolio/PositionsTab.vue'
import { usePortfolioStore } from '@/stores/portfolio'
import { useUiStore } from '@/stores/ui'
import { fmtDate } from '@/utils/format'

const route = useRoute()
const router = useRouter()
const store = usePortfolioStore()
const ui = useUiStore()
const { t } = useI18n()
const TABS = computed(() =>
  ['overview', 'positions', 'analysis', 'optimize'].map((v) => ({
    value: v,
    label: t(`portfolio.tabs.${v}`),
  })),
)
const tab = computed({
  get: () =>
    ['overview', 'positions', 'analysis', 'optimize'].includes(String(route.params.tab))
      ? String(route.params.tab)
      : 'overview',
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
      store.selected
        ? `${store.selected.name} · ${t('portfolio.updated')} ${fmtDate(store.valuation?.as_of)}`
        : ''
    "
    :title="t('portfolio.title')"
  >
    <template #actions>
      <RouterLink :to="{ name: 'report' }" class="btn">{{ t('portfolio.report') }}</RouterLink>
      <button type="button" class="btn" :disabled="!store.selected" @click="ui.openOperation()">
        <IconPlus class="ic sm" :size="16" />{{ t('portfolio.addOperation') }}
      </button>
      <button type="button" class="btn btn-primary" @click="tab = 'optimize'">
        <IconSparkles class="ic sm" :size="16" />{{ t('portfolio.optimize') }}
      </button>
    </template>
  </PageHeader>
  <EmptyState
    v-if="store.loaded && !store.selected"
    :title="t('portfolio.emptyTitle')"
    :text="t('portfolio.emptyText')"
  >
    <RouterLink :to="{ name: 'portfolios' }" class="btn btn-primary">{{
      t('portfolio.createPortfolio')
    }}</RouterLink>
  </EmptyState>
  <template v-else-if="store.selected">
    <SubNav v-model="tab" :tabs="TABS" />
    <OverviewTab v-if="tab === 'overview'" :portfolio="store.selected" />
    <PositionsTab v-else-if="tab === 'positions'" :portfolio="store.selected" />
    <AnalysisTab v-else-if="tab === 'analysis'" :portfolio="store.selected" />
    <OptimizeTab v-else :portfolio="store.selected" />
  </template>
</template>
