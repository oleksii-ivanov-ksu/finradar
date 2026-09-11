<script setup lang="ts">
defineProps<{ pretitle?: string; title: string }>()
</script>

<template>
  <div class="page-header d-print-none mb-3">
    <div class="row align-items-center">
      <div class="col">
        <div v-if="pretitle" class="page-pretitle">{{ pretitle }}</div>
        <h2 class="page-title">{{ title }}</h2>
      </div>
      <div class="col-auto ms-auto d-print-none">
        <slot name="actions" />
      </div>
    </div>
  </div>
</template>
