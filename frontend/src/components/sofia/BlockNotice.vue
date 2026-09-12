<script setup lang="ts">
import { IconAlertTriangle, IconInfoCircle } from '@tabler/icons-vue'
import { useI18n } from 'vue-i18n'

import type { NoticeBlock } from '@/api/assistant'
import { fmtDate } from '@/utils/format'

const props = defineProps<{ block: NoticeBlock }>()
const { t, te } = useI18n()
function text(): string {
  const { code, params } = props.block.data
  const key = `sofia.notices.${code}`
  const p: Record<string, unknown> = { ...params }
  if (typeof p.as_of === 'string') p.as_of = fmtDate(p.as_of)
  if (p.portfolio && typeof p.portfolio === 'object')
    p.portfolio = (p.portfolio as { name?: string }).name ?? ''
  if (code === 'context_switched')
    return t(
      p.as_of
        ? 'sofia.notices.context_switched_historical'
        : 'sofia.notices.context_switched_current',
      p,
    )
  return te(key) ? t(key, p) : String(p.error ?? code)
}
</script>

<template>
  <div class="alert mt8" :class="{ warn: block.data.level !== 'info' }" role="status">
    <IconAlertTriangle v-if="block.data.level !== 'info'" class="ic" :size="16" />
    <IconInfoCircle v-else class="ic" :size="16" />
    <div class="sm">{{ text() }}</div>
  </div>
</template>
