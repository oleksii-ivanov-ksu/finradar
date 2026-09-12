<script setup lang="ts">
import { useI18n } from 'vue-i18n'

import type { PositionListBlock } from '@/api/assistant'
import type { Confidence } from '@/api/types'
import ViewBadge from '@/components/ViewBadge.vue'
import { fmtDate, fmtMoney, fmtNumber, fmtPercent, noData } from '@/utils/format'

/** One table for four variants (positions, candidates, events, ledger); `columns` drives the cells. */
defineProps<{ block: PositionListBlock }>()
const { t, te } = useI18n()
const NUMERIC = new Set(['weight', 'pnl_pct', 'value', 'quantity', 'price', 'amount'])
const str = (v: unknown) => (v == null ? '' : String(v))
const num = (v: unknown) => (typeof v === 'number' ? v : null)
const trend = (v: unknown) =>
  num(v) == null ? '' : (num(v) as number) > 0 ? 'up' : (num(v) as number) < 0 ? 'down' : ''
const statusCls: Record<string, string> = {
  ok: 'b-green',
  breached: 'b-red',
  borderline: 'b-orange',
  no_data: 'b-gray',
}
const PCT_ROWS = new Set(['position_cap', 'sector_cap', 'min_cash'])
const fmtLimit = (r: Record<string, unknown>, c: string) => {
  const v = r[c]
  if (v == null) return '—'
  if (typeof v === 'number' && PCT_ROWS.has(str(r.code))) return fmtPercent(v, 1)
  return str(v)
}
const kindLabel = (k: unknown) => {
  const key = `sofia.blocks.events.kinds.${str(k)}`
  const op = `operations.kinds.${str(k)}`
  return te(key) ? t(key) : te(op) ? t(op) : str(k)
}
</script>

<template>
  <div class="card mt8 sofia-card">
    <div class="card-h">
      <div class="card-title">{{ t(`sofia.blocks.${block.data.variant}.title`) }}</div>
      <span v-if="block.data.truncated" class="xs mut">{{
        t('sofia.blocks.truncated', { n: block.data.truncated })
      }}</span>
    </div>
    <div style="overflow-x: auto">
      <table class="tbl wtbl wtbl-compact">
        <caption class="visually-hidden">
          {{
            t(`sofia.blocks.${block.data.variant}.title`)
          }}
        </caption>
        <thead>
          <tr>
            <th v-for="c in block.data.columns" :key="c" :class="{ num: NUMERIC.has(c) }">
              {{ t(`sofia.blocks.columns.${c}`) }}
            </th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="(r, i) in block.data.rows" :key="i">
            <td
              v-for="c in block.data.columns"
              :key="c"
              :class="{ num: NUMERIC.has(c), nowrap: true }"
            >
              <template v-if="c === 'ticker'">
                <RouterLink
                  v-if="r.ticker"
                  :to="{ name: 'company', params: { ticker: str(r.ticker) } }"
                  class="tick"
                  >{{ r.ticker }}<small v-if="r.name">{{ r.name }}</small></RouterLink
                ><span v-else class="mut">—</span>
              </template>
              <template v-else-if="c === 'weight'">{{
                r.price_missing ? noData() : fmtPercent(num(r.weight), 1)
              }}</template>
              <template v-else-if="c === 'pnl_pct'"
                ><span :class="trend(r.pnl_pct)">{{
                  r.price_missing ? noData() : fmtPercent(num(r.pnl_pct), 1, true)
                }}</span></template
              >
              <template v-else-if="c === 'value' || c === 'amount' || c === 'price'">{{
                num(r[c]) == null ? noData() : fmtMoney(num(r[c]), 2)
              }}</template>
              <template v-else-if="c === 'quantity'">{{
                num(r.quantity) == null ? '—' : fmtNumber(num(r.quantity), 4)
              }}</template>
              <template v-else-if="c === 'view'"
                ><ViewBadge
                  :view-bps="num(r.view_bps)"
                  :confidence="str(r.confidence) as Confidence"
              /></template>
              <template v-else-if="c === 'filing'"
                >{{ r.filing_type }} · {{ fmtDate(str(r.filing_date)) }}</template
              >
              <template v-else-if="c === 'date' || c === 'executed_at'">{{
                fmtDate(str(r[c]))
              }}</template>
              <template v-else-if="c === 'kind'">{{ kindLabel(r.kind) }}</template>
              <template v-else-if="c === 'code'">{{
                t(`riskProfile.compliance.rows.${str(r.code)}`)
              }}</template>
              <template v-else-if="c === 'status'"
                ><span class="badge" :class="statusCls[str(r.status)] ?? 'b-gray'">{{
                  t(`riskProfile.compliance.status.${str(r.status)}`)
                }}</span></template
              >
              <template v-else-if="c === 'limit' || c === 'actual'">{{ fmtLimit(r, c) }}</template>
              <template v-else-if="c === 'title'"
                >{{ r.title
                }}<span v-if="r.impact" class="xs mut"> · {{ r.impact }}</span></template
              >
              <template v-else>{{ str(r[c]) || '—' }}</template>
            </td>
          </tr>
          <tr v-if="!block.data.rows.length">
            <td :colspan="block.data.columns.length">
              <div class="empty">{{ t('common.noData') }}</div>
            </td>
          </tr>
        </tbody>
      </table>
    </div>
    <div v-if="block.data.incomplete.missing.length" class="card-f xs mut">
      {{
        t('sofia.blocks.positions.missing', { tickers: block.data.incomplete.missing.join(', ') })
      }}
    </div>
    <div v-else-if="block.data.variant === 'candidates'" class="card-f xs mut">
      {{ t('optimize.candidatesFooter') }}
    </div>
    <div v-else-if="block.data.variant === 'events'" class="card-f xs mut">
      {{ t('sofia.blocks.events.footer') }}
    </div>
  </div>
</template>
