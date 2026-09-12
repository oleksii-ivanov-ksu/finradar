<script setup lang="ts">
import { useI18n } from 'vue-i18n'

import type { ProfileFlag } from '@/api/types'

/** Consistency flags with severity; «Уточнити» jumps back to the answers, «Залишити» accepts. */
defineProps<{ flags: ProfileFlag[]; accepted?: string[]; editable?: boolean }>()
const emit = defineEmits<{ jump: [keys: string[]]; accept: [code: string] }>()
const { t } = useI18n()
const cls: Record<string, string> = { block: 'b-red', warn: 'b-orange', info: 'b-azure' }
</script>

<template>
  <div v-if="!flags.length" class="sm mut">{{ t('riskProfile.flags.none') }}</div>
  <div v-for="f in flags" :key="f.code" class="flag-row">
    <span class="badge" :class="cls[f.severity]">{{
      t(`riskProfile.flags.severity.${f.severity}`)
    }}</span>
    <div class="flag-text sm">
      {{ t(`riskProfile.flags.${f.code}`) }}
      <span v-if="f.accepted || accepted?.includes(f.code)" class="xs mut">
        · {{ t('riskProfile.flags.acceptedNote') }}</span
      >
    </div>
    <div v-if="editable" class="flag-actions">
      <button
        v-if="f.jump_to.length"
        type="button"
        class="btn btn-sm"
        @click="emit('jump', f.jump_to)"
      >
        {{ t('riskProfile.flags.clarify') }}
      </button>
      <button
        v-if="f.severity === 'block' && !accepted?.includes(f.code)"
        type="button"
        class="btn btn-sm"
        @click="emit('accept', f.code)"
      >
        {{ t('riskProfile.flags.keep') }}
      </button>
    </div>
  </div>
</template>
