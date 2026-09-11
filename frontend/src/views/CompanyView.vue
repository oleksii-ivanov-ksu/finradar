<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'

import { analysisApi } from '@/api/analysis'
import { marketApi } from '@/api/market'
import { track } from '@/api/research'
import type {
  Filing,
  FundamentalRecord,
  InstrumentDetail,
  InvestmentView,
  InvestmentViewDetail,
} from '@/api/types'
import ApexChart from '@/components/ApexChart.vue'
import EvidenceQuote from '@/components/EvidenceQuote.vue'
import KpiCard from '@/components/KpiCard.vue'
import PageHeader from '@/components/PageHeader.vue'
import SentimentBadge from '@/components/SentimentBadge.vue'
import StateBlock from '@/components/StateBlock.vue'
import SubNav from '@/components/SubNav.vue'
import TradingViewChart from '@/components/TradingViewChart.vue'
import ViewBadge from '@/components/ViewBadge.vue'
import { useAsync } from '@/composables/useAsync'
import { usePortfolioStore } from '@/stores/portfolio'
import { useUiStore } from '@/stores/ui'
import { fmtDate, fmtMoney, fmtNumber, fmtPercent } from '@/utils/format'

const TABS = [
  { value: 'overview', label: 'Огляд' },
  { value: 'reports', label: 'Звіти й аналіз' },
  { value: 'financials', label: 'Фінанси' },
  { value: 'analysts', label: 'Оцінки аналітиків' },
]
const route = useRoute()
const router = useRouter()
const store = usePortfolioStore()
const ui = useUiStore()
const tab = ref('overview')
const search = ref('')

const ticker = computed(() => String(route.params.ticker ?? '').toUpperCase())
const instrument = useAsync<InstrumentDetail>(() => marketApi.instrument(ticker.value))
const views = ref<InvestmentView[]>([])
const filings = ref<Filing[]>([])
const fundamentals = ref<FundamentalRecord[]>([])
const latestDetail = ref<InvestmentViewDetail | null>(null)
const expanded = ref<string | null>(null)
const details = ref<Record<string, InvestmentViewDetail>>({})
const generating = ref(false)

async function load() {
  if (!ticker.value) return
  latestDetail.value = null
  await instrument.run()
  if (!instrument.data.value) return
  ;[views.value, filings.value, fundamentals.value] = await Promise.all([
    analysisApi.instrumentViews(ticker.value, store.asOfDate),
    marketApi.filings(ticker.value),
    marketApi.fundamentals(ticker.value),
  ])
  if (views.value[0]) latestDetail.value = await analysisApi.view(views.value[0].id)
  await store.loadValuation()
}
onMounted(load)
watch(ticker, load)

const held = computed(() =>
  (store.valuation?.positions ?? []).find((p) => p.ticker === ticker.value),
)
const profile = computed(
  () =>
    (instrument.data.value?.profile ?? {}) as Record<string, string | number | null | undefined>,
)
const exchangeCode = computed(() => {
  const ex = instrument.data.value?.exchange ?? ''
  return ex.startsWith('NASDAQ') ? 'NASDAQ' : ex.startsWith('NYSE') ? 'NYSE' : ex || 'NASDAQ'
})
const latest = computed(() => views.value[0] ?? null)
const timelineSeries = computed(() => [
  {
    name: 'Погляд, бп',
    data: [...views.value]
      .slice(0, 8)
      .reverse()
      .map((v) => ({ x: `${v.filing_type} ${fmtDate(v.filing_date)}`, y: v.view_bps })),
  },
])
const timelineOptions = {
  plotOptions: {
    bar: {
      columnWidth: '55%',
      colors: {
        ranges: [
          { from: -1000, to: -1, color: '#d63939' },
          { from: 0, to: 1000, color: '#2fb344' },
        ],
      },
    },
  },
  xaxis: { labels: { rotate: -30 } },
  yaxis: { labels: { formatter: (x: number) => `${x} бп` } },
}
const quarters = computed(() =>
  [...fundamentals.value]
    .filter((f) => f.period_end)
    .sort((a, b) => (a.period_end! < b.period_end! ? -1 : 1))
    .slice(-8),
)
const finSeries = computed(() => [
  {
    name: 'Виручка, $ млрд',
    type: 'column',
    data: quarters.value.map((q) => Math.round((Number(q.values.revenue ?? 0) / 1e9) * 100) / 100),
  },
  {
    name: 'EPS, $',
    type: 'line',
    data: quarters.value.map((q) => Number(q.values.epsDiluted ?? q.values.eps ?? 0)),
  },
])
const finOptions = computed(() => ({
  xaxis: { categories: quarters.value.map((q) => `${q.fiscal_period} ${q.fiscal_year}`) },
  yaxis: [{ title: { text: 'Виручка, $ млрд' } }, { opposite: true, title: { text: 'EPS, $' } }],
  legend: { show: true, position: 'top' },
  stroke: { width: [0, 3] },
}))

async function toggle(v: InvestmentView) {
  expanded.value = expanded.value === v.id ? null : v.id
  if (expanded.value)
    track('evidence.opened', { ticker: ticker.value, view_id: v.id, place: 'company' })
  if (!details.value[v.id]) details.value[v.id] = await analysisApi.view(v.id)
}
async function generate() {
  generating.value = true
  try {
    const r = await analysisApi.generate(ticker.value)
    ui.toast(
      r.status === 'ready'
        ? 'Погляд за останнім звітом уже є.'
        : 'Аналіз останнього звіту поставлено в чергу; оновіть сторінку за хвилину.',
      'info',
    )
  } finally {
    generating.value = false
  }
}
function go() {
  if (search.value.trim())
    router.push({ name: 'company', params: { ticker: search.value.trim().toUpperCase() } })
}
</script>

<template>
  <div v-if="!ticker" class="card">
    <div class="card-body">
      <h3>Компанія</h3>
      <form class="input-group" @submit.prevent="go">
        <input
          v-model="search"
          class="form-control"
          placeholder="Введіть тікер, наприклад NVDA"
          aria-label="Тікер"
        /><button class="btn btn-primary" type="submit">Відкрити</button>
      </form>
      <p class="text-secondary small mt-2 mb-0">
        Або оберіть компанію у <RouterLink :to="{ name: 'screener' }">скринері</RouterLink>.
      </p>
    </div>
  </div>

  <StateBlock
    v-else
    :loading="instrument.loading.value"
    :error="instrument.error.value"
    :empty="!instrument.data.value"
    empty-text="Компанію не знайдено."
    @retry="load"
  >
    <PageHeader
      :pretitle="`${instrument.data.value?.sector || 'сектор невідомий'} · ${instrument.data.value?.industry || ''}${held ? ` · у портфелі: ${fmtPercent(held.weight, 1)}` : ''}`"
      :title="`${instrument.data.value?.name} ${ticker}`"
    >
      <template #actions>
        <div class="d-flex align-items-center gap-3">
          <div v-if="instrument.data.value?.last_price" class="text-end">
            <div class="h2 num mb-0">
              ${{ fmtNumber(Number(instrument.data.value.last_price.close), 2) }}
            </div>
            <div class="text-secondary small">
              станом на {{ fmtDate(instrument.data.value.last_price.date) }}
            </div>
          </div>
          <RouterLink :to="{ name: 'operations', query: { buy: ticker } }" class="btn btn-primary"
            >Купити</RouterLink
          >
        </div>
      </template>
    </PageHeader>

    <div class="row row-cards mb-3">
      <div class="col-sm-6 col-lg-3">
        <KpiCard
          label="Капіталізація"
          :value="
            profile.marketCap
              ? fmtMoney(Number(profile.marketCap) / 1e9, 1) + ' млрд'
              : 'немає даних'
          "
          :note="profile.exchangeFullName ? String(profile.exchangeFullName) : undefined"
        />
      </div>
      <div class="col-sm-6 col-lg-3">
        <KpiCard
          label="Чутливість до ринку (бета)"
          :value="profile.beta != null ? fmtNumber(Number(profile.beta), 2) : 'немає даних'"
          note="за даними провайдера"
        />
      </div>
      <div class="col-sm-6 col-lg-3">
        <KpiCard
          label="Дивіденд за рік"
          :value="
            profile.lastDividend != null ? fmtMoney(Number(profile.lastDividend), 2) : 'немає даних'
          "
          note="на акцію"
        />
      </div>
      <div class="col-sm-6 col-lg-3">
        <KpiCard
          label="Сигнал зі звітності"
          :value="latest ? `${latest.view_bps > 0 ? '+' : ''}${latest.view_bps} бп` : 'немає даних'"
          :badge="
            latest
              ? `впевненість: ${{ high: 'висока', medium: 'середня', low: 'низька' }[latest.confidence]}`
              : undefined
          "
          :badge-class="
            latest && latest.view_bps > 0 ? 'bg-green-lt text-green' : 'bg-red-lt text-red'
          "
          :note="
            latest
              ? `${latest.filing_type} від ${fmtDate(latest.filing_date)}`
              : 'аналіз ще не виконано'
          "
        />
      </div>
    </div>

    <SubNav v-model="tab" :tabs="TABS" />

    <div v-if="tab === 'overview'" class="row row-cards">
      <div class="col-lg-8">
        <div class="card mb-3">
          <div class="card-body p-0">
            <TradingViewChart :symbol="`${exchangeCode}:${ticker}`" :height="430" />
          </div>
        </div>
        <div class="card">
          <div class="card-header">
            <h3 class="card-title">
              Останній звіт{{
                latest ? ` — ${latest.filing_type} від ${fmtDate(latest.filing_date)}` : ''
              }}
            </h3>
            <span class="ms-2 badge bg-azure-lt text-azure">автоматичний аналіз</span>
            <div class="ms-auto d-flex gap-2 align-items-center">
              <SentimentBadge :view-bps="latest?.view_bps ?? null" />
              <a
                v-if="latest?.edgar_url"
                :href="latest.edgar_url"
                target="_blank"
                rel="noopener"
                class="small"
                >Першоджерело EDGAR ↗</a
              >
            </div>
          </div>
          <div class="card-body">
            <template v-if="latestDetail">
              <h4>Обґрунтування</h4>
              <p>{{ latestDetail.reasoning }}</p>
              <h4>Ключові факти (з дослівними цитатами)</h4>
              <EvidenceQuote
                v-for="e in latestDetail.evidence"
                :key="e.position"
                :evidence="e"
                :edgar-url="latestDetail.edgar_url"
              />
              <div class="d-flex align-items-center gap-2 mt-3">
                <strong>Сигнал за цим звітом:</strong>
                <ViewBadge
                  :view-bps="latestDetail.view_bps"
                  :confidence="latestDetail.confidence"
                />
                <span v-if="held" class="badge bg-primary-lt text-primary"
                  >впливає на портфель</span
                >
                <span class="text-secondary small"
                  >цитат підтверджено {{ latestDetail.grounding.grounded }}/{{
                    latestDetail.grounding.total_quotes
                  }}
                  · модель {{ latestDetail.model }}</span
                >
              </div>
            </template>
            <div v-else class="text-secondary">
              Аналіз останнього звіту ще не виконано.
              <button
                type="button"
                class="btn btn-sm btn-outline-primary ms-2"
                :disabled="generating"
                @click="generate"
              >
                Проаналізувати
              </button>
            </div>
          </div>
          <div class="card-footer text-secondary small">
            Кожен факт супроводжується дослівною цитатою зі звіту та результатом її перевірки в
            тексті першоджерела.
          </div>
        </div>
      </div>
      <div class="col-lg-4">
        <div class="card mb-3">
          <div class="card-header"><h3 class="card-title">Історія сигналів</h3></div>
          <div class="card-body">
            <ApexChart
              v-if="views.length"
              type="bar"
              :series="timelineSeries"
              :options="timelineOptions"
              :height="240"
            />
            <p v-else class="text-secondary mb-0">немає даних</p>
          </div>
        </div>
        <div class="card">
          <div class="card-header"><h3 class="card-title">Контекст</h3></div>
          <div class="card-body small">
            <div v-if="latestDetail?.quant" class="mb-2">
              <div class="d-flex justify-content-between">
                <span>EPS проти консенсусу</span
                ><span class="num">{{
                  latestDetail.quant.eps_surprise_pct != null
                    ? fmtPercent(Number(latestDetail.quant.eps_surprise_pct), 1, true)
                    : 'немає даних'
                }}</span>
              </div>
              <div class="d-flex justify-content-between">
                <span>Виручка проти консенсусу</span
                ><span class="num">{{
                  latestDetail.quant.revenue_surprise_pct != null
                    ? fmtPercent(Number(latestDetail.quant.revenue_surprise_pct), 1, true)
                    : 'немає даних'
                }}</span>
              </div>
              <div class="d-flex justify-content-between">
                <span>Дохідність 1М / 3М</span
                ><span class="num"
                  >{{ fmtPercent(latestDetail.quant.price_return_1m as number | null, 1, true) }} /
                  {{
                    fmtPercent(latestDetail.quant.price_return_3m as number | null, 1, true)
                  }}</span
                >
              </div>
              <div class="d-flex justify-content-between">
                <span>Волатильність 60 дн.</span
                ><span class="num">{{
                  fmtPercent(latestDetail.quant.price_volatility_60d as number | null, 1)
                }}</span>
              </div>
            </div>
            <p class="text-secondary mb-0">
              Кількісний контекст — станом на дату звіту (point-in-time), як його бачила модель.
            </p>
          </div>
        </div>
      </div>
    </div>

    <div v-else-if="tab === 'reports'" class="card">
      <div class="card-header">
        <h3 class="card-title">Усі доступні звіти та вилучені дані</h3>
        <span class="ms-2 text-secondary small">клік по рядку — цитати</span>
      </div>
      <div class="table-responsive">
        <table class="table table-vcenter card-table">
          <thead>
            <tr>
              <th>Форма</th>
              <th>Період</th>
              <th>Подано</th>
              <th>Настрій</th>
              <th>Сигнал</th>
              <th class="text-end">Цитат підтверджено</th>
              <th>Джерело</th>
            </tr>
          </thead>
          <tbody>
            <template v-for="v in views" :key="v.id">
              <tr class="cursor-pointer" @click="toggle(v)">
                <td>{{ v.filing_type }}</td>
                <td>{{ v.fiscal_period || '—' }}</td>
                <td class="text-secondary">{{ fmtDate(v.filing_date) }}</td>
                <td><SentimentBadge :view-bps="v.view_bps" /></td>
                <td><ViewBadge :view-bps="v.view_bps" :confidence="v.confidence" /></td>
                <td class="text-end num">
                  {{ v.grounding.grounded ?? 0 }}/{{ v.grounding.total_quotes ?? 0 }}
                </td>
                <td>
                  <span class="badge bg-secondary-lt text-secondary">{{
                    v.source === 'research_corpus' ? 'корпус дослідження' : 'live'
                  }}</span>
                </td>
              </tr>
              <tr v-if="expanded === v.id">
                <td colspan="7" class="bg-light">
                  <template v-if="details[v.id]"
                    ><p class="mb-2">{{ details[v.id].reasoning }}</p>
                    <EvidenceQuote
                      v-for="e in details[v.id].evidence"
                      :key="e.position"
                      :evidence="e"
                      :edgar-url="details[v.id].edgar_url"
                  /></template>
                  <span v-else class="text-secondary">Завантаження…</span>
                </td>
              </tr>
            </template>
            <tr v-if="!views.length">
              <td colspan="7" class="text-secondary">
                Аналізу звітів ще немає. Файлінгів у базі: {{ filings.length }}.
              </td>
            </tr>
          </tbody>
        </table>
      </div>
    </div>

    <div v-else-if="tab === 'financials'" class="row row-cards">
      <div class="col-lg-7">
        <div class="card">
          <div class="card-header">
            <h3 class="card-title">Виручка та EPS</h3>
            <span class="ms-2 text-secondary small">останні 8 кварталів</span>
          </div>
          <div class="card-body">
            <ApexChart
              v-if="quarters.length"
              type="line"
              :series="finSeries"
              :options="finOptions"
              :height="300"
            />
            <p v-else class="text-secondary mb-0">немає даних</p>
          </div>
        </div>
      </div>
      <div class="col-lg-5">
        <div class="card">
          <div class="table-responsive">
            <table class="table table-sm card-table table-vcenter">
              <thead>
                <tr>
                  <th>Квартал</th>
                  <th class="text-end">Виручка, $ млрд</th>
                  <th class="text-end">EPS, $</th>
                  <th class="text-end">Валова маржа, %</th>
                  <th>Опубліковано</th>
                </tr>
              </thead>
              <tbody>
                <tr v-for="q in [...quarters].reverse()" :key="q.id">
                  <td>{{ q.fiscal_period }} {{ q.fiscal_year }}</td>
                  <td class="text-end num">
                    {{
                      q.values.revenue != null
                        ? fmtNumber(Number(q.values.revenue) / 1e9, 2)
                        : 'немає даних'
                    }}
                  </td>
                  <td class="text-end num">
                    {{ q.values.epsDiluted ?? q.values.eps ?? 'немає даних' }}
                  </td>
                  <td class="text-end num">
                    {{
                      q.values.grossProfit != null && Number(q.values.revenue)
                        ? fmtNumber(
                            (Number(q.values.grossProfit) / Number(q.values.revenue)) * 100,
                            1,
                          )
                        : 'немає даних'
                    }}
                  </td>
                  <td class="text-secondary small">{{ fmtDate(q.published_at) }}</td>
                </tr>
                <tr v-if="!quarters.length">
                  <td colspan="5" class="text-secondary">немає даних</td>
                </tr>
              </tbody>
            </table>
          </div>
          <div class="card-footer text-secondary small">
            Джерело: звітність за даними провайдера ({{ quarters[0]?.currency ?? 'USD' }}). Дата
            публікації ≠ дата періоду.
          </div>
        </div>
      </div>
    </div>

    <div v-else class="card">
      <div class="card-body">
        <h3>Оцінки аналітиків</h3>
        <p class="text-secondary">
          Консенсус-прогнози провайдера використовуються лише як контекст для сигналу (EPS/виручка
          проти консенсусу в картці «Контекст»). Розподіл рекомендацій «купувати/тримати/продавати»
          і цільові ціни в цій версії не показуються — це зовнішні дані, що не є частиною методу.
        </p>
      </div>
    </div>
  </StateBlock>
</template>
