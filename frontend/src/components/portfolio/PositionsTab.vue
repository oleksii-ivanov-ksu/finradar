<script setup lang="ts">
import { computed, onMounted, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { useRouter } from 'vue-router'

import type { Portfolio, Valuation } from '@/api/types'
import ScrollTable from '@/components/ScrollTable.vue'
import StateBlock from '@/components/StateBlock.vue'
import { useAsync } from '@/composables/useAsync'
import { useChunked } from '@/composables/usePagedList'
import { usePortfolioStore } from '@/stores/portfolio'
import { fmtMoney, fmtNumber, fmtPercent, noData } from '@/utils/format'

const props = defineProps<{ portfolio: Portfolio }>()
const store = usePortfolioStore()
const router = useRouter()
const { t } = useI18n()
const valuation = useAsync<Valuation>(() => store.loadValuation(true) as Promise<Valuation>)
onMounted(() => valuation.run())
watch(
  () => props.portfolio.id,
  () => valuation.run(),
)
const v = computed(() => valuation.data.value)
const chunked = useChunked(() => v.value?.positions ?? [], 50)
const n = (x: string | number | null | undefined) => (x == null ? null : Number(x))
const cls = (x: number | null) =>
  x == null ? 'flat' : x > 0.005 ? 'up' : x < -0.005 ? 'down' : 'flat'
const signed = (x: number | null, d = 0) =>
  x == null ? noData() : `${x >= 0 ? '+' : '−'}${fmtNumber(Math.abs(x), d)}`
</script>

<template>
  <div class="card">
    <div class="card-h">
      <div class="card-title">{{ t('positions.title') }}</div>
      <span class="xs mut">{{ t('positions.hint') }}</span>
    </div>
    <StateBlock
      :loading="valuation.loading.value"
      :error="valuation.error.value"
      :empty="!v?.positions.length"
      :empty-text="t('positions.empty')"
      @retry="valuation.run()"
    >
      <ScrollTable
        :shown="chunked.items.value.length"
        :total="chunked.total.value"
        :has-more="chunked.hasMore.value"
        max-height="calc(100vh - 420px)"
        @more="chunked.more"
      >
        <table class="tbl">
          <thead>
            <tr>
              <th>{{ t('positions.asset') }}</th>
              <th class="num">{{ t('positions.qty') }}</th>
              <th class="num">{{ t('positions.avg') }}</th>
              <th class="num">{{ t('positions.price') }}</th>
              <th class="num">{{ t('positions.day') }}</th>
              <th class="num">{{ t('positions.invested') }}</th>
              <th class="num">{{ t('positions.value') }}</th>
              <th class="num">{{ t('positions.share') }}</th>
              <th class="num">{{ t('positions.dayPnl') }}</th>
              <th class="num">{{ t('positions.pnl') }}</th>
              <th class="num">{{ t('positions.pnlPct') }}</th>
            </tr>
          </thead>
          <tbody>
            <tr
              v-for="p in chunked.items.value"
              :key="p.ticker"
              class="rowlink"
              @click="router.push({ name: 'company', params: { ticker: p.ticker } })"
            >
              <td>
                <span class="tick"
                  >{{ p.ticker }}<small>{{ p.name }}</small></span
                >
              </td>
              <td class="num">{{ fmtNumber(n(p.quantity), 0) }}</td>
              <td class="num">{{ fmtNumber(n(p.avg_cost), 2) }}</td>
              <td class="num">{{ p.price ? fmtNumber(n(p.price), 2) : noData() }}</td>
              <td class="num">
                <span class="trend" :class="cls(p.day_change_pct)">{{
                  fmtPercent(p.day_change_pct, 1, true)
                }}</span>
              </td>
              <td class="num mut">{{ fmtNumber(n(p.invested), 0) }}</td>
              <td class="num">
                <b>{{ p.value ? fmtNumber(n(p.value), 0) : noData() }}</b>
              </td>
              <td class="num">{{ fmtPercent(p.weight, 1) }}</td>
              <td class="num">
                <span class="trend" :class="cls(n(p.day_pnl))">{{ signed(n(p.day_pnl)) }}</span>
              </td>
              <td class="num">
                <span class="trend" :class="cls(n(p.pnl))">{{ signed(n(p.pnl)) }}</span>
              </td>
              <td class="num">
                <span class="trend" :class="cls(p.pnl_pct)">{{
                  fmtPercent(p.pnl_pct, 1, true)
                }}</span>
              </td>
            </tr>
          </tbody>
          <tfoot v-if="v">
            <tr>
              <td>
                <b>{{ t('positions.total') }}</b>
              </td>
              <td></td>
              <td></td>
              <td></td>
              <td></td>
              <td class="num mut">{{ fmtNumber(n(v.invested), 0) }}</td>
              <td class="num">
                <b>{{ fmtNumber(n(v.market_value), 0) }}</b>
              </td>
              <td class="num">
                {{
                  fmtPercent(
                    v.positions.reduce((s, p) => s + (p.weight ?? 0), 0),
                    1,
                  )
                }}
              </td>
              <td class="num">
                <span class="trend" :class="cls(n(v.day_pnl))">{{ signed(n(v.day_pnl)) }}</span>
              </td>
              <td class="num">
                <span class="trend" :class="cls(n(v.pnl))">{{ signed(n(v.pnl)) }}</span>
              </td>
              <td class="num">
                <span class="trend" :class="cls(v.pnl_pct)">{{
                  fmtPercent(v.pnl_pct, 1, true)
                }}</span>
              </td>
            </tr>
          </tfoot>
        </table>
      </ScrollTable>
      <div class="card-f">
        {{ t('positions.footer') }} {{ t('positions.cash') }}: {{ fmtMoney(n(v?.cash)) }}.<span
          v-if="v && !v.complete"
        >
          {{ t('portfolio.attention.missingPrice', { tickers: v.missing.join(', ') }) }}</span
        >
      </div>
    </StateBlock>
  </div>
</template>
