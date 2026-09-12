<script setup lang="ts">
import { IconEraser, IconPlus, IconSend, IconTrash } from '@tabler/icons-vue'
import { computed, nextTick, onMounted, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { useRoute, useRouter } from 'vue-router'

import { assistantApi, type ChatMessage, type ChatSession } from '@/api/assistant'
import { errorMessage } from '@/api/errors'
import { track } from '@/api/research'
import PageHeader from '@/components/PageHeader.vue'
import { usePortfolioStore } from '@/stores/portfolio'
import { useUiStore } from '@/stores/ui'
import { fmtBps, fmtDate, fmtDateShort } from '@/utils/format'
import { renderMarkdownLite } from '@/utils/markdown'

const portfolio = usePortfolioStore()
const ui = useUiStore()
const route = useRoute()
const router = useRouter()
const { t, locale } = useI18n()

const sessions = ref<ChatSession[]>([])
const current = ref<ChatSession | null>(null)
const messages = ref<ChatMessage[]>([])
const input = ref('')
const busy = ref(false)
const loading = ref(false)
const error = ref<string | null>(null)
const list = ref<HTMLDivElement | null>(null)

const suggestions = computed(() => {
  const tickers = (portfolio.valuation?.positions ?? []).map((p) => p.ticker)
  const top = tickers[0] ?? 'NVDA'
  return [
    t('sofia.q.weight', { ticker: top }),
    t('sofia.q.risks'),
    t('sofia.q.changes'),
    t('sofia.q.profile'),
  ]
})

async function scrollDown() {
  await nextTick()
  if (list.value) list.value.scrollTop = list.value.scrollHeight
}
async function loadSessions() {
  sessions.value = await assistantApi.sessions(portfolio.selected?.id ?? null)
}
async function open(session: ChatSession) {
  current.value = session
  loading.value = true
  error.value = null
  try {
    messages.value = await assistantApi.messages(session.id)
  } catch (e) {
    error.value = errorMessage(e)
  } finally {
    loading.value = false
  }
  await scrollDown()
}
async function ensureCurrent(): Promise<ChatSession> {
  if (current.value) return current.value
  const session = await assistantApi.session(portfolio.selected?.id ?? null, portfolio.asOfDate)
  await loadSessions()
  current.value = sessions.value.find((s) => s.id === session.id) ?? session
  messages.value = await assistantApi.messages(session.id)
  return current.value
}
async function newChat() {
  error.value = null
  const session = await assistantApi.session(
    portfolio.selected?.id ?? null,
    portfolio.asOfDate,
    true,
  )
  await loadSessions()
  current.value = sessions.value.find((s) => s.id === session.id) ?? session
  messages.value = []
}
async function clearChat() {
  if (!current.value) return
  await assistantApi.clear(current.value.id)
  messages.value = []
  ui.toast(t('sofia.cleared'))
  await loadSessions()
  current.value = sessions.value.find((s) => s.id === current.value?.id) ?? current.value
}
async function removeSession(session: ChatSession) {
  await assistantApi.deleteSession(session.id)
  ui.toast(t('sofia.deleted'))
  await loadSessions()
  if (current.value?.id === session.id) {
    current.value = null
    messages.value = []
    if (sessions.value[0]) await open(sessions.value[0])
  }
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
    created_at: new Date().toISOString(),
  })
  await scrollDown()
  try {
    const session = await ensureCurrent()
    messages.value.push(await assistantApi.ask(session.id, text))
    await loadSessions()
    current.value = sessions.value.find((s) => s.id === session.id) ?? session
  } catch (e) {
    error.value = errorMessage(e)
  } finally {
    busy.value = false
    await scrollDown()
  }
}
function sourceLine(m: ChatMessage): string {
  return `${t('sofia.sources')}: ${m.citations.map((c, i) => `[${i + 1}] ${c.filing_type} ${c.ticker}, ${fmtDate(c.filing_date)}`).join(' · ')} · ${t('sofia.chain')}`
}
function title(s: ChatSession): string {
  return s.title || t('sofia.untitled')
}

async function init() {
  await portfolio.load()
  if (portfolio.selected) await portfolio.loadValuation()
  await loadSessions()
  // deep link: /sofia?q=… asks in the latest chat; add new=1 to start a fresh one first
  const pending = typeof route.query.q === 'string' ? route.query.q : ''
  const fresh = route.query.new === '1'
  if (pending || fresh) {
    await router.replace({ name: 'sofia' })
    if (fresh) await newChat()
    if (pending) await send(pending)
    return
  }
  if (sessions.value[0]) await open(sessions.value[0])
}
onMounted(init)
watch(
  () => [portfolio.selected?.id, portfolio.asOfDate],
  async () => {
    current.value = null
    messages.value = []
    await loadSessions()
    if (sessions.value[0]) await open(sessions.value[0])
  },
)
</script>

<template>
  <PageHeader
    :pretitle="t('sofia.context', { name: portfolio.selected?.name ?? t('sofia.noPortfolio') })"
    :title="t('sofia.name')"
    :sub="t('sofia.pageSub')"
  >
    <template #actions>
      <button type="button" class="btn btn-primary" @click="newChat">
        <IconPlus class="ic sm" :size="16" />{{ t('sofia.newChat') }}
      </button>
    </template>
  </PageHeader>

  <div class="grid g-38">
    <div class="grid" style="grid-template-columns: 1fr; gap: 16px; align-content: start">
      <div class="card">
        <div class="card-h">
          <div class="card-title">{{ t('sofia.chats') }}</div>
          <span class="xs mut">{{ sessions.length }}</span>
        </div>
        <div v-if="!sessions.length" class="card-b sm mut">{{ t('sofia.noChats') }}</div>
        <div v-else class="chat-list">
          <div
            v-for="s in sessions"
            :key="s.id"
            class="chat-item"
            :class="{ on: current?.id === s.id }"
            role="button"
            tabindex="0"
            @click="open(s)"
            @keydown.enter="open(s)"
          >
            <div style="min-width: 0; flex: 1">
              <div class="sm chat-title">{{ title(s) }}</div>
              <div class="xs mut">
                {{ s.message_count }} {{ t('sofia.msgs') }} ·
                {{ fmtDateShort(s.last_message_at ?? s.updated_at) }}
                <template v-if="s.as_of"> · {{ t('sofia.asOf') }} {{ fmtDate(s.as_of) }}</template>
              </div>
            </div>
            <button
              type="button"
              class="icon-btn"
              :aria-label="t('sofia.delete')"
              :title="t('sofia.delete')"
              @click.stop="removeSession(s)"
            >
              <IconTrash class="ic sm" :size="15" />
            </button>
          </div>
        </div>
      </div>
      <div class="card">
        <div class="card-h">
          <div class="card-title">{{ t('sofia.aboutTitle') }}</div>
        </div>
        <div class="card-b sm">
          <div>{{ t('sofia.about1') }}</div>
          <div class="mt8 mut">{{ t('sofia.note') }}</div>
        </div>
      </div>
    </div>

    <div class="card chat-card">
      <div class="sofia-h">
        <div class="sofia-av">{{ locale === 'uk' ? 'С' : 'S' }}</div>
        <div style="flex: 1; min-width: 0">
          <b>{{ current ? title(current) : t('sofia.name') }}</b>
          <div class="xs mut">
            {{ t('sofia.context', { name: portfolio.selected?.name ?? t('sofia.noPortfolio') }) }}
            <template v-if="portfolio.asOfDate">
              · {{ t('sofia.asOf') }} {{ fmtDate(portfolio.asOfDate) }}</template
            >
          </div>
        </div>
        <button
          type="button"
          class="btn btn-sm"
          :disabled="!current || !messages.length || busy"
          @click="clearChat"
        >
          <IconEraser class="ic sm" :size="15" />{{ t('sofia.clear') }}
        </button>
      </div>
      <div ref="list" class="sofia-msgs chat-msgs" aria-live="polite">
        <div v-if="loading" class="xs mut">{{ t('common.loading') }}</div>
        <template v-else-if="!messages.length">
          <div class="msg bot">{{ t('sofia.greeting') }}</div>
          <div class="chips">
            <button
              v-for="q in suggestions"
              :key="q"
              type="button"
              class="btn btn-sm"
              :disabled="busy"
              @click="send(q)"
            >
              {{ q }}
            </button>
          </div>
        </template>
        <div
          v-for="m in messages"
          :key="m.id"
          class="msg"
          :class="m.role === 'user' ? 'me' : 'bot'"
        >
          <div v-if="m.role === 'assistant'" class="md" v-html="renderMarkdownLite(m.text)"></div>
          <div v-else style="white-space: pre-wrap">{{ m.text }}</div>
          <div v-if="m.citations.length" class="src">
            <div>{{ sourceLine(m) }}</div>
            <div v-for="(c, i) in m.citations" :key="`${c.view_id}-${c.position}`" class="mt4">
              [{{ i + 1 }}]
              <RouterLink :to="{ name: 'company', params: { ticker: c.ticker } }">{{
                c.ticker
              }}</RouterLink>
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
        <button
          type="submit"
          class="btn btn-primary"
          :aria-label="t('sofia.send')"
          :disabled="busy"
        >
          <IconSend class="ic" :size="18" />
        </button>
      </form>
    </div>
  </div>
</template>
