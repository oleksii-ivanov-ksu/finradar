<script setup lang="ts">
import { useUiStore } from '@/stores/ui'

const ui = useUiStore()
</script>

<template>
  <div class="toast" :class="{ on: ui.toasts.length > 0 }" role="status" aria-live="polite">
    {{ ui.toasts.at(-1)?.text }}
  </div>
</template>
