<script setup lang="ts">
/** Prototype-style 24×24 stroke icon (class .ic / .ic.sm / .ic.lg) via @tabler/icons-vue. */
import type { Component } from 'vue'

defineProps<{ icon: Component; size?: 'sm' | 'lg' }>()
</script>

<template>
  <component
    :is="icon"
    class="ic"
    :class="size"
    :size="size === 'sm' ? 16 : size === 'lg' ? 22 : 18"
    :stroke-width="2"
  />
</template>
