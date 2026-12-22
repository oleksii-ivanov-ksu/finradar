import { api } from '@/api/client'
import type {
  Tape,
  Filing,
  FilingPassages,
  FundamentalRecord,
  Instrument,
  InstrumentDetail,
  Page,
  PriceBar,
  AnalystEstimate,
  AnalystConsensus,
  ExchangeSession,
  MacroResponse,
  SectorSnapshot,
  TreasuryResponse,
  MarketsOverview,
  NewsFeed,
  FinancialMetricRecord,
  InsiderStat,
  InsiderTrade,
  MetricsSnapshot,
  NewsItem,
  RevenueSegment,
} from '@/api/types'

export interface InstrumentQuery {
  scope?: 'tracked' | 'all' | 'universe'
  search?: string
  sector?: string
  ordering?: string
  page?: number
  page_size?: number
}

export const marketApi = {
  instruments: (params: InstrumentQuery = {}) =>
    api
      .get<Page<Instrument>>('/market/instruments/', { params: { page_size: 500, ...params } })
      .then((r) => r.data),
  instrument: (ticker: string) =>
    api.get<InstrumentDetail>(`/market/instruments/${ticker}/`).then((r) => r.data),
  prices: (ticker: string, from?: string, to?: string) =>
    api
      .get<PriceBar[]>(`/market/instruments/${ticker}/prices/`, { params: { from, to } })
      .then((r) => r.data),
  filings: (ticker: string) =>
    api.get<Page<Filing>>(`/market/instruments/${ticker}/filings/`).then((r) => r.data.results),
  filingPassages: (filingId: string, from: number, to: number) =>
    api
      .get<FilingPassages>(`/market/filings/${filingId}/passages/`, { params: { from, to } })
      .then((r) => r.data),
  fundamentals: (ticker: string, statement = 'income', period_type = 'quarter') =>
    api
      .get<
        Page<FundamentalRecord>
      >(`/market/instruments/${ticker}/fundamentals/`, { params: { statement, period_type, page_size: 12 } })
      .then((r) => r.data.results),
  estimates: (ticker: string, period_type = 'quarter') =>
    api
      .get<AnalystEstimate[]>(`/market/instruments/${ticker}/estimates/`, {
        params: { period_type },
      })
      .then((r) => r.data),
  consensus: (ticker: string) =>
    api
      .get<AnalystConsensus>(`/market/instruments/${ticker}/consensus/`)
      .then((r) => r.data)
      .catch(() => null),
  exchanges: () => api.get<ExchangeSession[]>('/market/exchanges/status/').then((r) => r.data),
  treasury: (days = 365) =>
    api.get<TreasuryResponse>('/market/rates/treasury/', { params: { days } }).then((r) => r.data),
  sectorSnapshot: (level: 'sector' | 'industry' = 'sector', days = 1) =>
    api
      .get<{ date: string | null; rows: SectorSnapshot[] }>('/market/sectors/snapshot/', {
        params: { level, days },
      })
      .then((r) => r.data),
  macro: (names: string[], days = 3650) =>
    api
      .get<MacroResponse>('/market/macro/indicators/', { params: { names: names.join(','), days } })
      .then((r) => r.data),
  metrics: (ticker: string) =>
    api
      .get<{
        snapshot: MetricsSnapshot | null
        history: FinancialMetricRecord[]
      }>(`/market/instruments/${ticker}/metrics/`)
      .then((r) => r.data),
  segments: (ticker: string) =>
    api.get<RevenueSegment[]>(`/market/instruments/${ticker}/segments/`).then((r) => r.data),
  insiders: (ticker: string) =>
    api
      .get<{
        trades: InsiderTrade[]
        stats: InsiderStat[]
      }>(`/market/instruments/${ticker}/insiders/`)
      .then((r) => r.data),
  news: (ticker: string, kind?: 'press' | 'news') =>
    api
      .get<NewsItem[]>(`/market/instruments/${ticker}/news/`, { params: kind ? { kind } : {} })
      .then((r) => r.data),
  newsFeed: (params: {
    tickers?: string
    kind?: 'press' | 'news' | 'general' | 'company' | ''
    q?: string
    days?: number
    page?: number
    limit?: number
  }) => api.get<NewsFeed>('/market/news/', { params }).then((r) => r.data),
  marketsOverview: () => api.get<MarketsOverview>('/market/markets/overview/').then((r) => r.data),
  tape: () => api.get<Tape>('/market/markets/tape/').then((r) => r.data),
  sectors: () => api.get<{ sectors: string[] }>('/market/sectors/').then((r) => r.data.sectors),
}
