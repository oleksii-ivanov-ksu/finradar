<script setup lang="ts">
import { IconInfoCircle } from '@tabler/icons-vue'
import { ref } from 'vue'
import { useI18n } from 'vue-i18n'

defineProps<{ text: string; title?: string; align?: 'left' | 'right' }>()
const { t } = useI18n()
const pinned = ref(false)
</script>

<template>
  <span class="tip" :class="{ pinned, right: align === 'right' }" @mouseleave="pinned = false">
    <button
      type="button"
      class="tip-btn"
      :aria-label="t('common.whatIsThis')"
      :aria-expanded="pinned"
      @click.stop="pinned = !pinned"
      @blur="pinned = false"
    >
      <IconInfoCircle :size="14" />
    </button>
    <span role="tooltip" class="tip-box">
      <b v-if="title" class="tip-title">{{ title }}</b>
      {{ text }}
    </span>
  </span>
</template>
