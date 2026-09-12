import { api } from '@/api/client'
import type {
  Filing,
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
  sectors: () => api.get<{ sectors: string[] }>('/market/sectors/').then((r) => r.data.sectors),
}
