<script setup lang="ts">
import { computed } from 'vue'
import { useI18n } from 'vue-i18n'

import type { FundamentalsBlock } from '@/api/assistant'
import ApexChart from '@/components/ApexChart.vue'
import { cssColors } from '@/utils/colors'
import { fmtDate, fmtNumber, fmtPercent } from '@/utils/format'

/** Reported results: revenue and profit columns plus a table with growth and margins. */
const props = defineProps<{ block: FundamentalsBlock }>()
const { t } = useI18n()
const data = computed(() => props.block.data)
const millions = (v: number | null) => (v == null ? null : v / 1e6)
const newestFirst = computed(() => [...data.value.periods].reverse())
const series = computed(() => [
  {
    name: t('sofia.blocks.fundamentals.revenue'),
    data: data.value.periods.map((p) => ({ x: p.label, y: millions(p.revenue) })),
  },
  {
    name: t('sofia.blocks.fundamentals.netIncome'),
    data: data.value.periods.map((p) => ({ x: p.label, y: millions(p.net_income) })),
  },
])
const options = computed(() => ({
  colors: cssColors(['--primary', '--teal']),
  xaxis: { type: 'category' },
  yaxis: { labels: { formatter: (v: number) => fmtNumber(v, 0) } },
  plotOptions: { bar: { columnWidth: '60%', borderRadius: 2 } },
  legend: { position: 'top', horizontalAlign: 'left' },
}))
const trend = (v: number | null) => (v == null ? '' : v > 0 ? 'up' : v < 0 ? 'down' : '')
const growth = (v: number | null) => (v == null ? '—' : fmtPercent(v, 1, true))
</script>

<template>
  <div class="card mt8 sofia-card">
    <div class="card-h">
      <div class="card-title">
        {{ t('sofia.blocks.fundamentals.title', { ticker: data.ticker }) }}
      </div>
      <span class="xs mut">{{
        t('sofia.blocks.fundamentals.unit', { currency: data.currency })
      }}</span>
    </div>
    <div class="card-b">
      <ApexChart type="bar" :series="series" :options="options" :height="210" />
    </div>
    <div style="overflow-x: auto">
      <table class="tbl wtbl wtbl-compact">
        <caption class="visually-hidden">
          {{
            t('sofia.blocks.fundamentals.title', { ticker: data.ticker })
          }}
        </caption>
        <thead>
          <tr>
            <th>{{ t('sofia.blocks.fundamentals.period') }}</th>
            <th class="num">{{ t('sofia.blocks.fundamentals.revenue') }}</th>
            <th class="num">{{ t('sofia.blocks.fundamentals.yoy') }}</th>
            <th class="num">{{ t('sofia.blocks.fundamentals.netIncome') }}</th>
            <th class="num">{{ t('sofia.blocks.fundamentals.yoy') }}</th>
            <th class="num">{{ t('company.kf.net_margin') }}</th>
            <th class="num">{{ t('sofia.blocks.fundamentals.eps') }}</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="p in newestFirst" :key="p.label">
            <td class="nowrap">
              {{ p.label }}
              <div class="xs mut">{{ fmtDate(p.period_end) }}</div>
            </td>
            <td class="num">{{ fmtNumber(millions(p.revenue), 0) }}</td>
            <td class="num" :class="trend(p.revenue_yoy_pct)">{{ growth(p.revenue_yoy_pct) }}</td>
            <td class="num">{{ fmtNumber(millions(p.net_income), 0) }}</td>
            <td class="num" :class="trend(p.net_income_yoy_pct)">
              {{ growth(p.net_income_yoy_pct) }}
            </td>
            <td class="num">{{ fmtPercent(p.net_margin_pct, 1) }}</td>
            <td class="num">{{ fmtNumber(p.eps, 2) }}</td>
          </tr>
        </tbody>
      </table>
    </div>
    <div class="card-f xs mut">{{ t('sofia.blocks.fundamentals.footer') }}</div>
  </div>
</template>
