/**
 * 类型定义
 */

// ========== API 响应 ==========
export interface ApiResponse<T = any> {
  code: number
  message: string
  data: T
  timestamp: string
  request_id: string
}

// ========== 用户 ==========
export interface User {
  id: string
  username: string
  email?: string
  phone?: string
  nickname?: string
  avatar?: string
  status: number
  roles: Role[]
  created_at: string
}

export interface Role {
  id: string
  name: string
  code: string
  description?: string
}

// ========== 设备 ==========
export interface Device {
  id: string
  device_id: string
  short_id: string
  name: string
  description?: string
  type?: string
  status: number
  status_text: string
  last_heartbeat_at?: string
  location?: {
    name: string
    latitude: number
    longitude: number
  }
  version?: string
  created_at: string
}

// ========== 进程 ==========
export interface Process {
  name: string
  exe_path: string
  arguments?: string[]
  working_directory?: string
  auto_restart: boolean
  collect_data: boolean
  collect_logs: boolean
  is_active: boolean
  current_state?: {
    is_running: boolean
    pid?: number
    uptime_seconds?: number
  }
}

// ========== 告警 ==========
export interface Alert {
  id: string
  device_id: string
  device_name: string
  process_name?: string
  severity: number
  severity_text: string
  alert_title: string
  alert_message: string
  status: number
  status_text: string
  alert_at: string
}

// ========== 分页 ==========
export interface PaginationParams {
  page?: number
  page_size?: number
}

export interface PaginatedResponse<T> {
  total: number
  page: number
  page_size: number
  total_pages?: number
  has_next?: boolean
  has_prev?: boolean
  items: T[]
}
