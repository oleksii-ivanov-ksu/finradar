import { computed } from 'vue'

import { useAuthStore } from '@/stores/auth'

/** Demo accounts browse and run the method; every other write is disabled in the UI. */
export function useDemo() {
  const auth = useAuthStore()
  const isDemo = computed(() => !!auth.user?.is_demo)
  return { isDemo }
}
