<script setup lang="ts">
import { IconX } from '@tabler/icons-vue'
import { useI18n } from 'vue-i18n'

defineProps<{ title: string; open: boolean; wide?: boolean }>()
const emit = defineEmits<{ close: [] }>()
const { t } = useI18n()
</script>

<template>
  <teleport to="body">
    <div
      class="modal"
      :class="{ on: open }"
      role="dialog"
      aria-modal="true"
      :aria-label="title"
      @click.self="emit('close')"
    >
      <div class="modal-c" :class="{ wide }">
        <div class="card-h">
          <div class="card-title">{{ title }}</div>
          <button
            type="button"
            class="icon-btn"
            :aria-label="t('common.close')"
            @click="emit('close')"
          >
            <IconX class="ic" :size="18" />
          </button>
        </div>
        <div class="card-b"><slot /></div>
        <div v-if="$slots.footer" class="card-f row" style="justify-content: flex-end; gap: 8px">
          <slot name="footer" />
        </div>
      </div>
    </div>
  </teleport>
</template>
