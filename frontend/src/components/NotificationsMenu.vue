<script setup lang="ts">
import { IconBell } from '@tabler/icons-vue'
import { onBeforeUnmount, onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'

import { notificationsApi, type Notification } from '@/api/notifications'
import { fmtDate } from '@/utils/format'

const router = useRouter()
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
  <div class="position-relative">
    <button
      type="button"
      class="btn btn-icon btn-ghost-secondary position-relative"
      aria-label="Сповіщення"
      :aria-expanded="open"
      @click="toggle"
    >
      <IconBell :size="18" />
      <span v-if="unread" class="badge bg-red badge-notification badge-pill">{{ unread }}</span>
    </button>
    <div
      v-if="open"
      class="card position-absolute end-0 mt-1 shadow"
      style="width: 360px; z-index: 1040"
    >
      <div class="card-header py-2"><h4 class="card-title mb-0">Сповіщення</h4></div>
      <div class="list-group list-group-flush" style="max-height: 360px; overflow: auto">
        <button
          v-for="n in items"
          :key="n.id"
          type="button"
          class="list-group-item list-group-item-action text-start"
          @click="go(n)"
        >
          <div class="d-flex justify-content-between">
            <strong class="small">{{ n.title }}</strong
            ><span class="text-secondary small">{{ fmtDate(n.created_at) }}</span>
          </div>
          <div class="text-secondary small">{{ n.text }}</div>
        </button>
        <div v-if="!items.length" class="list-group-item text-secondary small">
          Сповіщень ще немає.
        </div>
      </div>
    </div>
  </div>
</template>
