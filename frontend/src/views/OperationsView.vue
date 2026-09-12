<script setup lang="ts">
import { IconPlus } from '@tabler/icons-vue'
import { computed, onMounted, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { useRoute } from 'vue-router'

import { errorMessage } from '@/api/errors'
import { portfoliosApi } from '@/api/portfolios'
import type { Transaction, TransactionKind } from '@/api/types'
import AppModal from '@/components/AppModal.vue'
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
const open = ref(false)
const error = ref<string | null>(null)
const form = ref({
  kind: 'buy' as TransactionKind,
  ticker: '',
  quantity: '1',
  price: '',
  amount: '',
  fee: '0',
  executed_at: new Date().toISOString().slice(0, 16),
  note: '',
})
onMounted(async () => {
  await store.load()
  if (store.selected) await list.run()
  if (route.query.buy) {
    form.value.kind = 'buy'
    form.value.ticker = String(route.query.buy)
    open.value = true
  }
})
watch(
  () => store.selected?.id,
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
const kinds: TransactionKind[] = ['buy', 'sell', 'dividend', 'deposit', 'withdrawal', 'fee']
const needsInstrument = computed(() => ['buy', 'sell', 'dividend'].includes(form.value.kind))
const needsQty = computed(() => ['buy', 'sell'].includes(form.value.kind))
const sum = computed(() =>
  needsQty.value
    ? Number(form.value.quantity || 0) * Number(form.value.price || 0)
    : Number(form.value.amount || 0),
)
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
async function save() {
  if (!store.selected) return
  error.value = null
  try {
    await portfoliosApi.addTransaction(store.selected.id, {
      kind: form.value.kind,
      ticker: needsInstrument.value ? form.value.ticker.toUpperCase() : undefined,
      quantity: needsQty.value ? form.value.quantity : '0',
      price: needsQty.value ? form.value.price : '0',
      amount: needsQty.value ? null : form.value.amount,
      fee: form.value.fee || '0',
      executed_at: new Date(form.value.executed_at).toISOString(),
      note: form.value.note,
    })
    open.value = false
    ui.toast(t('operations.toastSaved'))
    store.invalidate()
    await store.load(true)
    await list.run()
  } catch (e) {
    error.value = errorMessage(e)
  }
}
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
        @click="open = true"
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
  <AppModal :title="t('operations.modalTitle')" :open="open" @close="open = false">
    <form id="new-tx" @submit.prevent="save">
      <div class="grid g-2">
        <div class="field">
          <label for="tx-date">{{ t('operations.date') }}</label
          ><input id="tx-date" v-model="form.executed_at" type="datetime-local" required />
        </div>
        <div class="field">
          <label for="tx-kind">{{ t('operations.kind') }}</label
          ><select id="tx-kind" v-model="form.kind">
            <option v-for="k in kinds" :key="k" :value="k">{{ t(`operations.kinds.${k}`) }}</option>
          </select>
        </div>
      </div>
      <div v-if="needsInstrument" class="field">
        <label for="tx-ticker">{{ t('operations.ticker') }}</label
        ><input
          id="tx-ticker"
          v-model="form.ticker"
          required
          placeholder="NVDA"
          style="text-transform: uppercase"
        />
      </div>
      <div v-if="needsQty" class="grid g-2">
        <div class="field">
          <label for="tx-qty">{{ t('operations.quantity') }}</label
          ><input id="tx-qty" v-model="form.quantity" type="number" min="0" step="any" required />
        </div>
        <div class="field">
          <label for="tx-price">{{ t('operations.priceUsd') }}</label
          ><input id="tx-price" v-model="form.price" type="number" min="0" step="0.01" required />
        </div>
      </div>
      <div v-else class="field">
        <label for="tx-amount">{{ t('operations.amountUsd') }}</label
        ><input id="tx-amount" v-model="form.amount" type="number" min="0" step="0.01" required />
      </div>
      <div class="grid g-2">
        <div class="field">
          <label for="tx-fee">{{ t('operations.fee') }}</label
          ><input id="tx-fee" v-model="form.fee" type="number" min="0" step="0.01" />
        </div>
        <div class="field">
          <label for="tx-note">{{ t('operations.note') }}</label
          ><input id="tx-note" v-model="form.note" maxlength="300" />
        </div>
      </div>
      <div class="row-sb sm">
        <span class="mut">{{ t('operations.sum') }}</span
        ><b>{{ fmtMoney(sum, 2) }}</b>
      </div>
      <div v-if="error" class="alert warn mt8">
        <div class="sm">{{ error }}</div>
      </div>
    </form>
    <template #footer
      ><button type="button" class="btn" @click="open = false">{{ t('common.cancel') }}</button
      ><button type="submit" form="new-tx" class="btn btn-primary">
        {{ t('operations.save') }}
      </button></template
    >
  </AppModal>
</template>
