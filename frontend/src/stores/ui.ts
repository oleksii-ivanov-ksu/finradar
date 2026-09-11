import { defineStore } from 'pinia'
import { ref } from 'vue'

export interface Toast {
  id: number
  text: string
  kind: 'success' | 'danger' | 'info'
}

export const useUiStore = defineStore('ui', () => {
  const sofiaOpen = ref(false)
  const sofiaPendingQuestion = ref<string | null>(null)
  const toasts = ref<Toast[]>([])
  /** Tickers picked in the screener to be sent to the optimiser. */
  const screenerSelection = ref<Set<string>>(new Set())

  function openSofia(question?: string) {
    sofiaOpen.value = true
    if (question) sofiaPendingQuestion.value = question
  }
  function closeSofia() {
    sofiaOpen.value = false
  }
  let seq = 0
  function toast(text: string, kind: Toast['kind'] = 'success') {
    const id = ++seq
    toasts.value.push({ id, text, kind })
    setTimeout(() => (toasts.value = toasts.value.filter((t) => t.id !== id)), 3500)
  }
  function toggleSelection(ticker: string) {
    const next = new Set(screenerSelection.value)
    if (next.has(ticker)) next.delete(ticker)
    else next.add(ticker)
    screenerSelection.value = next
  }
  function clearSelection() {
    screenerSelection.value = new Set()
  }

  return {
    sofiaOpen,
    sofiaPendingQuestion,
    toasts,
    screenerSelection,
    openSofia,
    closeSofia,
    toast,
    toggleSelection,
    clearSelection,
  }
})
