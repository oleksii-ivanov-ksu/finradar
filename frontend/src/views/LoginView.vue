<script setup lang="ts">
import { ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'

import { errorMessage } from '@/api/errors'
import { useAuthStore } from '@/stores/auth'

const auth = useAuthStore()
const router = useRouter()
const route = useRoute()

const mode = ref<'login' | 'register'>('login')
const email = ref('')
const password = ref('')
const displayName = ref('')
const error = ref<string | null>(null)
const busy = ref(false)

function done() {
  router.push((route.query.next as string) || { name: 'portfolio' })
}

async function submit() {
  busy.value = true
  error.value = null
  try {
    if (mode.value === 'login') {
      const ok = await auth.login(email.value, password.value)
      if (!ok) {
        error.value = 'Не вдалося увійти. Перевірте email і пароль.'
        return
      }
    } else {
      await auth.register(email.value, password.value, displayName.value)
    }
    done()
  } catch (e) {
    error.value = errorMessage(e)
  } finally {
    busy.value = false
  }
}

async function demo() {
  busy.value = true
  error.value = null
  try {
    await auth.demoLogin()
    done()
  } catch (e) {
    error.value = errorMessage(e)
  } finally {
    busy.value = false
  }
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
          <h2 class="h2 text-center mb-4">{{ mode === 'login' ? 'Вхід' : 'Реєстрація' }}</h2>
          <div v-if="mode === 'register'" class="mb-3">
            <label class="form-label" for="name">Ім’я</label>
            <input id="name" v-model="displayName" type="text" class="form-control" />
          </div>
          <div class="mb-3">
            <label class="form-label" for="email">Email</label>
            <input
              id="email"
              v-model="email"
              type="email"
              class="form-control"
              required
              autocomplete="email"
            />
          </div>
          <div class="mb-3">
            <label class="form-label" for="password">Пароль</label>
            <input
              id="password"
              v-model="password"
              type="password"
              class="form-control"
              required
              minlength="8"
              autocomplete="current-password"
            />
          </div>
          <div v-if="error" class="alert alert-danger" role="alert">{{ error }}</div>
          <div class="form-footer d-grid gap-2">
            <button type="submit" class="btn btn-primary" :disabled="busy">
              {{ mode === 'login' ? 'Увійти' : 'Створити акаунт' }}
            </button>
            <button type="button" class="btn btn-outline-purple" :disabled="busy" @click="demo">
              Спробувати демо без реєстрації
            </button>
          </div>
        </div>
      </form>
      <div class="text-center text-secondary mt-3">
        <button
          type="button"
          class="btn btn-link"
          @click="mode = mode === 'login' ? 'register' : 'login'"
        >
          {{ mode === 'login' ? 'Немає акаунта? Зареєструватися' : 'Уже є акаунт? Увійти' }}
        </button>
      </div>
      <p class="text-center text-secondary small mt-2">
        Демо-режим: віртуальний портфель, без реальних коштів і брокера.
      </p>
    </div>
  </div>
</template>
