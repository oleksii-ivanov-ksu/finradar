import axios from 'axios'

import { i18n } from '@/i18n'

/** Extract the backend's `{error}` message (or field errors) for display. */
export function errorMessage(error: unknown, fallback?: string): string {
  const t = i18n.global.t
  if (axios.isAxiosError(error)) {
    const data = error.response?.data as
      | { error?: string; fields?: Record<string, string[]> }
      | undefined
    if (data?.fields) {
      const first = Object.entries(data.fields)[0]
      if (first) return `${first[0]}: ${first[1].join(' ')}`
    }
    if (data?.error) return data.error
    if (!error.response) return t('common.serverUnavailable')
  }
  return fallback ?? t('common.genericError')
}
