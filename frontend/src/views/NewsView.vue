<script setup lang="ts">
import { IconSearch } from '@tabler/icons-vue'
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { useRoute } from 'vue-router'

import { marketApi } from '@/api/market'
import type { NewsItem } from '@/api/types'
import InfoTip from '@/components/InfoTip.vue'
import NewsCard from '@/components/NewsCard.vue'
import PageHeader from '@/components/PageHeader.vue'
import SegmentedControl from '@/components/SegmentedControl.vue'
import { usePortfolioStore } from '@/stores/portfolio'
import { fmtDate } from '@/utils/format'

const { t, locale } = useI18n()
const store = usePortfolioStore()
const route = useRoute()
const scope = ref<'all' | 'portfolio' | 'press' | 'news' | 'general'>(
  route.query.scope === 'portfolio' ? 'portfolio' : 'all',
)
const q = ref('')
const days = ref(7)
const ticker = ref('')
const items = ref<NewsItem[]>([])
const count = ref(0)
const latestAt = ref<string | null>(null)
const page = ref(0)
const loading = ref(false)
const PAGE = 40
let debounce = 0
let poll = 0

const held = computed(() => (store.valuation?.positions ?? []).map((p) => p.ticker))
function params(pageNo: number) {
  const base: Parameters<typeof marketApi.newsFeed>[0] = {
    q: q.value || undefined,
    days: days.value,
    page: pageNo,
    limit: PAGE,
  }
  if (ticker.value) base.tickers = ticker.value
  else if (scope.value === 'portfolio') base.tickers = held.value.join(',') || '-'
  else if (scope.value !== 'all') base.kind = scope.value
  return base
}
async function load(reset = true) {
  loading.value = true
  try {
    if (reset) page.value = 0
    const feed = await marketApi.newsFeed(params(page.value))
    items.value = reset ? feed.results : [...items.value, ...feed.results]
    count.value = feed.count
    latestAt.value = feed.latest_at
  } finally {
    loading.value = false
  }
}
async function more() {
  page.value += 1
  await load(false)
}
onMounted(async () => {
  await store.load()
  if (store.selected) await store.loadValuation()
  await load()
  poll = window.setInterval(() => load(), 5 * 60_000)
})
onBeforeUnmount(() => window.clearInterval(poll))
watch([scope, days, ticker, locale], () => load())
watch(q, () => {
  window.clearTimeout(debounce)
  debounce = window.setTimeout(() => load(), 350)
})
const groups = computed(() => {
  const map = new Map<string, NewsItem[]>()
  for (const it of items.value) {
    const day = it.published_at.slice(0, 10)
    map.set(day, [...(map.get(day) ?? []), it])
  }
  return [...map.entries()]
})
const tickerOptions = computed(() => held.value)
</script>

<template>
  <PageHeader
    :pretitle="latestAt ? t('news.pretitle', { time: fmtDate(latestAt) }) : t('news.pretitleEmpty')"
    :title="t('news.title')"
    :sub="t('news.sub')"
  />
  <div class="card" style="margin-bottom: 16px">
    <div class="filterbar">
      <div class="search">
        <IconSearch class="ic sm" :size="16" style="color: var(--muted)" />
        <input
          v-model="q"
          type="text"
          :placeholder="t('news.search')"
          :aria-label="t('news.search')"
        />
      </div>
      <SegmentedControl
        v-model="scope"
        :options="[
          { value: 'all', label: t('common.all') },
          { value: 'portfolio', label: t('news.myPortfolio') },
          { value: 'press', label: t('news.kinds.press') },
          { value: 'news', label: t('news.kinds.news') },
          { value: 'general', label: t('news.kinds.general') },
        ]"
      />
      <select v-model="ticker" class="select" :aria-label="t('news.ticker')">
        <option value="">{{ t('news.anyCompany') }}</option>
        <option v-for="tk in tickerOptions" :key="tk" :value="tk">{{ tk }}</option>
      </select>
      <SegmentedControl
        v-model="days"
        :options="[
          { value: 1, label: t('news.d1') },
          { value: 7, label: t('news.d7') },
          { value: 30, label: t('news.d30') },
        ]"
      />
      <span class="found"
        >{{ t('news.found', { n: count }) }}<InfoTip :text="t('news.tips.feed')"
      /></span>
    </div>
  </div>
  <div v-if="!items.length && !loading" class="card">
    <div class="card-b">
      <div class="empty">{{ t('news.empty') }}</div>
    </div>
  </div>
  <template v-for="[day, list] in groups" :key="day">
    <div class="subheader" style="margin: 14px 0 8px">{{ fmtDate(day) }}</div>
    <div class="news-grid">
      <NewsCard v-for="it in list" :key="it.url" :item="it" show-ticker />
    </div>
  </template>
  <div v-if="items.length < count" class="row mt16" style="justify-content: center">
    <button type="button" class="btn" :disabled="loading" @click="more">
      {{ loading ? t('common.loading') : t('news.more') }}
    </button>
  </div>
  <div class="xs mut mt16">{{ t('news.footer') }}</div>
</template>
