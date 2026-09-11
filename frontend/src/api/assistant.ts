import { api } from '@/api/client'

export interface Citation {
  view_id: string
  ticker: string
  filing_type: string
  filing_date: string
  view_bps: number
  confidence: string
  edgar_url: string
  quote: string | null
  position: number | null
}
export interface ChatMessage {
  id: string
  role: 'user' | 'assistant'
  text: string
  citations: Citation[]
  model: string
  created_at: string
}
export interface ChatSession {
  id: string
  portfolio: string | null
  as_of: string | null
  title: string
}

export const assistantApi = {
  session: (portfolioId: string | null, asOf: string | null) =>
    api
      .post<ChatSession>('/assistant/sessions/', { portfolio_id: portfolioId, as_of: asOf })
      .then((r) => r.data),
  messages: (sessionId: string) =>
    api.get<ChatMessage[]>(`/assistant/sessions/${sessionId}/messages/`).then((r) => r.data),
  ask: (sessionId: string, text: string) =>
    api
      .post<ChatMessage>(
        `/assistant/sessions/${sessionId}/messages/`,
        { text },
        { timeout: 60_000 },
      )
      .then((r) => r.data),
}
