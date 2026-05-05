/**
 * 成员管理 API
 */
import request from './index'

// 首次登录状态
export interface FirstTimeStatus {
  is_first_time: boolean
  has_pending_request: boolean
  joined_projects_count: number
  pending_requests_count: number
  should_show_guide: boolean
}

// 成员申请相关类型
export interface MemberRequest {
  id: number
  user_id: number
  project_id: number
  project_name?: string
  status: string
  reason?: string
  created_at: string
  reviewed_at?: string
  reviewed_by?: number
  username?: string
  nickname?: string
}

export interface MemberRequestCreate {
  project_id: number
  reason?: string
  requested_role?: 'member' | 'project_admin'
}

export interface MemberRequestListResponse {
  items: MemberRequest[]
  total: number
  page: number
  page_size: number
}

export interface BatchApproveRequest {
  request_ids: number[]
  approve: boolean
  reason?: string
}

// 项目成员相关类型
export interface ProjectMember {
  id: number
  project_id: number
  user_id: number
  role: string
  joined_at: string
  username?: string
  nickname?: string
}

// 成员 API
export const membersApi = {
  // 获取首次登录状态
  getFirstTimeStatus() {
    return request.get<any, FirstTimeStatus>('/v1/members/users/me/first-time-status')
  },

  // 提交加入申请
  createRequest(data: MemberRequestCreate) {
    return request.post<any, MemberRequest>('/v1/members/member-requests', data)
  },

  // 获取我的申请列表
  getMyRequests(params?: { page?: number; page_size?: number }) {
    return request.get<any, MemberRequestListResponse>('/v1/members/member-requests/my', { params })
  },

  // 获取待审批列表（仅超级管理员）
  getPendingRequests(params?: { page?: number; page_size?: number }) {
    return request.get<any, MemberRequestListResponse>('/v1/members/member-requests/pending', { params })
  },

  // 批准申请（仅超级管理员）
  approveRequest(id: number) {
    return request.post(`/v1/members/member-requests/${id}/approve`)
  },

  // 拒绝申请（仅超级管理员）
  rejectRequest(id: number, reason?: string) {
    return request.post(`/v1/members/member-requests/${id}/reject`, { reason })
  },

  // 撤回申请（申请人本人）
  cancelRequest(id: number) {
    return request.post(`/v1/members/member-requests/${id}/cancel`)
  },

  // 批量审批（仅超级管理员）
  batchApprove(data: BatchApproveRequest) {
    return request.post('/v1/members/member-requests/batch-approve', data)
  }
}

export default membersApi
