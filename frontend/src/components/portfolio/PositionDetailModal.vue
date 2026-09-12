<script setup lang="ts">
import { IconExternalLink } from '@tabler/icons-vue'
import { computed, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'

import { analysisApi } from '@/api/analysis'
import { marketApi } from '@/api/market'
import { portfoliosApi } from '@/api/portfolios'
import { errorMessage } from '@/api/errors'
import type { InvestmentView, InvestmentViewDetail, ProposalReason, Transaction } from '@/api/types'
import ApexChart from '@/components/ApexChart.vue'
import AppModal from '@/components/AppModal.vue'
import EvidenceQuote from '@/components/EvidenceQuote.vue'
import ViewBadge from '@/components/ViewBadge.vue'
import { fmtBps, fmtDate, fmtMoney, fmtNumber, fmtPercent, fmtPp } from '@/utils/format'

/**
 * One position of a proposal: what the plan does with it and why — the filing signal, the
 * model's reasoning and the verbatim quotes (share ← view ← facts ← quotes). Loaded by view
 * ID; fixed-width modal with its own scroll so long reports never stretch the table.
 */
/** Analysis mode: a held position and its latest view instead of a proposal row. */
export interface PositionContext {
  ticker: string
  name: string
  sector?: string
  weight: number | null
  price: number | null
  day_change_pct: number | null
  pnl_pct: number | null
  pnl?: number | null
  day_pnl?: number | null
  quantity?: number
  avg_cost?: number
  invested?: number
  value?: number | null
  ret_ytd: number | null
  vol: number | null
}
const props = defineProps<{
  row?: ProposalReason | null
  position?: PositionContext | null
  view?: InvestmentView | null
  portfolioId?: string
  open: boolean
}>()
const emit = defineEmits<{ close: [] }>()
const { t } = useI18n()
const detail = ref<InvestmentViewDetail | null>(null)
const loading = ref(false)
const error = ref<string | null>(null)
const cache = new Map<string, InvestmentViewDetail>()

const viewId = computed(() => props.row?.view_id ?? props.view?.id ?? null)
const ticker = computed(() => props.row?.ticker ?? props.position?.ticker ?? '')
const signal = computed(() =>
  props.row?.view_bps !== undefined
    ? {
        bps: props.row.view_bps,
        confidence: props.row.confidence,
        form: props.row.filing_type,
        date: props.row.filing_date,
      }
    : props.view
      ? {
          bps: props.view.view_bps,
          confidence: props.view.confidence,
          form: props.view.filing_type,
          date: props.view.filing_date,
        }
      : null,
)
watch(
  () => [props.open, viewId.value] as const,
  async ([open, viewId]) => {
    detail.value = null
    error.value = null
    if (!open || !viewId) return
    const cached = cache.get(viewId)
    if (cached) {
      detail.value = cached
      return
    }
    loading.value = true
    try {
      const d = await analysisApi.view(viewId)
      cache.set(viewId, d)
      detail.value = d
    } catch (e) {
      error.value = errorMessage(e)
    } finally {
      loading.value = false
    }
  },
  { immediate: true },
)
// ---- position history: ledger rows of the ticker and the P&L path built from prices ----
const history = ref<Transaction[]>([])
const pnlSeries = ref<{ x: number; y: number }[]>([])
const valueSeries = ref<{ x: number; y: number }[]>([])
const historyLoading = ref(false)
watch(
  () => [props.open, props.position?.ticker, props.portfolioId] as const,
  async ([open, ticker, portfolioId]) => {
    history.value = []
    pnlSeries.value = []
    valueSeries.value = []
    if (!open || !ticker || !portfolioId) return
    historyLoading.value = true
    try {
      const rows = (await portfoliosApi.transactions(portfolioId, 500, 0, ticker)).results
      history.value = rows
      const trades = rows
        .filter((r) => r.kind === 'buy' || r.kind === 'sell')
        .sort((a, b) => a.executed_at.localeCompare(b.executed_at))
      if (!trades.length) return
      const from = trades[0].executed_at.slice(0, 10)
      const bars = await marketApi.prices(ticker, from)
      // Walk the days: holdings and cost basis change on trade days, value on every close.
      let qty = 0
      let cost = 0
      let i = 0
      const pnl: { x: number; y: number }[] = []
      const value: { x: number; y: number }[] = []
      for (const bar of bars) {
        while (i < trades.length && trades[i].executed_at.slice(0, 10) <= bar.date) {
          const tr = trades[i]
          const q = Number(tr.quantity)
          if (tr.kind === 'buy') {
            cost += q * Number(tr.price)
            qty += q
          } else {
            const avg = qty > 0 ? cost / qty : 0
            cost -= avg * q
            qty -= q
          }
          i += 1
        }
        const x = new Date(bar.date).getTime()
        const val = qty * Number(bar.close)
        value.push({ x, y: Math.round(val) })
        pnl.push({ x, y: Math.round(val - cost) })
      }
      pnlSeries.value = pnl
      valueSeries.value = value
    } catch {
      /* history is optional */
    } finally {
      historyLoading.value = false
    }
  },
  { immediate: true },
)
const pnlChart = computed(() => [{ name: t('positions.pnl'), data: pnlSeries.value }])
const pnlOptions = computed(() => ({
  chart: {
    type: 'area',
    sparkline: { enabled: false },
    animations: { enabled: false },
    toolbar: { show: false },
  },
  colors: [(pnlSeries.value.at(-1)?.y ?? 0 >= 0) ? '#2fb344' : '#d63939'],
  stroke: { width: 2, curve: 'straight' },
  fill: { type: 'gradient', gradient: { opacityFrom: 0.25, opacityTo: 0.02 } },
  xaxis: { type: 'datetime', labels: { style: { fontSize: '10px' } } },
  yaxis: { labels: { formatter: (y: number) => fmtMoney(y, 0), style: { fontSize: '10px' } } },
  annotations: { yaxis: [{ y: 0, borderColor: '#adb5bd', strokeDashArray: 4 }] },
  tooltip: { x: { format: 'dd MMM yyyy' }, y: { formatter: (y: number) => fmtMoney(y, 0) } },
  dataLabels: { enabled: false },
  grid: { borderColor: '#eef1f5' },
}))
const kindCls: Record<string, string> = {
  buy: 'b-azure',
  sell: 'b-orange',
  dividend: 'b-green',
  deposit: 'b-teal',
  withdrawal: 'b-yellow',
  fee: 'b-gray',
}
const delta = computed(() => (props.row ? props.row.target - props.row.base : 0))
const pctCls = (x: number | null) => (x == null ? '' : x > 0.005 ? 'up' : x < -0.005 ? 'down' : '')
const dCls = (d: number) => (Math.abs(d) < 0.05 ? 'flat' : d > 0 ? 'up' : 'down')
</script>

<template>
  <AppModal
    :title="
      row
        ? `${row.ticker} · ${t('optimize.detail.title')}`
        : position
          ? `${position.ticker} · ${position.name}`
          : ''
    "
    :open="open"
    wide
    @close="emit('close')"
  >
    <template v-if="row || position">
      <div v-if="position && !row" class="grid g-4 detail-kpis">
        <div>
          <div class="subheader">{{ t('positions.value') }}</div>
          <b>{{ position.value != null ? fmtMoney(position.value, 0) : '—' }}</b>
          <small class="mut" style="display: block"
            >{{ fmtPercent(position.weight, 1) }} ·
            {{ fmtNumber(position.quantity ?? null, (position.quantity ?? 0) % 1 ? 2 : 0) }} ×
            {{ position.price != null ? fmtMoney(position.price, 2) : '—' }}</small
          >
        </div>
        <div>
          <div class="subheader">{{ t('positions.pnl') }}</div>
          <b :class="pctCls(position.pnl ?? null)"
            >{{
              position.pnl != null
                ? (position.pnl >= 0 ? '+' : '−') + fmtMoney(Math.abs(position.pnl), 0)
                : '—'
            }}
            <small>{{ fmtPercent(position.pnl_pct, 1, true) }}</small></b
          >
          <small class="mut" style="display: block"
            >{{ t('positions.avg') }} {{ fmtNumber(position.avg_cost ?? null, 2) }} ·
            {{ t('positions.invested') }} {{ fmtNumber(position.invested ?? null, 0) }}</small
          >
        </div>
        <div>
          <div class="subheader">{{ t('positions.day') }}</div>
          <b :class="pctCls(position.day_change_pct)">{{
            fmtPercent(position.day_change_pct, 1, true)
          }}</b>
          <small class="mut" style="display: block">{{
            position.day_pnl != null
              ? (position.day_pnl >= 0 ? '+' : '−') + fmtMoney(Math.abs(position.day_pnl), 0)
              : '—'
          }}</small>
        </div>
        <div>
          <div class="subheader">{{ t('analysis.ytd') }}</div>
          <b :class="pctCls(position.ret_ytd)">{{ fmtPercent(position.ret_ytd, 1, true) }}</b>
          <small class="mut" style="display: block"
            >{{ t('analysis.volShort') }} {{ fmtPercent(position.vol, 1) }}</small
          >
        </div>
      </div>

      <div v-if="position && !row" class="card mt12">
        <div class="card-h">
          <div class="card-title">{{ t('positions.pnlOverTime') }}</div>
          <span class="xs mut">{{ t('positions.pnlOverTimeSub') }}</span>
        </div>
        <div class="card-b">
          <div v-if="historyLoading" class="mut sm" aria-busy="true">{{ t('common.loading') }}</div>
          <ApexChart
            v-else-if="pnlSeries.length > 1"
            type="area"
            :series="pnlChart"
            :options="pnlOptions"
            :height="200"
          />
          <div v-else class="empty">{{ t('positions.noHistory') }}</div>
        </div>
        <div v-if="history.length" style="overflow-x: auto">
          <table class="tbl wtbl wtbl-compact">
            <thead>
              <tr>
                <th>{{ t('operations.date') }}</th>
                <th>{{ t('operations.kind') }}</th>
                <th class="num">{{ t('operations.qty') }}</th>
                <th class="num">{{ t('operations.price') }}</th>
                <th class="num">{{ t('operations.amount') }}</th>
                <th>{{ t('operations.note') }}</th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="x in history.slice(0, 12)" :key="x.id">
                <td class="nowrap">{{ fmtDate(x.executed_at) }}</td>
                <td>
                  <span class="badge" :class="kindCls[x.kind]">{{
                    t(`operations.kinds.${x.kind}`)
                  }}</span>
                </td>
                <td class="num nowrap">
                  {{
                    Number(x.quantity)
                      ? fmtNumber(Number(x.quantity), Number(x.quantity) % 1 ? 4 : 0)
                      : '—'
                  }}
                </td>
                <td class="num nowrap">
                  {{ Number(x.price) ? fmtMoney(Number(x.price), 2) : '—' }}
                </td>
                <td class="num nowrap">
                  <b :class="Number(x.amount) >= 0 ? 'up' : ''">{{
                    fmtMoney(Number(x.amount), 2)
                  }}</b>
                </td>
                <td class="sm mut">{{ x.note }}</td>
              </tr>
            </tbody>
          </table>
          <div v-if="history.length > 12" class="card-f xs mut">
            {{ t('positions.moreOps', { n: history.length - 12 }) }}
            <RouterLink :to="{ name: 'portfolio', params: { tab: 'operations' } }" class="lnk">{{
              t('optimize.openLedger')
            }}</RouterLink>
          </div>
        </div>
      </div>

      <div v-else-if="row" class="grid g-4 detail-kpis">
        <div>
          <div class="subheader">{{ t('optimize.now') }}</div>
          <b>{{ fmtPercent(row.base, 1) }}</b>
        </div>
        <div>
          <div class="subheader">{{ t('optimize.proposed') }}</div>
          <b>{{ fmtPercent(row.target, 1) }}</b>
          <small class="trend" :class="dCls(delta)" style="margin-left: 6px">{{
            fmtPp(delta)
          }}</small>
        </div>
        <div>
          <div class="subheader">{{ t('optimize.action') }}</div>
          <span v-if="row.action === 'sell'" class="pill sell"
            >{{ t('optimize.sell') }} · {{ fmtMoney(-(row.trade_amount ?? 0), 0) }}</span
          >
          <span v-else-if="row.action === 'buy'" class="pill buy"
            >{{ t('optimize.buy') }} · {{ fmtMoney(row.trade_amount ?? 0, 0) }}</span
          >
          <span v-else class="pill hold">{{ t('optimize.hold') }}</span>
        </div>
        <div>
          <div class="subheader">{{ t('optimize.detail.status') }}</div>
          <b>{{ t(`optimize.labels.${row.status ?? 'no_view'}`) }}</b>
          <small v-if="row.multiplier" class="mut" style="display: block"
            >{{ t('optimize.multiplier') }} ×{{ fmtNumber(row.multiplier, 2) }}</small
          >
        </div>
      </div>

      <div class="alert mt12">
        <div class="sm">
          <b>{{ t('optimize.chain') }}</b>
          {{ t('optimize.share') }}
          {{ fmtPercent(row ? row.target : (position?.weight ?? null), 1) }} ←
          {{ t('optimize.viewWord') }}
          {{
            signal
              ? `${fmtBps(signal.bps)} (${t('common.confidence')}: ${t(`common.${signal.confidence}`)})`
              : t('optimize.absent')
          }}<span v-if="signal?.form">
            ←
            {{ t('optimize.quotesFrom', { form: signal.form, date: fmtDate(signal.date) }) }}</span
          >
        </div>
      </div>

      <div v-if="!viewId" class="empty mt12">{{ t('optimize.detail.noView') }}</div>
      <div v-else-if="loading" class="mut sm mt12" aria-busy="true">{{ t('common.loading') }}</div>
      <div v-else-if="error" class="alert warn mt12">
        <div class="sm">{{ error }}</div>
      </div>
      <template v-else-if="detail">
        <div class="card mt12">
          <div class="card-h">
            <div class="card-title">
              {{
                t('optimize.detail.report', {
                  form: detail.filing_type,
                  date: fmtDate(detail.filing_date),
                })
              }}
            </div>
            <ViewBadge :view-bps="detail.view_bps" :confidence="detail.confidence" />
          </div>
          <div class="card-b">
            <div class="row xs mut" style="gap: 14px; flex-wrap: wrap">
              <span v-if="detail.fiscal_period">{{
                t('optimize.detail.period', { p: detail.fiscal_period })
              }}</span>
              <span>{{ t('optimize.detail.viewDate', { d: fmtDate(detail.view_date) }) }}</span>
            </div>
            <div class="subheader mt8">{{ t('optimize.detail.reasoning') }}</div>
            <p class="sm">{{ detail.reasoning }}</p>
            <div class="subheader mt8">
              {{ t('optimize.detail.quotes', { n: detail.evidence.length }) }}
            </div>
            <div v-if="!detail.evidence.length" class="xs mut">
              {{ t('optimize.detail.noQuotes') }}
            </div>
            <EvidenceQuote
              v-for="e in detail.evidence"
              :key="e.position"
              :evidence="e"
              :edgar-url="detail.edgar_url"
            />
          </div>
          <div class="card-f xs mut">{{ t('optimize.detail.footer') }}</div>
        </div>
      </template>
    </template>
    <template #footer>
      <RouterLink
        v-if="ticker"
        class="btn"
        :to="{ name: 'company', params: { ticker } }"
        @click="emit('close')"
      >
        <IconExternalLink class="ic sm" :size="16" />{{ t('optimize.detail.openCompany') }}
      </RouterLink>
      <button type="button" class="btn btn-primary" @click="emit('close')">
        {{ t('common.close') }}
      </button>
    </template>
  </AppModal>
</template>
