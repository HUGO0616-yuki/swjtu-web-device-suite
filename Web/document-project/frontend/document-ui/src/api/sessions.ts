/**
 * Sessions API
 * Manages user sessions (active login sessions tracked by the backend).
 */
import request from './index'

// ── Types ──────────────────────────────────────────────────────────

export interface Session {
  id: string
  user_id: number
  username: string
  ip_address: string
  user_agent: string
  created_at: string
  last_active_at: string
  is_current: boolean
  is_expired: boolean
}

export interface SessionListResponse {
  items: Session[]
  total: number
  page: number
  page_size: number
}

export interface SessionDetailResponse extends Session {
  metadata?: Record<string, unknown>
}

// ── API ────────────────────────────────────────────────────────────

const sessionsApi = {
  list(params?: {
    page?: number
    page_size?: number
    user_id?: number
    username?: string
    is_expired?: boolean
  }) {
    return request.get<any, SessionListResponse>('/v1/sessions', { params })
  },

  getById(id: string) {
    return request.get<any, SessionDetailResponse>(`/v1/sessions/${id}`)
  },

  revoke(id: string) {
    return request.delete(`/v1/sessions/${id}`)
  },

  revokeAll() {
    return request.post('/v1/sessions/revoke-all')
  }
}

export default sessionsApi
