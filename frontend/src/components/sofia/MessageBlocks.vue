<script setup lang="ts">
import type { Component } from 'vue'

import type { Block } from '@/api/assistant'
import BlockChart from '@/components/sofia/BlockChart.vue'
import BlockCitations from '@/components/sofia/BlockCitations.vue'
import BlockCompanyCompare from '@/components/sofia/BlockCompanyCompare.vue'
import BlockFilingQuotes from '@/components/sofia/BlockFilingQuotes.vue'
import BlockFundamentals from '@/components/sofia/BlockFundamentals.vue'
import BlockPerformance from '@/components/sofia/BlockPerformance.vue'
import BlockValuation from '@/components/sofia/BlockValuation.vue'
import BlockLink from '@/components/sofia/BlockLink.vue'
import BlockMetricsCompare from '@/components/sofia/BlockMetricsCompare.vue'
import BlockNotice from '@/components/sofia/BlockNotice.vue'
import BlockOperationReceipt from '@/components/sofia/BlockOperationReceipt.vue'
import BlockPendingAction from '@/components/sofia/BlockPendingAction.vue'
import BlockPositionList from '@/components/sofia/BlockPositionList.vue'
import BlockProfileCard from '@/components/sofia/BlockProfileCard.vue'
import BlockProposalSummary from '@/components/sofia/BlockProposalSummary.vue'
import BlockQuickReplies from '@/components/sofia/BlockQuickReplies.vue'
import BlockText from '@/components/sofia/BlockText.vue'
import BlockWeightsTable from '@/components/sofia/BlockWeightsTable.vue'

/** Renders a message's ordered block list; unknown block types are skipped, never crash. */
defineProps<{ blocks: Block[]; busy?: boolean }>()
const emit = defineEmits<{
  send: [text: string]
  confirm: [actionId: string, argsHash: string, ack: boolean]
  cancel: [actionId: string]
}>()
const MAP: Record<string, Component> = {
  text: BlockText,
  citations: BlockCitations,
  proposal_summary: BlockProposalSummary,
  weights_table: BlockWeightsTable,
  metrics_compare: BlockMetricsCompare,
  position_list: BlockPositionList,
  profile_card: BlockProfileCard,
  operation_receipt: BlockOperationReceipt,
  pending_action: BlockPendingAction,
  chart: BlockChart,
  link: BlockLink,
  notice: BlockNotice,
  quick_replies: BlockQuickReplies,
  filing_quotes: BlockFilingQuotes,
  performance: BlockPerformance,
  fundamentals: BlockFundamentals,
  valuation: BlockValuation,
  company_compare: BlockCompanyCompare,
}
function known(block: Block): boolean {
  if (MAP[block.type]) return true
  console.warn('[sofia] unknown block type', block.type)
  return false
}
</script>

<template>
  <template v-for="b in blocks" :key="b.id">
    <component
      :is="MAP[b.type]"
      v-if="known(b)"
      :block="b"
      :busy="busy"
      :disabled="busy"
      @send="(text: string) => emit('send', text)"
      @confirm="(id: string, hash: string, ack: boolean) => emit('confirm', id, hash, ack)"
      @cancel="(id: string) => emit('cancel', id)"
    />
  </template>
</template>
