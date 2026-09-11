<script setup lang="ts">
import { IconSend } from '@tabler/icons-vue'
import { ref, watch } from 'vue'

import { usePortfolioStore } from '@/stores/portfolio'
import { useUiStore } from '@/stores/ui'

interface Message {
  role: 'bot' | 'me'
  text: string
  source?: string
}

const ui = useUiStore()
const portfolio = usePortfolioStore()
const input = ref('')
const messages = ref<Message[]>([
  {
    role: 'bot',
    text: 'Вітаю! Я пояснюю рекомендації системи простою мовою і завжди посилаюся на конкретні факти зі звітності. Запитайте, наприклад: «чому в портфелі NVIDIA має таку вагу?»',
  },
])

function send(text = input.value.trim()) {
  if (!text) return
  messages.value.push({ role: 'me', text })
  input.value = ''
  // Phase 7 wires this to /api/assistant/ (streaming). Until then, an honest placeholder.
  messages.value.push({
    role: 'bot',
    text: 'Помічник ще не підключений до аналітики. Відповіді з посиланнями на факти зі звітності з’являться після етапу 7 дорожньої карти.',
  })
}

watch(
  () => ui.sofiaPendingQuestion,
  (q) => {
    if (q) {
      send(q)
      ui.sofiaPendingQuestion = null
    }
  },
)
</script>

<template>
  <div
    v-if="ui.sofiaOpen"
    class="offcanvas-backdrop fade show"
    role="presentation"
    @click="ui.closeSofia()"
  />
  <aside
    class="offcanvas offcanvas-end sofia-panel"
    :class="{ show: ui.sofiaOpen }"
    tabindex="-1"
    aria-labelledby="sofia-title"
    :aria-hidden="!ui.sofiaOpen"
  >
    <div class="offcanvas-header">
      <div class="d-flex align-items-center gap-2">
        <span class="avatar bg-purple-lt text-purple">С</span>
        <div>
          <h2 id="sofia-title" class="offcanvas-title mb-0">Софія</h2>
          <div class="text-secondary small">
            радник у контексті: {{ portfolio.selected?.name ?? 'портфель не обрано' }}
          </div>
        </div>
      </div>
      <button type="button" class="btn-close" aria-label="Закрити" @click="ui.closeSofia()" />
    </div>

    <div class="offcanvas-body d-flex flex-column">
      <div class="flex-fill overflow-auto mb-3" aria-live="polite">
        <div
          v-for="(m, i) in messages"
          :key="i"
          class="mb-2 d-flex"
          :class="m.role === 'me' ? 'justify-content-end' : 'justify-content-start'"
        >
          <div
            class="rounded p-2"
            :class="m.role === 'me' ? 'bg-primary text-white' : 'bg-secondary-lt'"
            style="max-width: 85%"
          >
            <div>{{ m.text }}</div>
            <div v-if="m.source" class="small text-secondary mt-1">{{ m.source }}</div>
          </div>
        </div>
      </div>

      <form class="input-group" @submit.prevent="send()">
        <input
          v-model="input"
          type="text"
          class="form-control"
          placeholder="Запитайте про портфель…"
          aria-label="Запитання до Софії"
        />
        <button type="submit" class="btn btn-primary btn-icon" aria-label="Надіслати">
          <IconSend :size="18" />
        </button>
      </form>
    </div>
  </aside>
</template>

<style scoped>
.offcanvas.show {
  visibility: visible;
  transform: none;
}
</style>
