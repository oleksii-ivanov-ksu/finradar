<script setup lang="ts">
import { computed, onMounted, watch } from 'vue'
import { useRouter } from 'vue-router'

import type { Portfolio, Valuation } from '@/api/types'
import StateBlock from '@/components/StateBlock.vue'
import { useAsync } from '@/composables/useAsync'
import { usePortfolioStore } from '@/stores/portfolio'
import { fmtMoney, fmtNumber, fmtPercent } from '@/utils/format'

const props = defineProps<{ portfolio: Portfolio }>()
const store = usePortfolioStore()
const router = useRouter()
const valuation = useAsync<Valuation>(() => store.loadValuation(true) as Promise<Valuation>)
onMounted(() => valuation.run())
watch(
  () => props.portfolio.id,
  () => valuation.run(),
)

const v = computed(() => valuation.data.value)
const num = (x: string | number | null | undefined) =>
  x === null || x === undefined ? null : Number(x)
</script>

<template>
  <div class="card">
    <div class="card-header">
      <h3 class="card-title">Мої позиції</h3>
      <span class="ms-2 text-secondary small">клік по рядку — сторінка компанії</span>
    </div>
    <StateBlock
      :loading="valuation.loading.value"
      :error="valuation.error.value"
      :empty="!v?.positions.length"
      empty-text="Позицій ще немає — додайте операцію купівлі."
      @retry="valuation.run()"
    >
      <div class="table-responsive">
        <table class="table table-vcenter table-hover card-table">
          <thead>
            <tr>
              <th>Актив</th>
              <th class="text-end">К-сть, шт</th>
              <th class="text-end">Сер. ціна, $</th>
              <th class="text-end">Ціна, $</th>
              <th class="text-end">За день</th>
              <th class="text-end">Вкладено, $</th>
              <th class="text-end">Вартість, $</th>
              <th class="text-end">Частка</th>
              <th class="text-end">P&amp;L день, $</th>
              <th class="text-end">P&amp;L, $</th>
              <th class="text-end">P&amp;L, %</th>
            </tr>
          </thead>
          <tbody>
            <tr
              v-for="p in v?.positions"
              :key="p.ticker"
              class="cursor-pointer"
              @click="router.push({ name: 'company', params: { ticker: p.ticker } })"
            >
              <td>
                <strong>{{ p.ticker }}</strong>
                <div class="text-secondary small">{{ p.name }}</div>
              </td>
              <td class="text-end num">{{ fmtNumber(num(p.quantity), 0) }}</td>
              <td class="text-end num">{{ fmtNumber(num(p.avg_cost), 2) }}</td>
              <td class="text-end num">
                {{ p.price ? fmtNumber(num(p.price), 2) : 'немає даних' }}
              </td>
              <td
                class="text-end num"
                :class="(p.day_change_pct ?? 0) >= 0 ? 'text-green' : 'text-red'"
              >
                {{ fmtPercent(p.day_change_pct, 1, true) }}
              </td>
              <td class="text-end num">{{ fmtNumber(num(p.invested), 0) }}</td>
              <td class="text-end num">
                {{ p.value ? fmtNumber(num(p.value), 0) : 'немає даних' }}
              </td>
              <td class="text-end num">{{ fmtPercent(p.weight, 1) }}</td>
              <td class="text-end num">
                {{ p.day_pnl ? fmtNumber(num(p.day_pnl), 0) : 'немає даних' }}
              </td>
              <td
                class="text-end num"
                :class="num(p.pnl) !== null && num(p.pnl)! >= 0 ? 'text-green' : 'text-red'"
              >
                {{ p.pnl ? fmtNumber(num(p.pnl), 0) : 'немає даних' }}
              </td>
              <td class="text-end num">{{ fmtPercent(p.pnl_pct, 1, true) }}</td>
            </tr>
          </tbody>
          <tfoot v-if="v">
            <tr class="fw-bold">
              <td>Разом</td>
              <td />
              <td />
              <td />
              <td />
              <td class="text-end num">{{ fmtNumber(num(v.invested), 0) }}</td>
              <td class="text-end num">{{ fmtNumber(num(v.market_value), 0) }}</td>
              <td class="text-end num">
                {{
                  fmtPercent(
                    v.positions.reduce((s, p) => s + (p.weight ?? 0), 0),
                    1,
                  )
                }}
              </td>
              <td class="text-end num">{{ fmtNumber(num(v.day_pnl), 0) }}</td>
              <td class="text-end num">{{ fmtNumber(num(v.pnl), 0) }}</td>
              <td class="text-end num">{{ fmtPercent(v.pnl_pct, 1, true) }}</td>
            </tr>
          </tfoot>
        </table>
      </div>
      <div class="card-footer text-secondary small">
        Середня ціна — за вашими операціями купівлі. Готівка: {{ fmtMoney(num(v?.cash)) }}.
        <span v-if="v && !v.complete">Немає свіжої ціни для: {{ v.missing.join(', ') }}.</span>
      </div>
    </StateBlock>
  </div>
</template>
