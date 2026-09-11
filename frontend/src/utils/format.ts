/**
 * Ukrainian-locale formatting helpers. Numbers use a decimal comma and a non-breaking
 * space as thousands separator; dates are DD.MM.YYYY. Missing values are rendered as
 * "немає даних", never as zero.
 */
const NBSP = '\u00a0'
export const NO_DATA = 'немає даних'

export function fmtNumber(value: number | null | undefined, digits = 1): string {
  if (value === null || value === undefined || Number.isNaN(value)) return NO_DATA
  return value.toLocaleString('uk-UA', {
    minimumFractionDigits: digits,
    maximumFractionDigits: digits,
  })
}

export function fmtMoney(value: number | null | undefined, digits = 0): string {
  if (value === null || value === undefined || Number.isNaN(value)) return NO_DATA
  return `$${NBSP}${fmtNumber(value, digits)}`
}

export function fmtPercent(value: number | null | undefined, digits = 1, sign = false): string {
  if (value === null || value === undefined || Number.isNaN(value)) return NO_DATA
  const prefix = sign && value > 0 ? '+' : ''
  return `${prefix}${fmtNumber(value, digits)}${NBSP}%`
}

export function fmtBps(value: number | null | undefined): string {
  if (value === null || value === undefined || Number.isNaN(value)) return NO_DATA
  const prefix = value > 0 ? '+' : ''
  return `${prefix}${value}${NBSP}бп`
}

export function fmtDate(value: string | Date | null | undefined): string {
  if (!value) return NO_DATA
  const d = typeof value === 'string' ? new Date(value) : value
  if (Number.isNaN(d.getTime())) return NO_DATA
  return d.toLocaleDateString('uk-UA', { day: '2-digit', month: '2-digit', year: 'numeric' })
}
