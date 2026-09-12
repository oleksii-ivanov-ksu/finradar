<script setup lang="ts">
import { IconArrowRight } from '@tabler/icons-vue'
import { useI18n } from 'vue-i18n'
import { RouterLink, RouterView } from 'vue-router'

import AppEntryLink from '@/components/AppEntryLink.vue'
import TickerTape from '@/components/TickerTape.vue'
import { setLocale, type Locale } from '@/i18n'
import { useAuthStore } from '@/stores/auth'

const auth = useAuthStore()
const { t, locale } = useI18n()

const links = [
  { name: 'landing', key: 'public.home' },
  { name: 'about', key: 'public.about' },
  { name: 'terms', key: 'public.terms' },
  { name: 'privacy', key: 'public.privacy' },
]
</script>

<template>
  <TickerTape />
  <header class="topbar">
    <div class="topbar-in">
      <RouterLink
        :to="{ name: 'landing' }"
        class="brand"
        style="text-decoration: none; color: inherit"
      >
        <div class="brand-mark">{{ locale === 'uk' ? 'ФР' : 'FR' }}</div>
        <div>{{ locale === 'uk' ? 'ФінРадар' : 'FinRadar' }}</div>
      </RouterLink>
      <div class="tb-spacer" />
      <div class="seg" :aria-label="t('common.language')">
        <button type="button" :class="{ on: locale === 'en' }" @click="setLocale('en' as Locale)">
          EN
        </button>
        <button type="button" :class="{ on: locale === 'uk' }" @click="setLocale('uk' as Locale)">
          UK
        </button>
      </div>
      <AppEntryLink>
        <span class="btn btn-primary btn-sm">
          {{ auth.isAuthenticated ? t('public.openApp') : t('public.signIn') }}
          <IconArrowRight class="ic sm" :size="16" />
        </span>
      </AppEntryLink>
    </div>
  </header>

  <nav class="mainnav">
    <div class="mainnav-in">
      <RouterLink
        v-for="item in links"
        :key="item.name"
        :to="{ name: item.name }"
        class="nav-link"
        active-class="active"
        style="text-decoration: none"
      >
        {{ t(item.key) }}
      </RouterLink>
    </div>
  </nav>

  <main class="page">
    <RouterView />
  </main>

  <footer class="app-footer">
    <div class="app-footer-in">
      <span>{{ t('public.footerNote') }}</span>
      <span class="app-footer-links">
        <RouterLink
          v-for="item in links.filter((l) => l.name !== 'landing')"
          :key="item.name"
          :to="{ name: item.name }"
        >
          {{ t(item.key) }}
        </RouterLink>
      </span>
      <span>{{ t('public.copyright') }}</span>
    </div>
  </footer>
</template>
