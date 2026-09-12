import axios from 'axios'

import { currentLocale } from '@/i18n'
import { useAuthStore } from '@/stores/auth'

export const api = axios.create({ baseURL: '/api', timeout: 15_000 })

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
    return Promise.reject(error)
  },
)
