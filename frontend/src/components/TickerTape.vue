<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'
import { useI18n } from 'vue-i18n'
import { RouterLink } from 'vue-router'

import { marketApi } from '@/api/market'
import type { TapeItem } from '@/api/types'
import { appUrl, isLandingHost } from '@/hosts'
import { fmtDateTime, fmtMoney, fmtPercent } from '@/utils/format'

/**
 * Exchange-style ticker tape above the topbar: benchmarks first, then the
 * tracked universe, each with the delayed quote and the day change. The list is rendered
 * twice for a seamless CSS loop; hover pauses it; the snapshot time is the tooltip of the
 * strip (nothing here is «real-time», but the owner wants no visible label).
 */
const REFRESH_MS = 5 * 60 * 1000
const { t } = useI18n()
const items = ref<TapeItem[]>([])
const quoteAt = ref<string | null>(null)
let timer: number | undefined

async function load() {
  try {
    const tape = await marketApi.tape()
    items.value = tape.items
    quoteAt.value = tape.quote_at
  } catch {
    /* the tape is decoration: stay silent */
  }
}
onMounted(() => {
  load()
  timer = window.setInterval(load, REFRESH_MS)
})
onBeforeUnmount(() => window.clearInterval(timer))
const loop = computed(() => [...items.value, ...items.value])
/** ~4 s per item keeps the pace readable regardless of the universe size. */
const duration = computed(() => `${Math.max(60, items.value.length * 4)}s`)
const cls = (x: number | null) => (x == null ? '' : x > 0.005 ? 'up' : x < -0.005 ? 'down' : '')
</script>

<template>
  <div
    v-if="items.length"
    class="tape"
    role="marquee"
    :aria-label="t('tape.aria')"
    :title="t('tape.asOf', { time: quoteAt ? fmtDateTime(quoteAt) : '—' })"
  >
    <div class="tape-viewport">
      <div class="tape-track" :style="{ animationDuration: duration }">
        <component
          :is="isLandingHost ? 'a' : RouterLink"
          v-for="(it, i) in loop"
          :key="`${it.ticker}-${i}`"
          class="tape-item"
          :class="{ etf: it.is_etf }"
          v-bind="
            isLandingHost
              ? { href: appUrl(`/company/${it.ticker}`) }
              : { to: { name: 'company', params: { ticker: it.ticker } } }
          "
          :title="it.name"
        >
          <b>{{ it.ticker }}</b>
          <span>{{ fmtMoney(Number(it.price), 2) }}</span>
          <span class="tape-chg" :class="cls(it.change_pct)">{{
            it.change_pct == null ? '—' : fmtPercent(it.change_pct, 2, true)
          }}</span>
        </component>
      </div>
    </div>
  </div>
</template>
