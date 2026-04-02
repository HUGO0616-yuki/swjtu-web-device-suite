/**
 * 团队管理 API
 */
import request from './index'

// 项目相关类型（简化版）
export interface ManagedProject {
  id: number
  name: string
  member_count?: number
}

// 成员申请类型
export interface TeamMemberRequest {
  id: number
  user_id: number
  project_id: number
  project_name?: string
  requested_role: string
  status: string
  reason?: string
  created_at: string
  username?: string
  nickname?: string
}

// 项目成员类型
export interface TeamMember {
  id: number
  project_id: number
  user_id: number
  role: string
  joined_at: string
  username?: string
  nickname?: string
}

// API 响应类型
export interface ManagedProjectsResponse {
  items: ManagedProject[]
  total: number
}

export interface MemberRequestsResponse {
  items: TeamMemberRequest[]
  total: number
  page: number
  page_size: number
}

export interface TeamMembersResponse {
  items: TeamMember[]
  total: number
}

// 团队管理 API
export const teamApi = {
  /**
   * 获取当前用户管理的项目列表
   * 只返回当前用户作为管理员的项目
   */
  getMyManagedProjects(): Promise<ManagedProjectsResponse> {
    return request.get<any, ManagedProjectsResponse>('/v1/projects', {
      params: { role: 'admin', page_size: 100 }
    })
  },

  /**
   * 获取项目的待审批成员申请
   * 只返回 requested_role=member 的申请
   */
  getPendingMemberRequests(projectId: number, params?: {
    page?: number
    page_size?: number
  }): Promise<MemberRequestsResponse> {
    return request.get<any, MemberRequestsResponse>('/v1/members/member-requests', {
      params: {
        project_id: projectId,
        status: 'pending',
        requested_role: 'member',
        ...params
      }
    })
  },

  /**
   * 移除普通成员
   * 只能移除 role=member 的成员
   */
  removeMember(projectId: number, userId: number): Promise<void> {
    return request.delete<any, void>(`/v1/members/projects/${projectId}/members/${userId}`)
  },

  /**
   * 获取项目成员列表
   */
  getProjectMembers(projectId: number): Promise<TeamMembersResponse> {
    return request.get<any, TeamMembersResponse>(`/v1/members/projects/${projectId}/members`)
  },

  /**
   * 检查是否可以移除成员（不能是管理员）
   */
  async checkCanRemove(projectId: number, userId: number): Promise<boolean> {
    const members = await this.getProjectMembers(projectId)
    const member = members.items.find(m => m.user_id === userId)
    // 只有普通成员可以被移除
    return member?.role === 'member'
  },

  /**
   * 批准成员申请
   */
  approveRequest(requestId: number): Promise<void> {
    return request.post(`/v1/members/member-requests/${requestId}/approve`)
  },

  /**
   * 拒绝成员申请
   */
  rejectRequest(requestId: number, reason?: string): Promise<void> {
    return request.post(`/v1/members/member-requests/${requestId}/reject`, { reason })
  },

  /**
   * 批量审批项目成员申请
   * 项目管理员可用，只能审批 requested_role=member 的申请
   */
  batchApproveRequests(projectId: number, data: {
    request_ids: number[]
    approve: boolean
    reason?: string
  }): Promise<{ approved: number; rejected: number; total: number }> {
    return request.post(`/v1/members/member-requests/${projectId}/batch-approve`, data)
  }
}

export default teamApi
