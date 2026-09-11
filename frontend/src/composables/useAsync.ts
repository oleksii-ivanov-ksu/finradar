import { ref, shallowRef } from 'vue'

import { errorMessage } from '@/api/errors'

/** Tiny loading/error/data holder so every table has the three mandatory states. */
export function useAsync<T>(loader: () => Promise<T>) {
  const data = shallowRef<T | null>(null)
  const loading = ref(false)
  const error = ref<string | null>(null)

  async function run() {
    loading.value = true
    error.value = null
    try {
      data.value = await loader()
    } catch (e) {
      error.value = errorMessage(e)
    } finally {
      loading.value = false
    }
    return data.value
  }

  return { data, loading, error, run }
}
