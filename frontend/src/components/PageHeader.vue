<script setup lang="ts">
defineProps<{ pretitle?: string; title: string; sub?: string }>()
</script>

<template>
  <div class="page-head">
    <div>
      <div v-if="pretitle" class="pretitle">{{ pretitle }}</div>
      <h2 class="page-title">
        <slot name="title">{{ title }}</slot>
      </h2>
      <div v-if="sub" class="page-sub">{{ sub }}</div>
    </div>
    <div class="row"><slot name="actions" /></div>
  </div>
</template>
