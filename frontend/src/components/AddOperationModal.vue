<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'

import { errorMessage } from '@/api/errors'
import { portfoliosApi } from '@/api/portfolios'
import type { TransactionKind } from '@/api/types'
import AppModal from '@/components/AppModal.vue'
import SegmentedControl from '@/components/SegmentedControl.vue'
import { usePortfolioStore } from '@/stores/portfolio'
import { useUiStore } from '@/stores/ui'
import { fmtMoney } from '@/utils/format'

const store = usePortfolioStore()
const ui = useUiStore()
const { t } = useI18n()
const error = ref<string | null>(null)
const kinds: TransactionKind[] = ['buy', 'sell', 'dividend', 'deposit', 'withdrawal', 'fee']

/** ``datetime-local`` wants local wall-clock digits; ISO gives UTC ones (off by the zone). */
function localNow() {
  const d = new Date()
  d.setMinutes(d.getMinutes() - d.getTimezoneOffset())
  return d.toISOString().slice(0, 16)
}
function blank() {
  return {
    kind: 'buy' as TransactionKind,
    ticker: '',
    quantity: '1',
    price: '',
    amount: '',
    fee: '0',
    executed_at: localNow(),
    note: '',
  }
}
const form = ref(blank())

watch(
  () => ui.operationOpen,
  (isOpen) => {
    if (!isOpen) return
    form.value = blank()
    error.value = null
    if (ui.operationPreset?.kind) form.value.kind = ui.operationPreset.kind
    if (ui.operationPreset?.ticker) form.value.ticker = ui.operationPreset.ticker
  },
)

const kindOptions = computed(() =>
  kinds.map((k) => ({ value: k, label: t(`operations.kinds.${k}`) })),
)
const cashKinds: TransactionKind[] = ['deposit', 'withdrawal']
const isCash = computed(() => cashKinds.includes(form.value.kind))
const cashNow = computed(() => Number(store.selected?.cash ?? store.valuation?.cash ?? 0))
/** Cash after this operation, for the kinds that touch it directly. */
const cashAfter = computed(() => {
  const s = sum.value + Number(form.value.fee || 0)
  if (form.value.kind === 'deposit') return cashNow.value + sum.value - Number(form.value.fee || 0)
  if (['withdrawal', 'fee', 'buy'].includes(form.value.kind)) return cashNow.value - s
  if (['sell', 'dividend'].includes(form.value.kind))
    return cashNow.value + sum.value - Number(form.value.fee || 0)
  return cashNow.value
})
const needsInstrument = computed(() => ['buy', 'sell', 'dividend'].includes(form.value.kind))
const needsQty = computed(() => ['buy', 'sell'].includes(form.value.kind))
const sum = computed(() =>
  needsQty.value
    ? Number(form.value.quantity || 0) * Number(form.value.price || 0)
    : Number(form.value.amount || 0),
)
function close() {
  ui.closeOperation()
}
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
    ui.closeOperation()
    ui.toast(t('operations.toastSaved'))
    store.invalidate()
    await store.load(true)
    ui.operationSaved()
  } catch (e) {
    error.value = errorMessage(e)
  }
}
</script>

<template>
  <AppModal :title="t('operations.modalTitle')" :open="ui.operationOpen" @close="close()">
    <form id="new-tx" @submit.prevent="save">
      <div class="grid g-2">
        <div class="field">
          <label for="tx-date">{{ t('operations.date') }}</label
          ><input id="tx-date" v-model="form.executed_at" type="datetime-local" required />
        </div>
      </div>
      <div class="field">
        <label>{{ t('operations.kind') }}</label>
        <SegmentedControl
          v-model="form.kind"
          :options="kindOptions"
          :aria-label="t('operations.kind')"
        />
        <div v-if="isCash" class="xs mut mt4">
          {{
            form.kind === 'deposit' ? t('operations.depositHint') : t('operations.withdrawalHint')
          }}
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
      <div class="row-sb sm mt4">
        <span class="mut">{{ t('operations.cashNow') }}</span
        ><span
          >{{ fmtMoney(cashNow, 2) }} →
          <b :class="cashAfter < 0 ? 'down' : ''">{{ fmtMoney(cashAfter, 2) }}</b></span
        >
      </div>
      <div v-if="error" class="alert warn mt8">
        <div class="sm">{{ error }}</div>
      </div>
    </form>
    <template #footer
      ><button type="button" class="btn" @click="close()">{{ t('common.cancel') }}</button
      ><button type="submit" form="new-tx" class="btn btn-primary">
        {{ t('operations.save') }}
      </button></template
    >
  </AppModal>
</template>
