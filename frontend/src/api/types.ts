/** Shared API DTOs. Keep in sync with backend serializers (docs/DATA_MODEL.md). */

export type Confidence = 'high' | 'medium' | 'low'

export interface Page<T> {
  count: number
  next: string | null
  previous: string | null
  results: T[]
}

export interface HealthResponse {
  status: 'ok' | 'degraded'
  db: boolean
  redis: boolean
  s3: boolean
}

export interface TokenPair {
  access: string
  refresh: string
}

export interface User {
  id: string
  email: string
  display_name: string
  initials: string
  is_demo: boolean
  research_consent: boolean
  language: 'en' | 'uk'
  date_joined: string
}

export interface AuthPayload extends TokenPair {
  user: User
}

// ---- users / profile ----------------------------------------------------------

export interface QuestionOption {
  value: string
  label: string
  points?: number
  count?: number
}
export type ItemKind = 'single' | 'multi' | 'scale' | 'amount' | 'date' | 'tickers'
export interface QuestionnaireItem {
  key: string
  block: string
  kind: ItemKind
  question: string
  options: QuestionOption[]
  optional?: boolean
  quiz?: boolean
  money?: boolean
  show_if?: Record<string, string[]>
  default_from?: 'cap' | 'sector' | 'cash'
  min?: number
  max?: number
}
export interface QuestionnaireBlock {
  key: string
  title: string
  items: QuestionnaireItem[]
}
export interface Questionnaire {
  version: string
  blocks: QuestionnaireBlock[]
}
export type Answers = Record<string, string | string[]>
export type Band = 'defensive' | 'cautious' | 'balanced' | 'growth' | 'aggressive'
export type FlagSeverity = 'block' | 'warn' | 'info'
export interface ProfileFlag {
  code: string
  severity: FlagSeverity
  jump_to: string[]
  accepted?: boolean
}
export interface ProfileExplanationRow {
  key: string
  field: string
  value: string
  effect: string
  sources: string[]
  override?: number | null
}
export interface ProfileBehaviour {
  alert_cadence?: string
  explanation_depth?: string
  bias_flags?: string[]
}
export interface ProfileDefaults {
  cap: number
  sector: number
  sigma: number
  tilt: number
}
/** Derived profile fields shared by a preview and a stored version. */
export interface ProfileDerived {
  questionnaire_version: string
  band: Band
  score: number
  knowledge_score: number
  capacity_score: number
  tolerance_score: number
  risk_tolerance: 'low' | 'moderate' | 'high'
  label: string
  goal: string
  horizon_years: number
  drawdown_reaction: string
  excluded_sectors: string[]
  excluded_industries: string[]
  excluded_tickers: string[]
  max_position_weight: string | number
  max_sector_weight: string | number
  min_cash_weight: string | number
  sigma_scale: string | number
  covariance_window_months: number
  rebalance_frequency: string
  default_tilt: string | number
  loss_aversion: string | number | null
  behaviour: ProfileBehaviour
  budget_amount: string | number | null
  contribution_monthly: string | number | null
  target_amount: string | number | null
  target_date: string | null
  required_return_pct: string | number | null
  need_fit: 'not_needed' | 'within' | 'stretch' | 'unrealistic'
  range_floor_pct: string | number
  range_ceiling_pct: string | number
  overrides: Record<string, number>
  defaults: ProfileDefaults
  explanation: ProfileExplanationRow[]
}
export interface ProfilePreview extends ProfileDerived {
  flags: ProfileFlag[]
  missing: string[]
}
export interface ProfileVersion extends ProfileDerived {
  id: string
  version: number
  answers: Answers
  consistency_flags: ProfileFlag[]
  derived_from: string | null
  changes: { field: string; from: unknown; to: unknown }[]
  proposals: { total: number; stale: number }
  created_at: string
}
export interface ProfileDraft {
  answers: Answers
  block: string
  questionnaire_version: string
  updated_at: string
}
export type ComplianceStatus = 'ok' | 'breached' | 'borderline' | 'no_data'
export interface ComplianceRow {
  code: 'position_cap' | 'sector_cap' | 'excluded' | 'min_cash' | 'horizon' | 'realised_range'
  limit: number | string | null
  actual: number | string | null
  subject: string
  status: ComplianceStatus
  detail?: Record<string, number> | null
}
export interface Compliance {
  portfolio: string
  profile_version: number
  is_current: boolean
  rows: ComplianceRow[]
  breaches: number
}
export interface OutcomesBin {
  from: number
  to: number
  count: number
  share: number
  open?: boolean
}
export interface Outcomes {
  n_windows: number
  start: string
  end: string
  p10: number
  p50: number
  p90: number
  worst: number
  best: number
  max_drawdown: number
  annualised_return: number
  annualised_volatility: number
  bins: OutcomesBin[]
  share_negative: number
  universe_size: number
  notes: string[]
}
export interface OutcomesParams {
  cap: number
  sector_cap?: number
  min_cash?: number
  exclude_sectors?: string[]
  exclude_industries?: string[]
  exclude_tickers?: string[]
}

// ---- market ----------------------------------------------------------------------

export interface Instrument {
  id: string
  ticker: string
  name: string
  sector: string
  industry: string
  sub_industry: string
  exchange: string
  country: string
  market_cap: number | null
  is_tracked: boolean
  fmp_coverage: string
  tags: string[]
  last_price: { date: string; close: string } | null
  last_filing: { form: string; filing_date: string } | null
}
export interface InstrumentQuote {
  price: string | null
  change: string | null
  change_pct: number | null
  volume: number | null
  day_low: string | null
  day_high: string | null
  year_low: string | null
  year_high: string | null
  price_avg_50: string | null
  price_avg_200: string | null
  open: string | null
  previous_close: string | null
  market_cap: number | null
  quote_at: string | null
  retrieved_at: string
}
export interface SectorSnapshot {
  date: string
  exchange: string
  level: 'sector' | 'industry'
  name: string
  average_change: number | null
  pe: number | null
}
export interface InstrumentDetail extends Instrument {
  cik: string
  currency: string
  profile: Record<string, unknown>
  profile_synced_at: string | null
  quote: InstrumentQuote | null
  performance: Record<string, number | string | null>
  sector_context: {
    date: string
    sector: SectorSnapshot | null
    industry: SectorSnapshot | null
  } | null
}
export interface ExchangeSession {
  exchange: string
  name: string
  timezone: string
  is_open: boolean
  opens_at: string | null
  closes_at: string | null
  early_close: boolean
  holiday_name: string
  fetched_at: string | null
  next_holidays: { date: string; name: string; is_closed: boolean; adj_close_time: string }[]
  session: { open: string; close: string; days: string }
}
export interface TreasuryRate {
  date: string
  month1: number | null
  month3: number | null
  month6: number | null
  year1: number | null
  year2: number | null
  year5: number | null
  year10: number | null
  year20: number | null
  year30: number | null
}
export interface TreasuryResponse {
  risk_free: { tenor: string; rate_pct: number; date: string } | null
  rows: TreasuryRate[]
}
export interface MacroResponse {
  series: Record<string, { date: string; value: number }[]>
  risk_premium: {
    country: string
    country_risk_premium: number | null
    total_equity_risk_premium: number | null
    retrieved_at: string
  } | null
}
export interface PriceBar {
  date: string
  open: string | null
  high: string | null
  low: string | null
  close: string
  volume: number | null
  source: string
}
export interface Filing {
  id: string
  ticker: string
  form: string
  filing_date: string
  published_at: string | null
  available_at: string | null
  edgar_url: string
  document_url: string
  status: string
  sections_found: string[]
  source: string
}
export interface AnalystConsensus {
  strong_buy: number
  buy: number
  hold: number
  sell: number
  strong_sell: number
  total: number
  consensus: string
  target_high: number | null
  target_low: number | null
  target_consensus: number | null
  target_median: number | null
  target_last_quarter_avg: number | null
  target_last_quarter_count: number | null
  target_last_year_avg: number | null
  target_last_year_count: number | null
  upside_pct: number | null
  recent_grades: { date: string; firm: string; previous: string; new: string; action: string }[]
  rating_history: {
    date: string
    strong_buy: number
    buy: number
    hold: number
    sell: number
    strong_sell: number
  }[]
  source: string
  retrieved_at: string
}
export interface AnalystEstimate {
  id: string
  period_end: string
  period_type: 'quarter' | 'annual'
  eps_avg: number | null
  eps_low: number | null
  eps_high: number | null
  revenue_avg: number | null
  revenue_low: number | null
  revenue_high: number | null
  num_analysts_eps: number | null
  num_analysts_revenue: number | null
  retrieved_at: string
  source: string
}
export interface FundamentalRecord {
  id: string
  statement: 'income' | 'balance' | 'cash_flow'
  period_type: string
  fiscal_year: number
  fiscal_period: string
  period_end: string | null
  published_at: string | null
  available_at: string | null
  currency: string
  unit: string
  values: Record<string, number | string | null>
  quality_status: string
  source: string
}

// ---- analysis ------------------------------------------------------------------

export interface Evidence {
  position: number
  quote: string
  grounded: boolean
  score: number
  method: 'exact' | 'fuzzy' | 'none' | 'empty' | 'unverified' | 'corpus'
}
export interface Grounding {
  total_quotes?: number
  grounded?: number
  dropped?: number
  threshold?: number
  regrounded?: boolean
}
/** One-stage pipeline output: the contract is frozen (finradar_core.pipeline.singlestage). */
export interface InvestmentView {
  id: string
  ticker: string
  filing_id: string | null
  filing_type: string
  filing_date: string
  fiscal_period: string
  view_date: string
  available_at: string | null
  view_bps: number
  confidence: Confidence
  architecture_id: string
  source: string
  grounding: Grounding
  edgar_url: string
}
export interface InvestmentViewDetail extends InvestmentView {
  reasoning: string
  quant: Record<string, number | string | null>
  model: string
  published_at: string | null
  evidence: Evidence[]
}

// ---- portfolios ---------------------------------------------------------------------

export interface Portfolio {
  id: string
  name: string
  kind: 'demo' | 'model' | 'imported'
  currency: string
  cash: string
  benchmark: string
  description: string
  target_amount: string | null
  target_date: string | null
  history_incomplete: boolean
  profile_version_id: string | null
  profile_label: string | null
  active_proposal_id: string | null
  created_at: string
  updated_at: string
}
export interface PositionValue {
  instrument_id: string
  ticker: string
  name: string
  sector: string
  quantity: string
  avg_cost: string
  price: string | null
  price_date: string | null
  invested: string
  value: string | null
  weight: number | null
  day_change_pct: number | null
  day_pnl: string | null
  pnl: string | null
  pnl_pct: number | null
}
export interface Valuation {
  as_of: string
  cash: string
  invested: string
  market_value: string
  total_value: string
  pnl: string
  pnl_pct: number | null
  day_pnl: string
  complete: boolean
  missing: string[]
  positions: PositionValue[]
  by_sector: Record<string, number>
}
export interface SeriesPoint {
  date: string
  value: number
  pct?: number
}
export interface History {
  period: string
  portfolio: SeriesPoint[]
  benchmark: { ticker: string; series: SeriesPoint[] }
}
export type TransactionKind = 'buy' | 'sell' | 'dividend' | 'deposit' | 'withdrawal' | 'fee'
export interface Transaction {
  id: string
  kind: TransactionKind
  ticker: string | null
  quantity: string
  price: string
  amount: string
  fee: string
  cash_after: string
  executed_at: string
  note: string
}
export interface ProposalReason {
  ticker: string
  base: number
  equal: number
  target: number
  delta_pp: number
  action?: 'buy' | 'sell' | 'hold'
  trade_amount?: number
  status?: 'used' | 'weak' | 'negative' | 'no_view' | 'excluded' | 'no_prices' | 'dropped'
  label?: string
  view_id?: string
  view_bps?: number
  confidence?: Confidence
  filing_type?: string
  filing_date?: string
  multiplier?: number
  sigma?: number
}
export interface ProposalMetrics {
  total_value?: number
  min_cash_pct?: number
  tilt_strength?: number
  tilt_label?: string
  views_used?: number
  return_per_risk_equal?: number | null
  return_per_risk_target?: number | null
  expected_return_equal_pct?: number
  expected_return_current_pct?: number
  volatility_current_pct?: number
  volatility_equal_pct?: number
  return_per_risk_current?: number | null
  active_share_vs_current_pct?: number
  expected_return_target_pct?: number
  volatility_target_pct?: number
  active_share_pct?: number
  cash_target_pct?: number
  risk_free_rate_pct?: number | null
  risk_free_date?: string | null
  invested_value?: number
  cash_value?: number
  turnover_pct?: number
  buy_total?: number
  sell_total?: number
  basis?: string
}
export interface Proposal {
  id: string
  status: 'queued' | 'running' | 'ready' | 'failed' | 'stale' | 'applied'
  as_of: string
  params: {
    tilt_strength: number
    extra_tickers: string[]
    drop_tickers?: string[]
    method: string
  }
  profile_version_id: string
  profile_version_number: number
  universe: string[]
  base_weights: Record<string, number>
  target_weights: Record<string, number>
  reasons: ProposalReason[]
  constraints: {
    feasible?: boolean
    violations?: { code: string; subject: string; message: string }[]
  }
  metrics: ProposalMetrics
  error: string
  is_stale: boolean
  is_active: boolean
  applied_at: string | null
  applied_summary: {
    operations?: number
    sell_total?: string
    buy_total?: string
    cash_before?: string
    cash_after?: string
  }
  decisions: { action: string; reason: string; created_at: string }[]
  created_at: string
  finished_at: string | null
}
export interface PlannedOperation {
  ticker: string
  name: string
  side: 'buy' | 'sell'
  quantity: string
  price: string
  price_date: string
  amount: string
  quantity_before: string
  quantity_after: string
  weight_before_pct: number
  weight_after_pct: number
  opens: boolean
  closes: boolean
}
export interface ApplyPlan {
  proposal_id: string
  plan_hash: string
  operations: PlannedOperation[]
  cash_before: string
  cash_after: string
  sell_total: string
  buy_total: string
  invested_value: string
  price_dates: string[]
  blockers: { code: string; message: string }[]
  notes: string[]
  executable: boolean
  counts: { sell: number; buy: number; opens: number; closes: number }
}

// ---- report --------------------------------------------------------------------------

export interface ReportPosition {
  ticker: string
  name: string
  sector: string
  weight: number | null
  pnl_pct: number | null
  target_weight: number | null
  reason: string | null
  view: null | {
    id: string
    filing_type: string
    filing_date: string
    view_bps: number
    confidence: Confidence
    reasoning: string
    edgar_url: string
    grounding: Grounding
    source: string
    model: string
    evidence: { position: number; quote: string; grounded: boolean; method: Evidence['method'] }[]
  }
}
export interface PortfolioReport {
  generated_at: string
  as_of: string
  portfolio: { name: string; kind: string; benchmark: string }
  valuation: {
    total_value: string
    invested: string
    pnl_pct: number | null
    cash: string
    complete: boolean
    missing: string[]
    by_sector: Record<string, number>
  }
  profile: null | { label: string; version: number; explanation: ProfileExplanationRow[] }
  proposal: null | {
    id: string
    status: string
    as_of: string
    metrics: ProposalMetrics
    constraints: Proposal['constraints']
    params: Proposal['params']
    profile_version: number
  }
  positions: ReportPosition[]
  method: { architecture: string; note: string }
}

export interface MetricsSnapshot {
  key_figures: Record<string, number | null>
  scores: Record<string, number | string | null>
  dcf: { dcf: number | null; price: number | null; date: string | null } | Record<string, never>
  rating: Record<string, number | string | null>
  shares:
    | {
        free_float_pct: number | null
        float_shares: number | null
        outstanding_shares: number | null
        date: string | null
      }
    | Record<string, never>
  employees: { period: string; filing_date: string; count: number; form: string; source: string }[]
  sec_profile: Record<string, string | null>
  peers: { symbol: string; name: string; price: number | null; market_cap: number | null }[]
  retrieved_at: string
}
export interface FinancialMetricRecord {
  kind: 'key_metrics' | 'ratios' | 'growth'
  period_type: string
  fiscal_year: number | null
  fiscal_period: string
  period_end: string
  available_at: string | null
  values: Record<string, number | null>
}
export interface RevenueSegment {
  kind: 'product' | 'geographic'
  period_type: string
  fiscal_year: number | null
  fiscal_period: string
  period_end: string
  currency: string
  data: Record<string, number | null>
}
export interface InsiderTrade {
  filing_date: string
  transaction_date: string | null
  reporting_name: string
  type_of_owner: string
  transaction_type: string
  acquisition_or_disposition: string
  direct_or_indirect: string
  form_type: string
  securities_transacted: number | null
  price: number | null
  securities_owned: number | null
  security_name: string
  url: string
}
export interface InsiderStat {
  year: number
  quarter: number
  acquired_transactions: number
  disposed_transactions: number
  total_acquired: number
  total_disposed: number
  total_purchases: number
  total_sales: number
}
export interface NewsItem {
  ticker: string | null
  kind: 'press' | 'news' | 'general'
  published_at: string
  publisher: string
  site: string
  title: string
  url: string
  image: string
}

export interface MarketMover {
  ticker: string
  name: string
  sector: string
  price: string | null
  change_pct: number | null
  quote_at: string | null
}
export interface MarketsOverview {
  quote_at: string | null
  benchmarks: ({ ticker: string; name: string } & InstrumentQuote)[]
  gainers: MarketMover[]
  losers: MarketMover[]
  benchmark_weights: Record<string, { sector: string; weight_pct: number }[]>
  membership_changes: {
    date: string
    symbol: string
    added: string
    removed_ticker: string
    removed: string
    reason: string
  }[]
  recent_8k: {
    id: string
    ticker: string | null
    kind: string
    date: string
    title: string
    payload: Record<string, string | number | boolean | null>
  }[]
}

export interface NewsFeed {
  count: number
  latest_at: string | null
  results: NewsItem[]
}

// ---- ticker tape --------------------------------------------------------------------

export interface TapeItem {
  ticker: string
  name: string
  price: string
  change_pct: number | null
  is_etf: boolean
  quote_at: string | null
}
export interface Tape {
  items: TapeItem[]
  quote_at: string | null
}

/** A window of a report's text (`/market/filings/<id>/passages/`). */
export interface FilingPassage {
  index: number
  section: string
  text: string
}
export interface FilingPassages {
  filing_id: string
  ticker: string
  form: string
  filing_date: string
  edgar_url: string
  version: string
  total: number
  passages: FilingPassage[]
}
