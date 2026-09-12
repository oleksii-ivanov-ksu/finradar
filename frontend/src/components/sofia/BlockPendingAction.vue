<script setup lang="ts">
import { IconAlertTriangle, IconCheck, IconX } from '@tabler/icons-vue'
import { computed, ref } from 'vue'
import { useI18n } from 'vue-i18n'

import type { ActionParam, PendingActionBlock } from '@/api/assistant'
import { fmtDate, fmtMoney, fmtNumber } from '@/utils/format'

/**
 * Confirmation card. Nothing here mutates: the parent calls the confirm/cancel endpoints
 * with the `args_hash` shown on this card. Buttons live outside the chat form, so Enter in
 * the input can never confirm. `risk: high` needs an explicit acknowledgement first.
 */
const props = defineProps<{ block: PendingActionBlock; busy?: boolean }>()
const emit = defineEmits<{
  confirm: [actionId: string, argsHash: string, ack: boolean]
  cancel: [actionId: string]
  send: [text: string]
}>()
const { t, te } = useI18n()
const ack = ref(false)
const status = computed(() => props.block.data.status)
const pending = computed(() => status.value === 'pending' && !props.block.data.blockers.length)
const title = computed(() =>
  te(props.block.data.title_key) ? t(props.block.data.title_key) : t('sofia.actions.generic.title'),
)
const riskCls: Record<string, string> = { low: 'b-green', medium: 'b-yellow', high: 'b-red' }
const canConfirm = computed(
  () => pending.value && !props.busy && (props.block.data.risk !== 'high' || ack.value),
)

function label(p: ActionParam): string {
  const key = `sofia.params.${p.key}`
  return te(key) ? t(key) : p.key
}
function value(p: ActionParam): string {
  if (p.display === 'enum') {
    const code = String(p.value_code ?? p.value ?? '')
    const keys = [
      `optimize.tiltWords.${code}`,
      `operations.kinds.${code}`,
      `sofia.actions.decision.${code}.word`,
    ]
    const hit = keys.find((k) => te(k))
    let out = hit ? t(hit) : code
    if (p.was_code) {
      const wasKey = `optimize.tiltWords.${p.was_code}`
      out += ` (${t('sofia.actions.was', { value: te(wasKey) ? t(wasKey) : p.was_code })})`
    }
    return out
  }
  if (p.display === 'tickers') {
    const list = Array.isArray(p.value) ? (p.value as string[]) : []
    return list.length ? list.join(', ') : t('optimize.none')
  }
  if (p.display === 'date') return fmtDate(String(p.value))
  if (p.display === 'datetime') return fmtDate(String(p.value))
  if (p.display === 'money') {
    let out = fmtMoney(Number(p.value), 2)
    if (p.note_code === 'last_close')
      out += ` (${t('sofia.actions.lastClose', { date: fmtDate(String(p.note_params?.date ?? '')) })})`
    return out
  }
  if (p.display === 'number') return fmtNumber(Number(p.value), 4)
  return String(p.value ?? '')
}
const preview = computed(() => {
  const d = props.block.data.preview as Record<string, unknown>
  const parts: string[] = []
  if (typeof d.universe_size === 'number')
    parts.push(t('sofia.actions.preview.universe', { n: d.universe_size }))
  if (typeof d.estimated_seconds === 'number')
    parts.push(t('sofia.actions.preview.seconds', { n: d.estimated_seconds }))
  if (typeof d.cash_after === 'number')
    parts.push(
      t('sofia.actions.preview.cash', {
        before: fmtMoney(Number(d.cash_before), 2),
        after: fmtMoney(Number(d.cash_after), 2),
      }),
    )
  if (d.closes_position === true) parts.push(t('sofia.actions.preview.closes'))
  if (d.creates_trades === false) parts.push(t('sofia.actions.preview.noTrades'))
  if (d.changes_nothing_in_portfolio === true) parts.push(t('sofia.actions.preview.noTrades'))
  return parts.join(' · ')
})
</script>

<template>
  <div
    class="card mt8 sofia-card sofia-action"
    :class="`is-${status}`"
    role="group"
    :aria-labelledby="`${block.id}-title`"
    :aria-describedby="`${block.id}-params`"
    :aria-busy="status === 'running'"
  >
    <div class="card-h">
      <div :id="`${block.id}-title`" class="card-title">{{ title }}</div>
      <span class="badge" :class="riskCls[block.data.risk]">{{
        t(`sofia.actions.risk.${block.data.risk}`)
      }}</span>
    </div>
    <div class="card-b sm">
      <dl :id="`${block.id}-params`" class="sofia-params">
        <template v-for="p in block.data.params" :key="p.key">
          <dt class="mut">{{ label(p) }}</dt>
          <dd>
            <b>{{ value(p) }}</b>
          </dd>
        </template>
      </dl>
      <div v-if="preview" class="xs mut mt8">{{ preview }} · {{ t('sofia.actions.demoLine') }}</div>
      <div v-if="block.data.blockers.length" class="alert warn mt8">
        <div class="sm">
          <div v-for="(b, i) in block.data.blockers" :key="i">
            {{ t(`sofia.notices.${b.code}`, b.params) }}
          </div>
        </div>
      </div>
      <label
        v-if="block.data.risk === 'high' && pending"
        class="row mt8 sm"
        style="gap: 8px; cursor: pointer"
      >
        <input v-model="ack" type="checkbox" />
        <span>{{ t('sofia.actions.highRiskAck') }}</span>
      </label>
      <div v-if="pending" class="row mt12" style="gap: 8px">
        <button
          type="button"
          class="btn btn-primary btn-sm"
          :disabled="!canConfirm"
          @click="emit('confirm', block.data.action_id, block.data.args_hash, ack)"
        >
          <IconCheck class="ic sm" :size="15" />{{ t('sofia.actions.confirm') }}
        </button>
        <button
          type="button"
          class="btn btn-sm"
          :disabled="busy"
          @click="emit('cancel', block.data.action_id)"
        >
          <IconX class="ic sm" :size="15" />{{ t('common.cancel') }}
        </button>
        <button
          type="button"
          class="lnk sm"
          :disabled="busy"
          @click="emit('send', t('sofia.actions.editPrompt'))"
        >
          {{ t('sofia.actions.edit') }}
        </button>
      </div>
      <div v-else-if="status === 'running'" class="row mt12 sm mut" style="gap: 8px">
        <span class="spinner" aria-hidden="true"></span>{{ t('sofia.actions.running') }}
      </div>
      <div v-else-if="status === 'executed'" class="row mt12 sm up" style="gap: 6px">
        <IconCheck class="ic sm" :size="15" />{{ t('sofia.actions.done') }}
      </div>
      <div v-else class="row mt12 sm mut" style="gap: 8px; flex-wrap: wrap">
        <IconAlertTriangle v-if="status === 'failed'" class="ic sm" :size="15" />
        <span
          >{{ t(`sofia.actions.status.${status}`)
          }}<template v-if="block.data.error">: {{ block.data.error }}</template></span
        >
        <button
          v-if="status !== 'superseded' && status !== 'pending'"
          type="button"
          class="lnk sm"
          :disabled="busy"
          @click="emit('send', t('sofia.actions.proposeAgainText'))"
        >
          {{ t('sofia.actions.proposeAgain') }}
        </button>
      </div>
    </div>
  </div>
</template>
