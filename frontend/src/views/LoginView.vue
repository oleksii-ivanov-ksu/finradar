<script setup lang="ts">
import { ref } from 'vue'
import { useI18n } from 'vue-i18n'
import { RouterLink, useRoute, useRouter } from 'vue-router'

import { errorMessage } from '@/api/errors'
import { setLocale, type Locale } from '@/i18n'
import { useAuthStore } from '@/stores/auth'

const auth = useAuthStore()
const router = useRouter()
const route = useRoute()
const { t, locale } = useI18n()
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
      if (!(await auth.login(email.value, password.value))) {
        error.value = t('auth.loginFailed')
        return
      }
    } else await auth.register(email.value, password.value, displayName.value)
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
  <main class="page" style="max-width: 460px; padding-top: 64px">
    <div class="row-sb" style="margin-bottom: 20px">
      <div class="brand">
        <div class="brand-mark">{{ locale === 'uk' ? 'ФР' : 'FR' }}</div>
        <div>{{ locale === 'uk' ? 'ФінРадар' : 'FinRadar' }}</div>
      </div>
      <div class="seg">
        <button type="button" :class="{ on: locale === 'en' }" @click="setLocale('en' as Locale)">
          EN</button
        ><button type="button" :class="{ on: locale === 'uk' }" @click="setLocale('uk' as Locale)">
          UK
        </button>
      </div>
    </div>
    <form class="card" @submit.prevent="submit">
      <div class="card-h">
        <div class="card-title">{{ mode === 'login' ? t('auth.signIn') : t('auth.register') }}</div>
      </div>
      <div class="card-b">
        <div v-if="mode === 'register'" class="field">
          <label for="name">{{ t('auth.name') }}</label
          ><input id="name" v-model="displayName" type="text" />
        </div>
        <div class="field">
          <label for="email">{{ t('auth.email') }}</label
          ><input id="email" v-model="email" type="email" required autocomplete="email" />
        </div>
        <div class="field">
          <label for="password">{{ t('auth.password') }}</label
          ><input
            id="password"
            v-model="password"
            type="password"
            required
            minlength="8"
            autocomplete="current-password"
          />
        </div>
        <div v-if="error" class="alert warn">
          <div class="sm">{{ error }}</div>
        </div>
        <button
          type="submit"
          class="btn btn-primary mt8"
          style="width: 100%; justify-content: center"
          :disabled="busy"
        >
          {{ mode === 'login' ? t('auth.signIn') : t('auth.register') }}
        </button>
        <button
          type="button"
          class="btn-sofia mt8"
          style="width: 100%; justify-content: center"
          :disabled="busy"
          @click="demo"
        >
          {{ t('auth.demo') }}
        </button>
      </div>
      <div class="card-f row-sb">
        <button type="button" class="lnk" @click="mode = mode === 'login' ? 'register' : 'login'">
          {{ mode === 'login' ? t('auth.noAccount') : t('auth.haveAccount') }}
        </button>
        <span class="xs mut">{{ t('auth.demoNote') }}</span>
      </div>
    </form>
    <div class="login-links xs mut">
      <RouterLink :to="{ name: 'about' }">{{ t('public.about') }}</RouterLink>
      <RouterLink :to="{ name: 'terms' }">{{ t('public.terms') }}</RouterLink>
      <RouterLink :to="{ name: 'privacy' }">{{ t('public.privacy') }}</RouterLink>
    </div>
  </main>
</template>
