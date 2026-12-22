<script setup lang="ts">
import { computed } from 'vue'
import { useI18n } from 'vue-i18n'

import type { PerformanceBlock, PerformanceLine } from '@/api/assistant'
import ApexChart from '@/components/ApexChart.vue'
import { cssColors } from '@/utils/colors'
import { fmtDate, fmtPercent, fmtPp, noData } from '@/utils/format'

/** Share price of a company against its sector and the market: lines and a table. */
const props = defineProps<{ block: PerformanceBlock }>()
const { t } = useI18n()

const COMPANY_COLORS = ['--primary', '--purple', '--teal', '--red']
const data = computed(() => props.block.data)
const colorOf = (line: PerformanceLine) => {
  if (line.key === 'sector') return '--orange'
  if (line.key === 'market') return '--muted'
  const companies = data.value.lines.filter((l) => l.key === 'company')
  return COMPANY_COLORS[companies.indexOf(line) % COMPANY_COLORS.length]
}
const label = (line: PerformanceLine) =>
  line.key === 'sector'
    ? t('sofia.blocks.performance.sector', { sector: data.value.sector ?? '' })
    : line.key === 'market'
      ? t('sofia.blocks.performance.market', { ticker: line.ticker ?? '' })
      : (line.ticker ?? '')
const plotted = computed(() => data.value.lines.filter((l) => l.points.length > 1))
const series = computed(() =>
  plotted.value.map((l) => ({
    name: label(l),
    data: l.points.map((p) => ({ x: new Date(p.x).getTime(), y: p.y })),
  })),
)
const options = computed(() => ({
  colors: cssColors(plotted.value.map(colorOf)),
  stroke: { width: plotted.value.map((l) => (l.key === 'company' ? 2.5 : 1.8)) },
  xaxis: { type: 'datetime', labels: { datetimeUTC: true } },
  yaxis: { labels: { formatter: (v: number) => fmtPercent(v, 0) } },
  tooltip: {
    theme: 'light',
    x: { formatter: (v: number) => fmtDate(new Date(v)) },
    y: { formatter: (v: number) => fmtPercent(v, 1, true) },
  },
  legend: { position: 'top', horizontalAlign: 'left' },
}))
const trend = (v: number | null) => (v == null ? '' : v > 0 ? 'up' : v < 0 ? 'down' : '')
</script>

<template>
  <div class="card mt8 sofia-card">
    <div class="card-h">
      <div class="card-title">
        {{ t('sofia.blocks.performance.title', { ticker: data.ticker }) }}
      </div>
      <span class="xs mut">{{ fmtDate(data.start) }} – {{ fmtDate(data.end) }}</span>
    </div>
    <div class="card-b">
      <ApexChart
        v-if="series.length"
        type="line"
        :series="series"
        :options="options"
        :height="230"
      />
      <table class="tbl wtbl-compact">
        <caption class="visually-hidden">
          {{
            t('sofia.blocks.performance.title', { ticker: data.ticker })
          }}
        </caption>
        <tbody>
          <tr v-for="l in data.lines" :key="`${l.key}-${l.ticker}`">
            <td>
              <span class="legend-dot" :style="{ background: `var(${colorOf(l)})` }"></span
              >{{ label(l) }}
              <div v-if="l.problem" class="xs mut">
                {{
                  t(`sofia.blocks.performance.problems.${l.problem}`, {
                    date: l.problem_date ? fmtDate(l.problem_date) : '',
                  })
                }}
              </div>
            </td>
            <td class="num">
              <b :class="trend(l.return_pct)">{{
                l.return_pct == null ? noData() : fmtPercent(l.return_pct, 1, true)
              }}</b>
            </td>
          </tr>
          <tr v-if="data.difference_pp != null">
            <td>{{ t('sofia.blocks.performance.difference') }}</td>
            <td class="num">
              <b>{{ fmtPp(data.difference_pp, 1) }}</b>
            </td>
          </tr>
        </tbody>
      </table>
    </div>
    <div class="card-f xs mut">
      {{ t('sofia.blocks.performance.footer') }}
      <template v-if="data.sector_companies">{{
        t('sofia.blocks.performance.basis', { n: data.sector_companies })
      }}</template>
    </div>
  </div>
</template>
