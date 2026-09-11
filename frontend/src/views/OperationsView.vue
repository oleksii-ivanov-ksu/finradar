<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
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

const list = useAsync<Transaction[]>(() => portfoliosApi.transactions(store.selected!.id))
const open = ref(false)
const error = ref<string | null>(null)
const form = ref({
  kind: 'buy' as TransactionKind,
  ticker: '',
  quantity: '',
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

const kinds: { value: TransactionKind; label: string; cls: string }[] = [
  { value: 'buy', label: 'Купівля', cls: 'bg-primary-lt text-primary' },
  { value: 'sell', label: 'Продаж', cls: 'bg-orange-lt text-orange' },
  { value: 'dividend', label: 'Дивіденд', cls: 'bg-green-lt text-green' },
  { value: 'deposit', label: 'Поповнення', cls: 'bg-teal-lt text-teal' },
  { value: 'withdrawal', label: 'Виведення', cls: 'bg-yellow-lt text-yellow' },
  { value: 'fee', label: 'Комісія', cls: 'bg-secondary-lt text-secondary' },
]
const kindOf = (k: TransactionKind) => kinds.find((x) => x.value === k)!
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
    .filter((t) => t.kind === 'deposit')
    .reduce((s, t) => s + Number(t.amount), 0),
  dividends: rows.value
    .filter((t) => t.kind === 'dividend')
    .reduce((s, t) => s + Number(t.amount), 0),
  fees: rows.value.reduce(
    (s, t) => s + Number(t.fee) + (t.kind === 'fee' ? -Number(t.amount) : 0),
    0,
  ),
  count: rows.value.filter((t) => new Date(t.executed_at).getFullYear() === year).length,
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
    ui.toast('Операцію збережено.')
    store.invalidate()
    await store.load(true)
    await list.run()
  } catch (e) {
    error.value = errorMessage(e)
  }
}
</script>

<template>
  <PageHeader pretitle="Журнал" title="Операції">
    <template #actions
      ><button
        type="button"
        class="btn btn-primary"
        :disabled="!store.selected"
        @click="open = true"
      >
        Додати операцію
      </button></template
    >
  </PageHeader>
  <div class="row row-cards mb-3">
    <div class="col-sm-6 col-lg-3">
      <KpiCard label="Вкладено" :value="fmtMoney(kpi.deposited)" />
    </div>
    <div class="col-sm-6 col-lg-3">
      <KpiCard label="Дивідендів отримано" :value="fmtMoney(kpi.dividends)" />
    </div>
    <div class="col-sm-6 col-lg-3">
      <KpiCard label="Комісій сплачено" :value="fmtMoney(kpi.fees)" />
    </div>
    <div class="col-sm-6 col-lg-3">
      <KpiCard label="Операцій за рік" :value="String(kpi.count)" />
    </div>
  </div>
  <div class="card">
    <div class="card-header">
      <h3 class="card-title">{{ store.selected?.name ?? 'Портфель' }}</h3>
    </div>
    <StateBlock
      :loading="list.loading.value"
      :error="list.error.value"
      :empty="!rows.length"
      empty-text="Операцій ще немає."
      @retry="list.run()"
    >
      <div class="table-responsive">
        <table class="table table-vcenter card-table">
          <thead>
            <tr>
              <th>Дата</th>
              <th>Тип</th>
              <th>Актив</th>
              <th class="text-end">К-сть</th>
              <th class="text-end">Ціна, $</th>
              <th class="text-end">Сума, $</th>
              <th class="text-end">Баланс після, $</th>
              <th>Примітка</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="t in rows" :key="t.id">
              <td class="text-secondary">{{ fmtDate(t.executed_at) }}</td>
              <td>
                <span class="badge" :class="kindOf(t.kind).cls">{{ kindOf(t.kind).label }}</span>
              </td>
              <td>{{ t.ticker ?? '—' }}</td>
              <td class="text-end num">
                {{ Number(t.quantity) ? fmtNumber(Number(t.quantity), 0) : '—' }}
              </td>
              <td class="text-end num">
                {{ Number(t.price) ? fmtNumber(Number(t.price), 2) : '—' }}
              </td>
              <td class="text-end num" :class="Number(t.amount) >= 0 ? 'text-green' : ''">
                {{ fmtNumber(Number(t.amount), 2) }}
              </td>
              <td class="text-end num">{{ fmtNumber(Number(t.cash_after), 2) }}</td>
              <td class="text-secondary small">{{ t.note }}</td>
            </tr>
          </tbody>
        </table>
      </div>
    </StateBlock>
  </div>

  <AppModal title="Нова операція" :open="open" @close="open = false">
    <form id="new-tx" @submit.prevent="save">
      <div class="row g-2">
        <div class="col-6">
          <label class="form-label" for="tx-date">Дата</label
          ><input
            id="tx-date"
            v-model="form.executed_at"
            type="datetime-local"
            class="form-control"
            required
          />
        </div>
        <div class="col-6">
          <label class="form-label" for="tx-kind">Тип</label
          ><select id="tx-kind" v-model="form.kind" class="form-select">
            <option v-for="k in kinds" :key="k.value" :value="k.value">{{ k.label }}</option>
          </select>
        </div>
        <div v-if="needsInstrument" class="col-12">
          <label class="form-label" for="tx-ticker">Актив (тікер)</label
          ><input
            id="tx-ticker"
            v-model="form.ticker"
            class="form-control text-uppercase"
            required
            placeholder="NVDA"
          />
        </div>
        <template v-if="needsQty">
          <div class="col-6">
            <label class="form-label" for="tx-qty">Кількість</label
            ><input
              id="tx-qty"
              v-model="form.quantity"
              type="number"
              min="0"
              step="any"
              class="form-control"
              required
            />
          </div>
          <div class="col-6">
            <label class="form-label" for="tx-price">Ціна, $</label
            ><input
              id="tx-price"
              v-model="form.price"
              type="number"
              min="0"
              step="0.01"
              class="form-control"
              required
            />
          </div>
        </template>
        <div v-else class="col-12">
          <label class="form-label" for="tx-amount">Сума, $</label
          ><input
            id="tx-amount"
            v-model="form.amount"
            type="number"
            min="0"
            step="0.01"
            class="form-control"
            required
          />
        </div>
        <div class="col-6">
          <label class="form-label" for="tx-fee">Комісія, $</label
          ><input
            id="tx-fee"
            v-model="form.fee"
            type="number"
            min="0"
            step="0.01"
            class="form-control"
          />
        </div>
        <div class="col-6">
          <label class="form-label">Сума операції</label>
          <div class="form-control-plaintext num">{{ fmtMoney(sum, 2) }}</div>
        </div>
        <div class="col-12">
          <label class="form-label" for="tx-note">Примітка</label
          ><input id="tx-note" v-model="form.note" class="form-control" maxlength="300" />
        </div>
      </div>
      <div v-if="error" class="alert alert-danger mt-3 mb-0" role="alert">{{ error }}</div>
    </form>
    <template #footer>
      <button type="button" class="btn" @click="open = false">Скасувати</button>
      <button type="submit" form="new-tx" class="btn btn-primary">Зберегти операцію</button>
    </template>
  </AppModal>
</template>
