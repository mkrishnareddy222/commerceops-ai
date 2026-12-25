import type {
  AnalyticsQueryResponse,
  ApprovalDecisionResponse,
  ApprovalItem,
  ApprovalListResponse,
  AuthTokens,
  ChatResponse,
  HistoryMessage,
  MarketIntelligenceResponse,
  ProviderCredential,
  ProviderInfo,
  SupervisorCheckpoint,
  User,
} from '../types'

const ACCESS_TOKEN_KEY = 'commerceops-access-token'
const REFRESH_TOKEN_KEY = 'commerceops-refresh-token'

export class ApiError extends Error {
  status: number
  detail: unknown

  constructor(status: number, message: string, detail: unknown = null) {
    super(message)
    this.name = 'ApiError'
    this.status = status
    this.detail = detail
  }
}

export function formatApiError(payload: unknown, fallback: string): string {
  if (!payload || typeof payload !== 'object') return fallback

  const detail = (payload as { detail?: unknown }).detail
  if (typeof detail === 'string') return detail

  if (Array.isArray(detail)) {
    const messages = detail
      .map((item) => {
        if (!item || typeof item !== 'object') return null
        const error = item as { msg?: unknown; loc?: unknown[] }
        const field = Array.isArray(error.loc)
          ? error.loc.filter((part) => part !== 'body').join('.')
          : ''
        const message = typeof error.msg === 'string' ? error.msg : null
        return message ? (field ? `${field}: ${message}` : message) : null
      })
      .filter((message): message is string => Boolean(message))

    return messages.length ? messages.join(' · ') : fallback
  }

  if (typeof detail === 'object' && detail !== null) {
    const message = (detail as { message?: unknown }).message
    if (typeof message === 'string') return message
  }

  return fallback
}

type RequestOptions = {
  auth?: boolean
  method?: string
  body?: unknown
}

class ApiClient {
  baseUrl: string

  constructor() {
    this.baseUrl = import.meta.env.VITE_API_BASE_URL ?? 'https://commerceops-backend-mna0.onrender.com'
  }

  getAccessToken(): string | null {
    return localStorage.getItem(ACCESS_TOKEN_KEY)
  }

  getRefreshToken(): string | null {
    return localStorage.getItem(REFRESH_TOKEN_KEY)
  }

  setTokens(tokens: AuthTokens): void {
    localStorage.setItem(ACCESS_TOKEN_KEY, tokens.access_token)
    localStorage.setItem(REFRESH_TOKEN_KEY, tokens.refresh_token)
  }

  clearTokens(): void {
    localStorage.removeItem(ACCESS_TOKEN_KEY)
    localStorage.removeItem(REFRESH_TOKEN_KEY)
  }

  private async rawRequest(
    path: string,
    options: RequestOptions,
    includeAuth: boolean,
  ): Promise<Response> {
    const headers: Record<string, string> = {}
    if (options.body !== undefined) headers['Content-Type'] = 'application/json'
    const accessToken = this.getAccessToken()
    if (includeAuth && accessToken) headers.Authorization = `Bearer ${accessToken}`

    return fetch(`${this.baseUrl}${path}`, {
      method: options.method ?? 'GET',
      headers,
      body: options.body === undefined ? undefined : JSON.stringify(options.body),
    })
  }

  private async parse<T>(response: Response): Promise<T | undefined> {
    if (response.status === 204) return undefined
    const text = await response.text()
    return text ? (JSON.parse(text) as T) : undefined
  }

  private async refreshSession(): Promise<boolean> {
    const refreshToken = this.getRefreshToken()
    if (!refreshToken) return false

    const response = await fetch(`${this.baseUrl}/api/v1/auth/refresh`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ refresh_token: refreshToken }),
    })

    if (!response.ok) {
      this.clearTokens()
      return false
    }

    const tokens = (await response.json()) as AuthTokens
    this.setTokens(tokens)
    return true
  }

  async request<T>(path: string, options: RequestOptions = {}): Promise<T> {
    const auth = options.auth ?? true
    let response = await this.rawRequest(path, options, auth)

    if (response.status === 401 && auth) {
      const refreshed = await this.refreshSession()
      if (refreshed) response = await this.rawRequest(path, options, auth)
    }

    if (!response.ok) {
      let payload: unknown = null
      try {
        payload = await response.json()
      } catch {
        payload = null
      }
      throw new ApiError(
        response.status,
        formatApiError(payload, `Request failed with status ${response.status}`),
        payload,
      )
    }

    return (await this.parse<T>(response)) as T
  }

  signup(payload: { email: string; password: string; display_name: string }): Promise<User> {
    return this.request<User>('/api/v1/auth/signup', {
      auth: false,
      method: 'POST',
      body: payload,
    })
  }

  login(email: string, password: string): Promise<AuthTokens> {
    return this.request<AuthTokens>('/api/v1/auth/login', {
      auth: false,
      method: 'POST',
      body: { email, password },
    })
  }

  logout(): Promise<void> {
    const refreshToken = this.getRefreshToken()
    if (!refreshToken) return Promise.resolve()
    return this.request<void>('/api/v1/auth/logout', {
      method: 'POST',
      body: { refresh_token: refreshToken },
    })
  }

  getMe(): Promise<User> {
    return this.request<User>('/api/v1/auth/me')
  }

  sendChat(conversationId: string, message: string): Promise<ChatResponse> {
    return this.request<ChatResponse>('/api/v1/chat', {
      method: 'POST',
      body: { conversation_id: conversationId, message },
    })
  }

  getHistory(conversationId: string): Promise<{ messages: HistoryMessage[] }> {
    return this.request<{ messages: HistoryMessage[] }>(
      `/api/v1/chat/${encodeURIComponent(conversationId)}/history`,
    )
  }

  getCheckpoint(threadId: string): Promise<SupervisorCheckpoint> {
    return this.request<SupervisorCheckpoint>(
      `/api/v1/supervisor/${encodeURIComponent(threadId)}/checkpoint`,
      { method: 'POST' },
    )
  }

  listProviders(): Promise<ProviderInfo[]> {
    return this.request<ProviderInfo[]>('/api/v1/providers')
  }

  listCredentials(): Promise<ProviderCredential[]> {
    return this.request<ProviderCredential[]>('/api/v1/providers/credentials')
  }

  saveCredential(payload: {
    provider: string
    model: string
    api_key: string
    label: string
    is_default: boolean
  }): Promise<ProviderCredential> {
    return this.request<ProviderCredential>(
      `/api/v1/providers/${encodeURIComponent(payload.provider)}/credential`,
      { method: 'PUT', body: payload },
    )
  }

  deleteCredential(provider: string): Promise<void> {
    return this.request<void>(
      `/api/v1/providers/${encodeURIComponent(provider)}/credential`,
      { method: 'DELETE' },
    )
  }

  runAnalytics(question: string): Promise<AnalyticsQueryResponse> {
    return this.request<AnalyticsQueryResponse>('/api/v1/analytics/query', {
      method: 'POST',
      body: { question },
    })
  }

  runMarketIntelligence(question: string): Promise<MarketIntelligenceResponse> {
    return this.request<MarketIntelligenceResponse>('/api/v1/market/query', {
      method: 'POST',
      body: { question },
    })
  }

  listApprovalQueue(): Promise<ApprovalListResponse> {
    return this.request<ApprovalListResponse>('/api/v1/approvals')
  }

  listMyApprovals(): Promise<ApprovalListResponse> {
    return this.request<ApprovalListResponse>('/api/v1/approvals/mine')
  }

  decideApproval(
    approvalId: string,
    decision: 'approved' | 'rejected',
    reason: string,
  ): Promise<ApprovalDecisionResponse> {
    return this.request<ApprovalDecisionResponse>(
      `/api/v1/approvals/${encodeURIComponent(approvalId)}/decision`,
      { method: 'POST', body: { decision, reason } },
    )
  }

  getApproval(approvalId: string): Promise<ApprovalItem> {
    return this.request<ApprovalItem>(
      `/api/v1/approvals/${encodeURIComponent(approvalId)}`,
    )
  }
}

export const api = new ApiClient()
