<script setup lang="ts">
import {
  IconBell,
  IconBriefcase,
  IconBuilding,
  IconCalendar,
  IconHome,
  IconList,
  IconSearch,
  IconShield,
  IconSparkles,
} from '@tabler/icons-vue'
import { RouterLink, RouterView } from 'vue-router'

import SofiaPanel from '@/components/SofiaPanel.vue'
import { usePortfolioStore } from '@/stores/portfolio'
import { useUiStore } from '@/stores/ui'
import { fmtDate } from '@/utils/format'

const ui = useUiStore()
const portfolio = usePortfolioStore()

const nav = [
  { name: 'portfolio', label: 'Портфель', icon: IconHome },
  { name: 'screener', label: 'Скринер', icon: IconSearch },
  { name: 'portfolios', label: 'Мої портфелі', icon: IconBriefcase },
  { name: 'operations', label: 'Операції', icon: IconList },
  { name: 'calendar', label: 'Календар', icon: IconCalendar },
  { name: 'company', label: 'Компанія', icon: IconBuilding },
  { name: 'risk-profile', label: 'Профіль ризику', icon: IconShield },
]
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
          <select class="form-select form-select-sm w-auto" aria-label="Портфель">
            <option>Основний портфель</option>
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

          <button type="button" class="btn btn-icon btn-ghost-secondary" aria-label="Сповіщення">
            <IconBell :size="18" />
          </button>

          <span class="avatar avatar-sm" aria-label="Користувач">ОІ</span>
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
  </div>
</template>
