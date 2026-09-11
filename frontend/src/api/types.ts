/** Shared API DTOs. Keep in sync with backend serializers (docs/DATA_MODEL.md). */

export type Confidence = 'high' | 'medium' | 'low'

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

/** One-stage pipeline output: the contract is frozen (finradar_core.pipeline.singlestage). */
export interface InvestmentView {
  id: string
  ticker: string
  view_bps: number
  confidence: Confidence
  reasoning: string
  filing_type: '10-K' | '10-Q'
  filing_date: string
  view_date: string
}
