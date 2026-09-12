<script setup lang="ts">
import { computed, ref } from 'vue'
import { useI18n } from 'vue-i18n'

import type { RevenueSegment } from '@/api/types'
import ApexChart from '@/components/ApexChart.vue'
import InfoTip from '@/components/InfoTip.vue'
import SegmentedControl from '@/components/SegmentedControl.vue'
import { fmtDate, fmtMoney, fmtNumber, fmtPercent, noData } from '@/utils/format'

const props = defineProps<{ segments: RevenueSegment[] }>()
const { t } = useI18n()
const kind = ref<'product' | 'geographic'>('product')
const PALETTE = [
  '#206bc4',
  '#2fb344',
  '#f59f00',
  '#ae3ec9',
  '#0ca678',
  '#d63939',
  '#667382',
  '#f76707',
  '#4299e1',
  '#79a6dc',
]

const annual = computed(() =>
  props.segments.filter((s) => s.kind === kind.value && s.period_type === 'annual').slice(-8),
)
const names = computed(() => {
  const totals: Record<string, number> = {}
  for (const row of annual.value)
    for (const [name, v] of Object.entries(row.data)) totals[name] = (totals[name] ?? 0) + (v ?? 0)
  return Object.entries(totals)
    .sort((a, b) => b[1] - a[1])
    .map(([n]) => n)
})
const stackSeries = computed(() =>
  names.value.map((n) => ({
    name: n,
    data: annual.value.map((r) => Math.round(((r.data[n] ?? 0) / 1e9) * 100) / 100),
  })),
)
const stackOptions = computed(() => ({
  chart: { type: 'bar', stacked: true, toolbar: { show: false }, fontFamily: 'inherit' },
  colors: PALETTE,
  plotOptions: { bar: { columnWidth: '55%', borderRadius: 3 } },
  xaxis: {
    categories: annual.value.map((r) => `FY${r.fiscal_year ?? ''}`),
    labels: { style: { fontSize: '11px' } },
  },
  yaxis: {
    labels: { formatter: (v: number) => `${fmtNumber(v, 0)}`, style: { fontSize: '11px' } },
    title: { text: '$ bn', style: { fontSize: '11px' } },
  },
  legend: { position: 'bottom', fontSize: '11px' },
  dataLabels: { enabled: false },
  grid: { borderColor: '#eef1f5' },
  tooltip: { y: { formatter: (v: number) => `$${fmtNumber(v, 2)} bn` } },
}))
const latest = computed(() => annual.value.at(-1) ?? null)
const latestRows = computed(() => {
  if (!latest.value) return []
  const total = Object.values(latest.value.data).reduce((s: number, v) => s + (v ?? 0), 0)
  const prev = annual.value.at(-2)
  return Object.entries(latest.value.data)
    .filter(([, v]) => v != null)
    .sort((a, b) => (b[1] ?? 0) - (a[1] ?? 0))
    .map(([name, v]) => {
      const before = prev?.data[name]
      return {
        name,
        value: v ?? 0,
        share: total ? ((v ?? 0) / total) * 100 : 0,
        growth: before ? ((v ?? 0) / before - 1) * 100 : null,
      }
    })
})
const donutSeries = computed(() => latestRows.value.map((r) => Math.round(r.share * 10) / 10))
const donutOptions = computed(() => ({
  labels: latestRows.value.map((r) => r.name),
  colors: PALETTE,
  legend: { show: false },
  plotOptions: { pie: { donut: { size: '68%' } } },
  stroke: { width: 2, colors: ['#fff'] },
  dataLabels: { enabled: false },
  tooltip: { y: { formatter: (x: number) => fmtPercent(x, 1) } },
}))
</script>

<template>
  <div>
    <div class="card" style="margin-bottom: 16px">
      <div class="card-h">
        <div class="card-title">
          {{ t('company.segmentsTitle') }}<InfoTip :text="t('company.tips.segments')" />
        </div>
        <SegmentedControl
          v-model="kind"
          :options="[
            { value: 'product', label: t('company.byProduct') },
            { value: 'geographic', label: t('company.byGeography') },
          ]"
        />
      </div>
      <div class="card-b">
        <div class="chart-box">
          <ApexChart
            v-if="annual.length"
            type="bar"
            :series="stackSeries"
            :options="stackOptions"
            :height="320"
          />
          <div v-else class="empty">{{ t('company.noSegments') }}</div>
        </div>
      </div>
    </div>
    <div v-if="latest" class="grid g-38">
      <div class="card">
        <div class="card-h">
          <div class="card-title">
            {{ t('company.segmentShare', { year: latest.fiscal_year ?? '' }) }}
          </div>
        </div>
        <div class="card-b">
          <div class="chart-box">
            <ApexChart type="donut" :series="donutSeries" :options="donutOptions" :height="240" />
          </div>
        </div>
      </div>
      <div class="card">
        <div class="card-h">
          <div class="card-title">
            {{ t('company.segmentTable', { year: latest.fiscal_year ?? '' }) }}
          </div>
          <span class="xs mut"
            >{{ t('company.periodEnded') }} {{ fmtDate(latest.period_end) }} ·
            {{ latest.currency }}</span
          >
        </div>
        <div style="overflow-x: auto">
          <table class="tbl">
            <thead>
              <tr>
                <th>{{ t('company.segment') }}</th>
                <th class="num">{{ t('company.revenueBn') }}</th>
                <th class="num">{{ t('company.shareOfRevenue') }}</th>
                <th class="num">{{ t('company.yoy') }}</th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="r in latestRows" :key="r.name">
                <td>
                  <b>{{ r.name }}</b>
                </td>
                <td class="num">{{ fmtMoney(r.value / 1e9, 1) }}</td>
                <td class="num">
                  <div class="row" style="justify-content: flex-end; gap: 8px">
                    <div class="progress" style="width: 80px">
                      <i :style="{ width: r.share + '%', background: 'var(--blue)' }"></i>
                    </div>
                    <span>{{ fmtPercent(r.share, 1) }}</span>
                  </div>
                </td>
                <td class="num">
                  <span
                    v-if="r.growth != null"
                    class="trend"
                    :class="r.growth >= 0 ? 'up' : 'down'"
                    >{{ fmtPercent(r.growth, 1, true) }}</span
                  >
                  <span v-else class="mut">{{ noData() }}</span>
                </td>
              </tr>
            </tbody>
          </table>
        </div>
        <div class="card-f">{{ t('company.segmentsFooter') }}</div>
      </div>
    </div>
  </div>
</template>
