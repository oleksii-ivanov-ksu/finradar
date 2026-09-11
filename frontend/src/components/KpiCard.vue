<script setup lang="ts">
defineProps<{ label: string; value: string; badge?: string; badgeClass?: string; note?: string }>()
</script>

<template>
  <div class="card card-sm h-100">
    <div class="card-body">
      <div class="d-flex justify-content-between align-items-center mb-1">
        <div class="subheader mb-0">{{ label }}</div>
        <span v-if="badge" class="badge" :class="badgeClass ?? 'bg-secondary-lt text-secondary'">{{
          badge
        }}</span>
      </div>
      <div class="kpi-value num">{{ value }}</div>
      <div v-if="note" class="text-secondary small mt-1">{{ note }}</div>
    </div>
  </div>
</template>
