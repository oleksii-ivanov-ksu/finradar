<script setup lang="ts">
import { onMounted, watch } from 'vue'

import { portfoliosApi } from '@/api/portfolios'
import { track } from '@/api/research'
import type { PortfolioReport } from '@/api/types'
import EvidenceQuote from '@/components/EvidenceQuote.vue'
import StateBlock from '@/components/StateBlock.vue'
import ViewBadge from '@/components/ViewBadge.vue'
import { useAsync } from '@/composables/useAsync'
import { usePortfolioStore } from '@/stores/portfolio'
import { fmtDate, fmtMoney, fmtNumber, fmtPercent } from '@/utils/format'

const store = usePortfolioStore()
const report = useAsync<PortfolioReport>(() =>
  portfoliosApi.report(store.selected!.id, store.asOfDate),
)
async function load() {
  await store.load()
  if (store.selected) await report.run()
}
onMounted(load)
watch(() => store.selected?.id, load)
function print() {
  track('report.printed', { portfolio: store.selected?.id })
  window.print()
}
</script>

<template>
  <div class="d-print-none d-flex justify-content-between align-items-center mb-3">
    <div>
      <div class="page-pretitle">Пояснюваний звіт</div>
      <h2 class="page-title">Звіт по портфелю</h2>
    </div>
    <div class="btn-list">
      <RouterLink :to="{ name: 'portfolio' }" class="btn">← Портфель</RouterLink
      ><button type="button" class="btn btn-primary" @click="print">Зберегти як PDF</button>
    </div>
  </div>
  <StateBlock
    :loading="report.loading.value"
    :error="report.error.value"
    :empty="!report.data.value"
    @retry="load"
  >
    <article v-if="report.data.value" class="report">
      <header class="mb-4">
        <h1 class="mb-1">ФінРадар — звіт по портфелю «{{ report.data.value.portfolio.name }}»</h1>
        <div class="text-secondary">
          Дані станом на {{ fmtDate(report.data.value.as_of) }} · сформовано
          {{ fmtDate(report.data.value.generated_at) }} · демо-режим, без реальних коштів
        </div>
      </header>

      <section class="mb-4">
        <h2 class="h3">1. Підсумок</h2>
        <table class="table table-sm w-auto">
          <tbody>
            <tr>
              <td>Вартість портфеля</td>
              <td class="num text-end">
                {{ fmtMoney(Number(report.data.value.valuation.total_value)) }}
              </td>
            </tr>
            <tr>
              <td>Вкладено</td>
              <td class="num text-end">
                {{ fmtMoney(Number(report.data.value.valuation.invested)) }}
              </td>
            </tr>
            <tr>
              <td>Результат</td>
              <td class="num text-end">
                {{ fmtPercent(report.data.value.valuation.pnl_pct, 1, true) }}
              </td>
            </tr>
            <tr>
              <td>Готівка</td>
              <td class="num text-end">{{ fmtMoney(Number(report.data.value.valuation.cash)) }}</td>
            </tr>
            <tr v-if="report.data.value.profile">
              <td>Профіль ризику</td>
              <td class="text-end">
                {{ report.data.value.profile.label }} (v{{ report.data.value.profile.version }})
              </td>
            </tr>
          </tbody>
        </table>
        <p v-if="!report.data.value.valuation.complete" class="text-secondary small">
          Немає свіжої ціни для: {{ report.data.value.valuation.missing.join(', ') }} — оцінка
          неповна.
        </p>
      </section>

      <section v-if="report.data.value.proposal" class="mb-4">
        <h2 class="h3">2. Цільові частки</h2>
        <p class="text-secondary small">
          Пропозиція від {{ fmtDate(report.data.value.proposal.as_of) }}, профіль v{{
            report.data.value.proposal.profile_version
          }}, вплив звітності: {{ report.data.value.proposal.metrics.tilt_label }}.
          {{ report.data.value.proposal.metrics.basis }}
        </p>
        <table class="table table-sm">
          <thead>
            <tr>
              <th>Актив</th>
              <th class="text-end">Зараз</th>
              <th class="text-end">Цільова</th>
              <th>Підстава</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="p in report.data.value.positions" :key="p.ticker">
              <td>
                {{ p.ticker }} <span class="text-secondary">{{ p.name }}</span>
              </td>
              <td class="text-end num">{{ fmtPercent(p.weight, 1) }}</td>
              <td class="text-end num">{{ fmtPercent(p.target_weight, 1) }}</td>
              <td class="text-secondary">{{ p.reason ?? '—' }}</td>
            </tr>
          </tbody>
        </table>
      </section>

      <section class="mb-4">
        <h2 class="h3">{{ report.data.value.proposal ? 3 : 2 }}. Позиції та підстави</h2>
        <div v-for="p in report.data.value.positions" :key="p.ticker" class="mb-4 position-block">
          <h3 class="h4 mb-1">
            {{ p.ticker }} — {{ p.name }}
            <span class="text-secondary fw-normal">({{ p.sector || 'сектор невідомий' }})</span>
          </h3>
          <div class="mb-2">
            Частка {{ fmtPercent(p.weight, 1)
            }}<span v-if="p.target_weight !== null">
              → цільова {{ fmtPercent(p.target_weight, 1) }}</span
            >
            <template v-if="p.view">
              ← погляд <ViewBadge :view-bps="p.view.view_bps" :confidence="p.view.confidence" /> ←
              {{ p.view.filing_type }} від {{ fmtDate(p.view.filing_date) }}</template
            >
          </div>
          <template v-if="p.view">
            <p class="mb-2">{{ p.view.reasoning }}</p>
            <EvidenceQuote
              v-for="e in p.view.evidence"
              :key="e.position"
              :evidence="{ ...e, score: 0 }"
              :edgar-url="p.view.edgar_url"
            />
            <div class="text-secondary small">
              Цитат підтверджено {{ p.view.grounding.grounded ?? 0 }}/{{
                p.view.grounding.total_quotes ?? 0
              }}
              · модель {{ p.view.model }} · джерело:
              {{ p.view.source === 'research_corpus' ? 'корпус дослідження' : 'live' }} ·
              <a :href="p.view.edgar_url">{{ p.view.edgar_url }}</a>
            </div>
          </template>
          <p v-else class="text-secondary">
            Свіжого звіту з аналізом немає — частка не змінюється.
          </p>
        </div>
      </section>

      <section v-if="report.data.value.profile" class="mb-4">
        <h2 class="h3">
          {{ report.data.value.proposal ? 4 : 3 }}. Як профіль впливає на оптимізацію
        </h2>
        <table class="table table-sm">
          <tbody>
            <tr v-for="r in report.data.value.profile.explanation" :key="r.field">
              <td>{{ r.field }}</td>
              <td>{{ r.value }}</td>
              <td class="text-secondary">{{ r.effect }}</td>
            </tr>
          </tbody>
        </table>
      </section>

      <section class="mb-4">
        <h2 class="h3">Про метод</h2>
        <p class="text-secondary">{{ report.data.value.method.note }}</p>
        <p class="text-secondary small">
          Секторна структура:
          <span v-for="(w, s) in report.data.value.valuation.by_sector" :key="s"
            >{{ s }} {{ fmtNumber(w, 1) }} %;
          </span>
        </p>
      </section>
    </article>
  </StateBlock>
</template>

<style scoped>
.report {
  max-width: 900px;
}
@media print {
  .report {
    max-width: none;
    font-size: 11pt;
  }
  .position-block {
    break-inside: avoid;
  }
}
</style>
