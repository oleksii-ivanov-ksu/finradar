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
  /** Global "add operation" modal (mounted once in AppLayout). */
  const operationOpen = ref(false)
  const operationPreset = ref<{ ticker?: string; kind?: 'buy' | 'sell' } | null>(null)
  /** Bumped after every saved operation so lists can reload. */
  const operationsVersion = ref(0)

  function openSofia(question?: string) {
    sofiaOpen.value = true
    if (question) sofiaPendingQuestion.value = question
  }
  function closeSofia() {
    sofiaOpen.value = false
  }
  function openOperation(preset?: { ticker?: string; kind?: 'buy' | 'sell' }) {
    operationPreset.value = preset ?? null
    operationOpen.value = true
  }
  function closeOperation() {
    operationOpen.value = false
  }
  function operationSaved() {
    operationsVersion.value += 1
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
    operationOpen,
    operationPreset,
    operationsVersion,
    openOperation,
    closeOperation,
    operationSaved,
    openSofia,
    closeSofia,
    toast,
    toggleSelection,
    clearSelection,
  }
})
