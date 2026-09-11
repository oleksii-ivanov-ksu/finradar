<script setup lang="ts">
defineProps<{ label: string; value: string; badge?: string; badgeClass?: string; note?: string }>()
</script>

<template>
  <div class="card card-sm h-100">
    <div class="card-body">
      <div class="subheader">{{ label }}</div>
      <div class="d-flex align-items-baseline gap-2">
        <div class="h1 mb-0 num">{{ value }}</div>
        <span v-if="badge" class="badge" :class="badgeClass ?? 'bg-secondary-lt text-secondary'">{{
          badge
        }}</span>
      </div>
      <div v-if="note" class="text-secondary small mt-1">{{ note }}</div>
    </div>
  </div>
</template>
