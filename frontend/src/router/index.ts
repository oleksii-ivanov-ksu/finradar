import { createRouter, createWebHistory } from 'vue-router'

import { APP_ORIGIN, isLandingHost } from '@/hosts'
import { useAuthStore } from '@/stores/auth'

const router = createRouter({
  history: createWebHistory(),
  routes: [
    { path: '/login', name: 'login', component: () => import('@/views/LoginView.vue') },
    {
      path: '/',
      component: () => import('@/layouts/AppLayout.vue'),
      meta: { requiresAuth: true },
      children: [
        // on the landing host the root belongs to the landing page (see the public layout)
        ...(isLandingHost ? [] : [{ path: '', redirect: { name: 'portfolio' } }]),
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
        {
          path: 'operations',
          name: 'operations',
          component: () => import('@/views/OperationsView.vue'),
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
        {
          path: 'risk-profile/questionnaire',
          name: 'risk-profile-questionnaire',
          component: () => import('@/views/RiskQuestionnaireView.vue'),
        },
      ],
    },
    {
      path: '/',
      component: () => import('@/layouts/PublicLayout.vue'),
      children: [
        {
          path: isLandingHost ? '' : 'welcome',
          alias: isLandingHost ? ['welcome'] : [],
          name: 'landing',
          component: () => import('@/views/LandingView.vue'),
        },
        { path: 'about', name: 'about', component: () => import('@/views/AboutView.vue') },
        { path: 'terms', name: 'terms', component: () => import('@/views/TermsView.vue') },
        { path: 'privacy', name: 'privacy', component: () => import('@/views/PrivacyView.vue') },
      ],
    },
    { path: '/:pathMatch(.*)*', redirect: '/' },
  ],
})

router.beforeEach((to) => {
  const auth = useAuthStore()
  // the landing host only serves public pages; the app itself lives on APP_ORIGIN
  if (isLandingHost && APP_ORIGIN && (to.meta.requiresAuth || to.name === 'login')) {
    window.location.href = `${APP_ORIGIN}${to.fullPath}`
    return false
  }
  if (to.meta.requiresAuth && !auth.isAuthenticated) {
    return { name: 'login', query: { next: to.fullPath } }
  }
  if (to.name === 'login' && auth.isAuthenticated) return { name: 'portfolio' }
  return true
})

export default router
