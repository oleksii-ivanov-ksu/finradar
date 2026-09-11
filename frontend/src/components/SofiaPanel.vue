<script setup lang="ts">
import { IconSend } from '@tabler/icons-vue'
import { nextTick, ref, watch } from 'vue'

import { assistantApi, type ChatMessage } from '@/api/assistant'
import { errorMessage } from '@/api/errors'
import { track } from '@/api/research'
import { usePortfolioStore } from '@/stores/portfolio'
import { useUiStore } from '@/stores/ui'
import { fmtDate } from '@/utils/format'

const GREETING: ChatMessage = {
  id: 'greeting',
  role: 'assistant',
  text: 'Вітаю! Я пояснюю рекомендації системи простою мовою і завжди посилаюся на конкретні факти зі звітності. Запитайте, наприклад: «чому в портфелі NVIDIA має таку вагу?» або «які зараз ризики?».',
  citations: [],
  model: '',
  created_at: '',
}

const ui = useUiStore()
const portfolio = usePortfolioStore()
const input = ref('')
const messages = ref<ChatMessage[]>([GREETING])
const sessionId = ref<string | null>(null)
const busy = ref(false)
const error = ref<string | null>(null)
const list = ref<HTMLDivElement | null>(null)

async function ensureSession() {
  if (sessionId.value) return sessionId.value
  const session = await assistantApi.session(portfolio.selected?.id ?? null, portfolio.asOfDate)
  sessionId.value = session.id
  const history = await assistantApi.messages(session.id)
  if (history.length) messages.value = history
  return session.id
}

async function scrollDown() {
  await nextTick()
  if (list.value) list.value.scrollTop = list.value.scrollHeight
}

async function send(text = input.value.trim()) {
  if (!text || busy.value) return
  input.value = ''
  error.value = null
  busy.value = true
  track('sofia.asked', { length: text.length })
  messages.value.push({
    id: `local-${Date.now()}`,
    role: 'user',
    text,
    citations: [],
    model: '',
    created_at: '',
  })
  await scrollDown()
  try {
    const id = await ensureSession()
    const reply = await assistantApi.ask(id, text)
    messages.value.push(reply)
  } catch (e) {
    error.value = errorMessage(e)
  } finally {
    busy.value = false
    await scrollDown()
  }
}

watch(
  () => ui.sofiaOpen,
  async (open) => {
    if (open) {
      try {
        await ensureSession()
      } catch (e) {
        error.value = errorMessage(e)
      }
      await scrollDown()
    }
  },
)
watch(
  () => [portfolio.selected?.id, portfolio.asOfDate],
  () => {
    sessionId.value = null
    messages.value = [GREETING]
  },
)
watch(
  () => ui.sofiaPendingQuestion,
  (q) => {
    if (q) {
      ui.sofiaPendingQuestion = null
      send(q)
    }
  },
)

function sourceLine(m: ChatMessage): string {
  const parts = m.citations.map(
    (c, i) => `[${i + 1}] ${c.filing_type} ${c.ticker}, ${fmtDate(c.filing_date)}`,
  )
  return parts.length ? `Джерела: ${parts.join(' · ')} · ланцюжок: частка ← погляд ← цитати` : ''
}
</script>

<template>
  <div
    v-if="ui.sofiaOpen"
    class="offcanvas-backdrop fade show"
    role="presentation"
    @click="ui.closeSofia()"
  />
  <aside
    class="offcanvas offcanvas-end sofia-panel"
    :class="{ show: ui.sofiaOpen }"
    tabindex="-1"
    aria-labelledby="sofia-title"
    :aria-hidden="!ui.sofiaOpen"
  >
    <div class="offcanvas-header">
      <div class="d-flex align-items-center gap-2">
        <span class="avatar bg-purple-lt text-purple">С</span>
        <div>
          <h2 id="sofia-title" class="offcanvas-title mb-0">Софія</h2>
          <div class="text-secondary small">
            радник у контексті: {{ portfolio.selected?.name ?? 'портфель не обрано' }}
          </div>
        </div>
      </div>
      <button type="button" class="btn-close" aria-label="Закрити" @click="ui.closeSofia()" />
    </div>

    <div class="offcanvas-body d-flex flex-column">
      <div ref="list" class="flex-fill overflow-auto mb-3" aria-live="polite">
        <div
          v-for="m in messages"
          :key="m.id"
          class="mb-2 d-flex"
          :class="m.role === 'user' ? 'justify-content-end' : 'justify-content-start'"
        >
          <div
            class="rounded p-2"
            :class="m.role === 'user' ? 'bg-primary text-white' : 'bg-secondary-lt'"
            style="max-width: 88%"
          >
            <div style="white-space: pre-wrap">{{ m.text }}</div>
            <div v-if="m.citations.length" class="small text-secondary mt-2">
              <div>{{ sourceLine(m) }}</div>
              <ul class="list-unstyled mb-0 mt-1">
                <li v-for="(c, i) in m.citations" :key="`${c.view_id}-${c.position}`" class="mt-1">
                  [{{ i + 1 }}]
                  <RouterLink
                    :to="{ name: 'company', params: { ticker: c.ticker } }"
                    @click="ui.closeSofia()"
                    >{{ c.ticker }}</RouterLink
                  >
                  {{ c.view_bps > 0 ? '+' : '' }}{{ c.view_bps }} бп ({{ c.confidence }})
                  <span v-if="c.quote" class="font-monospace" lang="en">— “{{ c.quote }}”</span>
                  <a v-if="c.edgar_url" :href="c.edgar_url" target="_blank" rel="noopener"
                    >EDGAR ↗</a
                  >
                </li>
              </ul>
            </div>
          </div>
        </div>
        <div v-if="busy" class="text-secondary small ms-1">Софія думає…</div>
        <div v-if="error" class="alert alert-danger py-2 mt-2 mb-0" role="alert">{{ error }}</div>
      </div>

      <form class="input-group" @submit.prevent="send()">
        <input
          v-model="input"
          type="text"
          class="form-control"
          placeholder="Запитайте про портфель…"
          aria-label="Запитання до Софії"
          :disabled="busy"
        />
        <button
          type="submit"
          class="btn btn-primary btn-icon"
          aria-label="Надіслати"
          :disabled="busy"
        >
          <IconSend :size="18" />
        </button>
      </form>
      <p class="text-secondary small mt-2 mb-0">
        Софія пояснює, але не змінює портфель і не дає персональних порад «купуй/продавай».
      </p>
    </div>
  </aside>
</template>

<style scoped>
.offcanvas.show {
  visibility: visible;
  transform: none;
}
</style>
