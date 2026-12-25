export interface User {
  id: string
  email: string
  display_name: string
  role: 'employee' | 'approver' | 'admin' | string
  is_active: boolean
  created_at: string
}

export interface AuthTokens {
  access_token: string
  refresh_token: string
  token_type: string
}

export interface ProviderInfo {
  id: string
  name: string
  models: string[]
  requires_api_key: boolean
}

export interface ProviderCredential {
  id: string
  provider: string
  model: string
  label: string
  is_default: boolean
  is_valid: boolean
  validated_at: string | null
}

export interface ChatSource {
  document_id?: string
  title?: string
  source_file?: string
  source_label?: string
}

export interface ChatResponse {
  conversation_id: string
  role: 'assistant'
  content: string
  compacted: boolean
  intent: string
  route: string
  confidence: number
  grounded: boolean
  refused: boolean
  refusal_reason: string | null
  sources: ChatSource[]
  approval_id: string | null
}

export interface HistoryMessage {
  role: 'system' | 'user' | 'assistant'
  content: string
}

export interface AnalyticsQueryResponse {
  question: string
  sql: string
  tables: string[]
  columns: string[]
  rows: Record<string, string | number | null>[]
  row_count: number
  summary: string
  grounded: boolean
  refused: boolean
  refusal_reason: string | null
  generated_by: string
}

export interface MarketFinding {
  competitor: string
  market_segment: string
  observation: string
  source_label: string
}

export interface MarketStage {
  stage: string
  status: string
}

export interface MarketIntelligenceResponse {
  question: string
  research_plan: string[]
  findings: MarketFinding[]
  sources: string[]
  uncertainties: string[]
  reflections: string[]
  structured_summary: string
  stages: MarketStage[]
  metadata: Record<string, string | number | string[]>
  grounded: boolean
  refused: boolean
  refusal_reason: string | null
}

export interface ApprovalItem {
  id: string
  thread_id: string
  conversation_id: string | null
  requester_user_id: string
  action: string
  order_id: string | null
  refund_cents: number | null
  status: 'pending' | 'approved' | 'rejected' | string
  decided_by: string | null
  decision_reason: string | null
  created_at: string | null
  decided_at: string | null
}

export interface ApprovalListResponse {
  items: ApprovalItem[]
}

export interface ApprovalDecisionResponse {
  id: string
  status: string
  decided_by: string
  decision_reason: string
  decided_at: string
  executed: boolean
}

export interface SupervisorCheckpoint {
  thread_id?: string
  exists?: boolean
  status?: string | null
  approval_status?: string | null
  route?: string | null
}
