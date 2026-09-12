<script setup lang="ts">
import { IconPlus } from '@tabler/icons-vue'
import { computed, onMounted, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { useRoute } from 'vue-router'

import { portfoliosApi } from '@/api/portfolios'
import type { Transaction, TransactionKind } from '@/api/types'
import KpiCard from '@/components/KpiCard.vue'
import PageHeader from '@/components/PageHeader.vue'
import StateBlock from '@/components/StateBlock.vue'
import { useAsync } from '@/composables/useAsync'
import { usePortfolioStore } from '@/stores/portfolio'
import { useUiStore } from '@/stores/ui'
import { fmtDate, fmtMoney, fmtNumber } from '@/utils/format'

const store = usePortfolioStore()
const ui = useUiStore()
const route = useRoute()
const { t } = useI18n()
const list = useAsync<Transaction[]>(() => portfoliosApi.transactions(store.selected!.id))
onMounted(async () => {
  await store.load()
  if (store.selected) await list.run()
  if (route.query.buy) ui.openOperation({ kind: 'buy', ticker: String(route.query.buy) })
})
watch(
  () => [store.selected?.id, ui.operationsVersion],
  () => store.selected && list.run(),
)
const kindCls: Record<TransactionKind, string> = {
  buy: 'b-azure',
  sell: 'b-orange',
  dividend: 'b-green',
  deposit: 'b-teal',
  withdrawal: 'b-yellow',
  fee: 'b-gray',
}
const rows = computed(() => list.data.value ?? [])
const year = new Date().getFullYear()
const kpi = computed(() => ({
  deposited: rows.value
    .filter((x) => x.kind === 'deposit')
    .reduce((s, x) => s + Number(x.amount), 0),
  dividends: rows.value
    .filter((x) => x.kind === 'dividend')
    .reduce((s, x) => s + Number(x.amount), 0),
  fees: rows.value.reduce(
    (s, x) => s + Number(x.fee) + (x.kind === 'fee' ? -Number(x.amount) : 0),
    0,
  ),
  count: rows.value.filter((x) => new Date(x.executed_at).getFullYear() === year).length,
}))
</script>

<template>
  <PageHeader
    :pretitle="store.selected?.name ?? t('operations.pretitle')"
    :title="t('operations.title')"
  >
    <template #actions
      ><button
        type="button"
        class="btn btn-primary"
        :disabled="!store.selected"
        @click="ui.openOperation()"
      >
        <IconPlus class="ic sm" :size="16" />{{ t('operations.add') }}
      </button></template
    >
  </PageHeader>
  <div class="grid g-4" style="margin-bottom: 16px">
    <KpiCard :label="t('operations.deposited')" :value="fmtMoney(kpi.deposited)" />
    <KpiCard :label="t('operations.dividends')" :value="fmtMoney(kpi.dividends)" value-class="up" />
    <KpiCard :label="t('operations.fees')" :value="fmtMoney(kpi.fees)" />
    <KpiCard :label="t('operations.perYear')" :value="String(kpi.count)" />
  </div>
  <div class="card">
    <StateBlock
      :loading="list.loading.value"
      :error="list.error.value"
      :empty="!rows.length"
      :empty-text="t('operations.empty')"
      @retry="list.run()"
    >
      <div style="overflow-x: auto">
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
            <tr v-for="x in rows" :key="x.id">
              <td>{{ fmtDate(x.executed_at) }}</td>
              <td>
                <span class="badge" :class="kindCls[x.kind]">{{
                  t(`operations.kinds.${x.kind}`)
                }}</span>
              </td>
              <td class="tick">{{ x.ticker ?? '—' }}</td>
              <td class="num">{{ Number(x.quantity) ? fmtNumber(Number(x.quantity), 0) : '—' }}</td>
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
      </div>
    </StateBlock>
  </div>
</template>
