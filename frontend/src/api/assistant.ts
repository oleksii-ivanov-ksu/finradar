import { api } from '@/api/client'
import type { ProposalReason } from '@/api/types'

export interface Citation {
  n?: number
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

// ---- blocks (server-built render list; data carries codes and numbers, never sentences) ----

export interface BlockBase<T extends string, D> {
  type: T
  id: string
  data: D
  meta?: { source?: string }
}
export type TextBlock = BlockBase<'text', { markdown: string }>
export type CitationsBlock = BlockBase<'citations', { chain: string; items: Citation[] }>
export type ProposalSummaryBlock = BlockBase<
  'proposal_summary',
  {
    proposal_id: string
    status: string
    as_of: string | null
    is_active: boolean
    tilt_strength: number | null
    tilt_label: string | null
    method: string | null
    profile_version: number | null
    views_used: number | null
    counts: { buy: number; sell: number; hold: number }
    turnover_pct: number | null
    buy_total: number | null
    sell_total: number | null
    cash_target_pct: number | null
    constraints: {
      feasible?: boolean
      violations?: { code: string; subject: string; message: string }[]
    }
    dropped: string[]
    added: string[]
    error: string
    decided?: string
  }
>
export type WeightsTableBlock = BlockBase<
  'weights_table',
  {
    proposal_id: string
    invested_value: number | null
    threshold_pp: number
    rows: ProposalReason[]
    unallocated_pct: number
  }
>
export interface MetricsRow {
  key: 'expected_return_pct' | 'volatility_pct' | 'return_per_risk'
  values: (number | null)[]
  better: 'higher' | 'lower'
  digits: number
  unit: 'pct' | 'ratio'
}
export type MetricsCompareBlock = BlockBase<
  'metrics_compare',
  {
    variant: string
    columns: string[]
    rows: MetricsRow[]
    active_share_vs_current_pct: number | null
    turnover_pct: number | null
    cash_target_pct: number | null
    cap_pct: number | null
    notes: { code: string; params: Record<string, unknown> }[]
    basis_code: string
  }
>
export type PositionListVariant =
  | 'positions'
  | 'candidates'
  | 'events'
  | 'ledger'
  | 'news'
  | 'compliance'
export type PositionListBlock = BlockBase<
  'position_list',
  {
    variant: PositionListVariant
    columns: string[]
    rows: Record<string, unknown>[]
    truncated: number
    incomplete: { missing: string[] }
  }
>
export type ProfileCardBlock = BlockBase<
  'profile_card',
  {
    version: number
    label: string
    risk_tolerance: string
    goal: string
    horizon_years: number
    max_position_weight_pct: number
    sigma_scale: number
    covariance_window_months: number
    rebalance_frequency: string
    excluded_sectors: string[]
    excluded_tickers: string[]
    drawdown_reaction: string
    band?: string
    scores?: { knowledge: number; capacity: number; tolerance: number; composite: number }
    max_sector_weight_pct?: number | null
    min_cash_pct?: number
    comfort_range_pct?: [number, number]
    need_fit?: string
  }
>
export type OperationReceiptBlock = BlockBase<
  'operation_receipt',
  {
    transaction_id: string
    kind: string
    ticker: string | null
    quantity: number | null
    price: number | null
    amount: number | null
    fee: number | null
    cash_before: number | null
    cash_after: number | null
    position_after: { quantity: number; avg_cost: number | null } | null
    executed_at: string
    side_effects: { code: string; params: Record<string, unknown> }[]
  }
>
export interface ActionParam {
  key: string
  value?: unknown
  value_code?: string
  was_code?: string | null
  display: 'enum' | 'tickers' | 'date' | 'datetime' | 'money' | 'number' | 'ticker' | 'id'
  note_code?: string | null
  note_params?: Record<string, unknown>
}
export type ActionStatus =
  | 'pending'
  | 'running'
  | 'executed'
  | 'cancelled'
  | 'expired'
  | 'failed'
  | 'superseded'
export type PendingActionBlock = BlockBase<
  'pending_action',
  {
    action_id: string
    tool: string
    args_hash: string
    title_key: string
    risk: 'low' | 'medium' | 'high'
    status: ActionStatus
    expires_at: string
    params: ActionParam[]
    preview: Record<string, unknown>
    blockers: { code: string; params: Record<string, unknown> }[]
    high_risk_ack: boolean
    error?: string
  }
>
export type ChartBlock = BlockBase<
  'chart',
  {
    chart_type: 'bar' | 'line' | 'area' | 'donut'
    height: number
    series: { name_key: string; data: { x: string; y: number }[] }[]
    options: { y_unit: string; zero_line: boolean }
    caption: { code: string; params: Record<string, unknown> }
  }
>
export type LinkBlock = BlockBase<
  'link',
  {
    route: { name: string; params: Record<string, string>; query: Record<string, string> }
    label_key: string
    style: 'button' | 'link'
  }
>
export type NoticeBlock = BlockBase<
  'notice',
  { level: 'info' | 'warn' | 'error'; code: string; params: Record<string, unknown> }
>
export interface QuickReply {
  label?: string
  label_key?: string
  send?: string
  send_key?: string
  params?: Record<string, unknown>
}
export type QuickRepliesBlock = BlockBase<'quick_replies', { items: QuickReply[] }>

/** A quote found word for word in a stored report; `passage`/`start`/`end` locate it there. */
export interface FilingQuote {
  n: number
  filing_id: string
  ticker: string
  filing_type: string
  filing_date: string
  edgar_url: string
  section: string
  quote: string
  passage: number
  start: number
  end: number
  version: string
}
export type FilingQuotesBlock = BlockBase<'filing_quotes', { items: FilingQuote[] }>
export interface PerformanceLine {
  key: 'company' | 'sector' | 'market'
  ticker: string | null
  return_pct: number | null
  problem: 'no_history' | 'price_break' | null
  problem_date: string | null
  points: { x: string; y: number }[]
}
export type PerformanceBlock = BlockBase<
  'performance',
  {
    ticker: string
    period: string
    start: string
    end: string
    sector: string | null
    sector_companies: number
    difference_pp: number | null
    lines: PerformanceLine[]
  }
>
export type FundamentalsBlock = BlockBase<
  'fundamentals',
  {
    ticker: string
    period_type: 'quarter' | 'annual'
    currency: string
    periods: {
      label: string
      period_end: string
      published: string | null
      revenue: number | null
      revenue_yoy_pct: number | null
      net_income: number | null
      net_income_yoy_pct: number | null
      operating_margin_pct: number | null
      net_margin_pct: number | null
      eps: number | null
    }[]
  }
>
export type ValuationBlock = BlockBase<
  'valuation',
  {
    ticker: string
    sector: string | null
    as_of: string
    figures: {
      key: string
      unit: 'x' | 'pct'
      company: number | null
      sector_median: number | null
      companies: number
    }[]
  }
>
export interface CompanyCompareRow {
  ticker: string
  name: string
  sector: string | null
  return_1y_pct: number | null
  quarter: string | null
  revenue_yoy_pct: number | null
  net_margin_pct: number | null
  pe: number | null
  roe_pct: number | null
  dividend_yield_pct: number | null
  view_id: string | null
  view_bps: number | null
  confidence: string | null
  filing_date: string | null
}
export type CompanyCompareBlock = BlockBase<
  'company_compare',
  { as_of: string; rows: CompanyCompareRow[] }
>

export type Block =
  | TextBlock
  | CitationsBlock
  | ProposalSummaryBlock
  | WeightsTableBlock
  | MetricsCompareBlock
  | PositionListBlock
  | ProfileCardBlock
  | OperationReceiptBlock
  | PendingActionBlock
  | ChartBlock
  | LinkBlock
  | NoticeBlock
  | QuickRepliesBlock
  | FilingQuotesBlock
  | PerformanceBlock
  | FundamentalsBlock
  | ValuationBlock
  | CompanyCompareBlock

export interface ChatMessage {
  id: string
  role: 'user' | 'assistant'
  text: string
  blocks: Block[]
  citations: Citation[]
  model: string
  created_at: string
}
export interface ChatSession {
  id: string
  portfolio: string | null
  portfolio_name: string
  as_of: string | null
  title: string
  message_count: number
  last_message_at: string | null
  created_at: string
  updated_at: string
}
export interface AssistantAction {
  id: string
  session: string
  message: string | null
  tool: string
  status: ActionStatus
  risk: 'low' | 'medium' | 'high'
  args: Record<string, unknown>
  args_hash: string
  preview: Record<string, unknown>
  result: Record<string, unknown>
  error: string
  expires_at: string
  created_at: string
  confirmed_at: string | null
  finished_at: string | null
}
export interface QuotaWindow {
  scope: 'minute' | 'week'
  limit: number
  used: number
  remaining: number
  reset_at: string
}
export interface Quota {
  minute: QuotaWindow
  week: QuotaWindow
  allowed: boolean
  blocked_by: 'minute' | 'week' | null
  retry_after: number
}
export interface ConfirmResponse {
  action: AssistantAction
  messages: ChatMessage[]
}

export const assistantApi = {
  quota: () => api.get<Quota>('/assistant/quota/').then((r) => r.data),
  /** A page of sessions (newest first) plus the total count from `X-Total-Count`. */
  sessions: (portfolioId?: string | null, limit = 10, offset = 0) =>
    api
      .get<ChatSession[]>('/assistant/sessions/', {
        params: { ...(portfolioId ? { portfolio: portfolioId } : {}), limit, offset },
      })
      .then((r) => ({
        results: r.data,
        total: Number(r.headers['x-total-count'] ?? r.data.length),
      })),
  session: (portfolioId: string | null, asOf: string | null, fresh = false) =>
    api
      .post<ChatSession>('/assistant/sessions/', {
        portfolio_id: portfolioId,
        as_of: asOf,
        new: fresh,
      })
      .then((r) => r.data),
  getSession: (sessionId: string) =>
    api.get<ChatSession>(`/assistant/sessions/${sessionId}/`).then((r) => r.data),
  patchSession: (
    sessionId: string,
    patch: { portfolio_id?: string | null; as_of?: string | null },
  ) => api.patch<ChatSession>(`/assistant/sessions/${sessionId}/`, patch).then((r) => r.data),
  deleteSession: (sessionId: string) => api.delete(`/assistant/sessions/${sessionId}/`),
  clear: (sessionId: string) => api.delete(`/assistant/sessions/${sessionId}/messages/`),
  messages: (sessionId: string, after?: string) =>
    api
      .get<ChatMessage[]>(`/assistant/sessions/${sessionId}/messages/`, {
        params: after ? { after } : {},
      })
      .then((r) => r.data),
  ask: (sessionId: string, text: string) =>
    api
      .post<ChatMessage>(
        `/assistant/sessions/${sessionId}/messages/`,
        { text },
        { timeout: 90_000 },
      )
      .then((r) => r.data),
  action: (sessionId: string, actionId: string) =>
    api
      .get<AssistantAction>(`/assistant/sessions/${sessionId}/actions/${actionId}/`)
      .then((r) => r.data),
  confirm: (sessionId: string, actionId: string, argsHash: string, ack = false) =>
    api
      .post<ConfirmResponse>(
        `/assistant/sessions/${sessionId}/actions/${actionId}/confirm/`,
        { args_hash: argsHash, ack },
        { headers: { 'Idempotency-Key': crypto.randomUUID() }, timeout: 60_000 },
      )
      .then((r) => ({ status: r.status, ...r.data })),
  cancel: (sessionId: string, actionId: string) =>
    api
      .post<{
        action: AssistantAction
      }>(`/assistant/sessions/${sessionId}/actions/${actionId}/cancel/`)
      .then((r) => r.data.action),
}
