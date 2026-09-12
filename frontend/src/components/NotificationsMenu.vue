<script setup lang="ts">
import { IconBell } from '@tabler/icons-vue'
import { onBeforeUnmount, onMounted, ref } from 'vue'
import { useI18n } from 'vue-i18n'
import { useRouter } from 'vue-router'

import { notificationsApi, type Notification } from '@/api/notifications'
import { fmtDate } from '@/utils/format'

const router = useRouter()
const { t } = useI18n()
const open = ref(false)
const unread = ref(0)
const items = ref<Notification[]>([])
let timer: number | undefined

async function load() {
  try {
    const data = await notificationsApi.list()
    unread.value = data.unread
    items.value = data.results
  } catch {
    /* keep the last known state */
  }
}
async function toggle() {
  open.value = !open.value
  if (open.value && unread.value) {
    await notificationsApi.markRead()
    unread.value = 0
  }
}
function go(n: Notification) {
  open.value = false
  if (n.kind === 'new_signal' && n.payload.ticker)
    router.push({ name: 'company', params: { ticker: String(n.payload.ticker) } })
  else router.push({ name: 'portfolio', params: { tab: 'optimize' } })
}
onMounted(() => {
  load()
  timer = window.setInterval(load, 60_000)
})
onBeforeUnmount(() => window.clearInterval(timer))
</script>

<template>
  <div style="position: relative">
    <button
      type="button"
      class="icon-btn"
      :aria-label="t('nav.notifications')"
      :aria-expanded="open"
      @click="toggle"
    >
      <IconBell class="ic" :size="18" /><span v-if="unread" class="dot"></span>
    </button>
    <div
      v-if="open"
      class="card"
      style="
        position: absolute;
        right: 0;
        top: 40px;
        width: 360px;
        z-index: 60;
        box-shadow: 0 8px 24px rgba(24, 36, 51, 0.12);
      "
    >
      <div class="card-h">
        <div class="card-title">{{ t('notifications.title') }}</div>
      </div>
      <div style="max-height: 360px; overflow: auto">
        <button
          v-for="n in items"
          :key="n.id"
          type="button"
          class="newsitem"
          style="
            width: 100%;
            text-align: left;
            background: none;
            border: 0;
            border-bottom: 1px solid var(--border);
            cursor: pointer;
          "
          @click="go(n)"
        >
          <div style="flex: 1">
            <div class="nt">{{ n.title }}</div>
            <div class="nm">{{ fmtDate(n.created_at) }} · {{ n.text }}</div>
          </div>
        </button>
        <div v-if="!items.length" class="empty">{{ t('notifications.none') }}</div>
      </div>
    </div>
  </div>
</template>
