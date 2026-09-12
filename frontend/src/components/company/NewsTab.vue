<script setup lang="ts">
import { computed, ref } from 'vue'
import { useI18n } from 'vue-i18n'

import type { NewsItem } from '@/api/types'
import InfoTip from '@/components/InfoTip.vue'
import NewsCard from '@/components/NewsCard.vue'
import SegmentedControl from '@/components/SegmentedControl.vue'

const props = defineProps<{ items: NewsItem[] }>()
const { t } = useI18n()
const kind = ref<'all' | 'press' | 'news'>('all')
const rows = computed(() =>
  props.items.filter((n) => kind.value === 'all' || n.kind === kind.value),
)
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
    <div v-else class="card-b news-grid">
      <NewsCard v-for="n in rows" :key="n.url" :item="n" />
    </div>
    <div class="card-f">{{ t('company.newsFooter') }}</div>
  </div>
</template>
