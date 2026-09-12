<script setup lang="ts">
import { IconAlertTriangle, IconArrowRight, IconCheck } from '@tabler/icons-vue'
import { computed, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'

import { errorMessage } from '@/api/errors'
import { portfoliosApi } from '@/api/portfolios'
import type { ApplyPlan, Proposal } from '@/api/types'
import AppModal from '@/components/AppModal.vue'
import { fmtDate, fmtMoney, fmtPercent } from '@/utils/format'

/**
 * Accepting a proposal with its trades: step 1 shows the batch of demo-ledger operations
 * the plan implies (sells first, then buys, last closes), step 2 asks again with an explicit
 * acknowledgement. The confirmation is bound to the plan hash the person saw; if prices or
 * holdings moved, the server refuses and the batch is reloaded.
 */
const props = defineProps<{ open: boolean; portfolioId: string; proposal: Proposal | null }>()
const emit = defineEmits<{
  close: []
  applied: [proposal: Proposal, plan: ApplyPlan]
  targetOnly: []
  reject: []
}>()
const { t, locale } = useI18n()
const qty = (v: string) =>
  Number(v).toLocaleString(locale.value === 'uk' ? 'uk-UA' : 'en-US', { maximumFractionDigits: 4 })
const plan = ref<ApplyPlan | null>(null)
const loading = ref(false)
const busy = ref(false)
const error = ref<string | null>(null)
const step = ref<1 | 2>(1)
const ack = ref(false)

async function load() {
  if (!props.proposal) return
  loading.value = true
  error.value = null
  try {
    plan.value = await portfoliosApi.applyPlan(props.portfolioId, props.proposal.id)
  } catch (e) {
    plan.value = null
    error.value = errorMessage(e)
  } finally {
    loading.value = false
  }
}
watch(
  () => props.open,
  (open) => {
    if (open) {
      step.value = 1
      ack.value = false
      load()
    }
  },
  { immediate: true },
)
const num = (v: string | number | null | undefined) => (v == null ? 0 : Number(v))
const cashDelta = computed(() =>
  plan.value ? num(plan.value.cash_after) - num(plan.value.cash_before) : 0,
)

async function confirm() {
  if (!props.proposal || !plan.value || !ack.value) return
  busy.value = true
  error.value = null
  try {
    const result = await portfoliosApi.applyProposal(
      props.portfolioId,
      props.proposal.id,
      plan.value.plan_hash,
    )
    emit('applied', result.proposal, result.plan)
  } catch (e: unknown) {
    const data = (e as { response?: { data?: { code?: string; plan?: ApplyPlan } } }).response?.data
    error.value = errorMessage(e)
    if (data?.code === 'plan_changed' && data.plan) {
      plan.value = data.plan
      step.value = 1
      ack.value = false
    }
  } finally {
    busy.value = false
  }
}
</script>

<template>
  <AppModal
    :title="step === 1 ? t('optimize.applyModal.title') : t('optimize.applyModal.confirmTitle')"
    :open="open"
    wide
    @close="emit('close')"
  >
    <div v-if="loading" class="mut sm" aria-busy="true">{{ t('common.loading') }}</div>
    <template v-else-if="plan">
      <div v-if="plan.blockers.length" class="alert warn" style="margin-bottom: 10px">
        <IconAlertTriangle class="ic" :size="18" />
        <div class="sm">
          <div v-for="b in plan.blockers" :key="b.code">
            {{
              $te(`optimize.applyModal.blockers.${b.code}`)
                ? t(`optimize.applyModal.blockers.${b.code}`, { detail: b.message })
                : b.message
            }}
          </div>
        </div>
      </div>

      <template v-if="step === 1">
        <p class="sm">{{ t('optimize.applyModal.intro', { n: plan.operations.length }) }}</p>
        <div v-if="!plan.operations.length" class="empty">
          {{ t('optimize.applyModal.nothing') }}
        </div>
        <div v-else style="overflow-x: auto">
          <table class="tbl wtbl wtbl-compact">
            <thead>
              <tr>
                <th>{{ t('optimize.applyModal.side') }}</th>
                <th>{{ t('optimize.applyModal.company') }}</th>
                <th class="num">{{ t('optimize.applyModal.qty') }}</th>
                <th class="num">{{ t('optimize.applyModal.price') }}</th>
                <th class="num">{{ t('optimize.applyModal.amount') }}</th>
                <th class="num">{{ t('optimize.applyModal.weight') }}</th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="op in plan.operations" :key="op.ticker + op.side">
                <td>
                  <span class="badge" :class="op.side === 'buy' ? 'b-azure' : 'b-orange'">{{
                    t(`operations.kinds.${op.side}`)
                  }}</span>
                  <small v-if="op.opens" class="mut" style="display: block">{{
                    t('optimize.applyModal.opens')
                  }}</small>
                  <small v-else-if="op.closes" class="mut" style="display: block">{{
                    t('optimize.applyModal.closes')
                  }}</small>
                </td>
                <td class="tick">
                  {{ op.ticker }}<small>{{ op.name }}</small>
                </td>
                <td class="num">
                  {{ qty(op.quantity) }}
                  <small class="mut" style="display: block"
                    >{{ qty(op.quantity_before) }} → {{ qty(op.quantity_after) }}</small
                  >
                </td>
                <td class="num">
                  {{ fmtMoney(num(op.price), 2) }}
                  <small class="mut" style="display: block">{{ fmtDate(op.price_date) }}</small>
                </td>
                <td class="num">
                  <b :class="num(op.amount) >= 0 ? 'up' : ''">{{ fmtMoney(num(op.amount), 2) }}</b>
                </td>
                <td class="num mut">
                  {{ fmtPercent(op.weight_before_pct, 1) }} →
                  <b>{{ fmtPercent(op.weight_after_pct, 1) }}</b>
                </td>
              </tr>
            </tbody>
          </table>
        </div>
        <div class="grid g-4 mt12" style="gap: 10px">
          <div>
            <div class="subheader">
              {{ t('optimize.applyModal.sells', { n: plan.counts.sell }) }}
            </div>
            <b>{{ fmtMoney(num(plan.sell_total), 2) }}</b>
          </div>
          <div>
            <div class="subheader">{{ t('optimize.applyModal.buys', { n: plan.counts.buy }) }}</div>
            <b>{{ fmtMoney(num(plan.buy_total), 2) }}</b>
          </div>
          <div>
            <div class="subheader">{{ t('optimize.applyModal.cash') }}</div>
            <b
              >{{ fmtMoney(num(plan.cash_before), 2) }} → {{ fmtMoney(num(plan.cash_after), 2) }}</b
            >
            <small class="mut" style="display: block"
              >{{ cashDelta >= 0 ? '+' : '' }}{{ fmtMoney(cashDelta, 2) }}</small
            >
          </div>
          <div>
            <div class="subheader">{{ t('optimize.applyModal.positions') }}</div>
            <b>{{
              t('optimize.applyModal.openClose', {
                open: plan.counts.opens,
                close: plan.counts.closes,
              })
            }}</b>
          </div>
        </div>
        <div class="alert mt12">
          <div class="xs">
            <div>
              {{
                t('optimize.applyModal.noteLastClose', {
                  dates: plan.price_dates.map(fmtDate).join(', '),
                })
              }}
            </div>
            <div>{{ t('optimize.applyModal.noteFractional') }}</div>
            <div>{{ t('optimize.applyModal.noteAppendOnly') }}</div>
          </div>
        </div>
      </template>

      <template v-else>
        <div class="alert warn">
          <IconAlertTriangle class="ic" :size="18" />
          <div class="sm">
            <b>{{ t('optimize.applyModal.confirmLead') }}</b>
            <ul class="wizard-list">
              <li>
                {{
                  t('optimize.applyModal.confirmOps', {
                    n: plan.operations.length,
                    sells: plan.counts.sell,
                    buys: plan.counts.buy,
                  })
                }}
              </li>
              <li>
                {{
                  t('optimize.applyModal.confirmCash', {
                    before: fmtMoney(num(plan.cash_before), 2),
                    after: fmtMoney(num(plan.cash_after), 2),
                  })
                }}
              </li>
              <li v-if="plan.counts.closes">
                {{
                  t('optimize.applyModal.confirmCloses', {
                    n: plan.counts.closes,
                    tickers: plan.operations
                      .filter((o) => o.closes)
                      .map((o) => o.ticker)
                      .join(', '),
                  })
                }}
              </li>
              <li>{{ t('optimize.applyModal.confirmTarget') }}</li>
            </ul>
          </div>
        </div>
        <label class="row sm mt12" style="gap: 8px; align-items: flex-start">
          <input v-model="ack" type="checkbox" style="margin-top: 3px" />
          <span>{{ t('optimize.applyModal.ack', { n: plan.operations.length }) }}</span>
        </label>
      </template>
    </template>
    <div v-if="error" class="alert warn mt8">
      <div class="sm">{{ error }}</div>
    </div>

    <template #footer>
      <template v-if="step === 1">
        <button type="button" class="btn" :disabled="busy" @click="emit('reject')">
          {{ t('optimize.reject') }}
        </button>
        <button type="button" class="btn" :disabled="busy" @click="emit('targetOnly')">
          {{ t('optimize.applyModal.targetOnly') }}
        </button>
        <button
          type="button"
          class="btn btn-primary"
          :disabled="!plan || !plan.executable || busy"
          @click="step = 2"
        >
          {{ t('optimize.applyModal.next') }}<IconArrowRight class="ic sm" :size="16" />
        </button>
      </template>
      <template v-else>
        <button type="button" class="btn" :disabled="busy" @click="step = 1">
          {{ t('common.back') }}
        </button>
        <button type="button" class="btn btn-primary" :disabled="!ack || busy" @click="confirm">
          <IconCheck class="ic sm" :size="16" />{{ t('optimize.applyModal.yes') }}
        </button>
      </template>
    </template>
  </AppModal>
</template>
