<script setup lang="ts">
import { IconEraser, IconHistory, IconPlus, IconSend, IconTrash } from '@tabler/icons-vue'
import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { useRoute, useRouter } from 'vue-router'

import {
  assistantApi,
  type ActionStatus,
  type ChatMessage,
  type ChatSession,
  type Quota,
} from '@/api/assistant'
import { errorMessage } from '@/api/errors'
import { track } from '@/api/research'
import PageHeader from '@/components/PageHeader.vue'
import SubNav from '@/components/SubNav.vue'
import MessageBlocks from '@/components/sofia/MessageBlocks.vue'
import { useDemo } from '@/composables/useDemo'
import { usePortfolioStore } from '@/stores/portfolio'
import { useUiStore } from '@/stores/ui'
import { fmtBps, fmtDate, fmtDateShort, fmtDateTime } from '@/utils/format'
import { renderMarkdownLite } from '@/utils/markdown'

const portfolio = usePortfolioStore()
const ui = useUiStore()
const route = useRoute()
const router = useRouter()
const { t, locale } = useI18n()
const { isDemo } = useDemo()

/** One pane at a time: the conversation itself or the history of chats, both full width. */
const view = ref<'chat' | 'history'>('chat')
const tabs = computed(() => [
  { value: 'chat', label: t('sofia.tabs.chat') },
  { value: 'history', label: t('sofia.tabs.history', { n: sessionsTotal.value }) },
])
const sessions = ref<ChatSession[]>([])
const current = ref<ChatSession | null>(null)
const messages = ref<ChatMessage[]>([])
const input = ref('')
const busy = ref(false)
const loading = ref(false)
const error = ref<string | null>(null)
const list = ref<HTMLDivElement | null>(null)
const actionBusy = ref(false)
let pollTimer: number | undefined
/** Request quota: refreshed after every question; a 429 fills `blocked` until `reset_at`. */
const quota = ref<Quota | null>(null)
const now = ref(Date.now())
let clock: number | undefined
const blocked = computed(() => {
  const q = quota.value
  if (!q || q.allowed) return null
  const window = q.blocked_by === 'week' ? q.week : q.minute
  if (new Date(window.reset_at).getTime() <= now.value) return null
  return window
})
const secondsLeft = computed(() =>
  blocked.value
    ? Math.max(1, Math.ceil((new Date(blocked.value.reset_at).getTime() - now.value) / 1000))
    : 0,
)
const inputDisabled = computed(() => busy.value || blocked.value !== null || isDemo.value)
async function loadQuota() {
  try {
    quota.value = await assistantApi.quota()
  } catch {
    quota.value = null
  }
}
function blockedText(): string {
  const w = blocked.value
  if (!w) return ''
  return w.scope === 'week'
    ? t('sofia.quota.week', { limit: w.limit, date: fmtDateTime(w.reset_at) })
    : t('sofia.quota.minute', { seconds: secondsLeft.value })
}

const suggestions = computed(() => {
  const tickers = (portfolio.valuation?.positions ?? []).map((p) => p.ticker)
  const top = tickers[0] ?? 'CAT'
  return [
    t('sofia.q.weight', { ticker: top }),
    t('sofia.q.filing', { ticker: top }),
    t('sofia.q.performance', { ticker: top }),
    t('sofia.q.report', { ticker: top }),
    t('sofia.q.changes'),
    t('sofia.q.recompute'),
    t('sofia.q.calendar'),
  ]
})

async function scrollDown() {
  await nextTick()
  if (list.value) list.value.scrollTop = list.value.scrollHeight
}
/** The history shows ten chats a page; scrolling to the end appends the next page. */
const PAGE = 10
const sessionsTotal = ref(0)
const loadingMore = ref(false)
const listEnd = ref<HTMLDivElement | null>(null)
const hasMore = computed(() => sessions.value.length < sessionsTotal.value)
let observer: IntersectionObserver | undefined
async function loadSessions() {
  const keep = Math.max(PAGE, sessions.value.length)
  const page = await assistantApi.sessions(portfolio.selected?.id ?? null, keep, 0)
  sessions.value = page.results
  sessionsTotal.value = page.total
}
async function loadMoreSessions() {
  if (loadingMore.value || !hasMore.value) return
  loadingMore.value = true
  try {
    const page = await assistantApi.sessions(
      portfolio.selected?.id ?? null,
      PAGE,
      sessions.value.length,
    )
    const known = new Set(sessions.value.map((s) => s.id))
    sessions.value.push(...page.results.filter((s) => !known.has(s.id)))
    sessionsTotal.value = page.total
  } finally {
    loadingMore.value = false
  }
}
watch(listEnd, (el) => {
  observer?.disconnect()
  if (!el) return
  observer = new IntersectionObserver(
    (entries) => {
      if (entries.some((e) => e.isIntersecting)) void loadMoreSessions()
    },
    { root: el.parentElement, threshold: 0.1 },
  )
  observer.observe(el)
})
/** Which chat is open comes from the URL: `/sofia` = a fresh, not yet created chat,
 *  `/sofia/<id>` = a stored conversation. A session row is created only on the first message. */
const routeSessionId = computed(() =>
  typeof route.params.sessionId === 'string' ? route.params.sessionId : '',
)
function open(session: ChatSession) {
  void router.push({ name: 'sofia', params: { sessionId: session.id } })
}
async function showSession(sessionId: string) {
  view.value = 'chat'
  loading.value = true
  error.value = null
  try {
    const [session, history] = await Promise.all([
      assistantApi.getSession(sessionId),
      assistantApi.messages(sessionId),
    ])
    if (routeSessionId.value !== sessionId) return // the person moved on meanwhile
    current.value = session
    messages.value = history
  } catch (e) {
    current.value = null
    messages.value = []
    error.value = errorMessage(e)
  } finally {
    loading.value = false
  }
  await scrollDown()
}
function showFresh() {
  current.value = null
  messages.value = []
  error.value = null
  view.value = 'chat'
}
async function ensureCurrent(): Promise<ChatSession> {
  if (current.value) return current.value
  const session = await assistantApi.session(
    portfolio.selected?.id ?? null,
    portfolio.asOfDate,
    true,
  )
  current.value = session
  messages.value = []
  await router.replace({ name: 'sofia', params: { sessionId: session.id } })
  void loadSessions()
  return session
}
function newChat() {
  input.value = ''
  if (routeSessionId.value) void router.push({ name: 'sofia' })
  else showFresh()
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
  if (current.value?.id === session.id || routeSessionId.value === session.id) {
    view.value = 'history'
    await router.push({ name: 'sofia' })
    view.value = 'history'
  }
}
async function send(text = input.value.trim()) {
  if (!text || busy.value || blocked.value) return
  input.value = ''
  error.value = null
  busy.value = true
  track('sofia.asked', { length: text.length })
  messages.value.push({
    id: `local-${Date.now()}`,
    role: 'user',
    text,
    blocks: [],
    citations: [],
    model: '',
    created_at: new Date().toISOString(),
  })
  await scrollDown()
  try {
    const session = await ensureCurrent()
    const reply = await assistantApi.ask(session.id, text)
    messages.value.push(reply)
    track('sofia.answered', {
      blocks: reply.blocks.map((b) => b.type),
      pending: reply.blocks.some((b) => b.type === 'pending_action'),
    })
    await loadSessions()
    current.value = sessions.value.find((s) => s.id === session.id) ?? session
    if (reply.blocks.some((b) => b.type === 'notice' && b.data.code === 'context_switched'))
      await syncContext(current.value)
    void loadQuota()
  } catch (e) {
    const data = (e as { response?: { status?: number; data?: { code?: string; quota?: Quota } } })
      .response
    if (data?.status === 429 && data.data?.quota) {
      quota.value = data.data.quota
      messages.value = messages.value.filter((m) => !m.id.startsWith('local-'))
      input.value = text
    } else {
      error.value = errorMessage(e)
    }
  } finally {
    busy.value = false
    await scrollDown()
  }
}
/** Patch the status of a pending-action card in place (the server mirrors it too). */
function patchAction(actionId: string, status: ActionStatus, error = '') {
  for (const m of messages.value) {
    for (const b of m.blocks ?? []) {
      if (b.type === 'pending_action' && b.data.action_id === actionId) {
        b.data.status = status
        if (error) b.data.error = error
      }
    }
  }
}
async function refreshPortfolio() {
  portfolio.invalidate()
  await portfolio.load(true)
  if (portfolio.selected) await portfolio.loadValuation(true)
}
async function appendAfter(session: ChatSession, lastId: string) {
  const fresh = await assistantApi.messages(session.id, lastId)
  const known = new Set(messages.value.map((m) => m.id))
  for (const m of fresh) if (!known.has(m.id)) messages.value.push(m)
  await scrollDown()
}
function pollAction(session: ChatSession, actionId: string) {
  window.clearInterval(pollTimer)
  const lastId = messages.value[messages.value.length - 1]?.id ?? ''
  pollTimer = window.setInterval(async () => {
    try {
      const a = await assistantApi.action(session.id, actionId)
      if (a.status === 'running') return
      window.clearInterval(pollTimer)
      patchAction(actionId, a.status, a.error)
      await appendAfter(session, lastId)
      if (a.status === 'executed') await refreshPortfolio()
      actionBusy.value = false
    } catch (e) {
      window.clearInterval(pollTimer)
      actionBusy.value = false
      error.value = errorMessage(e)
    }
  }, 1500)
}
async function confirmAction(actionId: string, argsHash: string, ack: boolean) {
  if (!current.value || actionBusy.value) return
  const session = current.value
  actionBusy.value = true
  error.value = null
  track('sofia.action_confirmed', { action_id: actionId, ack })
  try {
    const res = await assistantApi.confirm(session.id, actionId, argsHash, ack)
    patchAction(actionId, res.action.status, res.action.error)
    if (res.status === 202 || res.action.status === 'running') {
      pollAction(session, actionId)
      return
    }
    const known = new Set(messages.value.map((m) => m.id))
    for (const m of res.messages) if (!known.has(m.id)) messages.value.push(m)
    if (res.action.status === 'executed') await refreshPortfolio()
    actionBusy.value = false
  } catch (e) {
    actionBusy.value = false
    const data = (
      e as { response?: { data?: { action?: { status?: ActionStatus; error?: string } } } }
    ).response?.data
    if (data?.action?.status) patchAction(actionId, data.action.status, data.action.error)
    error.value = errorMessage(e)
  } finally {
    await scrollDown()
  }
}
async function cancelAction(actionId: string) {
  if (!current.value) return
  track('sofia.action_cancelled', { action_id: actionId })
  try {
    const a = await assistantApi.cancel(current.value.id, actionId)
    patchAction(actionId, a.status)
  } catch (e) {
    error.value = errorMessage(e)
  }
}
function quickReply(text: string) {
  track('sofia.chip_clicked', { length: text.length })
  void send(text)
}
/** Sofia may switch the session's portfolio / as-of (announced in a notice): follow it. */
async function syncContext(session: ChatSession) {
  const fresh = await assistantApi.getSession(session.id)
  current.value = { ...session, ...fresh }
  if (fresh.portfolio && fresh.portfolio !== portfolio.selected?.id)
    portfolio.select(fresh.portfolio)
  if ((fresh.as_of ?? null) !== (portfolio.asOfDate ?? null)) portfolio.setAsOf(fresh.as_of ?? null)
}
function sourceLine(m: ChatMessage): string {
  return `${t('sofia.sources')}: ${m.citations.map((c, i) => `[${i + 1}] ${c.filing_type} ${c.ticker}, ${fmtDate(c.filing_date)}`).join(' · ')} · ${t('sofia.chain')}`
}
function title(s: ChatSession): string {
  return s.title || t('sofia.untitled')
}

async function init() {
  clock = window.setInterval(() => (now.value = Date.now()), 1000)
  void loadQuota()
  await portfolio.load()
  if (portfolio.selected) await portfolio.loadValuation()
  void loadSessions()
  // deep link: /sofia?q=… starts a fresh chat with the question already sent
  const pending = typeof route.query.q === 'string' ? route.query.q : ''
  if (pending) {
    await router.replace({ name: 'sofia' })
    showFresh()
    await send(pending)
    return
  }
  if (routeSessionId.value) await showSession(routeSessionId.value)
  else {
    showFresh()
    if (isDemo.value) view.value = 'history' // demo: the seeded explanations are the content
  }
}
watch(routeSessionId, async (id, previous) => {
  if (id === previous) return
  if (id) {
    if (current.value?.id !== id) await showSession(id)
  } else {
    showFresh()
  }
})
onMounted(init)
onBeforeUnmount(() => {
  window.clearInterval(pollTimer)
  window.clearInterval(clock)
  observer?.disconnect()
})
watch(blocked, (value, previous) => {
  if (previous && !value) void loadQuota()
})
watch(
  () => [portfolio.selected?.id, portfolio.asOfDate],
  async ([pid, asOf], [previousPid, previousAsOf]) => {
    // The getter returns a fresh array, so it fires on any store update: react to real switches.
    if (previousPid === undefined || (pid === previousPid && asOf === previousAsOf)) return
    // Sofia herself may have moved the session to this context: keep the conversation.
    if (current.value && current.value.portfolio === pid && (current.value.as_of ?? null) === asOf)
      return
    void loadSessions()
    if (routeSessionId.value) await router.push({ name: 'sofia' })
    else showFresh()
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
      <span v-if="isDemo" class="xs mut">{{ t('sofia.demoNote') }}</span>
      <button v-else type="button" class="btn btn-primary" @click="newChat">
        <IconPlus class="ic sm" :size="16" />{{ t('sofia.newChat') }}
      </button>
    </template>
  </PageHeader>

  <SubNav v-model="view" :tabs="tabs" class="mb16" />

  <template v-if="view === 'history'">
    <div class="card">
      <div class="card-h">
        <div class="card-title">{{ t('sofia.chats') }}</div>
        <span class="xs mut">{{ sessionsTotal }}</span>
      </div>
      <div v-if="!sessions.length" class="card-b sm mut">{{ t('sofia.noChats') }}</div>
      <div v-else class="chat-list-scroll">
        <table class="tbl">
          <thead>
            <tr>
              <th>{{ t('sofia.history.title') }}</th>
              <th class="num">{{ t('sofia.history.messages') }}</th>
              <th>{{ t('sofia.history.last') }}</th>
              <th>{{ t('sofia.history.asOf') }}</th>
              <th></th>
            </tr>
          </thead>
          <tbody>
            <tr
              v-for="s in sessions"
              :key="s.id"
              class="rowlink"
              :class="{ changed: current?.id === s.id }"
              tabindex="0"
              @click="open(s)"
              @keydown.enter="open(s)"
            >
              <td class="chat-title">{{ title(s) }}</td>
              <td class="num">{{ s.message_count }}</td>
              <td class="nowrap">{{ fmtDateShort(s.last_message_at ?? s.updated_at) }}</td>
              <td class="nowrap mut">{{ s.as_of ? fmtDate(s.as_of) : t('common.today') }}</td>
              <td class="num">
                <button
                  v-if="!isDemo"
                  type="button"
                  class="icon-btn"
                  :aria-label="t('sofia.delete')"
                  :title="t('sofia.delete')"
                  @click.stop="removeSession(s)"
                >
                  <IconTrash class="ic sm" :size="15" />
                </button>
              </td>
            </tr>
          </tbody>
        </table>
        <div v-if="hasMore || loadingMore" ref="listEnd" class="chat-more xs mut">
          {{
            loadingMore
              ? t('common.loading')
              : t('sofia.moreChats', { n: sessionsTotal - sessions.length })
          }}
        </div>
      </div>
    </div>
    <div class="card mt16">
      <div class="card-h">
        <div class="card-title">{{ t('sofia.aboutTitle') }}</div>
      </div>
      <div class="card-b sm">
        <div>{{ t('sofia.about1') }}</div>
        <div class="mt8 mut">{{ t('sofia.note') }}</div>
      </div>
    </div>
  </template>

  <div v-else class="card chat-card chat-card-wide">
    <div class="sofia-h">
      <div class="sofia-av">{{ locale === 'uk' ? 'С' : 'S' }}</div>
      <div style="flex: 1; min-width: 0">
        <b>{{ current ? title(current) : t('sofia.name') }}</b>
        <div class="xs mut">
          {{ t('sofia.context', { name: portfolio.selected?.name ?? t('sofia.noPortfolio') }) }}
          <template v-if="portfolio.asOfDate">
            · {{ t('sofia.asOf') }} {{ fmtDate(portfolio.asOfDate) }}</template
          >
          <template v-if="quota">
            ·
            {{
              t('sofia.quota.remaining', { n: quota.week.remaining, limit: quota.week.limit })
            }}</template
          >
        </div>
      </div>
      <button type="button" class="btn btn-sm" @click="view = 'history'">
        <IconHistory class="ic sm" :size="15" />{{ t('sofia.tabs.historyShort') }}
      </button>
      <button
        v-if="!isDemo"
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
      <template v-else-if="!messages.length && isDemo">
        <div class="msg bot">{{ t('sofia.demoGreeting') }}</div>
        <button type="button" class="btn btn-sm" @click="view = 'history'">
          <IconHistory class="ic sm" :size="15" />{{ t('sofia.tabs.historyShort') }}
        </button>
      </template>
      <template v-else-if="!messages.length">
        <div class="msg bot">{{ t('sofia.greeting') }}</div>
        <div class="chips">
          <button
            v-for="q in suggestions"
            :key="q"
            type="button"
            class="btn btn-sm"
            :disabled="inputDisabled"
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
        :class="[m.role === 'user' ? 'me' : 'bot', { 'has-blocks': m.blocks?.length }]"
      >
        <template v-if="m.role === 'assistant' && m.blocks?.length">
          <MessageBlocks
            :blocks="m.blocks"
            :busy="busy || actionBusy || blocked !== null"
            @send="quickReply"
            @confirm="confirmAction"
            @cancel="cancelAction"
          />
        </template>
        <div
          v-else-if="m.role === 'assistant'"
          class="md"
          v-html="renderMarkdownLite(m.text)"
        ></div>
        <div v-else style="white-space: pre-wrap">{{ m.text }}</div>
        <div v-if="m.citations.length && !m.blocks?.length" class="src">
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
      <div v-if="busy" class="xs mut" role="status">{{ t('sofia.thinking') }}</div>
      <div v-else-if="actionBusy" class="xs mut" role="status">
        {{ t('sofia.actions.running') }}
      </div>
      <div v-if="error" class="alert warn mt8">
        <div class="sm">{{ error }}</div>
      </div>
      <div v-if="blocked" class="alert warn mt8" role="status" aria-live="polite">
        <div class="sm">{{ blockedText() }}</div>
      </div>
    </div>
    <div v-if="isDemo" class="sofia-in sofia-in-demo xs mut">{{ t('sofia.demoInput') }}</div>
    <form v-else class="sofia-in" @submit.prevent="send()">
      <input
        v-model="input"
        type="text"
        :placeholder="blocked ? blockedText() : t('sofia.placeholder')"
        :aria-label="t('sofia.placeholder')"
        :disabled="inputDisabled"
      />
      <button
        type="submit"
        class="btn btn-primary"
        :aria-label="t('sofia.send')"
        :disabled="inputDisabled || !input.trim()"
      >
        <IconSend class="ic" :size="18" />
      </button>
    </form>
  </div>
</template>
