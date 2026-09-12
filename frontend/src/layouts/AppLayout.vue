<script setup lang="ts">
import {
  IconBriefcase,
  IconCalendar,
  IconChartBar,
  IconNews,
  IconClock,
  IconHome,
  IconLogout,
  IconSearch,
  IconShield,
  IconSparkles,
} from '@tabler/icons-vue'
import { onMounted } from 'vue'
import { useI18n } from 'vue-i18n'
import { RouterLink, RouterView, useRoute, useRouter } from 'vue-router'

import { authApi } from '@/api/auth'
import AddOperationModal from '@/components/AddOperationModal.vue'
import GlobalSearch from '@/components/GlobalSearch.vue'
import TickerTape from '@/components/TickerTape.vue'
import MarketChip from '@/components/MarketChip.vue'
import NotificationsMenu from '@/components/NotificationsMenu.vue'
import ToastStack from '@/components/ToastStack.vue'
import { setLocale, type Locale } from '@/i18n'
import { useAuthStore } from '@/stores/auth'
import { usePortfolioStore } from '@/stores/portfolio'
import { fmtDate } from '@/utils/format'

const auth = useAuthStore()
const portfolio = usePortfolioStore()
const router = useRouter()
const route = useRoute()
const { t, locale } = useI18n()

const nav = [
  { name: 'portfolio', key: 'nav.portfolio', icon: IconHome },
  { name: 'screener', key: 'nav.screener', icon: IconSearch },
  { name: 'portfolios', key: 'nav.portfolios', icon: IconBriefcase },
  { name: 'calendar', key: 'nav.calendar', icon: IconCalendar },
  { name: 'markets', key: 'nav.markets', icon: IconChartBar },
  { name: 'news', key: 'nav.news', icon: IconNews },
  { name: 'risk-profile', key: 'nav.riskProfile', icon: IconShield },
  { name: 'sofia', key: 'nav.sofia', icon: IconSparkles },
]

onMounted(async () => {
  await Promise.all([auth.loadUser(), portfolio.load()])
})

function onSelect(event: Event) {
  portfolio.select((event.target as HTMLSelectElement).value || null)
}
async function switchLocale(next: Locale) {
  setLocale(next)
  try {
    await authApi.updateMe({ language: next })
  } catch {
    /* language is still applied locally */
  }
  portfolio.invalidate()
  await portfolio.load(true)
  if (portfolio.selected) await portfolio.loadValuation(true)
}
function logout() {
  auth.logout()
  portfolio.invalidate()
  router.push({ name: 'login' })
}
</script>

<template>
  <TickerTape />
  <header class="topbar">
    <div class="topbar-in">
      <RouterLink
        :to="{ name: 'portfolio' }"
        class="brand"
        style="text-decoration: none; color: inherit"
      >
        <div class="brand-mark">{{ locale === 'uk' ? 'ФР' : 'FR' }}</div>
        <div>{{ locale === 'uk' ? 'ФінРадар' : 'FinRadar' }}</div>
      </RouterLink>
      <div class="tb-spacer"><GlobalSearch /></div>
      <div class="pf-select">
        <IconBriefcase class="ic sm" :size="16" />
        <select
          :aria-label="t('nav.portfolio')"
          :value="portfolio.selected?.id ?? ''"
          @change="onSelect"
        >
          <option v-if="!portfolio.portfolios.length" value="">{{ t('nav.noPortfolios') }}</option>
          <option v-for="p in portfolio.portfolios" :key="p.id" :value="p.id">{{ p.name }}</option>
        </select>
      </div>
      <div class="asof" :title="t('topbar.asOfTitle')">
        <IconClock class="ic sm" :size="16" />
        {{ t('topbar.asOf') }}
        <b>{{ portfolio.asOfDate ? fmtDate(portfolio.asOfDate) : t('common.today') }}</b>
      </div>
      <MarketChip />
      <div class="seg" :aria-label="t('common.language')">
        <button type="button" :class="{ on: locale === 'en' }" @click="switchLocale('en')">
          EN
        </button>
        <button type="button" :class="{ on: locale === 'uk' }" @click="switchLocale('uk')">
          UK
        </button>
      </div>
      <NotificationsMenu />
      <span
        v-if="auth.user?.is_demo"
        class="badge b-yellow demo-badge"
        :title="t('common.demoReadOnly')"
        >{{ t('common.demoBadge') }}</span
      >
      <div class="avatar" :title="auth.user?.email">{{ auth.initials }}</div>
      <button type="button" class="icon-btn" :aria-label="t('nav.logout')" @click="logout">
        <IconLogout class="ic" :size="18" />
      </button>
    </div>
  </header>

  <nav class="mainnav">
    <div class="mainnav-in">
      <RouterLink
        v-for="item in nav"
        :key="item.name"
        :to="{ name: item.name }"
        class="nav-link"
        active-class="active"
        style="text-decoration: none"
      >
        <component :is="item.icon" class="ic" :size="18" />{{ t(item.key) }}
      </RouterLink>
    </div>
  </nav>

  <main class="page" :class="{ 'page-fill': route.name === 'sofia' }">
    <RouterView />
  </main>

  <footer class="app-footer d-print-none">
    <div class="app-footer-in">
      <span>{{ t('public.footerNote') }}</span>
      <span class="app-footer-links">
        <RouterLink :to="{ name: 'about' }">{{ t('public.about') }}</RouterLink>
        <RouterLink :to="{ name: 'terms' }">{{ t('public.terms') }}</RouterLink>
        <RouterLink :to="{ name: 'privacy' }">{{ t('public.privacy') }}</RouterLink>
      </span>
      <span>{{ t('public.copyright') }}</span>
    </div>
  </footer>

  <AddOperationModal />
  <ToastStack />
</template>
