<script setup lang="ts">
import { computed, ref } from 'vue'
import { useI18n } from 'vue-i18n'

import { track } from '@/api/research'
import type { ProposalReason } from '@/api/types'
import PositionDetailModal from '@/components/portfolio/PositionDetailModal.vue'
import ViewBadge from '@/components/ViewBadge.vue'
import { fmtDate, fmtMoney, fmtPercent, fmtPp } from '@/utils/format'

/**
 * The "how the shares change" table shared by the Optimisation screen and Sofia's
 * `weights_table` block. Rows are the proposal's `reasons`; clicking a row opens the
 * position modal with the explanation chain (share ← view ← quotes) loaded by view ID.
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
const selected = ref<ProposalReason | null>(null)
const showAll = ref(false)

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

function toggle(r: ProposalReason) {
  if (!props.expandable) return
  selected.value = r
  track('evidence.opened', { ticker: r.ticker, view_id: r.view_id ?? null, place: props.place })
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
          <tr :class="{ changed: isChanged(r), rowlink: expandable }" @click="toggle(r)">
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
  <PositionDetailModal
    v-if="expandable"
    :row="selected"
    :open="!!selected"
    @close="selected = null"
  />
</template>
