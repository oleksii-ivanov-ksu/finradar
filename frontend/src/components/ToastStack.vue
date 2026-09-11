<script setup lang="ts">
import { useUiStore } from '@/stores/ui'

const ui = useUiStore()
</script>

<template>
  <div class="toast-container position-fixed bottom-0 end-0 p-3" aria-live="polite">
    <div v-for="t in ui.toasts" :key="t.id" class="toast show mb-2" role="status">
      <div class="toast-body d-flex align-items-center gap-2">
        <span class="badge" :class="`bg-${t.kind}`">&nbsp;</span>
        {{ t.text }}
      </div>
    </div>
  </div>
</template>
