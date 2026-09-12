<script setup lang="ts">
import type { TextBlock } from '@/api/assistant'
import { renderMarkdownLite } from '@/utils/markdown'

defineProps<{ block: TextBlock }>()
</script>

<template>
  <div class="md" v-html="renderMarkdownLite(block.data.markdown)"></div>
</template>
