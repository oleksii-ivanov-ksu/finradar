import { api } from '@/api/client'
import type { InvestmentView, InvestmentViewDetail } from '@/api/types'

export const analysisApi = {
  signals: (asOf?: string | null) =>
    api
      .get<InvestmentView[]>('/analysis/signals/', { params: { as_of: asOf ?? undefined } })
      .then((r) => r.data),
  instrumentViews: (ticker: string, asOf?: string | null) =>
    api
      .get<
        InvestmentView[]
      >(`/analysis/instruments/${ticker}/views/`, { params: { as_of: asOf ?? undefined } })
      .then((r) => r.data),
  view: (id: string) => api.get<InvestmentViewDetail>(`/analysis/views/${id}/`).then((r) => r.data),
  generate: (ticker: string, force = false) =>
    api
      .post<{
        status: string
        view_id?: string
        task_id?: string
        filing_id: string
      }>(
        `/analysis/instruments/${ticker}/generate/`,
        { force },
        { headers: { 'Idempotency-Key': crypto.randomUUID() } },
      )
      .then((r) => r.data),
}
