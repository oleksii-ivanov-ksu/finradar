import axios from 'axios'
import { defineStore } from 'pinia'
import { computed, ref } from 'vue'

import { authApi } from '@/api/auth'
import type { AuthPayload, TokenPair, User } from '@/api/types'

const STORAGE_KEY = 'finradar.auth'

function load(): TokenPair | null {
  try {
    const raw = localStorage.getItem(STORAGE_KEY)
    return raw ? (JSON.parse(raw) as TokenPair) : null
  } catch {
    return null
  }
}

export const useAuthStore = defineStore('auth', () => {
  const tokens = ref<TokenPair | null>(load())
  const user = ref<User | null>(null)

  const accessToken = computed(() => tokens.value?.access ?? null)
  const refreshToken = computed(() => tokens.value?.refresh ?? null)
  const isAuthenticated = computed(() => Boolean(tokens.value?.access))
  const initials = computed(() => user.value?.initials || '··')

  function setTokens(pair: TokenPair | null) {
    tokens.value = pair
    try {
      if (pair) localStorage.setItem(STORAGE_KEY, JSON.stringify(pair))
      else localStorage.removeItem(STORAGE_KEY)
    } catch {
      /* storage unavailable: session-only auth */
    }
  }

  function applyPayload(payload: AuthPayload) {
    setTokens({ access: payload.access, refresh: payload.refresh })
    user.value = payload.user
  }

  async function login(email: string, password: string): Promise<boolean> {
    try {
      const { data } = await axios.post<TokenPair>('/api/auth/token/', { email, password })
      setTokens(data)
      await loadUser()
      return true
    } catch {
      return false
    }
  }

  async function register(email: string, password: string, displayName: string) {
    applyPayload(await authApi.register(email, password, displayName))
  }

  async function demoLogin() {
    applyPayload(await authApi.demo())
  }

  async function loadUser() {
    if (!tokens.value) return
    try {
      user.value = await authApi.me()
    } catch {
      user.value = null
    }
  }

  async function refresh(): Promise<boolean> {
    if (!tokens.value?.refresh) return false
    try {
      const { data } = await axios.post<TokenPair>('/api/auth/token/refresh/', {
        refresh: tokens.value.refresh,
      })
      setTokens({ access: data.access, refresh: data.refresh ?? tokens.value.refresh })
      return true
    } catch {
      return false
    }
  }

  function logout() {
    setTokens(null)
    user.value = null
  }

  return {
    accessToken,
    refreshToken,
    isAuthenticated,
    user,
    initials,
    login,
    register,
    demoLogin,
    loadUser,
    refresh,
    logout,
  }
})
