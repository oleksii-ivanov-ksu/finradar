<script setup lang="ts">
import { computed, ref } from 'vue'
import { useI18n } from 'vue-i18n'

import type { NewsItem } from '@/api/types'
import { fmtDate } from '@/utils/format'

const props = defineProps<{ item: NewsItem; compact?: boolean; showTicker?: boolean }>()
const { t } = useI18n()
const host = computed(() => {
  try {
    return new URL(props.item.url).hostname.replace(/^www\./, '')
  } catch {
    return ''
  }
})
const when = computed(() => {
  const d = new Date(props.item.published_at)
  const hours = (Date.now() - d.getTime()) / 3_600_000
  if (hours < 1) return t('company.minutesAgo', { n: Math.max(1, Math.round(hours * 60)) })
  if (hours < 24) return t('company.hoursAgo', { n: Math.round(hours) })
  if (hours < 24 * 7) return t('company.daysAgo', { n: Math.round(hours / 24) })
  return fmtDate(props.item.published_at)
})
const broken = ref(false)
const kindCls: Record<string, string> = { press: 'b-azure', news: 'b-gray', general: 'b-purple' }
</script>

<template>
  <article class="newscard" :class="{ compact }">
    <a
      v-if="item.image && !compact && !broken"
      :href="item.url"
      target="_blank"
      rel="noopener"
      class="newscard-img"
      :aria-label="item.title"
    >
      <img
        :src="item.image"
        :alt="''"
        loading="lazy"
        referrerpolicy="no-referrer"
        @error="broken = true"
      />
    </a>
    <div class="newscard-body">
      <div class="row-sb xs">
        <span>
          <RouterLink
            v-if="showTicker && item.ticker"
            :to="{ name: 'company', params: { ticker: item.ticker } }"
            class="badge b-azure"
            style="text-decoration: none"
            >{{ item.ticker }}</RouterLink
          >
          <span
            class="badge"
            :class="kindCls[item.kind] ?? 'b-gray'"
            :style="showTicker && item.ticker ? 'margin-left:6px' : ''"
            >{{ t(`news.kinds.${item.kind}`) }}</span
          >
        </span>
        <span class="mut">{{ when }}</span>
      </div>
      <a :href="item.url" target="_blank" rel="noopener" class="newscard-title">{{ item.title }}</a>
      <div class="newscard-meta">
        <span>{{ item.publisher || item.site || host }}</span>
        <a :href="item.url" target="_blank" rel="noopener" class="lnk"
          >{{ t('news.readFull') }} · {{ host }} ↗</a
        >
      </div>
    </div>
  </article>
</template>
