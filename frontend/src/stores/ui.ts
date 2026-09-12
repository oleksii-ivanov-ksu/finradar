import { defineStore } from 'pinia'
import { ref } from 'vue'
import type { TransactionKind } from '@/api/types'

export interface Toast {
  id: number
  text: string
  kind: 'success' | 'danger' | 'info'
}

export const useUiStore = defineStore('ui', () => {
  const toasts = ref<Toast[]>([])
  /** Tickers picked in the screener to be sent to the optimiser. */
  const screenerSelection = ref<Set<string>>(new Set())
  /** Global "add operation" modal (mounted once in AppLayout). */
  const operationOpen = ref(false)
  const operationPreset = ref<{ ticker?: string; kind?: TransactionKind } | null>(null)
  /** Bumped after every saved operation so lists can reload. */
  const operationsVersion = ref(0)

  function openOperation(preset?: { ticker?: string; kind?: TransactionKind }) {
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
    toasts,
    screenerSelection,
    operationOpen,
    operationPreset,
    operationsVersion,
    openOperation,
    closeOperation,
    operationSaved,
    toast,
    toggleSelection,
    clearSelection,
  }
})
