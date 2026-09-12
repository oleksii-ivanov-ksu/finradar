<script setup lang="ts">
import { useI18n } from 'vue-i18n'

import InfoTip from '@/components/InfoTip.vue'
import { fmtNumber, fmtPercent, fmtPp } from '@/utils/format'

/**
 * "Expected effect": current vs equal vs proposed weights. Shared by the Optimisation
 * screen and Sofia's `metrics_compare` block. Values are model estimates from the
 * proposal's `metrics`, never forecasts — the caller renders the basis line.
 */
export interface MetricsCompareRow {
  key: 'expected_return_pct' | 'volatility_pct' | 'return_per_risk'
  values: (number | null | undefined)[]
  better: 'higher' | 'lower'
  digits: number
  unit: 'pct' | 'ratio'
}
withDefaults(
  defineProps<{
    rows: MetricsCompareRow[]
    /** Position cap (%) and gain vs equal (pp) for the "why is the return lower" tooltip. */
    capPct?: number | null
    gainVsEqualPp?: number | null
    tips?: boolean
  }>(),
  { capPct: null, gainVsEqualPp: null, tips: true },
)
const { t } = useI18n()
const LABEL: Record<MetricsCompareRow['key'], { label: string; tip: string }> = {
  expected_return_pct: { label: 'optimize.expReturn', tip: 'optimize.tips.expReturn' },
  volatility_pct: { label: 'optimize.volatility', tip: 'optimize.tips.volatility' },
  return_per_risk: { label: 'optimize.rpr', tip: 'optimize.tips.rpr' },
}
const fmt = (row: MetricsCompareRow, v: number | null | undefined) =>
  row.unit === 'pct' ? fmtPercent(v, row.digits) : fmtNumber(v, row.digits)
/** Class for the proposed value: green when it beats the current one, red when worse. */
function better(row: MetricsCompareRow): string {
  const proposed = row.values[2]
  const current = row.values[0]
  if (proposed == null || current == null) return ''
  const diff = row.better === 'higher' ? proposed - current : current - proposed
  return diff > 0.005 ? 'up' : diff < -0.005 ? 'down' : ''
}
</script>

<template>
  <table class="tbl cmp">
    <caption class="visually-hidden">
      {{
        t('optimize.effect')
      }}
    </caption>
    <thead>
      <tr>
        <th></th>
        <th class="num">
          {{ t('optimize.colCurrent') }}<InfoTip v-if="tips" :text="t('optimize.tips.current')" />
        </th>
        <th class="num mut">
          {{ t('optimize.colEqual') }}<InfoTip v-if="tips" :text="t('optimize.tips.equal')" />
        </th>
        <th class="num">
          {{ t('optimize.colProposed')
          }}<InfoTip v-if="tips" :text="t('optimize.tips.proposed')" align="right" />
        </th>
      </tr>
    </thead>
    <tbody>
      <tr v-for="row in rows" :key="row.key">
        <td class="mut">
          {{ t(LABEL[row.key].label) }}<InfoTip v-if="tips" :text="t(LABEL[row.key].tip)" />
        </td>
        <td class="num">{{ fmt(row, row.values[0]) }}</td>
        <td class="num mut">{{ fmt(row, row.values[1]) }}</td>
        <td class="num">
          <b :class="better(row)">
            <span class="visually-hidden" v-if="better(row) === 'up'">▲ </span
            ><span class="visually-hidden" v-else-if="better(row) === 'down'">▼ </span
            >{{ fmt(row, row.values[2]) }}</b
          ><InfoTip
            v-if="
              tips && row.key === 'expected_return_pct' && better(row) === 'down' && capPct != null
            "
            align="right"
            :title="t('optimize.tips.lowerReturnTitle')"
            :text="
              t('optimize.tips.lowerReturn', {
                cap: fmtPercent(capPct, 0),
                gain: fmtPp(gainVsEqualPp ?? 0),
              })
            "
          />
        </td>
      </tr>
    </tbody>
  </table>
</template>
