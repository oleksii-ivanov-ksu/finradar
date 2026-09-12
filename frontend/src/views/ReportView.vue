<script setup lang="ts">
import { onMounted, watch } from 'vue'
import { useI18n } from 'vue-i18n'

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
const { t, locale } = useI18n()
const report = useAsync<PortfolioReport>(() =>
  portfoliosApi.report(store.selected!.id, store.asOfDate),
)
async function load() {
  await store.load()
  if (store.selected) await report.run()
}
onMounted(load)
watch(() => [store.selected?.id, locale.value], load)
function print() {
  track('report.printed', { portfolio: store.selected?.id })
  window.print()
}
</script>

<template>
  <div class="page-head d-print-none">
    <div>
      <div class="pretitle">{{ t('report.pretitle') }}</div>
      <h2 class="page-title">{{ t('report.title') }}</h2>
    </div>
    <div class="row">
      <RouterLink :to="{ name: 'portfolio' }" class="btn">{{ t('report.toPortfolio') }}</RouterLink
      ><button type="button" class="btn btn-primary" @click="print">
        {{ t('report.savePdf') }}
      </button>
    </div>
  </div>
  <StateBlock
    :loading="report.loading.value"
    :error="report.error.value"
    :empty="!report.data.value"
    @retry="load"
  >
    <article v-if="report.data.value" class="card report">
      <div class="card-b">
        <h1 style="font-size: 20px; margin: 0 0 4px">
          {{ t('report.heading', { name: report.data.value.portfolio.name }) }}
        </h1>
        <div class="sm mut">
          {{
            t('report.meta', {
              asOf: fmtDate(report.data.value.as_of),
              gen: fmtDate(report.data.value.generated_at),
            })
          }}
        </div>
        <hr class="hr" />
        <div class="card-title">{{ t('report.summary') }}</div>
        <table class="tbl mt8" style="max-width: 420px">
          <tbody>
            <tr>
              <td>{{ t('report.value') }}</td>
              <td class="num">
                <b>{{ fmtMoney(Number(report.data.value.valuation.total_value)) }}</b>
              </td>
            </tr>
            <tr>
              <td>{{ t('report.invested') }}</td>
              <td class="num">{{ fmtMoney(Number(report.data.value.valuation.invested)) }}</td>
            </tr>
            <tr>
              <td>{{ t('report.result') }}</td>
              <td class="num">{{ fmtPercent(report.data.value.valuation.pnl_pct, 1, true) }}</td>
            </tr>
            <tr>
              <td>{{ t('report.cash') }}</td>
              <td class="num">{{ fmtMoney(Number(report.data.value.valuation.cash)) }}</td>
            </tr>
            <tr v-if="report.data.value.profile">
              <td>{{ t('report.profile') }}</td>
              <td class="num">
                {{ report.data.value.profile.label }} (v{{ report.data.value.profile.version }})
              </td>
            </tr>
          </tbody>
        </table>
        <div v-if="!report.data.value.valuation.complete" class="xs mut mt8">
          {{ t('report.missing', { tickers: report.data.value.valuation.missing.join(', ') }) }}
        </div>

        <template v-if="report.data.value.proposal">
          <hr class="hr" />
          <div class="card-title">{{ t('report.targets') }}</div>
          <div class="xs mut mt4">
            {{
              t('report.targetsNote', {
                date: fmtDate(report.data.value.proposal.as_of),
                v: report.data.value.proposal.profile_version,
                tilt: report.data.value.proposal.metrics.tilt_label,
              })
            }}
            {{ t('common.modelEstimate') }}.
          </div>
          <table class="tbl mt8">
            <thead>
              <tr>
                <th>{{ t('report.asset') }}</th>
                <th class="num">{{ t('report.now') }}</th>
                <th class="num">{{ t('report.target') }}</th>
                <th>{{ t('report.basis') }}</th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="p in report.data.value.positions" :key="p.ticker">
                <td>
                  <span class="tick"
                    >{{ p.ticker }}<small>{{ p.name }}</small></span
                  >
                </td>
                <td class="num">{{ fmtPercent(p.weight, 1) }}</td>
                <td class="num">
                  <b>{{ fmtPercent(p.target_weight, 1) }}</b>
                </td>
                <td class="sm mut">{{ p.reason ?? '—' }}</td>
              </tr>
            </tbody>
          </table>
        </template>

        <hr class="hr" />
        <div class="card-title">
          {{ report.data.value.proposal ? '3.' : '2.' }} {{ t('report.positions') }}
        </div>
        <div v-for="p in report.data.value.positions" :key="p.ticker" class="mt16 position-block">
          <div class="row">
            <b>{{ p.ticker }}</b
            ><span class="mut">{{ p.name }} · {{ p.sector || t('company.sectorUnknown') }}</span>
          </div>
          <div class="sm mt4">
            {{ t('optimize.share') }} {{ fmtPercent(p.weight, 1)
            }}<span v-if="p.target_weight !== null">
              → {{ t('report.targetWord') }} {{ fmtPercent(p.target_weight, 1) }}</span
            ><template v-if="p.view">
              ← {{ t('report.viewWord') }}
              <ViewBadge :view-bps="p.view.view_bps" :confidence="p.view.confidence" /> ←
              {{ p.view.filing_type }} {{ t('report.of') }}
              {{ fmtDate(p.view.filing_date) }}</template
            >
          </div>
          <template v-if="p.view">
            <div class="sm mt8">{{ p.view.reasoning }}</div>
            <EvidenceQuote
              v-for="e in p.view.evidence"
              :key="e.position"
              :evidence="{ ...e, score: 0 }"
              :edgar-url="p.view.edgar_url"
            />
            <div class="xs mut mt4">
              {{ t('report.verified') }} {{ p.view.grounding.grounded ?? 0 }}/{{
                p.view.grounding.total_quotes ?? 0
              }}
              · {{ t('report.model') }} {{ p.view.model }} · {{ t('report.source') }}:
              {{ p.view.source === 'research_corpus' ? t('report.corpus') : t('report.live') }} ·
              <a :href="p.view.edgar_url">{{ p.view.edgar_url }}</a>
            </div>
          </template>
          <div v-else class="sm mut mt4">{{ t('report.noReport') }}</div>
        </div>

        <template v-if="report.data.value.profile">
          <hr class="hr" />
          <div class="card-title">{{ t('report.howProfile') }}</div>
          <table class="tbl mt8">
            <tr v-for="r in report.data.value.profile.explanation" :key="r.field">
              <td>{{ r.field }}</td>
              <td>{{ r.value }}</td>
              <td class="mut">{{ r.effect }}</td>
            </tr>
          </table>
        </template>
        <hr class="hr" />
        <div class="card-title">{{ t('report.aboutMethod') }}</div>
        <div class="sm mut mt4">{{ report.data.value.method.note }}</div>
        <div class="xs mut mt8">
          {{ t('report.sectors') }}
          <span v-for="(w, s) in report.data.value.valuation.by_sector" :key="s"
            >{{ s }} {{ fmtNumber(w, 1) }}%;
          </span>
        </div>
      </div>
    </article>
  </StateBlock>
</template>

<style scoped>
.report {
  max-width: 960px;
}
@media print {
  .report {
    max-width: none;
    border: 0;
    font-size: 11pt;
  }
  .position-block {
    break-inside: avoid;
  }
}
</style>
