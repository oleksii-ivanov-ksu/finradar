<script setup lang="ts">
defineProps<{ title: string; text?: string }>()
</script>

<template>
  <div class="card">
    <div class="card-b" style="text-align: center; padding: 32px">
      <div style="font-weight: 600; font-size: 15px">{{ title }}</div>
      <div v-if="text" class="mut sm mt8">{{ text }}</div>
      <div class="mt16"><slot /></div>
    </div>
  </div>
</template>
