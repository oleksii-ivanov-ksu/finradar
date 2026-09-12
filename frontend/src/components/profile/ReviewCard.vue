<script setup lang="ts">
import { computed } from 'vue'
import { useI18n } from 'vue-i18n'

import type { Answers, ProfilePreview } from '@/api/types'
import FlagList from '@/components/profile/FlagList.vue'
import RiskGauge from '@/components/profile/RiskGauge.vue'
import { fmtMoney, fmtPercent } from '@/utils/format'

/** «Ось як я вас зрозуміла»: the derived profile with the answers each field came from. */
const props = defineProps<{ preview: ProfilePreview; answers: Answers; accepted: string[] }>()
const emit = defineEmits<{ jump: [keys: string[]]; accept: [code: string] }>()
const { t, te } = useI18n()
const label = (key: string) =>
  te(`riskProfile.items.${key}`) ? t(`riskProfile.items.${key}`) : key
const pct = (v: string | number) => fmtPercent(Number(v) * 100, 0)
const rows = computed(() => {
  const p = props.preview
  const exclusions = [
    ...p.excluded_sectors.map((s) => (te(`sectors.${s}`) ? t(`sectors.${s}`) : s)),
    ...p.excluded_industries.map((s) => (te(`industries.${s}`) ? t(`industries.${s}`) : s)),
    ...p.excluded_tickers,
  ]
  const out = [
    { key: 'goal', value: t(`riskProfile.goals.${p.goal}`), sources: ['goal'] },
    {
      key: 'horizon',
      value: t('riskProfile.horizonYears', { n: p.horizon_years }),
      sources: ['horizon'],
    },
    { key: 'cap', value: pct(p.max_position_weight), sources: ['max_position'] },
    {
      key: 'sector',
      value: Number(p.max_sector_weight) >= 1 ? t('riskProfile.noLimit') : pct(p.max_sector_weight),
      sources: ['max_sector'],
    },
    { key: 'cash', value: pct(p.min_cash_weight), sources: ['min_cash', 'liquidity_need'] },
    {
      key: 'exclusions',
      value: exclusions.join(', ') || t('riskProfile.none'),
      sources: ['excluded_sectors', 'excluded_industries', 'excluded_tickers'],
    },
    {
      key: 'range',
      value: `${fmtPercent(Number(p.range_floor_pct), 0, true)} … ${fmtPercent(Number(p.range_ceiling_pct), 0, true)}`,
      sources: ['range_choice'],
    },
  ]
  if (p.budget_amount)
    out.push({ key: 'budget', value: fmtMoney(Number(p.budget_amount)), sources: ['budget'] })
  if (p.required_return_pct != null && p.need_fit !== 'not_needed') {
    out.push({
      key: 'need',
      value: `${fmtPercent(Number(p.required_return_pct), 1)} · ${t(`riskProfile.needFit.${p.need_fit}`)}`,
      sources: ['target_amount', 'target_date', 'budget', 'contribution_monthly'],
    })
  }
  return out
})
</script>

<template>
  <div class="grid g-2 review">
    <div class="card">
      <div class="card-b">
        <RiskGauge
          :score="preview.score"
          :tolerance="preview.tolerance_score"
          :capacity="preview.capacity_score"
          :band="preview.band"
        />
        <p class="sm mt8">{{ t(`riskProfile.summary.${preview.band}`) }}</p>
        <p class="xs mut">
          {{
            t('riskProfile.summary.scores', {
              k: preview.knowledge_score,
              c: preview.capacity_score,
              t: preview.tolerance_score,
            })
          }}
        </p>
      </div>
    </div>
    <div class="card">
      <div class="card-h">
        <div class="card-title">{{ t('riskProfile.review.fields') }}</div>
      </div>
      <div class="card-b sm">
        <div v-for="r in rows" :key="r.key" class="review-row">
          <span class="mut">{{ t(`riskProfile.review.${r.key}`) }}</span>
          <span class="review-val">
            <b>{{ r.value }}</b>
            <button
              v-for="s in r.sources"
              :key="s"
              type="button"
              class="chip chip-src"
              :title="t('riskProfile.review.jump')"
              @click="emit('jump', [s])"
            >
              {{ label(s) }}
            </button>
          </span>
        </div>
      </div>
      <div class="card-f">
        <div class="subheader">{{ t('riskProfile.flags.title') }}</div>
        <FlagList
          :flags="preview.flags"
          :accepted="accepted"
          editable
          @jump="(k) => emit('jump', k)"
          @accept="(c) => emit('accept', c)"
        />
      </div>
    </div>
  </div>
</template>
