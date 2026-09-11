import axios from 'axios'

/** Extract the backend's `{error}` message (or field errors) for display. */
export function errorMessage(
  error: unknown,
  fallback = 'Сталася помилка. Спробуйте ще раз.',
): string {
  if (axios.isAxiosError(error)) {
    const data = error.response?.data as
      | { error?: string; fields?: Record<string, string[]> }
      | undefined
    if (data?.fields) {
      const first = Object.entries(data.fields)[0]
      if (first) return `${first[0]}: ${first[1].join(' ')}`
    }
    if (data?.error) return data.error
    if (!error.response) return 'Сервер недоступний.'
  }
  return fallback
}
