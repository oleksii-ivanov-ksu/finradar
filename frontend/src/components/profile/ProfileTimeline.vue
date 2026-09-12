<script setup lang="ts">
import { useI18n } from 'vue-i18n'

import type { ProfileVersion } from '@/api/types'
import ScrollTable from '@/components/ScrollTable.vue'
import { fmtDate, fmtPercent } from '@/utils/format'

/** Version history with what changed and how many proposals each version served. */
defineProps<{ versions: ProfileVersion[] }>()
const { t, te } = useI18n()
const PCT = new Set(['max_position_weight', 'max_sector_weight', 'min_cash_weight'])
function value(field: string, v: unknown) {
  if (v == null || v === '') return '—'
  if (Array.isArray(v)) return v.length ? v.join(', ') : t('riskProfile.none')
  if (PCT.has(field)) return fmtPercent(Number(v) * 100, 0)
  if (field === 'band') return t(`riskProfile.bands.${String(v)}`)
  if (field === 'goal') return t(`riskProfile.goals.${String(v)}`)
  if (field === 'need_fit') return t(`riskProfile.needFit.${String(v)}`)
  if (field === 'budget_amount' || field === 'target_amount')
    return `$${Number(v).toLocaleString()}`
  if (field === 'target_date') return fmtDate(String(v))
  return String(v)
}
const fieldLabel = (f: string) => (te(`riskProfile.fields.${f}`) ? t(`riskProfile.fields.${f}`) : f)
</script>

<template>
  <ScrollTable
    :shown="versions.length"
    :total="versions.length"
    :has-more="false"
    max-height="360px"
  >
    <table class="tbl">
      <thead>
        <tr>
          <th>{{ t('riskProfile.history.version') }}</th>
          <th>{{ t('riskProfile.history.date') }}</th>
          <th>{{ t('riskProfile.history.level') }}</th>
          <th>{{ t('riskProfile.history.changes') }}</th>
          <th class="num">{{ t('riskProfile.history.proposals') }}</th>
        </tr>
      </thead>
      <tbody>
        <tr v-for="v in versions" :key="v.id">
          <td>
            <b>v{{ v.version }}</b
            ><small v-if="v.questionnaire_version !== '2.0'" class="mut">
              · {{ t('riskProfile.history.legacy') }}</small
            >
          </td>
          <td class="sm">{{ fmtDate(v.created_at) }}</td>
          <td>
            <span class="badge b-azure">{{ t(`riskProfile.bands.${v.band}`) }}</span>
            <small class="mut"> {{ v.score }}</small>
          </td>
          <td class="sm">
            <template v-if="v.changes.length">
              <div v-for="c in v.changes.slice(0, 6)" :key="c.field">
                <span class="mut">{{ fieldLabel(c.field) }}:</span> {{ value(c.field, c.from) }} →
                <b>{{ value(c.field, c.to) }}</b>
              </div>
              <div v-if="v.changes.length > 6" class="xs mut">
                {{ t('riskProfile.history.more', { n: v.changes.length - 6 }) }}
              </div>
            </template>
            <span v-else class="mut">{{
              v.version === versions[versions.length - 1]?.version
                ? t('riskProfile.history.first')
                : t('riskProfile.history.noChange')
            }}</span>
          </td>
          <td class="num sm">
            {{ v.proposals.total
            }}<small v-if="v.proposals.stale" class="mut">
              · {{ t('riskProfile.history.stale', { n: v.proposals.stale }) }}</small
            >
          </td>
        </tr>
      </tbody>
    </table>
  </ScrollTable>
</template>
