<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'

import { analysisApi } from '@/api/analysis'
import { marketApi } from '@/api/market'
import type { Instrument, InvestmentView } from '@/api/types'
import PageHeader from '@/components/PageHeader.vue'
import SegmentedControl from '@/components/SegmentedControl.vue'
import SentimentBadge from '@/components/SentimentBadge.vue'
import StateBlock from '@/components/StateBlock.vue'
import ViewBadge from '@/components/ViewBadge.vue'
import { useAsync } from '@/composables/useAsync'
import { usePortfolioStore } from '@/stores/portfolio'
import { useUiStore } from '@/stores/ui'
import { fmtDate, fmtNumber } from '@/utils/format'

const router = useRouter()
const ui = useUiStore()
const store = usePortfolioStore()

const search = ref('')
const sector = ref('')
const sign = ref<'all' | 'pos' | 'neg'>('all')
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
    instruments: page.results,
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
  let list = d.instruments.filter((i) => !i.tags.includes('benchmark'))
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
function sortBy(k: typeof sortKey.value) {
  if (sortKey.value === k) sortDir.value = sortDir.value === 1 ? -1 : 1
  else {
    sortKey.value = k
    sortDir.value = k === 'ticker' ? 1 : -1
  }
}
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
    :pretitle="`${data.data.value?.instruments.length ?? 0} компаній · погляди з останніх 10-K/10-Q`"
    title="Скринер"
  />
  <div class="card">
    <div class="card-body border-bottom py-3">
      <div class="d-flex flex-wrap gap-2 align-items-center">
        <input
          v-model="search"
          type="search"
          class="form-control form-control-sm w-auto"
          placeholder="Тікер або назва…"
          aria-label="Пошук"
        />
        <select v-model="sector" class="form-select form-select-sm w-auto" aria-label="Сектор">
          <option value="">Усі сектори</option>
          <option v-for="s in data.data.value?.sectors ?? []" :key="s" :value="s">{{ s }}</option>
        </select>
        <SegmentedControl
          v-model="sign"
          :options="[
            { value: 'all', label: 'Всі' },
            { value: 'pos', label: 'Позитивні' },
            { value: 'neg', label: 'Негативні' },
          ]"
          aria-label="Знак погляду"
        />
        <select
          v-model="confidence"
          class="form-select form-select-sm w-auto"
          aria-label="Впевненість"
        >
          <option value="">Впевненість: будь-яка</option>
          <option value="high">Висока</option>
          <option value="medium">Середня</option>
          <option value="low">Низька</option>
        </select>
        <label class="form-check mb-0"
          ><input v-model="inPortfolio" class="form-check-input" type="checkbox" /><span
            class="form-check-label"
            >У портфелі</span
          ></label
        >
        <button type="button" class="btn btn-sm" @click="reset">Скинути</button>
        <span class="ms-auto text-secondary small"
          >Знайдено: {{ rows.length }} з {{ data.data.value?.instruments.length ?? 0 }}</span
        >
      </div>
    </div>
    <StateBlock
      :loading="data.loading.value"
      :error="data.error.value"
      :empty="!rows.length"
      empty-text="Нічого не знайдено — послабте фільтри."
      @retry="data.run()"
    >
      <div class="table-responsive">
        <table class="table table-vcenter table-hover card-table">
          <thead>
            <tr>
              <th class="w-1">
                <input
                  class="form-check-input"
                  type="checkbox"
                  :checked="allSelected"
                  aria-label="Вибрати всі"
                  @change="toggleAll"
                />
              </th>
              <th class="cursor-pointer" @click="sortBy('ticker')">Актив</th>
              <th>Сектор</th>
              <th class="text-end cursor-pointer" @click="sortBy('price')">Ціна, $</th>
              <th>Настрій</th>
              <th class="cursor-pointer" @click="sortBy('view')">Погляд, бп</th>
              <th>Останній звіт</th>
              <th />
            </tr>
          </thead>
          <tbody>
            <tr
              v-for="i in rows"
              :key="i.id"
              class="cursor-pointer"
              @click="router.push({ name: 'company', params: { ticker: i.ticker } })"
            >
              <td @click.stop>
                <input
                  class="form-check-input"
                  type="checkbox"
                  :checked="ui.screenerSelection.has(i.ticker)"
                  :aria-label="`Вибрати ${i.ticker}`"
                  @change="ui.toggleSelection(i.ticker)"
                />
              </td>
              <td>
                <strong>{{ i.ticker }}</strong>
                <span v-if="held.has(i.ticker)" class="badge bg-primary-lt text-primary ms-1"
                  >у портфелі</span
                >
                <div class="text-secondary small">{{ i.name }}</div>
              </td>
              <td>{{ i.sector || 'немає даних' }}</td>
              <td class="text-end num">
                {{ i.last_price ? fmtNumber(Number(i.last_price.close), 2) : 'немає даних' }}
              </td>
              <td>
                <SentimentBadge :view-bps="data.data.value?.signals[i.ticker]?.view_bps ?? null" />
              </td>
              <td>
                <ViewBadge
                  :view-bps="data.data.value?.signals[i.ticker]?.view_bps ?? null"
                  :confidence="data.data.value?.signals[i.ticker]?.confidence"
                />
              </td>
              <td class="text-secondary small">
                {{
                  i.last_filing
                    ? `${i.last_filing.form} · ${fmtDate(i.last_filing.filing_date)}`
                    : 'немає даних'
                }}
              </td>
              <td class="text-end" @click.stop>
                <RouterLink
                  :to="{ name: 'operations', query: { buy: i.ticker } }"
                  class="btn btn-sm"
                  >Купити</RouterLink
                >
              </td>
            </tr>
          </tbody>
        </table>
      </div>
    </StateBlock>
    <div class="card-footer text-secondary small">
      Вибрані акції передаються в «Оптимізацію» для розрахунку часток.
    </div>
  </div>
  <div
    v-if="ui.screenerSelection.size"
    class="position-fixed bottom-0 start-50 translate-middle-x mb-4 card shadow px-3 py-2 d-flex flex-row align-items-center gap-3"
    style="z-index: 1030"
  >
    <span
      >Вибрано: <strong>{{ ui.screenerSelection.size }}</strong></span
    >
    <button type="button" class="btn btn-sm" @click="ui.clearSelection()">Очистити</button>
    <RouterLink
      :to="{ name: 'portfolio', params: { tab: 'optimize' } }"
      class="btn btn-sm btn-primary"
      >До оптимізації →</RouterLink
    >
  </div>
</template>
