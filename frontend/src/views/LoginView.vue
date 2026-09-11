<script setup lang="ts">
import { ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'

import { useAuthStore } from '@/stores/auth'

const auth = useAuthStore()
const router = useRouter()
const route = useRoute()

const email = ref('')
const password = ref('')
const error = ref<string | null>(null)
const busy = ref(false)

async function submit() {
  busy.value = true
  error.value = null
  const ok = await auth.login(email.value, password.value)
  busy.value = false
  if (!ok) {
    error.value = 'Не вдалося увійти. Перевірте email і пароль.'
    return
  }
  router.push((route.query.next as string) || { name: 'portfolio' })
}
</script>

<template>
  <div class="page page-center">
    <div class="container container-tight py-4">
      <div class="text-center mb-4 d-flex align-items-center justify-content-center gap-2">
        <span class="avatar bg-primary text-white">ФР</span>
        <span class="h2 mb-0">ФінРадар</span>
      </div>
      <form class="card card-md" @submit.prevent="submit">
        <div class="card-body">
          <h2 class="h2 text-center mb-4">Вхід</h2>
          <div class="mb-3">
            <label class="form-label" for="email">Email</label>
            <input id="email" v-model="email" type="email" class="form-control" required />
          </div>
          <div class="mb-3">
            <label class="form-label" for="password">Пароль</label>
            <input id="password" v-model="password" type="password" class="form-control" required />
          </div>
          <div v-if="error" class="alert alert-danger" role="alert">{{ error }}</div>
          <div class="form-footer">
            <button type="submit" class="btn btn-primary w-100" :disabled="busy">Увійти</button>
          </div>
        </div>
      </form>
      <div class="text-center text-secondary mt-3">
        Демо-вхід і реєстрація з’являться на етапі 4 дорожньої карти.
      </div>
    </div>
  </div>
</template>
