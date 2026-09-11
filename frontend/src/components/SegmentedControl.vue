<script setup lang="ts">
defineProps<{
  options: { value: string; label: string }[]
  modelValue: string
  ariaLabel?: string
}>()
const emit = defineEmits<{ 'update:modelValue': [value: string] }>()
</script>

<template>
  <div class="btn-group" role="group" :aria-label="ariaLabel">
    <button
      v-for="o in options"
      :key="o.value"
      type="button"
      class="btn btn-sm"
      :class="o.value === modelValue ? 'btn-primary' : 'btn-outline-secondary'"
      :aria-pressed="o.value === modelValue"
      @click="emit('update:modelValue', o.value)"
    >
      {{ o.label }}
    </button>
  </div>
</template>
