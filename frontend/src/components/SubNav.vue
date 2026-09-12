<script setup lang="ts">
defineProps<{ tabs: { value: string; label: string }[]; modelValue: string }>()
const emit = defineEmits<{ 'update:modelValue': [value: string] }>()
</script>

<template>
  <div class="subnav" role="tablist">
    <button
      v-for="t in tabs"
      :key="t.value"
      type="button"
      :class="{ on: t.value === modelValue }"
      role="tab"
      :aria-selected="t.value === modelValue"
      @click="emit('update:modelValue', t.value)"
    >
      {{ t.label }}
    </button>
  </div>
</template>
