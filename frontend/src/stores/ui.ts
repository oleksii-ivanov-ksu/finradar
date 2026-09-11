import { defineStore } from 'pinia'
import { ref } from 'vue'

export const useUiStore = defineStore('ui', () => {
  const sofiaOpen = ref(false)
  const sofiaPendingQuestion = ref<string | null>(null)

  function openSofia(question?: string) {
    sofiaOpen.value = true
    if (question) sofiaPendingQuestion.value = question
  }
  function closeSofia() {
    sofiaOpen.value = false
  }

  return { sofiaOpen, sofiaPendingQuestion, openSofia, closeSofia }
})
