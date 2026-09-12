<script setup lang="ts">
import { computed, ref } from 'vue'
import { useI18n } from 'vue-i18n'

import { analysisApi } from '@/api/analysis'
import { track } from '@/api/research'
import type { InvestmentViewDetail, ProposalReason } from '@/api/types'
import EvidenceQuote from '@/components/EvidenceQuote.vue'
import ViewBadge from '@/components/ViewBadge.vue'
import { fmtBps, fmtDate, fmtMoney, fmtNumber, fmtPercent, fmtPp } from '@/utils/format'

/**
 * The "how the shares change" table shared by the Optimisation screen and Sofia's
 * `weights_table` block. Rows are the proposal's `reasons`; a row expands into the
 * explanation chain (share ← view ← quotes) loaded by view ID.
 */
const props = withDefaults(
  defineProps<{
    rows: ProposalReason[]
    unallocatedPct?: number
    cashNowPct?: number
    expandable?: boolean
    /** Chat mode: only the rows that change, sorted by |Δ|, with a "show all" toggle. */
    compact?: boolean
    compactLimit?: number
    place?: string
    emptyText?: string
  }>(),
  {
    unallocatedPct: 0,
    cashNowPct: 0,
    expandable: true,
    compact: false,
    compactLimit: 6,
    place: 'optimize',
  },
)
const { t } = useI18n()
const expanded = ref<string | null>(null)
const showAll = ref(false)
const viewDetails = ref<Record<string, InvestmentViewDetail>>({})

const dCls = (d: number) => (Math.abs(d) < 0.05 ? 'flat' : d > 0 ? 'up' : 'down')
/** Change of each position against its current weight (pp); |Δ| < 0.1 pp counts as unchanged. */
const deltaNow = (r: ProposalReason) => r.target - r.base
const isChanged = (r: ProposalReason) => Math.abs(deltaNow(r)) >= 0.1

const visible = computed(() => {
  if (!props.compact || showAll.value) return props.rows
  return [...props.rows]
    .sort((a, b) => Math.abs(deltaNow(b)) - Math.abs(deltaNow(a)))
    .slice(0, props.compactLimit)
})
const hidden = computed(() => props.rows.length - visible.value.length)

async function toggle(r: ProposalReason) {
  if (!props.expandable) return
  expanded.value = expanded.value === r.ticker ? null : r.ticker
  if (expanded.value)
    track('evidence.opened', { ticker: r.ticker, view_id: r.view_id ?? null, place: props.place })
  if (r.view_id && !viewDetails.value[r.view_id])
    viewDetails.value[r.view_id] = await analysisApi.view(r.view_id)
}
</script>

<template>
  <div style="overflow-x: auto">
    <table class="tbl wtbl" :class="{ 'wtbl-compact': compact }">
      <caption class="visually-hidden">
        {{
          t('optimize.weights')
        }}
      </caption>
      <thead>
        <tr>
          <th>{{ t('optimize.asset') }}</th>
          <th>{{ t('optimize.view') }}</th>
          <th class="num">{{ t('optimize.now') }}</th>
          <th class="num">{{ t('optimize.proposed') }}</th>
          <th class="num">{{ t('optimize.deltaNow') }}</th>
          <th>{{ t('optimize.action') }}</th>
          <th v-if="!compact" class="num">{{ t('optimize.signalEffect') }}</th>
        </tr>
      </thead>
      <tbody>
        <template v-for="r in visible" :key="r.ticker">
          <tr
            :class="{ changed: isChanged(r), rowlink: expandable }"
            :aria-expanded="expandable ? expanded === r.ticker : undefined"
            @click="toggle(r)"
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
            <td v-if="!compact" class="num nowrap">
              <span v-if="Math.abs(r.delta_pp) >= 0.05" class="trend" :class="dCls(r.delta_pp)">{{
                fmtPp(r.delta_pp)
              }}</span
              ><span v-else class="xs mut">—</span>
              <small class="mut xs" style="display: block"
                >{{ t('optimize.vsEqual') }} {{ fmtPercent(r.equal, 1) }}</small
              >
            </td>
          </tr>
          <tr v-if="expandable && expanded === r.ticker">
            <td :colspan="compact ? 6 : 7" style="background: #f8fafc">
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
                    t('optimize.quotesFrom', { form: r.filing_type, date: fmtDate(r.filing_date) })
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
        <tr
          v-if="
            rows.length && (unallocatedPct >= 0.1 || cashNowPct >= 0.1) && (!compact || showAll)
          "
          class="cash-row"
        >
          <td>
            <span class="tick"
              >{{ t('optimize.unallocated')
              }}<small>{{ t('optimize.unallocatedWhy') }}</small></span
            >
          </td>
          <td><span class="mut sm">—</span></td>
          <td class="num">{{ fmtPercent(cashNowPct, 1) }}</td>
          <td class="num">
            <b>{{ fmtPercent(unallocatedPct, 1) }}</b>
          </td>
          <td class="num">
            <span
              class="trend"
              :class="
                unallocatedPct - cashNowPct > 0.05
                  ? 'up'
                  : unallocatedPct - cashNowPct < -0.05
                    ? 'down'
                    : 'flat'
              "
              >{{ fmtPp(unallocatedPct - cashNowPct) }}</span
            >
          </td>
          <td>
            <span class="pill hold">{{ t('optimize.staysCash') }}</span>
          </td>
          <td v-if="!compact" class="num mut xs">—</td>
        </tr>
        <tr v-if="!rows.length">
          <td :colspan="compact ? 6 : 7">
            <div class="empty">{{ emptyText ?? t('optimize.pressCompute') }}</div>
          </td>
        </tr>
      </tbody>
    </table>
    <div v-if="compact && rows.length > compactLimit" class="xs mt4">
      <button type="button" class="lnk" @click="showAll = !showAll">
        {{ showAll ? t('optimize.showChanged') : t('optimize.showAll', { n: hidden }) }}
      </button>
    </div>
  </div>
</template>
