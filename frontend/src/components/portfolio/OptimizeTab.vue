<script setup lang="ts">
import { IconInfoCircle } from '@tabler/icons-vue'
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'

import { analysisApi } from '@/api/analysis'
import { authApi } from '@/api/auth'
import { errorMessage } from '@/api/errors'
import { portfoliosApi } from '@/api/portfolios'
import { track } from '@/api/research'
import type {
  InvestmentView,
  InvestmentViewDetail,
  Portfolio,
  ProfileVersion,
  Proposal,
  ProposalReason,
} from '@/api/types'
import EvidenceQuote from '@/components/EvidenceQuote.vue'
import InfoTip from '@/components/InfoTip.vue'
import ViewBadge from '@/components/ViewBadge.vue'
import { usePortfolioStore } from '@/stores/portfolio'
import { useUiStore } from '@/stores/ui'
import { fmtBps, fmtDate, fmtMoney, fmtNumber, fmtPercent, fmtPp } from '@/utils/format'

const props = defineProps<{ portfolio: Portfolio }>()
const store = usePortfolioStore()
const ui = useUiStore()
const { t, locale } = useI18n()
const tilt = ref(10)
const tiltValue = computed(() => tilt.value / 10)
const tiltWord = computed(() =>
  t(
    `optimize.tiltWords.${tiltValue.value === 0 ? 'off' : tiltValue.value < 0.7 ? 'cautious' : tiltValue.value < 1.4 ? 'moderate' : 'decisive'}`,
  ),
)
const profile = ref<ProfileVersion | null>(null)
const proposals = ref<Proposal[]>([])
const current = ref<Proposal | null>(null)
const busy = ref(false)
const error = ref<string | null>(null)
const expanded = ref<string | null>(null)
const viewDetails = ref<Record<string, InvestmentViewDetail>>({})
const signals = ref<InvestmentView[]>([])
let timer: number | undefined
const extraTickers = computed(() => [...ui.screenerSelection])
/** Positions the investor wants to close in the next proposal (sold in full). */
const dropTickers = ref<string[]>([])
function toggleDrop(ticker: string) {
  dropTickers.value = dropTickers.value.includes(ticker)
    ? dropTickers.value.filter((t) => t !== ticker)
    : [...dropTickers.value, ticker]
}
const dCls = (d: number) => (Math.abs(d) < 0.05 ? 'flat' : d > 0 ? 'up' : 'down')

async function load() {
  try {
    profile.value = await authApi.profile()
  } catch {
    profile.value = null
  }
  proposals.value = await portfoliosApi.proposals(props.portfolio.id)
  current.value =
    proposals.value.find((p) => p.id === props.portfolio.active_proposal_id) ??
    proposals.value[0] ??
    null
  signals.value = await analysisApi.signals(store.asOfDate)
  await store.loadValuation()
  if (current.value?.params.tilt_strength !== undefined)
    tilt.value = Math.round(current.value.params.tilt_strength * 10)
  dropTickers.value = current.value?.params.drop_tickers ?? []
}
onMounted(load)
watch(() => [props.portfolio.id, locale.value], load)
onBeforeUnmount(() => window.clearInterval(timer))

async function compute() {
  track('proposal.requested', { tilt: tiltValue.value, extra: extraTickers.value.length })
  busy.value = true
  error.value = null
  try {
    const { id } = await portfoliosApi.createProposal(props.portfolio.id, {
      tilt_strength: tiltValue.value,
      extra_tickers: extraTickers.value,
      drop_tickers: dropTickers.value,
      as_of: store.asOfDate,
    })
    window.clearInterval(timer)
    timer = window.setInterval(async () => {
      const p = await portfoliosApi.proposal(props.portfolio.id, id)
      current.value = p
      if (p.status === 'ready' || p.status === 'failed') {
        window.clearInterval(timer)
        busy.value = false
        proposals.value = await portfoliosApi.proposals(props.portfolio.id)
        if (p.status === 'failed') error.value = p.error
      }
    }, 1500)
  } catch (e) {
    error.value = errorMessage(e)
    busy.value = false
  }
}
async function accept() {
  if (!current.value) return
  track('proposal.accepted', { proposal_id: current.value.id })
  try {
    current.value = await portfoliosApi.decide(props.portfolio.id, current.value.id, 'accept')
    await store.load(true)
    ui.toast(t('optimize.toastApplied'))
  } catch (e) {
    ui.toast(errorMessage(e), 'danger')
  }
}
async function reject() {
  if (!current.value) return
  track('proposal.rejected', { proposal_id: current.value.id })
  current.value = await portfoliosApi.decide(props.portfolio.id, current.value.id, 'reject')
  ui.toast(t('optimize.toastRejected'), 'info')
}
async function toggle(ticker: string, viewId?: string) {
  expanded.value = expanded.value === ticker ? null : ticker
  if (expanded.value)
    track('evidence.opened', { ticker, view_id: viewId ?? null, place: 'optimize' })
  if (viewId && !viewDetails.value[viewId])
    viewDetails.value[viewId] = await analysisApi.view(viewId)
}
const heldTickers = computed(() => new Set((store.valuation?.positions ?? []).map((p) => p.ticker)))
const heldSignals = computed(() => signals.value.filter((s) => heldTickers.value.has(s.ticker)))
const candidates = computed(() =>
  signals.value
    .filter((s) => !heldTickers.value.has(s.ticker) && s.view_bps > 0 && s.confidence !== 'low')
    .sort((a, b) => b.view_bps - a.view_bps)
    .slice(0, 5),
)
const violationText = (x: { code: string; subject: string; message: string }) =>
  locale.value === 'uk' ? t(`optimize.violationCodes.${x.code}`, { subject: x.subject }) : x.message
const ready = computed(() => current.value?.status === 'ready' || current.value?.status === 'stale')
/** Change of each position against its current weight (pp); |Δ| < 0.1 pp counts as unchanged. */
function deltaNow(r: ProposalReason): number {
  return r.target - r.base
}
function isChanged(r: ProposalReason): boolean {
  return Math.abs(deltaNow(r)) >= 0.1
}
/** Cash never takes part in the rebalance; only leftovers forced by caps are reported. */
const unallocated = computed(() => current.value?.metrics.cash_target_pct ?? 0)
const trades = computed(() => {
  const rows = current.value?.reasons ?? []
  return {
    buys: rows.filter((r) => r.action === 'buy').length,
    sells: rows.filter((r) => r.action === 'sell').length,
    sellTotal: current.value?.metrics.sell_total ?? 0,
    buyTotal: current.value?.metrics.buy_total ?? 0,
    turnover: current.value?.metrics.turnover_pct ?? 0,
  }
})
/** Class for the proposed value: green when it beats the current one, red when worse. */
function better(a?: number | null, b?: number | null): string {
  if (a == null || b == null) return ''
  return a - b > 0.005 ? 'up' : b - a > 0.005 ? 'down' : ''
}
const maxWeightPct = computed(() =>
  profile.value ? Number(profile.value.max_position_weight) * 100 : 15,
)
const changes = computed(() => {
  const rows = current.value?.reasons ?? []
  const changed = rows.filter(isChanged)
  const up = [...changed].sort((a, b) => deltaNow(b) - deltaNow(a))[0]
  const down = [...changed].sort((a, b) => deltaNow(a) - deltaNow(b))[0]
  return {
    total: rows.length,
    count: changed.length,
    up: up && deltaNow(up) > 0 ? up : null,
    down: down && deltaNow(down) < 0 ? down : null,
  }
})
</script>

<template>
  <div class="alert good" style="margin-bottom: 16px">
    <IconInfoCircle class="ic" :size="18" />
    <div class="sm">
      <b>{{ t('optimize.how') }}</b> {{ t('optimize.howText') }}
    </div>
  </div>

  <div class="grid g-38">
    <div class="grid" style="grid-template-columns: 1fr; gap: 16px; align-content: start">
      <div class="card">
        <div class="card-h">
          <div class="card-title">{{ t('optimize.params') }}</div>
        </div>
        <div class="card-b">
          <div class="subheader">{{ t('optimize.tilt') }}</div>
          <div class="slider-wrap mt8">
            <input
              v-model.number="tilt"
              type="range"
              min="0"
              max="20"
              step="1"
              :aria-label="t('optimize.tilt')"
            /><b style="min-width: 70px; text-align: right">{{ tiltWord }}</b>
          </div>
          <div class="sm mut mt8">{{ t('optimize.tiltHint') }}</div>
          <hr class="hr" />
          <div class="sm mut">
            <b>{{ t('optimize.concentration') }}:</b>
            {{
              t('optimize.concentrationText', {
                limit: profile ? fmtPercent(Number(profile.max_position_weight) * 100, 0) : '—',
              })
            }}
          </div>
          <hr class="hr" />
          <div class="row-sb sm">
            <span class="mut">{{ t('optimize.whichSignals') }}</span
            ><b>{{ t('optimize.confidentPositive') }}</b>
          </div>
          <div class="row-sb sm mt8">
            <span class="mut">{{ t('optimize.trust') }}</span
            ><b
              >σ ×{{ profile ? fmtNumber(Number(profile.sigma_scale), 1) : '—' }} ({{
                profile?.label ?? t('portfolio.health.notFilled')
              }})</b
            >
          </div>
          <div class="row-sb sm mt8">
            <span class="mut">{{ t('optimize.excluded') }}</span
            ><b>{{ profile?.excluded_sectors.join(', ') || t('optimize.none') }}</b>
          </div>
          <div v-if="extraTickers.length" class="mt8">
            <div class="row-sb sm">
              <span class="mut">{{ t('optimize.fromScreener') }}</span>
              <button type="button" class="lnk" @click="ui.clearSelection()">
                {{ t('optimize.clearAdded') }}
              </button>
            </div>
            <div class="chips mt4" style="max-width: none">
              <button
                v-for="ticker in extraTickers"
                :key="ticker"
                type="button"
                class="chip add"
                :title="t('optimize.removeFromSelection')"
                @click="ui.toggleSelection(ticker)"
              >
                {{ ticker }}<span class="chip-x">×</span>
              </button>
            </div>
          </div>
          <hr class="hr" />
          <div class="subheader">
            {{ t('optimize.removeTitle') }}<InfoTip :text="t('optimize.tips.remove')" />
          </div>
          <div class="chips mt8" style="max-width: none">
            <button
              v-for="p in store.valuation?.positions ?? []"
              :key="p.ticker"
              type="button"
              class="chip"
              :class="{ off: dropTickers.includes(p.ticker) }"
              :aria-pressed="dropTickers.includes(p.ticker)"
              :title="
                dropTickers.includes(p.ticker) ? t('optimize.keepHint') : t('optimize.removeHint')
              "
              @click="toggleDrop(p.ticker)"
            >
              <span class="chip-x">{{ dropTickers.includes(p.ticker) ? '+' : '×' }}</span
              >{{ p.ticker }}
            </button>
          </div>
          <div v-if="dropTickers.length" class="sm mt8">
            <span class="mut">{{ t('optimize.willSell') }}</span>
            <b class="down">{{ dropTickers.join(', ') }}</b>
          </div>
          <div v-if="error" class="alert warn mt12">
            <div class="sm">{{ error }}</div>
          </div>
          <button
            type="button"
            class="btn btn-primary mt12"
            style="width: 100%; justify-content: center"
            :disabled="busy || !profile"
            @click="compute"
          >
            {{ busy ? t('optimize.computing') : t('optimize.compute') }}
          </button>
          <RouterLink
            v-if="!profile"
            :to="{ name: 'risk-profile' }"
            class="btn mt8"
            style="width: 100%; justify-content: center"
            >{{ t('optimize.fillProfile') }}</RouterLink
          >
        </div>
      </div>
      <div class="card">
        <div class="card-h">
          <div class="card-title">
            {{ t('optimize.effect') }}<InfoTip :text="t('optimize.tips.effect')" />
          </div>
          <span
            v-if="current"
            class="badge"
            :class="
              current.status === 'ready'
                ? 'b-green'
                : current.status === 'stale'
                  ? 'b-yellow'
                  : 'b-gray'
            "
            >{{ t(`optimize.status.${current.status}`) }}</span
          >
        </div>
        <div v-if="ready && current" class="card-b">
          <table class="tbl cmp">
            <thead>
              <tr>
                <th></th>
                <th class="num">
                  {{ t('optimize.colCurrent') }}<InfoTip :text="t('optimize.tips.current')" />
                </th>
                <th class="num mut">
                  {{ t('optimize.colEqual') }}<InfoTip :text="t('optimize.tips.equal')" />
                </th>
                <th class="num">
                  {{ t('optimize.colProposed')
                  }}<InfoTip :text="t('optimize.tips.proposed')" align="right" />
                </th>
              </tr>
            </thead>
            <tbody>
              <tr>
                <td class="mut">
                  {{ t('optimize.expReturn') }}<InfoTip :text="t('optimize.tips.expReturn')" />
                </td>
                <td class="num">
                  {{ fmtPercent(current.metrics.expected_return_current_pct, 1) }}
                </td>
                <td class="num mut">
                  {{ fmtPercent(current.metrics.expected_return_equal_pct, 1) }}
                </td>
                <td class="num">
                  <b
                    :class="
                      better(
                        current.metrics.expected_return_target_pct,
                        current.metrics.expected_return_current_pct,
                      )
                    "
                    >{{ fmtPercent(current.metrics.expected_return_target_pct, 1) }}</b
                  ><InfoTip
                    v-if="
                      better(
                        current.metrics.expected_return_target_pct,
                        current.metrics.expected_return_current_pct,
                      ) === 'down'
                    "
                    align="right"
                    :title="t('optimize.tips.lowerReturnTitle')"
                    :text="
                      t('optimize.tips.lowerReturn', {
                        cap: fmtPercent(maxWeightPct, 0),
                        gain: fmtPp(
                          (current.metrics.expected_return_target_pct ?? 0) -
                            (current.metrics.expected_return_equal_pct ?? 0),
                        ),
                      })
                    "
                  />
                </td>
              </tr>
              <tr>
                <td class="mut">
                  {{ t('optimize.volatility') }}<InfoTip :text="t('optimize.tips.volatility')" />
                </td>
                <td class="num">{{ fmtPercent(current.metrics.volatility_current_pct, 1) }}</td>
                <td class="num mut">{{ fmtPercent(current.metrics.volatility_equal_pct, 1) }}</td>
                <td class="num">
                  <b
                    :class="
                      better(
                        current.metrics.volatility_current_pct,
                        current.metrics.volatility_target_pct,
                      )
                    "
                    >{{ fmtPercent(current.metrics.volatility_target_pct, 1) }}</b
                  >
                </td>
              </tr>
              <tr>
                <td class="mut">
                  {{ t('optimize.rpr') }}<InfoTip :text="t('optimize.tips.rpr')" />
                </td>
                <td class="num">{{ fmtNumber(current.metrics.return_per_risk_current, 2) }}</td>
                <td class="num mut">{{ fmtNumber(current.metrics.return_per_risk_equal, 2) }}</td>
                <td class="num">
                  <b
                    :class="
                      better(
                        current.metrics.return_per_risk_target,
                        current.metrics.return_per_risk_current,
                      )
                    "
                    >{{ fmtNumber(current.metrics.return_per_risk_target, 2) }}</b
                  >
                </td>
              </tr>
            </tbody>
          </table>
          <div class="row-sb sm mt8">
            <span class="mut"
              >{{ t('optimize.activeVsCurrent')
              }}<InfoTip :text="t('optimize.tips.activeVsCurrent')"
            /></span>
            <b>{{ fmtPercent(current.metrics.active_share_vs_current_pct, 1) }}</b>
          </div>
          <div class="row-sb sm mt4">
            <span class="mut"
              >{{ t('optimize.activeShare') }}<InfoTip :text="t('optimize.tips.activeShare')"
            /></span>
            <b>{{ fmtPercent(current.metrics.active_share_pct, 1) }}</b>
          </div>
          <div v-if="(current.metrics.cash_target_pct ?? 0) >= 0.1" class="row-sb sm mt4">
            <span class="mut"
              >{{ t('optimize.unallocated') }}<InfoTip :text="t('optimize.tips.unallocated')"
            /></span>
            <b>{{ fmtPercent(current.metrics.cash_target_pct, 1) }}</b>
          </div>
          <div class="xs mut mt8">
            {{ t('optimize.viewsUsed') }}: {{ current.metrics.views_used }} ·
            {{ t('optimize.profileV', { v: current.profile_version_number }) }} ·
            {{ t('optimize.asOf', { date: fmtDate(current.as_of) })
            }}<InfoTip :text="t('optimize.tips.model')" />
          </div>
          <div v-if="current.constraints.violations?.length" class="alert warn mt8">
            <div class="sm">
              <b>{{ t('optimize.violations') }}</b>
              <div v-for="(x, i) in current.constraints.violations" :key="i">
                {{ violationText(x) }}
              </div>
            </div>
          </div>
          <div v-if="current.status === 'stale'" class="alert warn mt8">
            <div class="sm">{{ t('optimize.staleNote') }}</div>
          </div>
          <div v-if="current.is_active" class="badge b-azure mt8">
            {{ t('optimize.activeBadge') }}
          </div>
          <div v-else-if="current.status === 'ready'" class="sm mut mt12">
            {{ t('optimize.reviewNote') }}
          </div>
        </div>
        <div v-else class="card-b sm mut">
          {{ current ? t('optimize.computingNote') : t('optimize.pressCompute') }}
        </div>
      </div>
    </div>

    <div class="card">
      <div class="card-h">
        <div class="card-title">{{ t('optimize.weights') }}</div>
        <span class="xs mut">{{ t('optimize.weightsHint') }}</span>
      </div>
      <div v-if="ready && current" class="alert" style="margin: 12px 16px 0">
        <IconInfoCircle class="ic" :size="18" style="flex: none; color: var(--blue)" />
        <div class="sm">
          <b>{{ t('optimize.rebalanceNoteTitle') }}</b>
          {{
            t('optimize.rebalanceNote', {
              invested: fmtMoney(current.metrics.invested_value ?? 0),
              cash: fmtMoney(current.metrics.cash_value ?? 0),
            })
          }}
        </div>
      </div>
      <div style="overflow-x: auto">
        <table class="tbl wtbl">
          <thead>
            <tr>
              <th>{{ t('optimize.asset') }}</th>
              <th>{{ t('optimize.view') }}</th>
              <th class="num">{{ t('optimize.now') }}</th>
              <th class="num">{{ t('optimize.proposed') }}</th>
              <th class="num">{{ t('optimize.deltaNow') }}</th>
              <th>{{ t('optimize.action') }}</th>
              <th class="num">{{ t('optimize.signalEffect') }}</th>
            </tr>
          </thead>
          <tbody>
            <template v-for="r in current?.reasons ?? []" :key="r.ticker">
              <tr
                class="rowlink"
                :class="{ changed: isChanged(r) }"
                @click="toggle(r.ticker, r.view_id)"
              >
                <td>
                  <span class="tick"
                    >{{ r.ticker
                    }}<small>{{ t(`optimize.labels.${r.status ?? 'no_view'}`) }}</small></span
                  >
                </td>
                <td class="nowrap">
                  <ViewBadge
                    v-if="r.view_bps !== undefined"
                    :view-bps="r.view_bps"
                    :confidence="r.confidence"
                    :title="r.filing_type ? `${r.filing_type}, ${fmtDate(r.filing_date)}` : ''"
                  /><span v-else class="mut sm">—</span>
                </td>
                <td class="num nowrap" :class="{ mut: !isChanged(r) }">
                  {{ fmtPercent(r.base, 1) }}
                </td>
                <td class="num nowrap">
                  <b v-if="isChanged(r)">{{ fmtPercent(r.target, 1) }}</b
                  ><span v-else class="mut">{{ fmtPercent(r.target, 1) }}</span>
                </td>
                <td class="num nowrap">
                  <span v-if="isChanged(r)" class="trend" :class="dCls(deltaNow(r))">{{
                    fmtPp(deltaNow(r))
                  }}</span
                  ><span v-else class="xs mut">{{ t('optimize.unchanged') }}</span>
                </td>
                <td class="nowrap">
                  <span v-if="r.action === 'sell'" class="pill sell"
                    >{{ t('optimize.sell') }} · {{ fmtMoney(-(r.trade_amount ?? 0), 0) }}</span
                  ><span v-else-if="r.action === 'buy'" class="pill buy"
                    >{{ t('optimize.buy') }} · {{ fmtMoney(r.trade_amount ?? 0, 0) }}</span
                  ><span v-else class="pill hold">{{ t('optimize.hold') }}</span>
                </td>
                <td class="num nowrap">
                  <span
                    v-if="Math.abs(r.delta_pp) >= 0.05"
                    class="trend"
                    :class="dCls(r.delta_pp)"
                    >{{ fmtPp(r.delta_pp) }}</span
                  ><span v-else class="xs mut">—</span>
                  <small class="mut xs" style="display: block"
                    >{{ t('optimize.vsEqual') }} {{ fmtPercent(r.equal, 1) }}</small
                  >
                </td>
              </tr>
              <tr v-if="expanded === r.ticker">
                <td colspan="7" style="background: #f8fafc">
                  <div class="sm">
                    <b>{{ t('optimize.chain') }}</b> {{ t('optimize.share') }}
                    {{ fmtPercent(r.target, 1) }} ← {{ t('optimize.viewWord') }}
                    {{
                      r.view_bps !== undefined
                        ? `${fmtBps(r.view_bps)} (${t('common.confidence')}: ${t(`common.${r.confidence}`)})`
                        : t('optimize.absent')
                    }}<span v-if="r.multiplier">
                      ← {{ t('optimize.multiplier') }} ×{{ fmtNumber(r.multiplier, 2) }}</span
                    ><span v-if="r.filing_type">
                      ←
                      {{
                        t('optimize.quotesFrom', {
                          form: r.filing_type,
                          date: fmtDate(r.filing_date),
                        })
                      }}</span
                    >
                  </div>
                  <template v-if="r.view_id && viewDetails[r.view_id]"
                    ><div class="sm mt8">{{ viewDetails[r.view_id].reasoning }}</div>
                    <EvidenceQuote
                      v-for="e in viewDetails[r.view_id].evidence"
                      :key="e.position"
                      :evidence="e"
                      :edgar-url="viewDetails[r.view_id].edgar_url"
                  /></template>
                  <div v-else-if="r.view_id" class="xs mut mt8">{{ t('optimize.loading') }}</div>
                </td>
              </tr>
            </template>
            <tr v-if="current?.reasons.length && unallocated >= 0.1" class="cash-row">
              <td>
                <span class="tick"
                  >{{ t('optimize.unallocated')
                  }}<small>{{ t('optimize.unallocatedWhy') }}</small></span
                >
              </td>
              <td><span class="mut sm">—</span></td>
              <td class="num">{{ fmtPercent(0, 1) }}</td>
              <td class="num">
                <b>{{ fmtPercent(unallocated, 1) }}</b>
              </td>
              <td class="num">
                <span class="trend up">{{ fmtPp(unallocated) }}</span>
              </td>
              <td>
                <span class="pill hold">{{ t('optimize.staysCash') }}</span>
              </td>
              <td class="num mut xs">—</td>
            </tr>
            <tr v-if="!current?.reasons.length">
              <td colspan="7">
                <div class="empty">{{ t('optimize.pressCompute') }}</div>
              </td>
            </tr>
          </tbody>
        </table>
      </div>
      <div v-if="ready && current && !current.is_active" class="card-f">
        <div class="sm">
          <b v-if="changes.count">{{
            t('optimize.changesSummary', { n: changes.count, total: changes.total })
          }}</b
          ><b v-else>{{ t('optimize.noChanges') }}</b>
          <span v-if="changes.up" class="mut">
            · {{ t('optimize.largestUp') }} <b class="up">{{ changes.up.ticker }}</b>
            {{ fmtPercent(changes.up.base, 1) }} → {{ fmtPercent(changes.up.target, 1) }} ({{
              fmtPp(deltaNow(changes.up))
            }})</span
          ><span v-if="changes.down" class="mut">
            · {{ t('optimize.largestDown') }} <b class="down">{{ changes.down.ticker }}</b>
            {{ fmtPercent(changes.down.base, 1) }} → {{ fmtPercent(changes.down.target, 1) }} ({{
              fmtPp(deltaNow(changes.down))
            }})</span
          >
        </div>
        <div class="sm mt4">
          <span v-if="trades.sells" class="pill sell">{{
            t('optimize.sellsSummary', { n: trades.sells, total: fmtMoney(trades.sellTotal, 0) })
          }}</span>
          <span v-if="trades.buys" class="pill buy" :class="{ ml8: trades.sells }">{{
            t('optimize.buysSummary', { n: trades.buys, total: fmtMoney(trades.buyTotal, 0) })
          }}</span>
          <span class="mut" style="margin-left: 8px"
            >{{ t('optimize.turnover') }} {{ fmtPercent(trades.turnover, 1) }} ·
            {{ t('optimize.tradesNote') }}</span
          >
        </div>
        <div v-if="current.status === 'ready'" class="row mt12">
          <button
            type="button"
            class="btn btn-primary"
            :disabled="current.constraints.feasible === false"
            @click="accept"
          >
            {{ t('optimize.apply') }}
          </button>
          <button type="button" class="btn" @click="reject">{{ t('optimize.reject') }}</button>
          <button type="button" class="lnk" @click="compute">{{ t('optimize.recompute') }}</button>
        </div>
        <div v-else class="sm mut mt8">{{ t('optimize.staleNote') }}</div>
      </div>
      <div v-else class="card-f">{{ t('optimize.weightsFooter') }}</div>
    </div>
  </div>

  <div class="card mt16">
    <div class="card-h">
      <div class="card-title">{{ t('optimize.signals') }}</div>
    </div>
    <div class="card-b grid g-3">
      <div v-for="s in heldSignals" :key="s.id" class="card">
        <div class="card-b">
          <div class="row-sb">
            <RouterLink :to="{ name: 'company', params: { ticker: s.ticker } }"
              ><b>{{ s.ticker }}</b></RouterLink
            ><span><ViewBadge :view-bps="s.view_bps" :confidence="s.confidence" /></span>
          </div>
          <div class="xs mut mt4">
            {{ t('common.source') }}: {{ s.filing_type }} {{ fmtDate(s.filing_date) }} ·
            {{ t('optimize.quotesVerified') }} {{ s.grounding.grounded ?? 0 }}/{{
              s.grounding.total_quotes ?? 0
            }}
          </div>
        </div>
      </div>
      <div v-if="!heldSignals.length" class="empty">{{ t('common.noData') }}</div>
    </div>
  </div>

  <div class="card mt16">
    <div class="card-h">
      <div class="card-title">{{ t('optimize.candidates') }}</div>
      <span class="xs mut">{{ t('optimize.candidatesHint') }}</span>
    </div>
    <div style="overflow-x: auto">
      <table class="tbl">
        <thead>
          <tr>
            <th>{{ t('optimize.company') }}</th>
            <th>{{ t('optimize.signal') }}</th>
            <th></th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="s in candidates" :key="s.id">
            <td>
              <span class="tick"
                ><RouterLink :to="{ name: 'company', params: { ticker: s.ticker } }">{{
                  s.ticker
                }}</RouterLink></span
              >
            </td>
            <td>
              <ViewBadge :view-bps="s.view_bps" :confidence="s.confidence" />
              <div class="xs mut mt4">{{ s.filing_type }} · {{ fmtDate(s.filing_date) }}</div>
            </td>
            <td>
              <button
                type="button"
                class="btn btn-sm"
                :class="{ 'btn-added': ui.screenerSelection.has(s.ticker) }"
                :aria-pressed="ui.screenerSelection.has(s.ticker)"
                :title="ui.screenerSelection.has(s.ticker) ? t('optimize.removeFromSelection') : ''"
                @click="ui.toggleSelection(s.ticker)"
              >
                {{
                  ui.screenerSelection.has(s.ticker)
                    ? t('optimize.added')
                    : t('optimize.addToSelection')
                }}
              </button>
            </td>
          </tr>
          <tr v-if="!candidates.length">
            <td colspan="3">
              <div class="empty">{{ t('optimize.noCandidates') }}</div>
            </td>
          </tr>
        </tbody>
      </table>
    </div>
    <div class="card-f">{{ t('optimize.candidatesFooter') }}</div>
  </div>
</template>
