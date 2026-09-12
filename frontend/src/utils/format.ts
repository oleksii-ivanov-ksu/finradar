/**
 * Locale-aware formatting. Ukrainian uses a decimal comma and a non-breaking space as
 * thousands separator; English uses a point and a comma. Dates follow the locale
 * (DD.MM.YYYY / MM/DD/YYYY). Missing values are rendered as the translated "no data",
 * never as zero.
 */
import { currentLocale, i18n } from '@/i18n'

const NBSP = ' '

function tag(): string {
  return currentLocale() === 'uk' ? 'uk-UA' : 'en-US'
}

export function noData(): string {
  return i18n.global.t('common.noData')
}

export function fmtNumber(value: number | null | undefined, digits = 1, sign = false): string {
  if (value === null || value === undefined || Number.isNaN(value)) return noData()
  const prefix = sign && value > 0 ? '+' : ''
  return (
    prefix +
    value.toLocaleString(tag(), {
      minimumFractionDigits: digits,
      maximumFractionDigits: digits,
    })
  )
}

export function fmtMoney(value: number | null | undefined, digits = 0): string {
  if (value === null || value === undefined || Number.isNaN(value)) return noData()
  return currentLocale() === 'uk'
    ? `$${NBSP}${fmtNumber(value, digits)}`
    : `$${fmtNumber(value, digits)}`
}

export function fmtPercent(value: number | null | undefined, digits = 1, sign = false): string {
  if (value === null || value === undefined || Number.isNaN(value)) return noData()
  const prefix = sign && value > 0 ? '+' : ''
  return currentLocale() === 'uk'
    ? `${prefix}${fmtNumber(value, digits)}${NBSP}%`
    : `${prefix}${fmtNumber(value, digits)}%`
}

export function fmtBps(value: number | null | undefined): string {
  if (value === null || value === undefined || Number.isNaN(value)) return noData()
  const prefix = value > 0 ? '+' : ''
  return `${prefix}${value}${NBSP}${i18n.global.t('common.bps')}`
}

export function fmtPp(value: number | null | undefined, digits = 2): string {
  if (value === null || value === undefined || Number.isNaN(value)) return noData()
  const prefix = value > 0 ? '+' : ''
  return `${prefix}${fmtNumber(value, digits)}${NBSP}${i18n.global.t('common.pp')}`
}

export function fmtDate(value: string | Date | null | undefined): string {
  if (!value) return noData()
  const d = typeof value === 'string' ? new Date(value) : value
  if (Number.isNaN(d.getTime())) return noData()
  return d.toLocaleDateString(tag(), { day: '2-digit', month: '2-digit', year: 'numeric' })
}

export function fmtDateTime(value: string | Date | null | undefined): string {
  if (!value) return noData()
  const d = typeof value === 'string' ? new Date(value) : value
  if (Number.isNaN(d.getTime())) return noData()
  return d.toLocaleString(tag(), {
    day: '2-digit',
    month: '2-digit',
    year: 'numeric',
    hour: '2-digit',
    minute: '2-digit',
  })
}

export function fmtDateShort(value: string | Date | null | undefined): string {
  if (!value) return noData()
  const d = typeof value === 'string' ? new Date(value) : value
  if (Number.isNaN(d.getTime())) return noData()
  return d.toLocaleDateString(tag(), { day: '2-digit', month: 'short' })
}
