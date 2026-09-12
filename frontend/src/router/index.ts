import { createRouter, createWebHistory } from 'vue-router'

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
        {
          path: 'operations',
          name: 'operations',
          component: () => import('@/views/OperationsView.vue'),
        },
        { path: 'calendar', name: 'calendar', component: () => import('@/views/CalendarView.vue') },
        { path: 'sofia', name: 'sofia', component: () => import('@/views/SofiaView.vue') },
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
    {
      path: '/',
      component: () => import('@/layouts/PublicLayout.vue'),
      children: [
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
  if (to.meta.requiresAuth && !auth.isAuthenticated) {
    return { name: 'login', query: { next: to.fullPath } }
  }
  if (to.name === 'login' && auth.isAuthenticated) return { name: 'portfolio' }
  return true
})

export default router
