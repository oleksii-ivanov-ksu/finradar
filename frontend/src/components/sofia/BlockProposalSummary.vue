<script setup lang="ts">
import { useI18n } from 'vue-i18n'

import type { ProposalSummaryBlock } from '@/api/assistant'
import { fmtDate, fmtMoney, fmtPercent } from '@/utils/format'

defineProps<{ block: ProposalSummaryBlock }>()
const { t, locale } = useI18n()
const statusCls = (s: string) =>
  s === 'ready' ? 'b-green' : s === 'stale' ? 'b-yellow' : s === 'failed' ? 'b-red' : 'b-gray'
const violationText = (x: { code: string; subject: string; message: string }) =>
  locale.value === 'uk' ? t(`optimize.violationCodes.${x.code}`, { subject: x.subject }) : x.message
</script>

<template>
  <div class="card mt8 sofia-card">
    <div class="card-h">
      <div class="card-title">{{ t('sofia.blocks.proposal.title') }}</div>
      <span class="badge" :class="statusCls(block.data.status)">{{
        t(`optimize.status.${block.data.status}`)
      }}</span>
    </div>
    <div class="card-b sm">
      <div class="row-sb">
        <span class="mut">{{ t('optimize.tilt') }}</span>
        <b>{{ block.data.tilt_label ? t(`optimize.tiltWords.${block.data.tilt_label}`) : '—' }}</b>
      </div>
      <div class="row-sb mt4">
        <span class="mut">{{ t('optimize.asOf', { date: fmtDate(block.data.as_of) }) }}</span>
        <span class="xs mut"
          >{{ t('optimize.viewsUsed') }}: {{ block.data.views_used ?? '—' }}</span
        >
      </div>
      <div v-if="block.data.dropped.length || block.data.added.length" class="row-sb mt4">
        <span v-if="block.data.dropped.length" class="mut"
          >{{ t('sofia.params.drop') }}:
          <b class="down">{{ block.data.dropped.join(', ') }}</b></span
        >
        <span v-if="block.data.added.length" class="mut"
          >{{ t('sofia.params.add') }}: <b class="up">{{ block.data.added.join(', ') }}</b></span
        >
      </div>
      <div v-if="block.data.status === 'ready' || block.data.status === 'stale'" class="mt8">
        <span v-if="block.data.counts.sell" class="pill sell">{{
          t('optimize.sellsSummary', {
            n: block.data.counts.sell,
            total: fmtMoney(block.data.sell_total ?? 0, 0),
          })
        }}</span>
        <span
          v-if="block.data.counts.buy"
          class="pill buy"
          :class="{ ml8: block.data.counts.sell }"
          >{{
            t('optimize.buysSummary', {
              n: block.data.counts.buy,
              total: fmtMoney(block.data.buy_total ?? 0, 0),
            })
          }}</span
        >
        <span v-if="!block.data.counts.sell && !block.data.counts.buy" class="pill hold">{{
          t('optimize.noChanges')
        }}</span>
        <div class="xs mut mt4">
          {{ t('optimize.turnover') }} {{ fmtPercent(block.data.turnover_pct, 1) }} ·
          {{ t('optimize.tradesNote') }}
        </div>
      </div>
      <div v-if="block.data.constraints.violations?.length" class="alert warn mt8">
        <div class="sm">
          <b>{{ t('optimize.violations') }}</b>
          <div v-for="(x, i) in block.data.constraints.violations" :key="i">
            {{ violationText(x) }}
          </div>
        </div>
      </div>
      <div v-if="block.data.error" class="alert warn mt8">
        <div class="sm">{{ block.data.error }}</div>
      </div>
      <div v-if="block.data.is_active" class="badge b-azure mt8">
        {{ t('optimize.activeBadge') }}
      </div>
      <div v-else-if="block.data.decided" class="badge b-gray mt8">
        {{ t(`sofia.blocks.proposal.decided.${block.data.decided}`) }}
      </div>
    </div>
  </div>
</template>
