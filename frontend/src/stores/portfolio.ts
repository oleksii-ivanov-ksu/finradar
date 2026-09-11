import { defineStore } from 'pinia'
import { ref } from 'vue'

/**
 * Cross-page portfolio context: which portfolio is selected and the global
 * point-in-time "as-of" date (the system only sees data available before it).
 */
export const usePortfolioStore = defineStore('portfolio', () => {
  const selectedPortfolioId = ref<string | null>(null)
  const asOfDate = ref<string | null>(null) // ISO date; null = latest available snapshot

  function select(id: string | null) {
    selectedPortfolioId.value = id
  }
  function setAsOf(date: string | null) {
    asOfDate.value = date
  }

  return { selectedPortfolioId, asOfDate, select, setAsOf }
})
