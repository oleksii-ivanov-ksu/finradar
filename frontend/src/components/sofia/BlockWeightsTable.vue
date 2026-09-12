<script setup lang="ts">
import type { WeightsTableBlock } from '@/api/assistant'
import WeightsDiffTable from '@/components/portfolio/WeightsDiffTable.vue'

defineProps<{ block: WeightsTableBlock }>()
</script>

<template>
  <div class="card mt8 sofia-card">
    <WeightsDiffTable
      :rows="block.data.rows"
      :unallocated-pct="block.data.unallocated_pct"
      compact
      place="sofia"
    />
  </div>
</template>
