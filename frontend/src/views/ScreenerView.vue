<script setup lang="ts">
import { IconSearch } from '@tabler/icons-vue'
import { computed, onMounted, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { useRouter } from 'vue-router'

import { analysisApi } from '@/api/analysis'
import { marketApi } from '@/api/market'
import type { Instrument, InvestmentView } from '@/api/types'
import PageHeader from '@/components/PageHeader.vue'
import SegmentedControl from '@/components/SegmentedControl.vue'
import SentimentBadge from '@/components/SentimentBadge.vue'
import ScrollTable from '@/components/ScrollTable.vue'
import StateBlock from '@/components/StateBlock.vue'
import ViewBadge from '@/components/ViewBadge.vue'
import { useAsync } from '@/composables/useAsync'
import { useChunked } from '@/composables/usePagedList'
import { usePortfolioStore } from '@/stores/portfolio'
import { useUiStore } from '@/stores/ui'
import { fmtDate, fmtMoney } from '@/utils/format'

const router = useRouter()
const ui = useUiStore()
const store = usePortfolioStore()
const { t } = useI18n()
const search = ref('')
const sector = ref('')
const sign = ref('all')
const confidence = ref('')
const inPortfolio = ref(false)
const sortKey = ref<'ticker' | 'price' | 'view'>('view')
const sortDir = ref<1 | -1>(-1)
const data = useAsync(async () => {
  const [page, signals, sectors] = await Promise.all([
    marketApi.instruments({ scope: 'tracked' }),
    analysisApi.signals(store.asOfDate),
    marketApi.sectors(),
  ])
  return {
    instruments: page.results.filter((i) => !i.tags.includes('benchmark')),
    signals: Object.fromEntries(signals.map((s) => [s.ticker, s])) as Record<
      string,
      InvestmentView
    >,
    sectors,
  }
})
onMounted(async () => {
  await data.run()
  await store.loadValuation()
})
const held = computed(() => new Set((store.valuation?.positions ?? []).map((p) => p.ticker)))
const rows = computed(() => {
  const d = data.data.value
  if (!d) return []
  const q = search.value.trim().toLowerCase()
  let list = d.instruments
  if (q)
    list = list.filter(
      (i) => i.ticker.toLowerCase().includes(q) || i.name.toLowerCase().includes(q),
    )
  if (sector.value) list = list.filter((i) => i.sector === sector.value)
  if (sign.value !== 'all')
    list = list.filter((i) => {
      const v = d.signals[i.ticker]?.view_bps
      return v !== undefined && (sign.value === 'pos' ? v > 0 : v < 0)
    })
  if (confidence.value)
    list = list.filter((i) => d.signals[i.ticker]?.confidence === confidence.value)
  if (inPortfolio.value) list = list.filter((i) => held.value.has(i.ticker))
  const key = (i: Instrument) =>
    sortKey.value === 'ticker'
      ? i.ticker
      : sortKey.value === 'price'
        ? Number(i.last_price?.close ?? -1)
        : (d.signals[i.ticker]?.view_bps ?? -9999)
  return [...list].sort((a, b) => {
    const ka = key(a),
      kb = key(b)
    return (ka < kb ? -1 : ka > kb ? 1 : 0) * sortDir.value
  })
})
/** Mount rows in chunks of 50 while scrolling; any filter or sort change rewinds. */
const chunked = useChunked(() => rows.value, 50)
watch([search, sector, sign, confidence, inPortfolio, sortKey, sortDir], chunked.reset)
function sortBy(k: typeof sortKey.value) {
  if (sortKey.value === k) sortDir.value = sortDir.value === 1 ? -1 : 1
  else {
    sortKey.value = k
    sortDir.value = k === 'ticker' ? 1 : -1
  }
}
const arrow = (k: string) => (sortKey.value === k ? (sortDir.value > 0 ? '▲' : '▼') : '')
function reset() {
  search.value = ''
  sector.value = ''
  sign.value = 'all'
  confidence.value = ''
  inPortfolio.value = false
}
const allSelected = computed(
  () => rows.value.length > 0 && rows.value.every((r) => ui.screenerSelection.has(r.ticker)),
)
function toggleAll() {
  rows.value.forEach((r) => {
    if (allSelected.value === ui.screenerSelection.has(r.ticker)) ui.toggleSelection(r.ticker)
  })
}
</script>

<template>
  <PageHeader
    :pretitle="t('screener.pretitle', { n: data.data.value?.instruments.length ?? 0 })"
    :title="t('screener.title')"
  />
  <div class="card">
    <div class="filterbar">
      <div class="search">
        <IconSearch class="ic sm" :size="16" /><input
          v-model="search"
          type="text"
          :placeholder="t('screener.search')"
          :aria-label="t('screener.search')"
        />
      </div>
      <select v-model="sector" class="select" :aria-label="t('screener.sector')">
        <option value="">{{ t('screener.allSectors') }}</option>
        <option v-for="s in data.data.value?.sectors ?? []" :key="s" :value="s">{{ s }}</option>
      </select>
      <SegmentedControl
        v-model="sign"
        :options="[
          { value: 'all', label: t('common.all') },
          { value: 'pos', label: t('common.positive') },
          { value: 'neg', label: t('common.negative') },
        ]"
      />
      <select v-model="confidence" class="select" :aria-label="t('common.confidence')">
        <option value="">{{ t('screener.anyConfidence') }}</option>
        <option value="high">{{ t('common.high') }}</option>
        <option value="medium">{{ t('common.medium') }}</option>
        <option value="low">{{ t('common.low') }}</option>
      </select>
      <label class="row sm" style="display: flex; align-items: center; gap: 6px"
        ><input v-model="inPortfolio" type="checkbox" />{{ t('screener.inPortfolio') }}</label
      >
      <button type="button" class="btn btn-sm" @click="reset">{{ t('screener.reset') }}</button>
      <span class="found">{{
        t('screener.found', { n: rows.length, total: data.data.value?.instruments.length ?? 0 })
      }}</span>
    </div>
    <StateBlock
      :loading="data.loading.value"
      :error="data.error.value"
      :empty="!rows.length"
      :empty-text="t('common.notFound')"
      @retry="data.run()"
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
              <th style="width: 34px">
                <input
                  type="checkbox"
                  :checked="allSelected"
                  aria-label="all"
                  @change="toggleAll"
                />
              </th>
              <th class="sortable" @click="sortBy('ticker')">
                {{ t('screener.asset') }} <span class="arr">{{ arrow('ticker') }}</span>
              </th>
              <th>{{ t('screener.sector') }}</th>
              <th class="num sortable" @click="sortBy('price')">
                {{ t('screener.price') }} <span class="arr">{{ arrow('price') }}</span>
              </th>
              <th>{{ t('screener.sentiment') }}</th>
              <th class="num sortable" @click="sortBy('view')">
                {{ t('screener.view') }} <span class="arr">{{ arrow('view') }}</span>
              </th>
              <th>{{ t('screener.lastReport') }}</th>
              <th></th>
            </tr>
          </thead>
          <tbody>
            <tr
              v-for="i in chunked.items.value"
              :key="i.id"
              class="rowlink"
              @click="router.push({ name: 'company', params: { ticker: i.ticker } })"
            >
              <td @click.stop>
                <input
                  type="checkbox"
                  :checked="ui.screenerSelection.has(i.ticker)"
                  :aria-label="i.ticker"
                  @change="ui.toggleSelection(i.ticker)"
                />
              </td>
              <td>
                <span class="tick"
                  >{{ i.ticker
                  }}<span
                    v-if="held.has(i.ticker)"
                    class="badge b-azure"
                    style="font-size: 10.5px; padding: 0 6px; margin-left: 4px"
                    >{{ t('common.inPortfolio') }}</span
                  ><small>{{ i.name }}</small></span
                >
              </td>
              <td class="sm">{{ i.sector || '—' }}</td>
              <td class="num">
                {{ i.last_price ? fmtMoney(Number(i.last_price.close), 2) : '—' }}
              </td>
              <td>
                <SentimentBadge :view-bps="data.data.value?.signals[i.ticker]?.view_bps ?? null" />
              </td>
              <td class="num">
                <b
                  ><ViewBadge
                    :view-bps="data.data.value?.signals[i.ticker]?.view_bps ?? null"
                    :confidence="data.data.value?.signals[i.ticker]?.confidence"
                /></b>
              </td>
              <td class="sm mut">
                {{
                  i.last_filing
                    ? `${i.last_filing.form} · ${fmtDate(i.last_filing.filing_date)}`
                    : '—'
                }}
              </td>
              <td @click.stop>
                <button
                  type="button"
                  class="btn btn-sm"
                  @click="ui.openOperation({ kind: 'buy', ticker: i.ticker })"
                >
                  {{ t('common.buy') }}
                </button>
              </td>
            </tr>
          </tbody>
        </table>
      </ScrollTable>
    </StateBlock>
    <div class="card-f">{{ t('screener.footer') }}</div>
  </div>
  <div class="selbar" :class="{ on: ui.screenerSelection.size > 0 }">
    <span
      >{{ t('common.selected') }}: <b>{{ ui.screenerSelection.size }}</b></span
    >
    <button type="button" class="lnk" @click="ui.clearSelection()">{{ t('common.clear') }}</button>
    <RouterLink :to="{ name: 'portfolio', params: { tab: 'optimize' } }" class="btn btn-primary">{{
      t('screener.toOptimize')
    }}</RouterLink>
  </div>
</template>
