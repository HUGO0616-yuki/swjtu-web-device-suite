/**
 * 项目管理 API
 */
import request from './index'

// 项目相关类型
export interface Project {
  id: number
  name: string
  description?: string
  storage_disk_id: number
  disk_name?: string
  status: string
  created_by: number
  member_count?: number
  document_count?: number
  created_at: string
  updated_at: string
  // 用于前端显示的扩展字段
  is_member?: boolean
  has_pending_request?: boolean
}

export interface ProjectDetail extends Project {
  disk_mount_path?: string
  template_count?: number
  storage_used?: number
}

export interface ProjectCreate {
  name: string
  description?: string
  storage_disk_id: number
}

export interface ProjectUpdate {
  name?: string
  description?: string
  status?: string
}

export interface ProjectListResponse {
  items: Project[]
  total: number
  page: number
  page_size: number
}

// 项目 API
export const projectsApi = {
  // 获取项目列表
  list(params?: { status?: string; keyword?: string; page?: number; page_size?: number }) {
    return request.get<any, ProjectListResponse>('/v1/projects', { params })
  },

  // 获取项目详情
  get(id: number) {
    return request.get<any, ProjectDetail>(`/v1/projects/${id}`)
  },

  // 创建项目（仅超级管理员）
  create(data: ProjectCreate) {
    return request.post<any, Project>('/v1/projects', data)
  },

  // 更新项目（仅超级管理员）
  update(id: number, data: ProjectUpdate) {
    return request.put<any, Project>(`/v1/projects/${id}`, data)
  },

  // 删除项目（仅超级管理员）
  delete(id: number) {
    return request.delete(`/v1/projects/${id}`)
  },

  // 更新项目状态（仅超级管理员）
  updateStatus(id: number, status: string) {
    return request.patch(`/v1/projects/${id}/status`, { status })
  },

  // 迁移项目到其他硬盘（仅超级管理员）
  migrate(id: number, targetDiskId: number) {
    return request.post(`/v1/projects/${id}/migrate`, { target_disk_id: targetDiskId })
  },

  // 获取项目成员列表
  getMembers(id: number) {
    return request.get(`/v1/members/projects/${id}/members`)
  },

  // 移除项目成员
  removeMember(projectId: number, userId: number) {
    return request.delete(`/v1/members/projects/${projectId}/members/${userId}`)
  },

  // 添加项目成员
  addMember(projectId: number, data: { user_id: number; role?: string }) {
    return request.post(`/v1/members/projects/${projectId}/members`, data)
  },

  // 移动成员到其他项目
  moveMember(projectId: number, data: { user_id: number; target_project_id: number; role?: string }) {
    return request.post(`/v1/members/projects/${projectId}/members/move`, data)
  },

  // 更新项目成员角色
  updateMemberRole(projectId: number, userId: number, role: 'member' | 'admin') {
    return request.patch(`/v1/members/projects/${projectId}/members/${userId}/role`, null, {
      params: { role }
    })
  }
}

export default projectsApi
