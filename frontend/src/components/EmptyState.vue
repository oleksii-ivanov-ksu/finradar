<script setup lang="ts">
defineProps<{ title: string; text?: string }>()
</script>

<template>
  <div class="card">
    <div class="empty">
      <p class="empty-title">{{ title }}</p>
      <p v-if="text" class="empty-subtitle text-secondary">{{ text }}</p>
      <div class="empty-action"><slot /></div>
    </div>
  </div>
</template>
