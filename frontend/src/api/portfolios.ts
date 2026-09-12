import { api } from '@/api/client'
import type {
  ApplyPlan,
  History,
  Portfolio,
  Proposal,
  Transaction,
  TransactionKind,
  Valuation,
  PortfolioReport,
} from '@/api/types'

export interface NewTransaction {
  kind: TransactionKind
  ticker?: string
  quantity?: string
  price?: string
  amount?: string | null
  fee?: string
  executed_at: string
  note?: string
}

export const portfoliosApi = {
  list: () => api.get<Portfolio[]>('/portfolios/').then((r) => r.data),
  create: (data: Partial<Portfolio> & { name: string }) =>
    api.post<Portfolio>('/portfolios/', data).then((r) => r.data),
  update: (id: string, data: Partial<Portfolio>) =>
    api.patch<Portfolio>(`/portfolios/${id}/`, data).then((r) => r.data),
  remove: (id: string) => api.delete(`/portfolios/${id}/`),
  valuation: (id: string, asOf?: string | null) =>
    api
      .get<Valuation>(`/portfolios/${id}/valuation/`, { params: { as_of: asOf ?? undefined } })
      .then((r) => r.data),
  history: (id: string, period = '1y', benchmark?: string) =>
    api
      .get<History>(`/portfolios/${id}/history/`, { params: { period, benchmark } })
      .then((r) => r.data),
  report: (id: string, asOf?: string | null) =>
    api
      .get<PortfolioReport>(`/portfolios/${id}/report/`, { params: { as_of: asOf ?? undefined } })
      .then((r) => r.data),
  transactions: (id: string, limit?: number, offset = 0, ticker?: string) =>
    api
      .get<Transaction[]>(`/portfolios/${id}/transactions/`, {
        params: { ...(limit ? { limit, offset } : {}), ...(ticker ? { ticker } : {}) },
      })
      .then((r) => ({
        results: r.data,
        total: Number(r.headers['x-total-count'] ?? r.data.length),
      })),
  transactionSummary: (id: string) =>
    api
      .get<{
        deposited: string
        withdrawn: string
        dividends: string
        fees: string
        count_this_year: number
        total: number
      }>(`/portfolios/${id}/transactions/summary/`)
      .then((r) => r.data),
  addTransaction: (id: string, data: NewTransaction) =>
    api.post<Transaction>(`/portfolios/${id}/transactions/`, data).then((r) => r.data),
  proposals: (id: string) =>
    api.get<Proposal[]>(`/portfolios/${id}/proposals/`).then((r) => r.data),
  proposal: (id: string, proposalId: string) =>
    api.get<Proposal>(`/portfolios/${id}/proposals/${proposalId}/`).then((r) => r.data),
  createProposal: (
    id: string,
    data: {
      tilt_strength: number
      extra_tickers?: string[]
      drop_tickers?: string[]
      as_of?: string | null
    },
  ) =>
    api
      .post<{
        id: string
        status: string
      }>(`/portfolios/${id}/proposals/`, data, {
        headers: { 'Idempotency-Key': crypto.randomUUID() },
      })
      .then((r) => r.data),
  decide: (
    id: string,
    proposalId: string,
    action: 'accept' | 'reject' | 'defer' | 'restore',
    reason = '',
  ) =>
    api
      .post<Proposal>(`/portfolios/${id}/proposals/${proposalId}/decide/`, { action, reason })
      .then((r) => r.data),
  applyPlan: (id: string, proposalId: string) =>
    api.get<ApplyPlan>(`/portfolios/${id}/proposals/${proposalId}/apply/`).then((r) => r.data),
  applyProposal: (id: string, proposalId: string, planHash: string) =>
    api
      .post<{
        proposal: Proposal
        plan: ApplyPlan
      }>(
        `/portfolios/${id}/proposals/${proposalId}/apply/`,
        { plan_hash: planHash },
        { headers: { 'Idempotency-Key': crypto.randomUUID() } },
      )
      .then((r) => r.data),
}
