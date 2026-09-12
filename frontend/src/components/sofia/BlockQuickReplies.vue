<script setup lang="ts">
import { useI18n } from 'vue-i18n'

import type { QuickRepliesBlock, QuickReply } from '@/api/assistant'

defineProps<{ block: QuickRepliesBlock; disabled?: boolean }>()
const emit = defineEmits<{ send: [text: string] }>()
const { t, te } = useI18n()
const label = (q: QuickReply) =>
  q.label ?? (q.label_key && te(q.label_key) ? t(q.label_key, q.params ?? {}) : (q.label_key ?? ''))
const text = (q: QuickReply) =>
  q.send ?? (q.send_key && te(q.send_key) ? t(q.send_key, q.params ?? {}) : label(q))
</script>

<template>
  <div class="chips mt8" style="max-width: none">
    <button
      v-for="(q, i) in block.data.items"
      :key="i"
      type="button"
      class="btn btn-sm"
      :disabled="disabled"
      @click="emit('send', text(q))"
    >
      {{ label(q) }}
    </button>
  </div>
</template>
