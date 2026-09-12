import { describe, expect, it } from 'vitest'

import { setLocale } from '@/i18n'

import { fmtBps, fmtMoney, fmtNumber, fmtPercent, noData } from '../format'

const NBSP = ' '

describe('locale-aware formatting', () => {
  it('uses a decimal comma in Ukrainian and a point in English', () => {
    setLocale('uk')
    expect(fmtNumber(12.4)).toBe('12,4')
    setLocale('en')
    expect(fmtNumber(12.4)).toBe('12.4')
  })
  it('never renders missing values as zero', () => {
    setLocale('en')
    expect(fmtMoney(null)).toBe(noData())
    expect(fmtPercent(undefined)).toBe(noData())
  })
  it('formats basis points with a sign', () => {
    setLocale('uk')
    expect(fmtBps(85)).toBe(`+85${NBSP}бп`)
    setLocale('en')
    expect(fmtBps(-40)).toBe(`-40${NBSP}bps`)
  })
})
