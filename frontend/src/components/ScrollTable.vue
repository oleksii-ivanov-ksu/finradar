<script setup lang="ts">
import { onBeforeUnmount, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'

/**
 * A fixed-height scroll container for data tables: the height follows the viewport, the
 * table scrolls inside, and a sentinel at the bottom asks the parent for the next page.
 * The footer line always tells the person where they are ("shown 50 of 1 240") and when
 * the list has ended.
 */
const props = withDefaults(
  defineProps<{
    shown: number
    total: number
    hasMore: boolean
    loading?: boolean
    /** CSS height; default keeps the table inside the viewport under a page header. */
    maxHeight?: string
    minHeight?: string
  }>(),
  { loading: false, maxHeight: 'calc(100vh - 330px)', minHeight: '240px' },
)
const emit = defineEmits<{ more: [] }>()
const { t } = useI18n()
const root = ref<HTMLDivElement | null>(null)
const sentinel = ref<HTMLDivElement | null>(null)
let observer: IntersectionObserver | undefined

function observe() {
  observer?.disconnect()
  if (!sentinel.value || !root.value) return
  observer = new IntersectionObserver(
    (entries) => {
      if (entries.some((e) => e.isIntersecting) && props.hasMore && !props.loading) emit('more')
    },
    { root: root.value, rootMargin: '120px 0px', threshold: 0 },
  )
  observer.observe(sentinel.value)
}
watch(sentinel, observe)
// When a page arrives and the sentinel is still visible (short rows), keep loading.
watch(
  () => [props.shown, props.loading],
  () => {
    if (!props.loading && props.hasMore && sentinel.value && root.value) {
      const r = sentinel.value.getBoundingClientRect()
      const c = root.value.getBoundingClientRect()
      if (r.top < c.bottom + 120) emit('more')
    }
  },
)
onBeforeUnmount(() => observer?.disconnect())
</script>

<template>
  <div ref="root" class="scroll-table" :style="{ maxHeight, minHeight }">
    <slot />
    <div ref="sentinel" class="scroll-table-foot xs mut" aria-live="polite">
      <template v-if="loading">{{ t('common.loading') }}</template>
      <template v-else-if="hasMore">{{ t('common.shownOf', { n: shown, total }) }}</template>
      <template v-else-if="total">{{ t('common.listEnd', { total }) }}</template>
    </div>
  </div>
</template>
