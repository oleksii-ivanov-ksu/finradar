<script setup lang="ts">
import { useI18n } from 'vue-i18n'

import type { ValuationBlock } from '@/api/assistant'
import { fmtDate, fmtNumber, fmtPercent, noData } from '@/utils/format'

/** Multiples of a company next to the median of its sector. */
defineProps<{ block: ValuationBlock }>()
const { t } = useI18n()
const show = (v: number | null, unit: 'x' | 'pct') =>
  v == null ? noData() : unit === 'pct' ? fmtPercent(v, 1) : `${fmtNumber(v, 1)}×`
</script>

<template>
  <div class="card mt8 sofia-card">
    <div class="card-h">
      <div class="card-title">
        {{ t('sofia.blocks.valuation.title', { ticker: block.data.ticker }) }}
      </div>
      <span class="xs mut">{{ t('sofia.blocks.asOf', { date: fmtDate(block.data.as_of) }) }}</span>
    </div>
    <table class="tbl wtbl-compact">
      <caption class="visually-hidden">
        {{
          t('sofia.blocks.valuation.title', { ticker: block.data.ticker })
        }}
      </caption>
      <thead>
        <tr>
          <th>{{ t('sofia.blocks.valuation.figure') }}</th>
          <th class="num">{{ block.data.ticker }}</th>
          <th class="num">{{ t('sofia.blocks.valuation.median') }}</th>
        </tr>
      </thead>
      <tbody>
        <tr v-for="f in block.data.figures" :key="f.key">
          <td>{{ t(`company.kf.${f.key}`) }}</td>
          <td class="num">
            <b>{{ show(f.company, f.unit) }}</b>
          </td>
          <td class="num">{{ show(f.sector_median, f.unit) }}</td>
        </tr>
      </tbody>
    </table>
    <div class="card-f xs mut">
      {{
        t('sofia.blocks.valuation.footer', {
          sector: block.data.sector ?? '—',
          n: Math.max(0, ...block.data.figures.map((f) => f.companies)),
        })
      }}
    </div>
  </div>
</template>
