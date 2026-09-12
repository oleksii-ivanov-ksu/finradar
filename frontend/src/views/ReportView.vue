<script setup lang="ts">
import { IconFileTypePdf } from '@tabler/icons-vue'
import { computed, onMounted, watch } from 'vue'
import { useI18n } from 'vue-i18n'

import { portfoliosApi } from '@/api/portfolios'
import { track } from '@/api/research'
import type { PortfolioReport } from '@/api/types'
import AllocationBar from '@/components/AllocationBar.vue'
import EvidenceQuote from '@/components/EvidenceQuote.vue'
import StateBlock from '@/components/StateBlock.vue'
import ViewBadge from '@/components/ViewBadge.vue'
import { useAsync } from '@/composables/useAsync'
import { usePortfolioStore } from '@/stores/portfolio'
import { fmtDate, fmtMoney, fmtPercent, fmtPp } from '@/utils/format'

/**
 * Printable report: a document, not a dashboard — one column, numbered sections, every
 * position with its chain (share ← view ← quotes) and the EDGAR link. `window.print()`
 * turns it into the PDF; the print stylesheet hides the app chrome.
 */
const store = usePortfolioStore()
const { t, te, locale } = useI18n()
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
const r = computed(() => report.data.value)
const num = (x: string | number | null | undefined) => (x == null ? null : Number(x))
const marketValue = computed(() =>
  r.value ? Number(r.value.valuation.total_value) - Number(r.value.valuation.cash) : 0,
)
const cashShare = computed(() =>
  r.value && Number(r.value.valuation.total_value)
    ? (Number(r.value.valuation.cash) / Number(r.value.valuation.total_value)) * 100
    : 0,
)
const pctCls = (x: number | null | undefined) =>
  x == null ? '' : x > 0.005 ? 'up' : x < -0.005 ? 'down' : ''
const sectors = computed(() =>
  Object.entries(r.value?.valuation.by_sector ?? {}).sort((a, b) => b[1] - a[1]),
)
const sectorLabel = (s: string) => (te(`sectors.${s}`) ? t(`sectors.${s}`) : s)
const basisLabel = (code: string | null) =>
  code && te(`optimize.labels.${code}`) ? t(`optimize.labels.${code}`) : (code ?? '—')
const PALETTE = [
  '#206bc4',
  '#4299e1',
  '#0ca678',
  '#f59f00',
  '#ae3ec9',
  '#667382',
  '#f76707',
  '#2fb344',
  '#e06c9f',
  '#8b5cf6',
  '#14b8a6',
]
/** Section numbers follow the sections that actually appear. */
const sec = computed(() => {
  let i = 0
  return {
    summary: ++i,
    targets: r.value?.proposal ? ++i : null,
    positions: ++i,
    profile: r.value?.profile ? ++i : null,
    method: ++i,
  }
})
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
        <IconFileTypePdf class="ic sm" :size="16" />{{ t('report.savePdf') }}
      </button>
    </div>
  </div>
  <StateBlock :loading="report.loading.value" :error="report.error.value" :empty="!r" @retry="load">
    <article v-if="r" class="report">
      <!-- title band -->
      <header class="rep-head">
        <div>
          <div class="rep-brand">FinRadar</div>
          <h1 class="rep-title">{{ t('report.docTitle', { name: r.portfolio.name }) }}</h1>
          <div class="rep-meta">
            {{ t('report.meta', { asOf: fmtDate(r.as_of), gen: fmtDate(r.generated_at) }) }}
          </div>
        </div>
        <div class="rep-stamp">
          <span class="badge b-gray">{{ t('common.demoMode') }}</span>
          <span v-if="r.profile" class="badge b-azure">{{ r.profile.label }}</span>
        </div>
      </header>

      <!-- 1. summary -->
      <section class="rep-section">
        <h2 class="rep-h2">{{ sec.summary }}. {{ t('report.summary') }}</h2>
        <div class="rep-kpis">
          <div class="rep-kpi">
            <div class="subheader">{{ t('report.value') }}</div>
            <b>{{ fmtMoney(num(r.valuation.total_value)) }}</b>
            <small class="mut"
              >{{ t('report.invested') }} {{ fmtMoney(num(r.valuation.invested)) }}</small
            >
          </div>
          <div class="rep-kpi">
            <div class="subheader">{{ t('report.result') }}</div>
            <b :class="pctCls(r.valuation.pnl_pct)">{{
              fmtPercent(r.valuation.pnl_pct, 1, true)
            }}</b>
            <small class="mut">{{ t('report.resultNote') }}</small>
          </div>
          <div class="rep-kpi">
            <div class="subheader">{{ t('report.cash') }}</div>
            <b>{{ fmtMoney(num(r.valuation.cash)) }}</b>
            <small class="mut">{{ fmtPercent(cashShare, 1) }} {{ t('report.ofPortfolio') }}</small>
          </div>
          <div class="rep-kpi">
            <div class="subheader">{{ t('report.profile') }}</div>
            <b>{{ r.profile ? r.profile.label : '—' }}</b>
            <small v-if="r.profile" class="mut">{{
              t('report.profileVersion', { v: r.profile.version })
            }}</small>
          </div>
        </div>
        <AllocationBar
          class="mt12"
          compact
          :invested="marketValue"
          :cash="Number(r.valuation.cash)"
          :invested-label="t('portfolio.kpi.inPositions')"
          :cash-label="t('portfolio.kpi.cash')"
        />
        <div v-if="sectors.length" class="rep-sectors">
          <div class="rep-sector-bar">
            <i
              v-for="([s, w], i) in sectors"
              :key="s"
              :style="{ width: `${w}%`, background: PALETTE[i % PALETTE.length] }"
              :title="`${sectorLabel(s)} ${fmtPercent(w, 1)}`"
            ></i>
          </div>
          <div class="rep-sector-legend">
            <span v-for="([s, w], i) in sectors" :key="s"
              ><i :style="{ background: PALETTE[i % PALETTE.length] }"></i>{{ sectorLabel(s) }}
              <b>{{ fmtPercent(w, 1) }}</b></span
            >
          </div>
        </div>
        <div v-if="!r.valuation.complete" class="xs mut mt8">
          {{ t('report.missing', { tickers: r.valuation.missing.join(', ') }) }}
        </div>
      </section>

      <!-- 2. targets -->
      <section v-if="r.proposal" class="rep-section">
        <h2 class="rep-h2">{{ sec.targets }}. {{ t('report.targets') }}</h2>
        <p class="rep-lead">
          {{
            t('report.targetsNote', {
              date: fmtDate(r.proposal.as_of),
              v: r.proposal.profile_version,
              tilt: r.proposal.metrics.tilt_label,
            })
          }}
          {{ t('common.modelEstimate') }}.
        </p>
        <table class="tbl rep-tbl">
          <thead>
            <tr>
              <th>{{ t('report.asset') }}</th>
              <th>{{ t('market.sector') }}</th>
              <th class="num">{{ t('report.now') }}</th>
              <th class="num">{{ t('report.target') }}</th>
              <th class="num">{{ t('optimize.deltaNow') }}</th>
              <th>{{ t('report.basis') }}</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="p in r.positions" :key="p.ticker">
              <td>
                <span class="tick"
                  >{{ p.ticker }}<small>{{ p.name }}</small></span
                >
              </td>
              <td class="sm mut">{{ sectorLabel(p.sector) || t('company.sectorUnknown') }}</td>
              <td class="num">{{ fmtPercent(p.weight, 1) }}</td>
              <td class="num">
                <b>{{ fmtPercent(p.target_weight, 1) }}</b>
              </td>
              <td class="num">
                <span
                  v-if="p.target_weight != null && p.weight != null"
                  class="trend"
                  :class="pctCls(p.target_weight - p.weight) || 'flat'"
                  >{{ fmtPp(p.target_weight - p.weight) }}</span
                ><span v-else class="mut">—</span>
              </td>
              <td>
                <span class="badge b-gray">{{ basisLabel(p.reason) }}</span>
              </td>
            </tr>
          </tbody>
        </table>
      </section>

      <!-- 3. positions and evidence -->
      <section class="rep-section">
        <h2 class="rep-h2">{{ sec.positions }}. {{ t('report.positions') }}</h2>
        <p class="rep-lead">{{ t('report.positionsLead') }}</p>
        <div v-for="p in r.positions" :key="p.ticker" class="rep-pos">
          <div class="rep-pos-head">
            <div>
              <b class="rep-pos-ticker">{{ p.ticker }}</b>
              <span class="mut"
                >{{ p.name }} · {{ sectorLabel(p.sector) || t('company.sectorUnknown') }}</span
              >
            </div>
            <div class="rep-pos-nums">
              <span
                >{{ t('optimize.share') }} <b>{{ fmtPercent(p.weight, 1) }}</b
                ><template v-if="p.target_weight != null">
                  → {{ t('report.targetWord') }}
                  <b>{{ fmtPercent(p.target_weight, 1) }}</b></template
                ></span
              >
              <ViewBadge
                v-if="p.view"
                :view-bps="p.view.view_bps"
                :confidence="p.view.confidence"
              />
            </div>
          </div>
          <template v-if="p.view">
            <div class="rep-chain">
              {{ t('optimize.chain') }} {{ t('optimize.share') }}
              {{ fmtPercent(p.target_weight ?? p.weight, 1) }} ← {{ t('report.viewWord') }}
              {{ p.view.view_bps > 0 ? '+' : '' }}{{ p.view.view_bps }} {{ t('common.bps') }} ({{
                t('common.confidence')
              }}: {{ t(`common.${p.view.confidence}`) }}) ← {{ p.view.filing_type }}
              {{ t('report.of') }} {{ fmtDate(p.view.filing_date) }}
            </div>
            <p class="rep-reasoning">{{ p.view.reasoning }}</p>
            <EvidenceQuote
              v-for="e in p.view.evidence"
              :key="e.position"
              :evidence="{ ...e, score: 0 }"
              :edgar-url="p.view.edgar_url"
            />
            <div class="xs mut mt8">
              {{ t('report.source') }}:
              {{ p.view.source === 'research_corpus' ? t('report.corpus') : t('report.live') }} ·
              <a :href="p.view.edgar_url" class="rep-link">{{ p.view.filing_type }} · EDGAR</a>
            </div>
          </template>
          <div v-else class="sm mut">{{ t('report.noReport') }}</div>
        </div>
      </section>

      <!-- profile -->
      <section v-if="r.profile" class="rep-section">
        <h2 class="rep-h2">{{ sec.profile }}. {{ t('report.howProfile') }}</h2>
        <table class="tbl rep-tbl">
          <thead>
            <tr>
              <th>{{ t('riskProfile.field') }}</th>
              <th>{{ t('riskProfile.value') }}</th>
              <th>{{ t('riskProfile.param') }}</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="row in r.profile.explanation" :key="row.field">
              <td>{{ row.field }}</td>
              <td>
                <b>{{ row.value }}</b>
              </td>
              <td class="mut sm">{{ row.effect }}</td>
            </tr>
          </tbody>
        </table>
      </section>

      <!-- method -->
      <section class="rep-section">
        <h2 class="rep-h2">{{ sec.method }}. {{ t('report.aboutMethod') }}</h2>
        <p class="sm">{{ r.method.note }}</p>
        <p class="xs mut">{{ t('report.disclaimer') }}</p>
      </section>
      <footer class="rep-foot xs mut">
        {{ t('report.footer', { gen: fmtDate(r.generated_at) }) }}
      </footer>
    </article>
  </StateBlock>
</template>
