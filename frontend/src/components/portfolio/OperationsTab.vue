<script setup lang="ts">
import { IconCashBanknote, IconCashBanknoteOff, IconPlus } from '@tabler/icons-vue'
import { computed, onMounted, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { useRoute } from 'vue-router'

import { authApi } from '@/api/auth'
import { portfoliosApi } from '@/api/portfolios'
import type { Transaction, TransactionKind } from '@/api/types'
import AllocationBar from '@/components/AllocationBar.vue'
import KpiCard from '@/components/KpiCard.vue'
import ScrollTable from '@/components/ScrollTable.vue'
import StateBlock from '@/components/StateBlock.vue'
import { usePagedList } from '@/composables/usePagedList'
import { useDemo } from '@/composables/useDemo'
import { usePortfolioStore } from '@/stores/portfolio'
import { useUiStore } from '@/stores/ui'
import { fmtDate, fmtMoney, fmtNumber } from '@/utils/format'

const store = usePortfolioStore()
const ui = useUiStore()
const route = useRoute()
const { t, locale } = useI18n()
const { isDemo } = useDemo()
/** Whole shares stay whole; fractional demo quantities show up to four decimals. */
const fmtQty = (q: number) =>
  q.toLocaleString(locale.value === 'uk' ? 'uk-UA' : 'en-US', { maximumFractionDigits: 4 })

/**
 * Operations tab of the portfolio: the ledger is paged from the server (50 rows a time);
 * the KPIs come from a summary call. Mounted inside PortfolioView, so the portfolio is
 * already loaded.
 */
const list = usePagedList<Transaction>(
  (offset, limit) => portfoliosApi.transactions(store.selected!.id, limit, offset),
  50,
)
const summary = ref<{
  deposited: number
  withdrawn: number
  dividends: number
  fees: number
  count: number
} | null>(null)
async function loadSummary() {
  if (!store.selected) return
  try {
    const s = await portfoliosApi.transactionSummary(store.selected.id)
    summary.value = {
      deposited: Number(s.deposited),
      withdrawn: Number(s.withdrawn ?? 0),
      dividends: Number(s.dividends),
      fees: Number(s.fees),
      count: s.count_this_year,
    }
  } catch {
    summary.value = null
  }
}
async function reload() {
  if (!store.selected) return
  await Promise.all([list.reset(), loadSummary(), store.loadValuation(true)])
}
onMounted(async () => {
  await reload()
  if (route.query.buy) ui.openOperation({ kind: 'buy', ticker: String(route.query.buy) })
})
watch(() => [store.selected?.id, ui.operationsVersion], reload)
const total = computed(() => Number(store.valuation?.total_value ?? 0))
const cash = computed(() => Number(store.valuation?.cash ?? store.selected?.cash ?? 0))
const invested = computed(() => Number(store.valuation?.market_value ?? 0))
const minCashPct = ref<number | null>(null)
authApi
  .profile()
  .then((p) => (minCashPct.value = Number(p.min_cash_weight) * 100))
  .catch(() => (minCashPct.value = null))
const kindCls: Record<TransactionKind, string> = {
  buy: 'b-azure',
  sell: 'b-orange',
  dividend: 'b-green',
  deposit: 'b-teal',
  withdrawal: 'b-yellow',
  fee: 'b-gray',
}
</script>

<template>
  <div
    class="row"
    style="justify-content: flex-end; gap: 8px; margin-bottom: 12px; flex-wrap: wrap"
  >
    <button
      type="button"
      class="btn"
      :disabled="!store.selected || isDemo"
      @click="ui.openOperation({ kind: 'deposit' })"
    >
      <IconCashBanknote class="ic sm" :size="16" />{{ t('operations.deposit') }}
    </button>
    <button
      type="button"
      class="btn"
      :disabled="!store.selected || isDemo"
      @click="ui.openOperation({ kind: 'withdrawal' })"
    >
      <IconCashBanknoteOff class="ic sm" :size="16" />{{ t('operations.withdraw') }}
    </button>
    <button
      type="button"
      class="btn btn-primary"
      :disabled="!store.selected || isDemo"
      @click="ui.openOperation()"
    >
      <IconPlus class="ic sm" :size="16" />{{ t('operations.add') }}
    </button>
  </div>
  <div class="grid g-4" style="margin-bottom: 12px">
    <div class="card kpi" style="grid-column: span 2">
      <div class="card-b">
        <div class="row-sb">
          <span class="subheader">{{ t('operations.allocation') }}</span>
          <span class="xs mut">{{ fmtMoney(store.valuation ? total : null) }}</span>
        </div>
        <AllocationBar
          class="mt8"
          :invested="invested"
          :cash="cash"
          :invested-label="t('operations.investedKpi')"
          :cash-label="t('operations.cashNowKpi')"
          :min-cash-pct="minCashPct"
          :min-cash-label="t('portfolio.kpi.minCash')"
        />
      </div>
    </div>
    <KpiCard
      :label="t('operations.deposited')"
      :value="fmtMoney(summary?.deposited)"
      :note="
        summary?.withdrawn
          ? t('operations.withdrawnNote', { v: fmtMoney(summary.withdrawn) })
          : undefined
      "
    />
    <KpiCard
      :label="t('operations.dividends')"
      :value="fmtMoney(summary?.dividends)"
      value-class="up"
      :note="
        t('operations.feesNote', {
          fees: fmtMoney(summary?.fees),
          n: summary ? String(summary.count) : fmtNumber(null),
        })
      "
    />
  </div>
  <div class="card">
    <StateBlock
      :loading="list.loading.value"
      :error="list.error.value"
      :empty="list.loaded.value && !list.items.value.length"
      :empty-text="t('operations.empty')"
      @retry="reload"
    >
      <ScrollTable
        :shown="list.items.value.length"
        :total="list.total.value"
        :has-more="list.hasMore.value"
        :loading="list.loadingMore.value"
        @more="list.more"
      >
        <table class="tbl">
          <thead>
            <tr>
              <th>{{ t('operations.date') }}</th>
              <th>{{ t('operations.kind') }}</th>
              <th>{{ t('operations.asset') }}</th>
              <th class="num">{{ t('operations.qty') }}</th>
              <th class="num">{{ t('operations.price') }}</th>
              <th class="num">{{ t('operations.amount') }}</th>
              <th class="num">{{ t('operations.balance') }}</th>
              <th>{{ t('operations.note') }}</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="x in list.items.value" :key="x.id">
              <td>{{ fmtDate(x.executed_at) }}</td>
              <td>
                <span class="badge" :class="kindCls[x.kind]">{{
                  t(`operations.kinds.${x.kind}`)
                }}</span>
              </td>
              <td class="tick">{{ x.ticker ?? '—' }}</td>
              <td class="num">{{ Number(x.quantity) ? fmtQty(Number(x.quantity)) : '—' }}</td>
              <td class="num">{{ Number(x.price) ? fmtMoney(Number(x.price), 2) : '—' }}</td>
              <td class="num">
                <b :class="Number(x.amount) >= 0 ? 'up' : ''">{{
                  fmtMoney(Number(x.amount), 2)
                }}</b>
              </td>
              <td class="num mut">{{ fmtMoney(Number(x.cash_after), 2) }}</td>
              <td class="sm mut">{{ x.note }}</td>
            </tr>
          </tbody>
        </table>
      </ScrollTable>
    </StateBlock>
  </div>
</template>
