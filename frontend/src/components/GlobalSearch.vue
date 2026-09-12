<script setup lang="ts">
import { IconSearch } from '@tabler/icons-vue'
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { useRoute, useRouter } from 'vue-router'

import { marketApi } from '@/api/market'
import { track } from '@/api/research'
import type { Instrument } from '@/api/types'

/**
 * Global company search in the topbar. The universe is ~100 tracked companies, so the
 * list is loaded once and filtered locally by ticker / name; Enter or a click opens the
 * company page. "/" focuses the box from anywhere outside an input.
 */
const MAX_RESULTS = 8
const { t } = useI18n()
const router = useRouter()
const route = useRoute()
const query = ref('')
const open = ref(false)
const active = ref(0)
const loading = ref(false)
const universe = ref<Instrument[]>([])
const input = ref<HTMLInputElement | null>(null)
const root = ref<HTMLElement | null>(null)

async function ensureUniverse() {
  if (universe.value.length || loading.value) return
  loading.value = true
  try {
    universe.value = (await marketApi.instruments({ scope: 'tracked', page_size: 500 })).results
  } catch {
    universe.value = []
  } finally {
    loading.value = false
  }
}
const results = computed(() => {
  const q = query.value.trim().toLowerCase()
  if (!q) return []
  const starts: Instrument[] = []
  const contains: Instrument[] = []
  for (const i of universe.value) {
    const ticker = i.ticker.toLowerCase()
    const name = i.name.toLowerCase()
    if (ticker.startsWith(q) || name.startsWith(q)) starts.push(i)
    else if (ticker.includes(q) || name.includes(q)) contains.push(i)
  }
  return [...starts, ...contains].slice(0, MAX_RESULTS)
})
watch(results, () => (active.value = 0))

function go(instrument: Instrument | undefined) {
  if (!instrument) return
  track('search.opened', { ticker: instrument.ticker, length: query.value.length })
  query.value = ''
  open.value = false
  input.value?.blur()
  router.push({ name: 'company', params: { ticker: instrument.ticker } })
}
function onKeydown(e: KeyboardEvent) {
  if (e.key === 'ArrowDown') {
    e.preventDefault()
    active.value = Math.min(active.value + 1, results.value.length - 1)
  } else if (e.key === 'ArrowUp') {
    e.preventDefault()
    active.value = Math.max(active.value - 1, 0)
  } else if (e.key === 'Enter') {
    e.preventDefault()
    go(results.value[active.value])
  } else if (e.key === 'Escape') {
    open.value = false
    input.value?.blur()
  }
}
function onFocus() {
  open.value = true
  void ensureUniverse()
}
function onDocumentClick(e: MouseEvent) {
  if (root.value && !root.value.contains(e.target as Node)) open.value = false
}
function onGlobalKey(e: KeyboardEvent) {
  const target = e.target as HTMLElement | null
  const typing = target && ['INPUT', 'TEXTAREA', 'SELECT'].includes(target.tagName)
  if (e.key === '/' && !typing && !e.metaKey && !e.ctrlKey) {
    e.preventDefault()
    input.value?.focus()
  }
}
onMounted(() => {
  document.addEventListener('click', onDocumentClick)
  document.addEventListener('keydown', onGlobalKey)
})
onBeforeUnmount(() => {
  document.removeEventListener('click', onDocumentClick)
  document.removeEventListener('keydown', onGlobalKey)
})
watch(
  () => route.fullPath,
  () => (open.value = false),
)
</script>

<template>
  <div ref="root" class="tb-search">
    <label class="search" :class="{ on: open }">
      <IconSearch class="ic sm" :size="16" />
      <input
        ref="input"
        v-model="query"
        type="search"
        role="combobox"
        autocomplete="off"
        :placeholder="t('search.placeholder')"
        :aria-label="t('search.label')"
        :aria-expanded="open && results.length > 0"
        aria-controls="global-search-list"
        :aria-activedescendant="results.length ? `gs-${results[active]?.ticker}` : undefined"
        @focus="onFocus"
        @keydown="onKeydown"
      />
      <kbd v-if="!query" class="tb-kbd" aria-hidden="true">/</kbd>
    </label>
    <div
      v-if="open && query.trim()"
      id="global-search-list"
      class="card tb-search-list"
      role="listbox"
    >
      <div v-if="loading && !universe.length" class="xs mut" style="padding: 10px 12px">
        {{ t('common.loading') }}
      </div>
      <button
        v-for="(r, i) in results"
        v-else-if="results.length"
        :id="`gs-${r.ticker}`"
        :key="r.id"
        type="button"
        role="option"
        class="tb-search-item"
        :class="{ on: i === active }"
        :aria-selected="i === active"
        @mousedown.prevent
        @mouseenter="active = i"
        @click="go(r)"
      >
        <b class="tick">{{ r.ticker }}</b>
        <span class="tb-search-name">{{ r.name }}</span>
        <span class="xs mut">{{ r.sector }}</span>
      </button>
      <div v-else class="xs mut" style="padding: 10px 12px">{{ t('search.noResults') }}</div>
    </div>
  </div>
</template>
