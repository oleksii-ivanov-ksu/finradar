import { flushPromises, mount } from '@vue/test-utils'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { createI18n } from 'vue-i18n'

import type { FilingQuote, PerformanceBlock } from '@/api/assistant'
import { marketApi } from '@/api/market'
import en from '@/i18n/en.json'
import uk from '@/i18n/uk.json'
import { splitAt } from '@/utils/highlight'

import BlockCompanyCompare from '../BlockCompanyCompare.vue'
import BlockFilingQuotes from '../BlockFilingQuotes.vue'
import BlockFundamentals from '../BlockFundamentals.vue'
import BlockPerformance from '../BlockPerformance.vue'
import BlockValuation from '../BlockValuation.vue'

vi.mock('@/api/market', () => ({ marketApi: { filingPassages: vi.fn() } }))
const api = vi.mocked(marketApi.filingPassages)

const i18n = createI18n({ legacy: false, locale: 'en', messages: { en, uk } })
const RouterLink = { props: ['to'], template: '<a><slot /></a>' }
const global = { plugins: [i18n], stubs: { RouterLink, ApexChart: true, teleport: true } }

const quote: FilingQuote = {
  n: 1,
  filing_id: 'f1',
  ticker: 'AOS',
  filing_type: '10-Q',
  filing_date: '2026-07-30',
  edgar_url: 'https://www.sec.gov/x',
  section: 'Item 2. Results',
  quote: 'sales declined 28 percent',
  passage: 5,
  start: 6,
  end: 31,
  version: 'v1',
}
const page = (indexes: number[], version = 'v1') => ({
  filing_id: 'f1',
  ticker: 'AOS',
  form: '10-Q',
  filing_date: '2026-07-30',
  edgar_url: '',
  version,
  total: 20,
  passages: indexes.map((index) => ({
    index,
    section: 'Item 2. Results',
    text: index === 5 ? 'China sales declined 28 percent.' : `text ${index}`,
  })),
})
const quotes = () =>
  mount(BlockFilingQuotes, {
    props: { block: { type: 'filing_quotes', id: 'b2', data: { items: [quote] } } },
    global,
  })

describe('BlockFilingQuotes', () => {
  beforeEach(() => api.mockReset())

  it('opens the report at the quote and highlights exactly its words', async () => {
    api.mockResolvedValueOnce(page([3, 4, 5, 6, 7]))
    const w = quotes()
    expect(w.text()).toContain('sales declined 28 percent')
    expect(api).not.toHaveBeenCalled()
    await w.find('button.filing-quote').trigger('click')
    await flushPromises()
    expect(api).toHaveBeenCalledWith('f1', 3, 7)
    expect(w.find('mark').text()).toBe('sales declined 28 percent')
    api.mockResolvedValueOnce(page([8, 9]))
    const more = w.findAll('button.lnk').find((b) => b.text() === en.sofia.blocks.filing.later)
    await more?.trigger('click')
    await flushPromises()
    expect(api).toHaveBeenLastCalledWith('f1', 8, 15)
    expect(w.text()).toContain('text 9')
    expect(w.text()).toContain('text 3')
  })

  it('does not mark a wrong place when the stored report changed', async () => {
    api.mockResolvedValueOnce(page([3, 4, 5, 6, 7], 'v2'))
    const w = quotes()
    await w.find('button.filing-quote').trigger('click')
    await flushPromises()
    expect(w.find('mark').exists()).toBe(false)
    expect(w.text()).toContain('has been updated since this answer')
  })

  it('shows an error with a retry', async () => {
    api.mockRejectedValueOnce(new Error('x'))
    const w = quotes()
    await w.find('button.filing-quote').trigger('click')
    await flushPromises()
    expect(w.text()).toContain(en.common.retry)
  })
})

describe('splitAt', () => {
  it('counts code points like the server', () => {
    expect(splitAt('😀 abc def', 2, 5)).toEqual(['😀 ', 'abc', ' def'])
  })
})

describe('company widgets', () => {
  const line = { ticker: null, problem: null, problem_date: null, points: [] }
  const performance: PerformanceBlock = {
    type: 'performance',
    id: 'b1',
    data: {
      ticker: 'BKNG',
      period: '1y',
      start: '2025-09-11',
      end: '2026-09-11',
      sector: 'Consumer Cyclical',
      sector_companies: 9,
      difference_pp: null,
      lines: [
        {
          ...line,
          key: 'company',
          ticker: 'BKNG',
          return_pct: null,
          problem: 'price_break',
          problem_date: '2026-01-23',
        },
        {
          ...line,
          key: 'sector',
          return_pct: -1.7,
          points: [
            { x: '2025-09-11', y: 0 },
            { x: '2026-09-11', y: -1.7 },
          ],
        },
      ],
    },
  }

  it('explains a missing return instead of showing zero', () => {
    const w = mount(BlockPerformance, { props: { block: performance }, global })
    expect(w.text()).toContain('no data')
    expect(w.text()).toContain('possibly a share split')
    expect(w.text()).toContain('-1.7%')
    expect(w.text()).not.toContain('Difference from the sector')
  })

  it('renders results newest first with a dash for undefined growth', () => {
    const period = {
      period_end: '2026-06-30',
      published: null,
      revenue: 2e9,
      revenue_yoy_pct: 5,
      net_income: 1e8,
      net_income_yoy_pct: null,
      operating_margin_pct: 10,
      net_margin_pct: 5,
      eps: 1.234,
    }
    const w = mount(BlockFundamentals, {
      props: {
        block: {
          type: 'fundamentals',
          id: 'b1',
          data: {
            ticker: 'AOS',
            period_type: 'quarter',
            currency: 'USD',
            periods: [
              { ...period, label: 'Q1 2026' },
              { ...period, label: 'Q2 2026' },
            ],
          },
        },
      },
      global,
    })
    const rows = w.findAll('tbody tr').map((r) => r.text())
    expect(rows[0]).toContain('Q2 2026')
    expect(rows[0]).toContain('2,000')
    expect(rows[0]).toContain('—')
  })

  it('renders valuation and comparison with missing figures as no data', () => {
    const v = mount(BlockValuation, {
      props: {
        block: {
          type: 'valuation',
          id: 'b1',
          data: {
            ticker: 'AOS',
            sector: 'Industrials',
            as_of: '2026-09-13',
            figures: [{ key: 'pe', unit: 'x', company: null, sector_median: 29.1, companies: 13 }],
          },
        },
      },
      global,
    })
    expect(v.text()).toContain('no data')
    expect(v.text()).toContain('29.1×')
    const row = {
      name: '',
      sector: 'Industrials',
      return_1y_pct: 89.8,
      quarter: 'Q2 2026',
      revenue_yoy_pct: null,
      net_margin_pct: 10,
      pe: null,
      roe_pct: 1,
      dividend_yield_pct: 1,
      view_id: null,
      view_bps: null,
      confidence: null,
      filing_date: null,
    }
    const c = mount(BlockCompanyCompare, {
      props: {
        block: {
          type: 'company_compare',
          id: 'b1',
          data: {
            as_of: '2026-09-13',
            rows: [
              { ...row, ticker: 'CAT' },
              { ...row, ticker: 'AOS' },
            ],
          },
        },
      },
      global,
    })
    expect(c.text()).toContain('+89.8%')
    expect(c.text()).toContain('no data')
  })
})
