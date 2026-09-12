import { computed, ref, shallowRef } from 'vue'

import { errorMessage } from '@/api/errors'

export interface PageResult<T> {
  results: T[]
  total: number
}

/**
 * Infinite-scroll list state over an offset-paged endpoint (`limit`/`offset`,
 * `X-Total-Count`). `reset()` reloads the first page; `more()` appends the next one
 * until `total` is reached — the list always has an end.
 */
export function usePagedList<T>(
  fetchPage: (offset: number, limit: number) => Promise<PageResult<T>>,
  pageSize = 50,
) {
  const items = shallowRef<T[]>([])
  const total = ref(0)
  const loading = ref(false)
  const loadingMore = ref(false)
  const error = ref<string | null>(null)
  const loaded = ref(false)
  const hasMore = computed(() => items.value.length < total.value)
  let generation = 0

  async function reset() {
    const mine = ++generation
    loading.value = true
    error.value = null
    try {
      const page = await fetchPage(0, pageSize)
      if (mine !== generation) return
      items.value = page.results
      total.value = page.total
      loaded.value = true
    } catch (e) {
      if (mine === generation) error.value = errorMessage(e)
    } finally {
      if (mine === generation) loading.value = false
    }
  }

  async function more() {
    if (loading.value || loadingMore.value || !hasMore.value) return
    const mine = generation
    loadingMore.value = true
    try {
      const page = await fetchPage(items.value.length, pageSize)
      if (mine !== generation) return
      items.value = [...items.value, ...page.results]
      total.value = page.total
    } catch (e) {
      if (mine === generation) error.value = errorMessage(e)
    } finally {
      if (mine === generation) loadingMore.value = false
    }
  }

  return { items, total, loading, loadingMore, error, loaded, hasMore, reset, more }
}

/**
 * Client-side counterpart for endpoints that return everything at once: render the
 * rows in chunks as the person scrolls, so a long list never mounts 10 000 rows.
 */
export function useChunked<T>(source: () => T[], chunk = 50) {
  const shown = ref(chunk)
  const items = computed(() => source().slice(0, shown.value))
  const total = computed(() => source().length)
  const hasMore = computed(() => shown.value < total.value)
  function more() {
    if (hasMore.value) shown.value += chunk
  }
  function reset() {
    shown.value = chunk
  }
  return { items, total, hasMore, more, reset }
}
