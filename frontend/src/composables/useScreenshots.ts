import { reactive, watch } from 'vue'
import { useI18n } from 'vue-i18n'

/**
 * Screenshots for the public pages live in `public/screens/<key>.jpg` (English UI).
 * For other locales `<key>.<locale>.jpg` is tried first; a missing file falls back to the
 * English one and, if that is missing too, the frame is hidden (`hidden(key)`).
 */
export function useScreenshots() {
  const { locale } = useI18n()
  const stage = reactive<Record<string, number>>({})

  function src(key: string): string {
    const localized = locale.value !== 'en' && (stage[key] ?? 0) === 0
    return localized ? `/screens/${key}.${locale.value}.jpg` : `/screens/${key}.jpg`
  }
  function failed(key: string) {
    stage[key] = (stage[key] ?? 0) + 1
  }
  function hidden(key: string): boolean {
    return (stage[key] ?? 0) > 1
  }
  watch(locale, () => {
    for (const key of Object.keys(stage)) stage[key] = 0
  })

  return { src, failed, hidden }
}
