import axios from 'axios'

import { appUrl } from '@/hosts'
import { currentLocale } from '@/i18n'
import { i18n } from '@/i18n'
import { useAuthStore } from '@/stores/auth'
import { useUiStore } from '@/stores/ui'

// on the landing host the API lives on the app origin (CORS allows the landing origin)
export const api = axios.create({ baseURL: appUrl('/api'), timeout: 15_000 })

api.interceptors.request.use((config) => {
  const auth = useAuthStore()
  if (auth.accessToken) {
    config.headers.Authorization = `Bearer ${auth.accessToken}`
  }
  config.headers['Accept-Language'] = currentLocale()
  return config
})

api.interceptors.response.use(
  (response) => response,
  async (error) => {
    const auth = useAuthStore()
    if (error.response?.status === 401 && auth.refreshToken && !error.config._retried) {
      error.config._retried = true
      const refreshed = await auth.refresh()
      if (refreshed) return api(error.config)
      auth.logout()
    }
    // A demo account tried to write: one consistent toast instead of scattered messages.
    if (error.response?.status === 403 && error.response.data?.code === 'demo_read_only') {
      useUiStore().toast(i18n.global.t('common.demoReadOnly'), 'info')
    }
    return Promise.reject(error)
  },
)
