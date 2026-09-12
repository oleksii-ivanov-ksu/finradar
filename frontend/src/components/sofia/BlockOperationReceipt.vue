<script setup lang="ts">
import { useI18n } from 'vue-i18n'

import type { OperationReceiptBlock } from '@/api/assistant'
import { fmtDate, fmtMoney, fmtNumber } from '@/utils/format'

defineProps<{ block: OperationReceiptBlock }>()
const { t } = useI18n()
const kindCls = (k: string) =>
  k === 'sell' || k === 'withdrawal' || k === 'fee'
    ? 'sell'
    : k === 'buy' || k === 'deposit' || k === 'dividend'
      ? 'buy'
      : 'hold'
</script>

<template>
  <div class="card mt8 sofia-card">
    <div class="card-h">
      <div class="card-title">{{ t('sofia.blocks.receipt.title') }}</div>
      <span class="pill" :class="kindCls(block.data.kind)"
        >{{ t(`operations.kinds.${block.data.kind}`)
        }}<template v-if="block.data.ticker"> · {{ block.data.ticker }}</template></span
      >
    </div>
    <div class="card-b sm">
      <div v-if="block.data.quantity != null" class="row-sb">
        <span class="mut">{{ t('sofia.params.quantity') }}</span
        ><b>{{ fmtNumber(block.data.quantity, 4) }} × {{ fmtMoney(block.data.price, 2) }}</b>
      </div>
      <div class="row-sb mt4">
        <span class="mut">{{ t('sofia.params.amount') }}</span
        ><b>{{ fmtMoney(block.data.amount, 2) }}</b>
      </div>
      <div v-if="block.data.fee" class="row-sb mt4">
        <span class="mut">{{ t('sofia.params.fee') }}</span
        ><b>{{ fmtMoney(block.data.fee, 2) }}</b>
      </div>
      <div class="row-sb mt4">
        <span class="mut">{{ t('sofia.blocks.receipt.cash') }}</span
        ><b>{{ fmtMoney(block.data.cash_before, 2) }} → {{ fmtMoney(block.data.cash_after, 2) }}</b>
      </div>
      <div v-if="block.data.position_after" class="row-sb mt4">
        <span class="mut">{{ t('sofia.blocks.receipt.position') }}</span
        ><b>{{ fmtNumber(block.data.position_after.quantity, 4) }}</b>
      </div>
      <div class="xs mut mt8">
        {{ fmtDate(block.data.executed_at) }} · {{ t('sofia.blocks.receipt.demo') }}
      </div>
      <div v-for="(s, i) in block.data.side_effects" :key="i" class="xs mut mt4">
        {{ t(`sofia.notices.${s.code}`) }}
      </div>
    </div>
  </div>
</template>
