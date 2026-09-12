import { api } from '@/api/client'

export interface CalendarEvent {
  id: string
  ticker: string | null
  kind: 'earnings' | 'dividend' | 'split' | 'filing_8k' | 'macro'
  date: string
  title: string
  country: string
  impact: string
  payload: Record<string, number | string | null>
}

export const calendarApi = {
  events: (params: { from?: string; to?: string; tickers?: string; macro?: '0' | '1' }) =>
    api.get<CalendarEvent[]>('/market/events/', { params }).then((r) => r.data),
}
