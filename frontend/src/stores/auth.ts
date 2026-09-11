import axios from 'axios'
import { defineStore } from 'pinia'
import { computed, ref } from 'vue'

import type { TokenPair } from '@/api/types'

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

  const accessToken = computed(() => tokens.value?.access ?? null)
  const refreshToken = computed(() => tokens.value?.refresh ?? null)
  const isAuthenticated = computed(() => Boolean(tokens.value?.access))

  function setTokens(pair: TokenPair | null) {
    tokens.value = pair
    try {
      if (pair) localStorage.setItem(STORAGE_KEY, JSON.stringify(pair))
      else localStorage.removeItem(STORAGE_KEY)
    } catch {
      /* storage unavailable: session-only auth */
    }
  }

  async function login(email: string, password: string): Promise<boolean> {
    try {
      const { data } = await axios.post<TokenPair>('/api/auth/token/', { email, password })
      setTokens(data)
      return true
    } catch {
      return false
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
  }

  return { accessToken, refreshToken, isAuthenticated, login, refresh, logout }
})
