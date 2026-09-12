<script setup lang="ts">
import { useI18n } from 'vue-i18n'

defineProps<{ loading: boolean; error: string | null; empty: boolean; emptyText?: string }>()
const emit = defineEmits<{ retry: [] }>()
const { t } = useI18n()
</script>

<template>
  <div v-if="loading" class="card-b mut sm" aria-busy="true">{{ t('common.loading') }}</div>
  <div v-else-if="error" class="card-b">
    <div class="alert warn">
      <div class="sm">
        {{ error }}
        <button type="button" class="lnk" @click="emit('retry')">{{ t('common.retry') }}</button>
      </div>
    </div>
  </div>
  <div v-else-if="empty" class="empty">{{ emptyText ?? t('common.empty') }}</div>
  <slot v-else />
</template>
