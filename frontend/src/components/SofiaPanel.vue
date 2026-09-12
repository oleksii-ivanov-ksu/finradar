<script setup lang="ts">
import { IconSend, IconX } from '@tabler/icons-vue'
import { nextTick, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'

import { assistantApi, type ChatMessage } from '@/api/assistant'
import { errorMessage } from '@/api/errors'
import { track } from '@/api/research'
import { usePortfolioStore } from '@/stores/portfolio'
import { useUiStore } from '@/stores/ui'
import { fmtBps, fmtDate } from '@/utils/format'

const ui = useUiStore()
const portfolio = usePortfolioStore()
const { t, locale } = useI18n()
const greeting = (): ChatMessage => ({
  id: 'greeting',
  role: 'assistant',
  text: t('sofia.greeting'),
  citations: [],
  model: '',
  created_at: '',
})
const input = ref('')
const messages = ref<ChatMessage[]>([greeting()])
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
    messages.value.push(await assistantApi.ask(id, text))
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
  () => [portfolio.selected?.id, portfolio.asOfDate, locale.value],
  () => {
    sessionId.value = null
    messages.value = [greeting()]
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
  return `${t('sofia.sources')}: ${m.citations.map((c, i) => `[${i + 1}] ${c.filing_type} ${c.ticker}, ${fmtDate(c.filing_date)}`).join(' · ')} · ${t('sofia.chain')}`
}
</script>

<template>
  <div class="scrim" :class="{ on: ui.sofiaOpen }" @click="ui.closeSofia()"></div>
  <aside
    class="sofia"
    :class="{ open: ui.sofiaOpen }"
    :aria-label="t('sofia.name')"
    :aria-hidden="!ui.sofiaOpen"
  >
    <div class="sofia-h">
      <div class="sofia-av">{{ locale === 'uk' ? 'С' : 'S' }}</div>
      <div style="flex: 1">
        <b>{{ t('sofia.name') }}</b>
        <div class="xs mut">
          {{ t('sofia.context', { name: portfolio.selected?.name ?? t('sofia.noPortfolio') }) }}
        </div>
      </div>
      <button
        type="button"
        class="icon-btn"
        :aria-label="t('common.close')"
        @click="ui.closeSofia()"
      >
        <IconX class="ic" :size="18" />
      </button>
    </div>
    <div ref="list" class="sofia-msgs" aria-live="polite">
      <div v-for="m in messages" :key="m.id" class="msg" :class="m.role === 'user' ? 'me' : 'bot'">
        <div style="white-space: pre-wrap">{{ m.text }}</div>
        <div v-if="m.citations.length" class="src">
          <div>{{ sourceLine(m) }}</div>
          <div v-for="(c, i) in m.citations" :key="`${c.view_id}-${c.position}`" class="mt4">
            [{{ i + 1 }}]
            <RouterLink
              :to="{ name: 'company', params: { ticker: c.ticker } }"
              @click="ui.closeSofia()"
              >{{ c.ticker }}</RouterLink
            >
            {{ fmtBps(c.view_bps) }} ({{ t(`common.${c.confidence}`) }})<span
              v-if="c.quote"
              lang="en"
            >
              — “{{ c.quote }}”</span
            >
            <a v-if="c.edgar_url" :href="c.edgar_url" target="_blank" rel="noopener">EDGAR ↗</a>
          </div>
        </div>
      </div>
      <div v-if="busy" class="xs mut">{{ t('sofia.thinking') }}</div>
      <div v-if="error" class="alert warn mt8">
        <div class="sm">{{ error }}</div>
      </div>
    </div>
    <form class="sofia-in" @submit.prevent="send()">
      <input
        v-model="input"
        type="text"
        :placeholder="t('sofia.placeholder')"
        :aria-label="t('sofia.placeholder')"
        :disabled="busy"
      />
      <button type="submit" class="btn btn-primary" :aria-label="t('sofia.send')" :disabled="busy">
        <IconSend class="ic" :size="18" />
      </button>
    </form>
    <div class="xs mut" style="padding: 0 14px 12px">{{ t('sofia.note') }}</div>
  </aside>
</template>
