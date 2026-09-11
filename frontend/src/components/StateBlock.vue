<script setup lang="ts">
/** The three mandatory table states in one place: loading, error (with retry), empty. */
defineProps<{ loading: boolean; error: string | null; empty: boolean; emptyText?: string }>()
const emit = defineEmits<{ retry: [] }>()
</script>

<template>
  <div v-if="loading" class="p-4 placeholder-glow" aria-busy="true">
    <span class="placeholder col-8 mb-2" /><span class="placeholder col-6 mb-2" /><span
      class="placeholder col-7"
    />
  </div>
  <div
    v-else-if="error"
    class="alert alert-danger m-3 d-flex justify-content-between align-items-center"
    role="alert"
  >
    <span>{{ error }}</span>
    <button type="button" class="btn btn-sm btn-outline-danger" @click="emit('retry')">
      Повторити
    </button>
  </div>
  <div v-else-if="empty" class="empty py-4">
    <p class="empty-subtitle text-secondary mb-0">{{ emptyText ?? 'Нічого не знайдено.' }}</p>
  </div>
  <slot v-else />
</template>
