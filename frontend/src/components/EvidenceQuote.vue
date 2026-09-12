<script setup lang="ts">
import { useI18n } from 'vue-i18n'

import type { Evidence } from '@/api/types'

/** A verbatim quote from the filing with its EDGAR link. Only grounded quotes reach the
 * UI (the pipeline drops the rest), so no verification badge is shown here. */
defineProps<{ evidence: Evidence; edgarUrl?: string }>()
const { t } = useI18n()
</script>

<template>
  <div class="mt8">
    <div class="quote" lang="en">“{{ evidence.quote }}”</div>
    <div v-if="edgarUrl" class="row mt4 xs">
      <a :href="edgarUrl" target="_blank" rel="noopener">{{ t('common.edgar') }}</a>
    </div>
  </div>
</template>
