<script setup lang="ts">
import { computed } from 'vue'
import { useI18n } from 'vue-i18n'

import type { ProfileDerived } from '@/api/types'
import { fmtMoney } from '@/utils/format'

/** Loss sensitivity λ, habits and how the interface adapts — display only, never weights. */
const props = defineProps<{ profile: ProfileDerived }>()
const { t } = useI18n()
const lambda = computed(() =>
  props.profile.loss_aversion == null ? null : Number(props.profile.loss_aversion),
)
const biases = computed(() => props.profile.behaviour.bias_flags ?? [])
</script>

<template>
  <div class="card">
    <div class="card-h">
      <div class="card-title">{{ t('riskProfile.behaviour.title') }}</div>
      <span class="xs mut">{{ t('riskProfile.behaviour.sub') }}</span>
    </div>
    <div class="card-b sm">
      <div class="subheader">{{ t('riskProfile.behaviour.lossTitle') }}</div>
      <div class="loss-bar" aria-hidden="true">
        <i class="loss" style="width: 25%"></i>
        <i class="gain" :style="{ width: `${Math.min(75, 25 * (lambda ?? 3.2))}%` }"></i>
      </div>
      <div class="mt4">
        {{
          lambda == null
            ? t('riskProfile.behaviour.lossNever')
            : t('riskProfile.behaviour.loss', {
                loss: fmtMoney(100),
                gain: fmtMoney(100 * lambda),
                lambda: lambda.toFixed(1),
              })
        }}
      </div>
      <hr class="hr" />
      <div class="row-sb">
        <span class="mut">{{ t('riskProfile.behaviour.cadence') }}</span
        ><b>{{
          t(`riskProfile.behaviour.cadences.${profile.behaviour.alert_cadence ?? 'weekly'}`)
        }}</b>
      </div>
      <div class="row-sb mt4">
        <span class="mut">{{ t('riskProfile.behaviour.depth') }}</span
        ><b>{{
          t(`riskProfile.behaviour.depths.${profile.behaviour.explanation_depth ?? 'brief'}`)
        }}</b>
      </div>
      <template v-if="biases.length">
        <hr class="hr" />
        <div class="subheader">{{ t('riskProfile.behaviour.biasTitle') }}</div>
        <div v-for="b in biases" :key="b" class="mt4">
          <b>{{ t(`riskProfile.behaviour.biases.${b}`) }}</b>
          <div class="xs mut">{{ t(`riskProfile.behaviour.counter.${b}`) }}</div>
        </div>
      </template>
    </div>
    <div class="card-f xs mut">{{ t('riskProfile.behaviour.footer') }}</div>
  </div>
</template>
