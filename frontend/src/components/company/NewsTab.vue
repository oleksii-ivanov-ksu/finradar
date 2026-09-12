<script setup lang="ts">
import { computed, ref } from 'vue'
import { useI18n } from 'vue-i18n'

import type { NewsItem } from '@/api/types'
import InfoTip from '@/components/InfoTip.vue'
import SegmentedControl from '@/components/SegmentedControl.vue'
import { fmtDate } from '@/utils/format'

const props = defineProps<{ items: NewsItem[] }>()
const { t, locale } = useI18n()
const kind = ref<'all' | 'press' | 'news'>('all')
const rows = computed(() =>
  props.items.filter((n) => kind.value === 'all' || n.kind === kind.value),
)
function when(iso: string): string {
  const d = new Date(iso)
  const hours = (Date.now() - d.getTime()) / 3_600_000
  if (hours < 1) return t('company.minutesAgo', { n: Math.max(1, Math.round(hours * 60)) })
  if (hours < 24) return t('company.hoursAgo', { n: Math.round(hours) })
  if (hours < 24 * 7) return t('company.daysAgo', { n: Math.round(hours / 24) })
  return fmtDate(iso)
}
function host(url: string): string {
  try {
    return new URL(url).hostname.replace(/^www\./, '')
  } catch {
    return ''
  }
}
void locale
</script>

<template>
  <div class="card">
    <div class="card-h">
      <div class="card-title">
        {{ t('company.newsTitle') }}<InfoTip :text="t('company.tips.news')" />
      </div>
      <SegmentedControl
        v-model="kind"
        :options="[
          { value: 'all', label: t('common.all') },
          { value: 'press', label: t('company.pressReleases') },
          { value: 'news', label: t('company.newsWord') },
        ]"
      />
    </div>
    <div v-if="!rows.length" class="card-b">
      <div class="empty">{{ t('company.noNews') }}</div>
    </div>
    <div v-else>
      <a
        v-for="n in rows"
        :key="n.url"
        :href="n.url"
        target="_blank"
        rel="noopener"
        class="newsitem"
        style="display: block; text-decoration: none; color: inherit"
      >
        <div class="row-sb">
          <span class="badge" :class="n.kind === 'press' ? 'b-azure' : 'b-gray'">{{
            n.kind === 'press' ? t('company.pressRelease') : t('company.newsWord')
          }}</span>
          <span class="xs mut">{{ when(n.published_at) }}</span>
        </div>
        <div class="nt mt4">{{ n.title }}</div>
        <div class="nm">{{ n.publisher || n.site || host(n.url) }} · {{ host(n.url) }} ↗</div>
      </a>
    </div>
    <div class="card-f">{{ t('company.newsFooter') }}</div>
  </div>
</template>
