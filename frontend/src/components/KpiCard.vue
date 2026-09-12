<script setup lang="ts">
defineProps<{
  label: string
  value: string
  valueClass?: string
  unit?: string
  badge?: string
  badgeClass?: string
  trend?: 'up' | 'down' | 'flat'
  trendText?: string
  note?: string
}>()
</script>

<template>
  <div class="card kpi">
    <div class="card-b">
      <div class="row-sb">
        <span class="subheader">{{ label }}</span>
        <span v-if="trendText" class="trend" :class="trend ?? 'flat'">{{ trendText }}</span>
        <span v-else-if="badge" class="badge" :class="badgeClass ?? 'b-gray'">{{ badge }}</span>
      </div>
      <div class="kpi-row">
        <span class="kpi-val" :class="valueClass">{{ value }}</span
        ><span v-if="unit" class="mut sm">{{ unit }}</span>
      </div>
      <div v-if="note || $slots.note" class="kpi-note">
        <slot name="note">{{ note }}</slot>
      </div>
      <slot />
    </div>
  </div>
</template>
