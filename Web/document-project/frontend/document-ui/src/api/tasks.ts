/**
 * Tasks API
 * Manages asynchronous/background tasks tracked by the backend.
 */
import request from './index'

// ── Types ──────────────────────────────────────────────────────────

export type TaskStatus = 'pending' | 'running' | 'completed' | 'failed' | 'cancelled'

export interface Task {
  id: string
  name: string
  type: string
  status: TaskStatus
  progress: number
  created_by: number
  created_by_name: string
  started_at: string | null
  completed_at: string | null
  created_at: string
  error_message: string | null
  result: Record<string, unknown> | null
}

export interface TaskListResponse {
  items: Task[]
  total: number
  page: number
  page_size: number
}

export interface TaskDetailResponse extends Task {
  logs?: TaskLogEntry[]
}

export interface TaskLogEntry {
  timestamp: string
  level: 'info' | 'warn' | 'error' | 'debug'
  message: string
}

// ── API ────────────────────────────────────────────────────────────

const tasksApi = {
  list(params?: {
    page?: number
    page_size?: number
    status?: TaskStatus
    type?: string
    created_by?: number
  }) {
    return request.get<any, TaskListResponse>('/v1/tasks', { params })
  },

  getById(id: string) {
    return request.get<any, TaskDetailResponse>(`/v1/tasks/${id}`)
  },

  cancel(id: string) {
    return request.post(`/v1/tasks/${id}/cancel`)
  },

  retry(id: string) {
    return request.post(`/v1/tasks/${id}/retry`)
  },

  delete(id: string) {
    return request.delete(`/v1/tasks/${id}`)
  }
}

export default tasksApi
