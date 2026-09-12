import { createI18n } from 'vue-i18n'

import en from './en.json'
import uk from './uk.json'

export type Locale = 'en' | 'uk'
const STORAGE_KEY = 'finradar.locale'

function initialLocale(): Locale {
  try {
    const saved = localStorage.getItem(STORAGE_KEY)
    if (saved === 'en' || saved === 'uk') return saved
  } catch {
    /* ignore */
  }
  return navigator.language.toLowerCase().startsWith('uk') ? 'uk' : 'en'
}

export const i18n = createI18n({
  legacy: false,
  locale: initialLocale(),
  fallbackLocale: 'en',
  messages: { en, uk },
})

export function currentLocale(): Locale {
  return i18n.global.locale.value as Locale
}

export function setLocale(locale: Locale) {
  i18n.global.locale.value = locale
  document.documentElement.lang = locale
  document.title = i18n.global.t('common.appTitle')
  try {
    localStorage.setItem(STORAGE_KEY, locale)
  } catch {
    /* ignore */
  }
}

document.documentElement.lang = currentLocale()
document.title = i18n.global.t('common.appTitle')
