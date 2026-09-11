import { api } from '@/api/client'

/**
 * Research interaction log. Events are buffered and flushed in batches; the backend
 * discards them unless the user gave consent, so callers never need to branch.
 */
const UI_VERSION = '0.1.0'
let buffer: {
  action: string
  payload: Record<string, unknown>
  client_time: string
  ui_version: string
}[] = []
let timer: number | undefined

export function track(action: string, payload: Record<string, unknown> = {}) {
  buffer.push({ action, payload, client_time: new Date().toISOString(), ui_version: UI_VERSION })
  window.clearTimeout(timer)
  timer = window.setTimeout(flush, 2000)
}

export async function flush() {
  if (!buffer.length) return
  const events = buffer
  buffer = []
  try {
    await api.post('/research/events/', { events })
  } catch {
    /* research logging must never break the main flow */
  }
}
