<script setup lang="ts">
import { useI18n } from 'vue-i18n'

import type { MetricsCompareBlock } from '@/api/assistant'
import MetricsCompareTable from '@/components/portfolio/MetricsCompareTable.vue'
import { fmtPercent } from '@/utils/format'

defineProps<{ block: MetricsCompareBlock }>()
const { t } = useI18n()
</script>

<template>
  <div class="card mt8 sofia-card">
    <div class="card-h">
      <div class="card-title">{{ t('optimize.effect') }}</div>
    </div>
    <div class="card-b">
      <MetricsCompareTable :rows="block.data.rows" :cap-pct="block.data.cap_pct" :tips="false" />
      <div class="row-sb sm mt8">
        <span class="mut">{{ t('optimize.activeVsCurrent') }}</span>
        <b>{{ fmtPercent(block.data.active_share_vs_current_pct, 1) }}</b>
      </div>
      <div v-if="(block.data.cash_target_pct ?? 0) >= 0.1" class="row-sb sm mt4">
        <span class="mut">{{ t('optimize.unallocated') }}</span>
        <b>{{ fmtPercent(block.data.cash_target_pct, 1) }}</b>
      </div>
      <div v-for="(n, i) in block.data.notes" :key="i" class="xs mut mt4">
        {{
          t(`sofia.notices.${n.code}`, {
            tickers: (n.params.tickers as string[]).join(', '),
            cap: fmtPercent(n.params.cap_pct as number, 0),
          })
        }}
      </div>
      <div class="xs mut mt8">{{ t(`sofia.blocks.metrics.${block.data.basis_code}`) }}</div>
    </div>
  </div>
</template>
