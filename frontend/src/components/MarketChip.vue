<script setup lang="ts">
import { IconBuildingBank } from '@tabler/icons-vue'
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'
import { useI18n } from 'vue-i18n'

import { marketApi } from '@/api/market'
import type { ExchangeSession } from '@/api/types'
import { fmtDate, fmtDateShort } from '@/utils/format'

const { t, locale } = useI18n()
const sessions = ref<ExchangeSession[]>([])
const now = ref(Date.now())
const pinned = ref(false)
let poll = 0
let tick = 0

async function load() {
  try {
    sessions.value = await marketApi.exchanges()
  } catch {
    /* keep the last known state */
  }
}
onMounted(() => {
  load()
  poll = window.setInterval(load, 60_000)
  tick = window.setInterval(() => (now.value = Date.now()), 30_000)
})
onBeforeUnmount(() => {
  window.clearInterval(poll)
  window.clearInterval(tick)
})

const primary = computed(
  () => sessions.value.find((s) => s.exchange === 'NYSE') ?? sessions.value[0],
)

function countdown(iso: string | null): string {
  if (!iso) return ''
  const ms = new Date(iso).getTime() - now.value
  if (ms <= 0) return ''
  const h = Math.floor(ms / 3_600_000)
  const m = Math.floor((ms % 3_600_000) / 60_000)
  if (h >= 48) return t('market.inDays', { n: Math.round(h / 24) })
  return h ? t('market.inHm', { h, m }) : t('market.inM', { m })
}
function localTime(iso: string | null, tz: string): string {
  if (!iso) return ''
  return new Intl.DateTimeFormat(locale.value === 'uk' ? 'uk-UA' : 'en-US', {
    weekday: 'short',
    hour: '2-digit',
    minute: '2-digit',
    timeZone: tz,
    hour12: false,
  }).format(new Date(iso))
}
const label = computed(() => {
  const s = primary.value
  if (!s) return ''
  if (s.is_open) return t('market.openCloses', { x: s.exchange, when: countdown(s.closes_at) })
  if (s.holiday_name && !s.opens_at)
    return t('market.closedHoliday', { x: s.exchange, name: s.holiday_name })
  return t('market.closedOpens', { x: s.exchange, when: localTime(s.opens_at, s.timezone) })
})
</script>

<template>
  <div
    v-if="primary"
    class="asof mkt"
    :class="{ pinned }"
    tabindex="0"
    role="status"
    @click="pinned = !pinned"
    @mouseleave="pinned = false"
    @blur="pinned = false"
  >
    <span class="status-dot" :class="primary.is_open ? 'sd-g' : 'sd-r'"></span>
    <IconBuildingBank class="ic sm" :size="16" />
    <span class="mkt-label">{{ label }}</span>
    <div class="tip-box mkt-tip" role="tooltip">
      <div v-for="s in sessions" :key="s.exchange" class="mkt-row">
        <b>
          <span class="status-dot" :class="s.is_open ? 'sd-g' : 'sd-r'"></span>
          {{ s.name }}
        </b>
        <div>
          {{ s.is_open ? t('market.open') : t('market.closed') }} ·
          {{
            t('market.session', {
              open: s.session.open,
              close: s.session.close,
              days: s.session.days,
            })
          }}
          ({{ s.timezone }})
        </div>
        <div v-if="s.is_open && s.closes_at">
          {{ t('market.closesAt') }} {{ localTime(s.closes_at, s.timezone) }}
          <span v-if="s.early_close"> · {{ t('market.earlyClose') }}</span>
        </div>
        <div v-else-if="s.opens_at">
          {{ t('market.opensAt') }} {{ localTime(s.opens_at, s.timezone) }} ({{
            countdown(s.opens_at)
          }})
          <span v-if="s.early_close"> · {{ t('market.earlyClose') }}</span>
        </div>
        <div v-if="s.holiday_name">{{ t('market.todayHoliday') }}: {{ s.holiday_name }}</div>
      </div>
      <div v-if="primary.next_holidays.length" class="mkt-row">
        <b>{{ t('market.nextHolidays') }}</b>
        <div v-for="h in primary.next_holidays" :key="h.date">
          {{ fmtDateShort(h.date) }} · {{ h.name }}
          <span v-if="!h.is_closed && h.adj_close_time">
            · {{ t('market.earlyCloseAt', { time: h.adj_close_time }) }}</span
          >
        </div>
      </div>
      <div class="mkt-foot">
        {{ t('market.providerNote') }}
        <template v-if="primary.fetched_at">
          · {{ t('market.checked') }} {{ fmtDate(primary.fetched_at) }}</template
        >
      </div>
    </div>
  </div>
</template>
