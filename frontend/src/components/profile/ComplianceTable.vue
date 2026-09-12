<script setup lang="ts">
import { useI18n } from 'vue-i18n'

import type { ComplianceRow } from '@/api/types'
import { fmtPercent } from '@/utils/format'

/** Requirements table «Обмеження: параметр · значення · поточний стан · відповідність». */
defineProps<{ rows: ComplianceRow[] }>()
const { t, te } = useI18n()
const cls: Record<string, string> = {
  ok: 'b-green',
  breached: 'b-red',
  borderline: 'b-orange',
  no_data: 'b-gray',
}
const PCT = new Set(['position_cap', 'sector_cap', 'min_cash'])
function fmt(row: ComplianceRow, v: number | string | null) {
  if (v == null) return '—'
  if (typeof v === 'string') return v
  if (PCT.has(row.code)) return fmtPercent(v, 1)
  if (row.code === 'horizon') return t('riskProfile.compliance.years', { n: v })
  return String(v)
}
const subject = (row: ComplianceRow) =>
  row.code === 'sector_cap' && te(`sectors.${row.subject}`)
    ? t(`sectors.${row.subject}`)
    : row.subject
</script>

<template>
  <div style="overflow-x: auto">
    <table class="tbl">
      <thead>
        <tr>
          <th>{{ t('riskProfile.compliance.parameter') }}</th>
          <th class="num">{{ t('riskProfile.compliance.limit') }}</th>
          <th class="num">{{ t('riskProfile.compliance.current') }}</th>
          <th>{{ t('riskProfile.compliance.fit') }}</th>
        </tr>
      </thead>
      <tbody>
        <tr v-for="row in rows" :key="row.code">
          <td>{{ t(`riskProfile.compliance.rows.${row.code}`) }}</td>
          <td class="num">{{ fmt(row, row.limit) }}</td>
          <td class="num">
            {{ fmt(row, row.actual)
            }}<small v-if="row.subject" class="mut" style="display: block">{{
              subject(row)
            }}</small>
          </td>
          <td>
            <span class="badge" :class="cls[row.status]">{{
              t(`riskProfile.compliance.status.${row.status}`)
            }}</span>
          </td>
        </tr>
      </tbody>
    </table>
  </div>
</template>
