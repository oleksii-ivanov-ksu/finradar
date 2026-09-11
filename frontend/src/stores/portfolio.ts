import { defineStore } from 'pinia'
import { computed, ref } from 'vue'

import { portfoliosApi } from '@/api/portfolios'
import type { Portfolio, Valuation } from '@/api/types'

const SELECTED_KEY = 'finradar.portfolio'

/**
 * Cross-page portfolio context: the list of portfolios, the selected one, its latest
 * valuation, and the global point-in-time "as-of" date (null = today).
 */
export const usePortfolioStore = defineStore('portfolio', () => {
  const portfolios = ref<Portfolio[]>([])
  const selectedId = ref<string | null>(localStorage.getItem(SELECTED_KEY))
  const valuation = ref<Valuation | null>(null)
  const asOfDate = ref<string | null>(null)
  const loading = ref(false)
  const loaded = ref(false)

  const selected = computed(
    () => portfolios.value.find((p) => p.id === selectedId.value) ?? portfolios.value[0] ?? null,
  )

  async function load(force = false) {
    if (loaded.value && !force) return
    loading.value = true
    try {
      portfolios.value = await portfoliosApi.list()
      if (!portfolios.value.some((p) => p.id === selectedId.value)) {
        select(portfolios.value[0]?.id ?? null)
      }
      loaded.value = true
    } finally {
      loading.value = false
    }
  }

  function select(id: string | null) {
    selectedId.value = id
    valuation.value = null
    try {
      if (id) localStorage.setItem(SELECTED_KEY, id)
      else localStorage.removeItem(SELECTED_KEY)
    } catch {
      /* ignore */
    }
  }

  async function loadValuation(force = false) {
    if (!selected.value) return null
    if (valuation.value && !force) return valuation.value
    valuation.value = await portfoliosApi.valuation(selected.value.id, asOfDate.value)
    return valuation.value
  }

  function setAsOf(date: string | null) {
    asOfDate.value = date
    valuation.value = null
  }

  function invalidate() {
    valuation.value = null
    loaded.value = false
  }

  return {
    portfolios,
    selectedId,
    selected,
    valuation,
    asOfDate,
    loading,
    loaded,
    load,
    select,
    loadValuation,
    setAsOf,
    invalidate,
  }
})
