<script setup lang="ts">
import { useI18n } from 'vue-i18n'

import type { ProfileCardBlock } from '@/api/assistant'
import { fmtNumber, fmtPercent } from '@/utils/format'

defineProps<{ block: ProfileCardBlock }>()
const { t } = useI18n()
</script>

<template>
  <div class="card mt8 sofia-card">
    <div class="card-h">
      <div class="card-title">{{ t('sofia.blocks.profile.title') }}</div>
      <span class="badge b-azure">{{ block.data.label }} · v{{ block.data.version }}</span>
    </div>
    <div class="card-b sm">
      <div v-if="block.data.scores" class="row-sb">
        <span class="mut">{{ t('sofia.blocks.profile.scores') }}</span
        ><b
          >{{ block.data.scores.knowledge }} · {{ block.data.scores.capacity }} ·
          {{ block.data.scores.tolerance }}</b
        >
      </div>
      <div class="row-sb" :class="{ mt4: block.data.scores }">
        <span class="mut">{{ t('sofia.blocks.profile.cap') }}</span
        ><b>{{ fmtPercent(block.data.max_position_weight_pct, 0) }}</b>
      </div>
      <div v-if="block.data.max_sector_weight_pct != null" class="row-sb mt4">
        <span class="mut">{{ t('sofia.blocks.profile.sectorCap') }}</span
        ><b>{{ fmtPercent(block.data.max_sector_weight_pct, 0) }}</b>
      </div>
      <div v-if="block.data.comfort_range_pct" class="row-sb mt4">
        <span class="mut">{{ t('sofia.blocks.profile.range') }}</span
        ><b
          >{{ fmtPercent(block.data.comfort_range_pct[0], 0, true) }} …
          {{ fmtPercent(block.data.comfort_range_pct[1], 0, true) }}</b
        >
      </div>
      <div class="row-sb mt4">
        <span class="mut">{{ t('sofia.blocks.profile.sigma') }}</span
        ><b>σ ×{{ fmtNumber(block.data.sigma_scale, 1) }}</b>
      </div>
      <div class="row-sb mt4">
        <span class="mut">{{ t('sofia.blocks.profile.horizon') }}</span
        ><b
          >{{ block.data.horizon_years }} {{ t('sofia.blocks.profile.years') }} ·
          {{ block.data.covariance_window_months }} {{ t('sofia.blocks.profile.months') }}</b
        >
      </div>
      <div class="row-sb mt4">
        <span class="mut">{{ t('optimize.excluded') }}</span
        ><b>{{ block.data.excluded_sectors.join(', ') || t('optimize.none') }}</b>
      </div>
      <div v-if="block.data.excluded_tickers.length" class="row-sb mt4">
        <span class="mut">{{ t('sofia.blocks.profile.excludedTickers') }}</span
        ><b>{{ block.data.excluded_tickers.join(', ') }}</b>
      </div>
    </div>
  </div>
</template>
