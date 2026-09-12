import { createRouter, createWebHistory, type RouteRecordRaw } from 'vue-router'

import { APP_ORIGIN, isLandingHost } from '@/hosts'
import { useAuthStore } from '@/stores/auth'

// The app's route table; on the landing host (fin-radar.net) only the public pages are
// registered and every other path is handed over to the app origin.
const appRoutes: RouteRecordRaw[] = [
  { path: '/login', name: 'login', component: () => import('@/views/LoginView.vue') },
  {
    path: '/',
    component: () => import('@/layouts/AppLayout.vue'),
    meta: { requiresAuth: true },
    children: [
      { path: '', redirect: { name: 'portfolio' } },
      {
        path: 'portfolio/:tab?',
        name: 'portfolio',
        component: () => import('@/views/PortfolioView.vue'),
      },
      { path: 'screener', name: 'screener', component: () => import('@/views/ScreenerView.vue') },
      {
        path: 'portfolios',
        name: 'portfolios',
        component: () => import('@/views/PortfoliosView.vue'),
      },
      // The ledger lives in the portfolio tabs; the old address keeps working.
      {
        path: 'operations',
        name: 'operations',
        redirect: { name: 'portfolio', params: { tab: 'operations' } },
      },
      { path: 'calendar', name: 'calendar', component: () => import('@/views/CalendarView.vue') },
      {
        path: 'sofia/:sessionId?',
        name: 'sofia',
        component: () => import('@/views/SofiaView.vue'),
      },
      { path: 'markets', name: 'markets', component: () => import('@/views/MarketsView.vue') },
      { path: 'news', name: 'news', component: () => import('@/views/NewsView.vue') },
      {
        path: 'company/:ticker?',
        name: 'company',
        component: () => import('@/views/CompanyView.vue'),
      },
      {
        path: 'report',
        name: 'report',
        component: () => import('@/views/ReportView.vue'),
      },
      {
        path: 'risk-profile',
        name: 'risk-profile',
        component: () => import('@/views/RiskProfileView.vue'),
      },
    ],
  },
]

const publicRoutes: RouteRecordRaw = {
  path: '/',
  component: () => import('@/layouts/PublicLayout.vue'),
  children: [
    {
      path: isLandingHost ? '' : 'welcome',
      name: 'landing',
      component: () => import('@/views/LandingView.vue'),
    },
    { path: 'about', name: 'about', component: () => import('@/views/AboutView.vue') },
    { path: 'terms', name: 'terms', component: () => import('@/views/TermsView.vue') },
    { path: 'privacy', name: 'privacy', component: () => import('@/views/PrivacyView.vue') },
  ],
}

const router = createRouter({
  history: createWebHistory(),
  routes: isLandingHost
    ? [publicRoutes, { path: '/:pathMatch(.*)*', name: 'app-path', redirect: '/' }]
    : [...appRoutes, publicRoutes, { path: '/:pathMatch(.*)*', redirect: '/' }],
})

router.beforeEach((to) => {
  // the landing host serves only public pages; any other path belongs to the app
  if (isLandingHost && to.name === 'app-path' && APP_ORIGIN) {
    window.location.href = `${APP_ORIGIN}${to.fullPath}`
    return false
  }
  const auth = useAuthStore()
  if (to.meta.requiresAuth && !auth.isAuthenticated) {
    return { name: 'login', query: { next: to.fullPath } }
  }
  if (to.name === 'login' && auth.isAuthenticated) return { name: 'portfolio' }
  return true
})

export default router
