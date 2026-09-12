<script setup lang="ts">
import { useI18n } from 'vue-i18n'

import type { ProfileExplanationRow } from '@/api/types'
import { fmtPercent } from '@/utils/format'

/** «Як профіль впливає на оптимізацію» + where each parameter comes from. */
defineProps<{ rows: ProfileExplanationRow[]; showSources?: boolean }>()
const emit = defineEmits<{ source: [key: string] }>()
const { t, te } = useI18n()
const label = (key: string) =>
  te(`riskProfile.items.${key}`) ? t(`riskProfile.items.${key}`) : key
</script>

<template>
  <div style="overflow-x: auto">
    <table class="tbl">
      <thead>
        <tr>
          <th>{{ t('riskProfile.field') }}</th>
          <th>{{ t('riskProfile.value') }}</th>
          <th>{{ t('riskProfile.param') }}</th>
          <th v-if="showSources">{{ t('riskProfile.mapping.sources') }}</th>
        </tr>
      </thead>
      <tbody>
        <tr v-for="row in rows" :key="row.key">
          <td>{{ row.field }}</td>
          <td>
            <b>{{ row.value }}</b>
            <small v-if="row.override != null" class="mut" style="display: block">{{
              t('riskProfile.mapping.override', { v: fmtPercent(row.override * 100, 0) })
            }}</small>
          </td>
          <td class="mut sm">{{ row.effect }}</td>
          <td v-if="showSources">
            <button
              v-for="s in row.sources"
              :key="s"
              type="button"
              class="chip chip-src"
              @click="emit('source', s)"
            >
              {{ label(s) }}
            </button>
          </td>
        </tr>
      </tbody>
    </table>
  </div>
</template>
