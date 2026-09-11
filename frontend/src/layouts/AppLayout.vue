<script setup lang="ts">
import {
  IconBriefcase,
  IconBuilding,
  IconCalendar,
  IconHome,
  IconList,
  IconLogout,
  IconSearch,
  IconShield,
  IconSparkles,
} from '@tabler/icons-vue'
import { onMounted } from 'vue'
import { RouterLink, RouterView, useRouter } from 'vue-router'

import NotificationsMenu from '@/components/NotificationsMenu.vue'
import SofiaPanel from '@/components/SofiaPanel.vue'
import ToastStack from '@/components/ToastStack.vue'
import { useAuthStore } from '@/stores/auth'
import { usePortfolioStore } from '@/stores/portfolio'
import { useUiStore } from '@/stores/ui'
import { fmtDate } from '@/utils/format'

const ui = useUiStore()
const auth = useAuthStore()
const portfolio = usePortfolioStore()
const router = useRouter()

const nav = [
  { name: 'portfolio', label: 'Портфель', icon: IconHome },
  { name: 'screener', label: 'Скринер', icon: IconSearch },
  { name: 'portfolios', label: 'Мої портфелі', icon: IconBriefcase },
  { name: 'operations', label: 'Операції', icon: IconList },
  { name: 'calendar', label: 'Календар', icon: IconCalendar },
  { name: 'company', label: 'Компанія', icon: IconBuilding },
  { name: 'risk-profile', label: 'Профіль ризику', icon: IconShield },
]

onMounted(async () => {
  await Promise.all([auth.loadUser(), portfolio.load()])
})

function onSelect(event: Event) {
  portfolio.select((event.target as HTMLSelectElement).value || null)
}

function logout() {
  auth.logout()
  portfolio.invalidate()
  router.push({ name: 'login' })
}
</script>

<template>
  <div class="page">
    <header class="navbar navbar-expand-md d-print-none">
      <div class="container-xl">
        <RouterLink
          :to="{ name: 'portfolio' }"
          class="navbar-brand d-flex align-items-center gap-2"
        >
          <span class="avatar avatar-sm bg-primary text-white">ФР</span>
          <span class="fw-bold">ФінРадар</span>
        </RouterLink>

        <div class="navbar-nav flex-row order-md-last align-items-center gap-2">
          <select
            class="form-select form-select-sm w-auto"
            aria-label="Портфель"
            :value="portfolio.selected?.id ?? ''"
            @change="onSelect"
          >
            <option v-if="!portfolio.portfolios.length" value="">Немає портфелів</option>
            <option v-for="p in portfolio.portfolios" :key="p.id" :value="p.id">
              {{ p.name }}
            </option>
          </select>

          <span
            class="badge bg-secondary-lt text-secondary"
            title="Режим point-in-time: система бачить лише дані, доступні до цієї дати"
          >
            Дані станом на {{ portfolio.asOfDate ? fmtDate(portfolio.asOfDate) : 'сьогодні' }}
          </span>

          <button
            type="button"
            class="btn btn-outline-purple btn-sm d-flex align-items-center gap-1"
            @click="ui.openSofia()"
          >
            <IconSparkles :size="16" />
            Софія
          </button>

          <NotificationsMenu />
          <span class="avatar avatar-sm" :title="auth.user?.email">{{ auth.initials }}</span>
          <button
            type="button"
            class="btn btn-icon btn-ghost-secondary"
            aria-label="Вийти"
            @click="logout"
          >
            <IconLogout :size="18" />
          </button>
        </div>
      </div>
    </header>

    <header class="navbar-expand-md">
      <div class="collapse navbar-collapse show">
        <div class="navbar">
          <div class="container-xl">
            <ul class="navbar-nav">
              <li v-for="item in nav" :key="item.name" class="nav-item">
                <RouterLink :to="{ name: item.name }" class="nav-link" active-class="active">
                  <span class="nav-link-icon"><component :is="item.icon" :size="18" /></span>
                  <span class="nav-link-title">{{ item.label }}</span>
                </RouterLink>
              </li>
            </ul>
          </div>
        </div>
      </div>
    </header>

    <div class="page-wrapper">
      <div class="page-body">
        <div class="container-xl">
          <RouterView />
        </div>
      </div>
    </div>

    <SofiaPanel />
    <ToastStack />
  </div>
</template>
