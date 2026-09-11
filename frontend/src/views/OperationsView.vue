<script setup lang="ts">
import EmptyState from '@/components/EmptyState.vue'
import PageHeader from '@/components/PageHeader.vue'
</script>

<template>
  <PageHeader pretitle="Журнал" title="Операції" />
  <EmptyState
    title="Розділ у розробці"
    text="Купівлі, продажі, дивіденди, поповнення та комісії. З’явиться на етапі 4 дорожньої карти (docs/ROADMAP.md)."
  />
</template>
