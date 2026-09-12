<script setup lang="ts">
import { onBeforeUnmount, onMounted, ref, watch } from 'vue'

/** TradingView Advanced Chart embed. Symbol = "NASDAQ:NVDA" etc. Loads its script per mount. */
const props = defineProps<{ symbol: string; height?: number; locale?: string }>()
const container = ref<HTMLDivElement | null>(null)

function render() {
  if (!container.value) return
  container.value.innerHTML = ''
  const widget = document.createElement('div')
  widget.className = 'tradingview-widget-container__widget'
  widget.style.height = `${props.height ?? 430}px`
  container.value.appendChild(widget)
  const script = document.createElement('script')
  script.src = 'https://s3.tradingview.com/external-embedding/embed-widget-advanced-chart.js'
  script.async = true
  script.innerHTML = JSON.stringify({
    autosize: true,
    symbol: props.symbol,
    interval: 'D',
    timezone: 'Europe/Kiev',
    theme: 'light',
    style: '1',
    locale: props.locale ?? 'en',
    hide_top_toolbar: false,
    allow_symbol_change: false,
    save_image: false,
  })
  container.value.appendChild(script)
}

onMounted(render)
watch(() => [props.symbol, props.locale], render)
onBeforeUnmount(() => {
  if (container.value) container.value.innerHTML = ''
})
</script>

<template>
  <div
    ref="container"
    class="tradingview-widget-container"
    :style="{ height: `${height ?? 430}px` }"
  />
</template>
