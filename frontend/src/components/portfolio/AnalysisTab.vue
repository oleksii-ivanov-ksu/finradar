<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'

import { analysisApi } from '@/api/analysis'
import { marketApi } from '@/api/market'
import type { InvestmentView, Portfolio, Valuation } from '@/api/types'
import ApexChart from '@/components/ApexChart.vue'
import SentimentBadge from '@/components/SentimentBadge.vue'
import StateBlock from '@/components/StateBlock.vue'
import ViewBadge from '@/components/ViewBadge.vue'
import { useAsync } from '@/composables/useAsync'
import { usePortfolioStore } from '@/stores/portfolio'
import { fmtDate, fmtNumber, fmtPercent } from '@/utils/format'

const props = defineProps<{ portfolio: Portfolio }>()
const store = usePortfolioStore()
const valuation = useAsync<Valuation>(() => store.loadValuation(true) as Promise<Valuation>)
const signals = ref<Record<string, InvestmentView>>({})
const stats = ref<Record<string, { ret: number; vol: number }>>({})

async function load() {
  await valuation.run()
  const list = await analysisApi.signals(store.asOfDate)
  signals.value = Object.fromEntries(list.map((s) => [s.ticker, s]))
  const positions = valuation.data.value?.positions ?? []
  const start = new Date(new Date().getFullYear(), 0, 1).toISOString().slice(0, 10)
  const results = await Promise.all(
    positions.map(async (p) => {
      try {
        const bars = await marketApi.prices(p.ticker, start)
        if (bars.length < 20) return [p.ticker, null] as const
        const closes = bars.map((b) => Number(b.close))
        const rets = closes.slice(1).map((c, i) => c / closes[i] - 1)
        const mean = rets.reduce((s, r) => s + r, 0) / rets.length
        const vol =
          Math.sqrt(rets.reduce((s, r) => s + (r - mean) ** 2, 0) / (rets.length - 1)) *
          Math.sqrt(252) *
          100
        return [p.ticker, { ret: (closes.at(-1)! / closes[0] - 1) * 100, vol }] as const
      } catch {
        return [p.ticker, null] as const
      }
    }),
  )
  stats.value = Object.fromEntries(
    results.filter((r): r is readonly [string, { ret: number; vol: number }] => r[1] !== null),
  )
}
onMounted(load)
watch(() => props.portfolio.id, load)

const v = computed(() => valuation.data.value)
const scatter = computed(() => [
  {
    name: 'Позиції',
    data: Object.entries(stats.value).map(([t, s]) => ({
      x: Math.round(s.vol * 10) / 10,
      y: Math.round(s.ret * 10) / 10,
      ticker: t,
    })),
  },
])
const scatterOptions = {
  xaxis: { title: { text: 'Волатильність з початку року, %' }, tickAmount: 6 },
  yaxis: { title: { text: 'Дохідність з початку року, %' } },
  markers: { size: 7 },
  dataLabels: {
    enabled: true,
    formatter: (
      _: number,
      ctx: {
        w: { config: { series: { data: { ticker: string }[] }[] } }
        seriesIndex: number
        dataPointIndex: number
      },
    ) => ctx.w.config.series[ctx.seriesIndex].data[ctx.dataPointIndex].ticker,
    offsetY: -10,
    style: { colors: ['#182433'] },
    background: { enabled: false },
  },
  tooltip: {
    custom: ({
      dataPointIndex,
      w,
    }: {
      dataPointIndex: number
      w: { config: { series: { data: { ticker: string; x: number; y: number }[] }[] } }
    }) => {
      const d = w.config.series[0].data[dataPointIndex]
      return `<div class="p-2">${d.ticker}: дохідність ${fmtPercent(d.y, 1, true)}, волатильність ${fmtPercent(d.x, 1)}</div>`
    },
  },
}
const sectorCount = computed(
  () => new Set((v.value?.positions ?? []).map((p) => p.sector).filter(Boolean)).size,
)
</script>

<template>
  <div class="row row-cards">
    <div class="col-lg-7">
      <div class="card">
        <div class="card-header"><h3 class="card-title">Активи портфеля</h3></div>
        <StateBlock
          :loading="valuation.loading.value"
          :error="valuation.error.value"
          :empty="!v?.positions.length"
          empty-text="Позицій ще немає."
          @retry="load"
        >
          <div class="table-responsive">
            <table class="table table-vcenter card-table">
              <thead>
                <tr>
                  <th>Актив</th>
                  <th class="text-end">Частка</th>
                  <th class="text-end">Ціна, $</th>
                  <th class="text-end">За день</th>
                  <th>Настрій звітності</th>
                  <th>Сигнал зі звітності</th>
                </tr>
              </thead>
              <tbody>
                <tr v-for="p in v?.positions" :key="p.ticker">
                  <td>
                    <RouterLink :to="{ name: 'company', params: { ticker: p.ticker } }"
                      ><strong>{{ p.ticker }}</strong></RouterLink
                    >
                    <div class="text-secondary small">
                      {{ p.name }} · {{ p.sector || 'сектор невідомий' }}
                    </div>
                  </td>
                  <td class="text-end num">{{ fmtPercent(p.weight, 1) }}</td>
                  <td class="text-end num">
                    {{ p.price ? fmtNumber(Number(p.price), 2) : 'немає даних' }}
                  </td>
                  <td
                    class="text-end num"
                    :class="(p.day_change_pct ?? 0) >= 0 ? 'text-green' : 'text-red'"
                  >
                    {{ fmtPercent(p.day_change_pct, 1, true) }}
                  </td>
                  <td><SentimentBadge :view-bps="signals[p.ticker]?.view_bps ?? null" /></td>
                  <td>
                    <ViewBadge
                      v-if="signals[p.ticker]"
                      :view-bps="signals[p.ticker].view_bps"
                      :confidence="signals[p.ticker].confidence"
                      :title="`Файлінг: ${signals[p.ticker].filing_type}, ${fmtDate(signals[p.ticker].filing_date)}`"
                    />
                    <span v-else class="text-secondary">немає свіжого звіту</span>
                  </td>
                </tr>
              </tbody>
            </table>
          </div>
          <div class="card-footer text-secondary small">
            Обидві оцінки — з останнього квартального чи річного звіту компанії (10-Q / 10-K).
          </div>
        </StateBlock>
      </div>
    </div>
    <div class="col-lg-5">
      <div class="card mb-3">
        <div class="card-header">
          <h3 class="card-title">Ризик / дохідність позицій</h3>
          <span class="ms-2 text-secondary small">з початку року</span>
        </div>
        <div class="card-body">
          <ApexChart
            v-if="Object.keys(stats).length"
            type="scatter"
            :series="scatter"
            :options="scatterOptions"
            :height="280"
          />
          <p v-else class="text-secondary mb-0">Недостатньо історії цін для розрахунку.</p>
        </div>
      </div>
      <div class="card">
        <div class="card-header"><h3 class="card-title">Ключові показники</h3></div>
        <div class="card-body">
          <div class="d-flex justify-content-between mb-2">
            <span>Секторів у портфелі</span><span class="num">{{ sectorCount }} з 11 GICS</span>
          </div>
          <div class="d-flex justify-content-between mb-2">
            <span>Компаній із сигналом</span
            ><span class="num"
              >{{ (v?.positions ?? []).filter((p) => signals[p.ticker]).length }} з
              {{ v?.positions.length ?? 0 }}</span
            >
          </div>
          <div class="d-flex justify-content-between mb-2">
            <span>Прибуткових позицій</span
            ><span class="num">{{
              (v?.positions ?? []).filter((p) => (p.pnl_pct ?? 0) > 0).length
            }}</span>
          </div>
          <p class="text-secondary small mb-0 mt-2">
            Дохідність на одиницю ризику та чутливість до ринку показуються в «Оптимізації» як
            модельні оцінки на основі коваріації цін.
          </p>
        </div>
      </div>
    </div>
  </div>
</template>
