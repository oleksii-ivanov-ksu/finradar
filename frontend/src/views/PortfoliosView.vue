<script setup lang="ts">
import EmptyState from '@/components/EmptyState.vue'
import PageHeader from '@/components/PageHeader.vue'
</script>

<template>
  <PageHeader pretitle="Сукупні активи" title="Мої портфелі" />
  <EmptyState
    title="Розділ у розробці"
    text="Список портфелів з профілем ризику й мандатом. З’явиться на етапі 4 дорожньої карти (docs/ROADMAP.md)."
  />
</template>
