/**
 * Logs API
 * Query and inspect system operation logs.
 */
import request from './index'

// ── Types ──────────────────────────────────────────────────────────

export interface LogEntry {
  id: string
  user_id: number
  username: string
  service: string
  action: string
  project_id: number | null
  resource_type: string | null
  resource_id: number | null
  resource_name: string
  details: Record<string, unknown> | null
  request_id: string | null
  method: string | null
  path: string | null
  ip_address: string | null
  user_agent: string | null
  status_code: number | null
  response_time_ms: number | null
  error_message: string | null
  created_at: string
}

export interface LogListResponse {
  items: LogEntry[]
  total: number
  page: number
  page_size: number
}

export interface LogDetailResponse extends LogEntry {}

// ── API ────────────────────────────────────────────────────────────

const logsApi = {
  list(params?: {
    page?: number
    page_size?: number
    service?: string
    action?: string
    user_id?: number
    project_id?: number
    status_code?: number
    start_date?: string
    end_date?: string
    keyword?: string
  }) {
    return request.get<any, LogListResponse>('/v1/logs', { params })
  },

  getById(id: string) {
    return request.get<any, LogDetailResponse>(`/v1/logs/${id}`)
  },

  export(params?: {
    service?: string
    action?: string
    user_id?: number
    start_date?: string
    end_date?: string
    format?: 'json' | 'csv'
  }) {
    return request.get('/v1/logs/export', {
      params,
      responseType: 'blob'
    })
  }
}

export default logsApi
