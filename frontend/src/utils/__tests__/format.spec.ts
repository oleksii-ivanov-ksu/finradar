import { describe, expect, it } from 'vitest'

import { NO_DATA, fmtBps, fmtMoney, fmtNumber, fmtPercent } from '../format'

const NBSP = ' '

describe('uk-UA formatting', () => {
  it('uses a decimal comma', () => {
    expect(fmtNumber(12.4)).toBe('12,4')
  })
  it('never renders missing values as zero', () => {
    expect(fmtMoney(null)).toBe(NO_DATA)
    expect(fmtPercent(undefined)).toBe(NO_DATA)
  })
  it('formats basis points with a sign and a non-breaking space', () => {
    expect(fmtBps(85)).toBe(`+85${NBSP}бп`)
    expect(fmtBps(-40)).toBe(`-40${NBSP}бп`)
  })
})
