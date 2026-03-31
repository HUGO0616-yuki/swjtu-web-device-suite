import axios from 'axios'
import { API_BASE_URL } from '../env'

const api = axios.create({
  baseURL: API_BASE_URL,
  timeout: 15000,
  headers: { 'Content-Type': 'application/json' },
})

// ── 会话管理 ────────────────────────────────

export interface SessionInfo {
  id: string
  project_path: string
  worktree_path: string | null
  branch_name: string | null
  adapter_type: string
  status: string
  pid: number | null
  prompt: string | null
  error_message: string | null
  created_at: string | null
  updated_at: string | null
}

export interface SessionListResponse {
  success: boolean
  data: SessionInfo[]
  total: number
}

export async function listSessions(status?: string): Promise<SessionListResponse> {
  const params = status ? { status } : {}
  const res = await api.get('/api/v1/sessions/', { params })
  return res.data
}

export async function getSession(sessionId: string): Promise<SessionInfo> {
  const res = await api.get(`/api/v1/sessions/${sessionId}`)
  return res.data
}

export async function createSession(data: {
  project_path: string
  adapter_type?: string
  prompt?: string
  use_worktree?: boolean
}): Promise<SessionInfo> {
  const res = await api.post('/api/v1/sessions/', data)
  return res.data
}

export async function stopSession(sessionId: string): Promise<SessionInfo> {
  const res = await api.post(`/api/v1/sessions/${sessionId}/stop`)
  return res.data
}

export async function deleteSession(sessionId: string): Promise<void> {
  await api.delete(`/api/v1/sessions/${sessionId}`)
}

// ── 任务管理 ────────────────────────────────

export interface TaskInfo {
  id: string
  session_id: string
  parent_task_id: string | null
  description: string
  status: string
  priority: string
  result: string | null
  error_message: string | null
  order_index: number
  created_at: string | null
  updated_at: string | null
}

export async function getSessionTasks(sessionId: string): Promise<TaskInfo[]> {
  const res = await api.get(`/api/v1/tasks/session/${sessionId}`)
  return res.data
}

export async function createTask(data: {
  session_id: string
  description: string
  priority?: string
  parent_task_id?: string
}): Promise<TaskInfo> {
  const res = await api.post('/api/v1/tasks/', data)
  return res.data
}

export async function decomposeTask(data: {
  session_id: string
  main_description: string
  sub_descriptions: string[]
}): Promise<TaskInfo[]> {
  const res = await api.post('/api/v1/tasks/decompose', data)
  return res.data
}

// ── MCP 管理 ────────────────────────────────

export interface MCPConfigInfo {
  id: string
  name: string
  description: string | null
  config_json: string
  scope: string
  enabled: boolean
  project_id: string | null
  server_count: number
  server_names: string[]
}

export interface MCPListResponse {
  configs: MCPConfigInfo[]
  total: number
}

export async function listMCPConfigs(params?: {
  scope?: string
  enabled_only?: boolean
}): Promise<MCPListResponse> {
  const res = await api.get('/api/v1/mcp', { params })
  return res.data
}

export async function getMCPConfig(configId: string): Promise<MCPConfigInfo> {
  const res = await api.get(`/api/v1/mcp/${configId}`)
  return res.data
}

export async function createMCPConfig(data: {
  name: string
  config_json: string
  scope?: string
  description?: string
  project_id?: string
}): Promise<MCPConfigInfo> {
  const res = await api.post('/api/v1/mcp', data)
  return res.data
}

export async function toggleMCPConfig(configId: string, enabled: boolean): Promise<MCPConfigInfo> {
  const res = await api.patch(`/api/v1/mcp/${configId}/toggle`, { enabled })
  return res.data
}

export async function deleteMCPConfig(configId: string): Promise<void> {
  await api.delete(`/api/v1/mcp/${configId}`)
}

// ── 健康检查 ────────────────────────────────

export async function healthCheck(): Promise<{ status: string; service: string }> {
  const res = await api.get('/api/v1/health')
  return res.data
}
