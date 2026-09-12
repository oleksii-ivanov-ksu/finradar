<script setup lang="ts">
import { computed } from 'vue'
import { RouterLink } from 'vue-router'

import { appUrl, isLandingHost } from '@/hosts'
import { useAuthStore } from '@/stores/auth'

/* Link into the application from a public page: the portfolio when signed in, the login page
   otherwise; on the landing host it becomes an absolute link to the app origin. */
const auth = useAuthStore()
const path = computed(() => (auth.isAuthenticated ? '/portfolio' : '/login'))
</script>

<template>
  <a v-if="isLandingHost" :href="appUrl(path)" style="text-decoration: none">
    <slot />
  </a>
  <RouterLink v-else :to="path" style="text-decoration: none">
    <slot />
  </RouterLink>
</template>
