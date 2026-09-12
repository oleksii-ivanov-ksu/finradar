<script setup lang="ts">
import { computed } from 'vue'
import { useI18n } from 'vue-i18n'

import type { InsiderStat, InsiderTrade } from '@/api/types'
import ApexChart from '@/components/ApexChart.vue'
import InfoTip from '@/components/InfoTip.vue'
import ScrollTable from '@/components/ScrollTable.vue'
import { useChunked } from '@/composables/usePagedList'
import { fmtDate, fmtMoney, fmtNumber, noData } from '@/utils/format'

const props = defineProps<{ trades: InsiderTrade[]; stats: InsiderStat[] }>()
const { t } = useI18n()
const chunked = useChunked(() => props.trades, 50)

const quarters = computed(() =>
  [...props.stats].sort((a, b) => a.year - b.year || a.quarter - b.quarter).slice(-8),
)
const barSeries = computed(() => [
  { name: t('company.insiderBuys'), data: quarters.value.map((q) => q.total_purchases) },
  { name: t('company.insiderSells'), data: quarters.value.map((q) => -q.total_sales) },
])
const barOptions = computed(() => ({
  chart: { type: 'bar', stacked: true, toolbar: { show: false }, fontFamily: 'inherit' },
  colors: ['#2fb344', '#d63939'],
  plotOptions: { bar: { columnWidth: '50%', borderRadius: 3 } },
  xaxis: {
    categories: quarters.value.map((q) => `Q${q.quarter} ${q.year}`),
    labels: { style: { fontSize: '11px' } },
  },
  yaxis: {
    labels: { formatter: (v: number) => fmtNumber(Math.abs(v), 0), style: { fontSize: '11px' } },
  },
  legend: { position: 'top', fontSize: '12px' },
  dataLabels: { enabled: false },
  grid: { borderColor: '#eef1f5' },
  tooltip: { y: { formatter: (v: number) => fmtNumber(Math.abs(v), 0) } },
}))
const last4 = computed(() => quarters.value.slice(-4))
const summary = computed(() => ({
  buys: last4.value.reduce((s, q) => s + q.total_purchases, 0),
  sells: last4.value.reduce((s, q) => s + q.total_sales, 0),
  bought: last4.value.reduce((s, q) => s + q.total_acquired, 0),
  sold: last4.value.reduce((s, q) => s + q.total_disposed, 0),
}))
const kindCls = (tr: InsiderTrade) =>
  tr.acquisition_or_disposition === 'A'
    ? 'b-green'
    : tr.acquisition_or_disposition === 'D'
      ? 'b-red'
      : 'b-gray'
const kindLabel = (tr: InsiderTrade) =>
  tr.acquisition_or_disposition === 'A'
    ? t('company.acquired')
    : tr.acquisition_or_disposition === 'D'
      ? t('company.disposed')
      : tr.transaction_type || '—'
</script>

<template>
  <div>
    <div class="grid g-38" style="margin-bottom: 16px">
      <div class="card">
        <div class="card-h">
          <div class="card-title">
            {{ t('company.insiderSummary') }}<InfoTip :text="t('company.tips.insiders')" />
          </div>
          <span class="xs mut">{{ t('company.last4q') }}</span>
        </div>
        <div class="card-b">
          <div class="row-sb sm">
            <span class="mut">{{ t('company.insiderBuys') }}</span
            ><b class="up">{{ summary.buys }}</b>
          </div>
          <div class="row-sb sm mt4">
            <span class="mut">{{ t('company.sharesBought') }}</span
            ><b>{{ fmtNumber(summary.bought, 0) }}</b>
          </div>
          <hr class="hr" />
          <div class="row-sb sm">
            <span class="mut">{{ t('company.insiderSells') }}</span
            ><b class="down">{{ summary.sells }}</b>
          </div>
          <div class="row-sb sm mt4">
            <span class="mut">{{ t('company.sharesSold') }}</span
            ><b>{{ fmtNumber(summary.sold, 0) }}</b>
          </div>
          <div class="xs mut mt8">{{ t('company.insiderNote') }}</div>
        </div>
      </div>
      <div class="card">
        <div class="card-h">
          <div class="card-title">{{ t('company.insiderTrend') }}</div>
          <span class="xs mut">{{ t('company.byQuarter') }}</span>
        </div>
        <div class="card-b">
          <div class="chart-box">
            <ApexChart
              v-if="quarters.length"
              type="bar"
              :series="barSeries"
              :options="barOptions"
              :height="220"
            />
            <div v-else class="empty">{{ noData() }}</div>
          </div>
        </div>
      </div>
    </div>
    <div class="card">
      <div class="card-h">
        <div class="card-title">{{ t('company.insiderTrades') }}</div>
        <span class="xs mut">{{ t('company.form4') }}</span>
      </div>
      <ScrollTable
        :shown="chunked.items.value.length"
        :total="chunked.total.value"
        :has-more="chunked.hasMore.value"
        max-height="520px"
        @more="chunked.more"
      >
        <table class="tbl">
          <thead>
            <tr>
              <th>{{ t('company.filed') }}</th>
              <th>{{ t('company.insider') }}</th>
              <th>{{ t('company.actionCol') }}</th>
              <th class="num">{{ t('company.sharesCol') }}</th>
              <th class="num">{{ t('company.priceCol') }}</th>
              <th class="num">{{ t('company.valueCol') }}</th>
              <th class="num">{{ t('company.ownedAfter') }}</th>
              <th></th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="(tr, i) in chunked.items.value" :key="i">
              <td class="sm">{{ fmtDate(tr.filing_date) }}</td>
              <td class="sm">
                <b>{{ tr.reporting_name }}</b>
                <small class="mut" style="display: block">{{ tr.type_of_owner }}</small>
              </td>
              <td>
                <span class="badge" :class="kindCls(tr)">{{ kindLabel(tr) }}</span>
                <small class="mut" style="display: block">{{ tr.transaction_type }}</small>
              </td>
              <td class="num">
                {{
                  tr.securities_transacted != null ? fmtNumber(tr.securities_transacted, 0) : '—'
                }}
              </td>
              <td class="num">{{ tr.price ? fmtMoney(tr.price, 2) : '—' }}</td>
              <td class="num">
                {{
                  tr.price && tr.securities_transacted
                    ? fmtMoney(tr.price * tr.securities_transacted, 0)
                    : '—'
                }}
              </td>
              <td class="num mut">
                {{ tr.securities_owned != null ? fmtNumber(tr.securities_owned, 0) : '—' }}
              </td>
              <td><a v-if="tr.url" :href="tr.url" target="_blank" rel="noopener">EDGAR ↗</a></td>
            </tr>
            <tr v-if="!trades.length">
              <td colspan="8">
                <div class="empty">{{ t('company.noInsiders') }}</div>
              </td>
            </tr>
          </tbody>
        </table>
      </ScrollTable>
      <div class="card-f">{{ t('company.insidersFooter') }}</div>
    </div>
  </div>
</template>
