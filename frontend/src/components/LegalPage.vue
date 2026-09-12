<script setup lang="ts">
import { computed } from 'vue'
import { useI18n } from 'vue-i18n'
import { RouterLink } from 'vue-router'

import PageHeader from '@/components/PageHeader.vue'

interface LegalSection {
  title: string
  paragraphs: string[]
}

const props = defineProps<{ ns: 'terms' | 'privacy' }>()
const { t, tm, rt } = useI18n()

const sections = computed(() =>
  (tm(`${props.ns}.sections`) as LegalSection[]).map((s) => ({
    title: rt(s.title),
    paragraphs: s.paragraphs.map((p) => rt(p)),
  })),
)
const other = computed(() => (props.ns === 'terms' ? 'privacy' : 'terms'))
</script>

<template>
  <PageHeader :pretitle="t(`${ns}.pretitle`)" :title="t(`${ns}.title`)" :sub="t(`${ns}.updated`)" />
  <div class="card legal">
    <div class="card-b">
      <p class="legal-intro">{{ t(`${ns}.intro`) }}</p>
      <section v-for="s in sections" :key="s.title">
        <h3>{{ s.title }}</h3>
        <p v-for="(p, i) in s.paragraphs" :key="i">{{ p }}</p>
      </section>
    </div>
    <div class="card-f row-sb">
      <RouterLink :to="{ name: 'about' }" class="lnk">{{ t('public.about') }}</RouterLink>
      <RouterLink :to="{ name: other }" class="lnk">{{ t(`public.${other}`) }}</RouterLink>
    </div>
  </div>
</template>
