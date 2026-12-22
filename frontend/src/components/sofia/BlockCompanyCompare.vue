<script setup lang="ts">
import { useI18n } from 'vue-i18n'

import type { CompanyCompareBlock, CompanyCompareRow } from '@/api/assistant'
import type { Confidence } from '@/api/types'
import ViewBadge from '@/components/ViewBadge.vue'
import { fmtDate, fmtNumber, fmtPercent, noData } from '@/utils/format'

/** Two to four companies side by side: a column per company, a row per figure. */
defineProps<{ block: CompanyCompareBlock }>()
const { t } = useI18n()
const ROWS: { key: string; show: (r: CompanyCompareRow) => string }[] = [
  { key: 'return1y', show: (r) => fmtPercent(r.return_1y_pct, 1, true) },
  { key: 'revenueYoy', show: (r) => fmtPercent(r.revenue_yoy_pct, 1, true) },
  { key: 'netMargin', show: (r) => fmtPercent(r.net_margin_pct, 1) },
  { key: 'pe', show: (r) => (r.pe == null ? noData() : `${fmtNumber(r.pe, 1)}×`) },
  { key: 'roe', show: (r) => fmtPercent(r.roe_pct, 1) },
  { key: 'dividend', show: (r) => fmtPercent(r.dividend_yield_pct, 2) },
]
</script>

<template>
  <div class="card mt8 sofia-card">
    <div class="card-h">
      <div class="card-title">{{ t('sofia.blocks.compare.title') }}</div>
      <span class="xs mut">{{ t('sofia.blocks.asOf', { date: fmtDate(block.data.as_of) }) }}</span>
    </div>
    <div style="overflow-x: auto">
      <table class="tbl wtbl wtbl-compact company-compare">
        <caption class="visually-hidden">
          {{
            t('sofia.blocks.compare.title')
          }}
        </caption>
        <thead>
          <tr>
            <th>{{ t('sofia.blocks.valuation.figure') }}</th>
            <th v-for="r in block.data.rows" :key="r.ticker" class="num">
              <RouterLink :to="{ name: 'company', params: { ticker: r.ticker } }" class="tick"
                >{{ r.ticker }}<small>{{ r.sector }}</small></RouterLink
              >
            </th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="row in ROWS" :key="row.key">
            <td>{{ t(`sofia.blocks.compare.${row.key}`) }}</td>
            <td v-for="r in block.data.rows" :key="r.ticker" class="num">{{ row.show(r) }}</td>
          </tr>
          <tr>
            <td>{{ t('sofia.blocks.compare.signal') }}</td>
            <td v-for="r in block.data.rows" :key="r.ticker" class="num">
              <template v-if="r.view_bps != null"
                ><ViewBadge :view-bps="r.view_bps" :confidence="r.confidence as Confidence"
              /></template>
              <template v-else>{{ noData() }}</template>
            </td>
          </tr>
        </tbody>
      </table>
    </div>
    <div class="card-f xs mut">{{ t('sofia.blocks.compare.footer') }}</div>
  </div>
</template>
