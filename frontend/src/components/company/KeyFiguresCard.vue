<script setup lang="ts">
import { computed } from 'vue'
import { useI18n } from 'vue-i18n'

import type { MetricsSnapshot } from '@/api/types'
import InfoTip from '@/components/InfoTip.vue'
import { fmtDate, fmtNumber, fmtPercent, noData } from '@/utils/format'

const props = defineProps<{ snapshot: MetricsSnapshot | null; sectorPe?: number | null }>()
const { t } = useI18n()

type Fmt = 'x' | 'pct' | 'num' | 'usd' | 'days'
const GROUPS: { key: string; items: { key: string; fmt: Fmt }[] }[] = [
  {
    key: 'valuation',
    items: [
      { key: 'pe', fmt: 'x' },
      { key: 'ps', fmt: 'x' },
      { key: 'pb', fmt: 'x' },
      { key: 'ev_to_ebitda', fmt: 'x' },
      { key: 'earnings_yield', fmt: 'pct' },
      { key: 'fcf_yield', fmt: 'pct' },
    ],
  },
  {
    key: 'profitability',
    items: [
      { key: 'gross_margin', fmt: 'pct' },
      { key: 'operating_margin', fmt: 'pct' },
      { key: 'net_margin', fmt: 'pct' },
      { key: 'roe', fmt: 'pct' },
      { key: 'roic', fmt: 'pct' },
      { key: 'tax_rate', fmt: 'pct' },
    ],
  },
  {
    key: 'balance',
    items: [
      { key: 'debt_to_equity', fmt: 'x' },
      { key: 'net_debt_to_ebitda', fmt: 'x' },
      { key: 'interest_coverage', fmt: 'x' },
      { key: 'current_ratio', fmt: 'x' },
      { key: 'cash_conversion_cycle', fmt: 'days' },
      { key: 'rnd_to_revenue', fmt: 'pct' },
    ],
  },
  {
    key: 'perShare',
    items: [
      { key: 'revenue_per_share', fmt: 'usd' },
      { key: 'fcf_per_share', fmt: 'usd' },
      { key: 'dividend_yield', fmt: 'pct' },
    ],
  },
]
function show(key: string, fmt: Fmt): string {
  const v = props.snapshot?.key_figures[key]
  if (v == null || Number.isNaN(v)) return noData()
  if (fmt === 'x') return `${fmtNumber(v, 1)}×`
  if (fmt === 'pct') return fmtPercent(v * 100, 1)
  if (fmt === 'usd') return `$${fmtNumber(v, 2)}`
  if (fmt === 'days') return `${fmtNumber(v, 0)} ${t('company.days')}`
  return fmtNumber(v, 2)
}
const peVsSector = computed(() => {
  const pe = props.snapshot?.key_figures.pe
  if (pe == null || props.sectorPe == null || props.sectorPe <= 0) return null
  return pe / props.sectorPe
})
</script>

<template>
  <div class="card">
    <div class="card-h">
      <div class="card-title">
        {{ t('company.keyFigures') }}<InfoTip :text="t('company.tips.keyFigures')" />
      </div>
      <span v-if="snapshot" class="xs mut">{{
        t('company.ttmAsOf', { date: fmtDate(snapshot.retrieved_at) })
      }}</span>
    </div>
    <div v-if="!snapshot" class="card-b">
      <div class="empty">{{ noData() }}</div>
    </div>
    <div v-else class="card-b kf-grid">
      <div v-for="g in GROUPS" :key="g.key" class="kf-group">
        <div class="subheader">{{ t(`company.kfGroups.${g.key}`) }}</div>
        <div v-for="it in g.items" :key="it.key" class="row-sb sm mt4">
          <span class="mut"
            >{{ t(`company.kf.${it.key}`) }}<InfoTip :text="t(`company.kfTips.${it.key}`)"
          /></span>
          <b>{{ show(it.key, it.fmt) }}</b>
        </div>
        <div v-if="g.key === 'valuation' && peVsSector != null" class="xs mut mt8">
          {{
            t('company.peVsSector', {
              x: fmtNumber(peVsSector, 2),
              sector: fmtNumber(sectorPe ?? 0, 1),
            })
          }}
        </div>
      </div>
    </div>
  </div>
</template>
