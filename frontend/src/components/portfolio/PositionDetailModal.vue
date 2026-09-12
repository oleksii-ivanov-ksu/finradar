<script setup lang="ts">
import { IconExternalLink } from '@tabler/icons-vue'
import { computed, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'

import { analysisApi } from '@/api/analysis'
import { errorMessage } from '@/api/errors'
import type { InvestmentViewDetail, ProposalReason } from '@/api/types'
import AppModal from '@/components/AppModal.vue'
import EvidenceQuote from '@/components/EvidenceQuote.vue'
import ViewBadge from '@/components/ViewBadge.vue'
import { fmtBps, fmtDate, fmtMoney, fmtNumber, fmtPercent, fmtPp } from '@/utils/format'

/**
 * One position of a proposal: what the plan does with it and why — the filing signal, the
 * model's reasoning and the verbatim quotes (share ← view ← facts ← quotes). Loaded by view
 * ID; fixed-width modal with its own scroll so long reports never stretch the table.
 */
const props = defineProps<{ row: ProposalReason | null; open: boolean }>()
const emit = defineEmits<{ close: [] }>()
const { t } = useI18n()
const detail = ref<InvestmentViewDetail | null>(null)
const loading = ref(false)
const error = ref<string | null>(null)
const cache = new Map<string, InvestmentViewDetail>()

watch(
  () => [props.open, props.row?.view_id] as const,
  async ([open, viewId]) => {
    detail.value = null
    error.value = null
    if (!open || !viewId) return
    const cached = cache.get(viewId)
    if (cached) {
      detail.value = cached
      return
    }
    loading.value = true
    try {
      const d = await analysisApi.view(viewId)
      cache.set(viewId, d)
      detail.value = d
    } catch (e) {
      error.value = errorMessage(e)
    } finally {
      loading.value = false
    }
  },
  { immediate: true },
)
const delta = computed(() => (props.row ? props.row.target - props.row.base : 0))
const dCls = (d: number) => (Math.abs(d) < 0.05 ? 'flat' : d > 0 ? 'up' : 'down')
const grounded = computed(() => detail.value?.grounding ?? {})
</script>

<template>
  <AppModal
    :title="row ? `${row.ticker} · ${t('optimize.detail.title')}` : ''"
    :open="open"
    wide
    @close="emit('close')"
  >
    <template v-if="row">
      <div class="grid g-4 detail-kpis">
        <div>
          <div class="subheader">{{ t('optimize.now') }}</div>
          <b>{{ fmtPercent(row.base, 1) }}</b>
        </div>
        <div>
          <div class="subheader">{{ t('optimize.proposed') }}</div>
          <b>{{ fmtPercent(row.target, 1) }}</b>
          <small class="trend" :class="dCls(delta)" style="margin-left: 6px">{{
            fmtPp(delta)
          }}</small>
        </div>
        <div>
          <div class="subheader">{{ t('optimize.action') }}</div>
          <span v-if="row.action === 'sell'" class="pill sell"
            >{{ t('optimize.sell') }} · {{ fmtMoney(-(row.trade_amount ?? 0), 0) }}</span
          >
          <span v-else-if="row.action === 'buy'" class="pill buy"
            >{{ t('optimize.buy') }} · {{ fmtMoney(row.trade_amount ?? 0, 0) }}</span
          >
          <span v-else class="pill hold">{{ t('optimize.hold') }}</span>
        </div>
        <div>
          <div class="subheader">{{ t('optimize.detail.status') }}</div>
          <b>{{ t(`optimize.labels.${row.status ?? 'no_view'}`) }}</b>
          <small v-if="row.multiplier" class="mut" style="display: block"
            >{{ t('optimize.multiplier') }} ×{{ fmtNumber(row.multiplier, 2) }}</small
          >
        </div>
      </div>

      <div class="alert mt12">
        <div class="sm">
          <b>{{ t('optimize.chain') }}</b> {{ t('optimize.share') }}
          {{ fmtPercent(row.target, 1) }} ←
          {{ t('optimize.viewWord') }}
          {{
            row.view_bps !== undefined
              ? `${fmtBps(row.view_bps)} (${t('common.confidence')}: ${t(`common.${row.confidence}`)})`
              : t('optimize.absent')
          }}<span v-if="row.filing_type">
            ←
            {{
              t('optimize.quotesFrom', { form: row.filing_type, date: fmtDate(row.filing_date) })
            }}</span
          >
        </div>
      </div>

      <div v-if="!row.view_id" class="empty mt12">{{ t('optimize.detail.noView') }}</div>
      <div v-else-if="loading" class="mut sm mt12" aria-busy="true">{{ t('common.loading') }}</div>
      <div v-else-if="error" class="alert warn mt12">
        <div class="sm">{{ error }}</div>
      </div>
      <template v-else-if="detail">
        <div class="card mt12">
          <div class="card-h">
            <div class="card-title">
              {{
                t('optimize.detail.report', {
                  form: detail.filing_type,
                  date: fmtDate(detail.filing_date),
                })
              }}
            </div>
            <ViewBadge :view-bps="detail.view_bps" :confidence="detail.confidence" />
          </div>
          <div class="card-b">
            <div class="row xs mut" style="gap: 14px; flex-wrap: wrap">
              <span>{{ t('optimize.detail.period', { p: detail.fiscal_period || '—' }) }}</span>
              <span>{{ t('optimize.detail.viewDate', { d: fmtDate(detail.view_date) }) }}</span>
              <span v-if="grounded.total_quotes != null">{{
                t('optimize.detail.grounding', {
                  g: grounded.grounded ?? 0,
                  n: grounded.total_quotes,
                })
              }}</span>
              <span>{{
                t('optimize.detail.model', { m: detail.model || detail.architecture_id })
              }}</span>
            </div>
            <div class="subheader mt8">{{ t('optimize.detail.reasoning') }}</div>
            <p class="sm">{{ detail.reasoning }}</p>
            <div class="subheader mt8">
              {{ t('optimize.detail.quotes', { n: detail.evidence.length }) }}
            </div>
            <div v-if="!detail.evidence.length" class="xs mut">
              {{ t('optimize.detail.noQuotes') }}
            </div>
            <EvidenceQuote
              v-for="e in detail.evidence"
              :key="e.position"
              :evidence="e"
              :edgar-url="detail.edgar_url"
            />
          </div>
          <div class="card-f xs mut">{{ t('optimize.detail.footer') }}</div>
        </div>
      </template>
    </template>
    <template #footer>
      <RouterLink
        v-if="row"
        class="btn"
        :to="{ name: 'company', params: { ticker: row.ticker } }"
        @click="emit('close')"
      >
        <IconExternalLink class="ic sm" :size="16" />{{ t('optimize.detail.openCompany') }}
      </RouterLink>
      <button type="button" class="btn btn-primary" @click="emit('close')">
        {{ t('common.close') }}
      </button>
    </template>
  </AppModal>
</template>
