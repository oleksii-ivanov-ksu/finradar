<script setup lang="ts">
defineProps<{ tabs: { value: string; label: string }[]; modelValue: string }>()
const emit = defineEmits<{ 'update:modelValue': [value: string] }>()
</script>

<template>
  <ul class="nav nav-pills mb-3" role="tablist">
    <li v-for="t in tabs" :key="t.value" class="nav-item" role="presentation">
      <button
        type="button"
        class="nav-link"
        :class="{ active: t.value === modelValue }"
        role="tab"
        :aria-selected="t.value === modelValue"
        @click="emit('update:modelValue', t.value)"
      >
        {{ t.label }}
      </button>
    </li>
  </ul>
</template>
