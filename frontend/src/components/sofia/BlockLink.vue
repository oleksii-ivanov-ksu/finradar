<script setup lang="ts">
import { IconArrowRight } from '@tabler/icons-vue'
import { useI18n } from 'vue-i18n'

import type { LinkBlock } from '@/api/assistant'

defineProps<{ block: LinkBlock }>()
const { t, te } = useI18n()
const label = (key: string) => (te(key) ? t(key) : t('sofia.links.open'))
</script>

<template>
  <div class="mt8">
    <RouterLink
      :to="{
        name: block.data.route.name,
        params: block.data.route.params,
        query: block.data.route.query,
      }"
      :class="block.data.style === 'button' ? 'btn btn-sm' : 'lnk sm'"
    >
      {{ label(block.data.label_key) }}
      <IconArrowRight class="ic sm" :size="14" />
    </RouterLink>
  </div>
</template>
