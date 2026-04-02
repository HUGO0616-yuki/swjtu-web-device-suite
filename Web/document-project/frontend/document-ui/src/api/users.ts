/**
 * 用户管理 API（Shared Service）
 */
import { sharedRequest } from './index'

export interface UserWithRoles {
  id: number
  username: string
  email: string
  nickname: string
  status: number
  roles: string[]
  created_at: string
}

export interface UsersListResponse {
  items: UserWithRoles[]
  total: number
  page: number
  page_size: number
}

export interface GetUsersParams {
  page?: number
  page_size?: number
  keyword?: string
  role?: string
  status?: number
}

export interface GrantRoleRequest {
  user_id: number
  role: string
}

export interface RevokeRoleRequest {
  user_id: number
  role: string
}

// 用户管理 API
export const usersApi = {
  // 获取用户列表
  getUsers(params: GetUsersParams = {}) {
    return sharedRequest.get<any, UsersListResponse>('/v1/users/', { params })
  },

  // 获取单个用户信息
  getUser(userId: number) {
    return sharedRequest.get<any, UserWithRoles>(`/v1/users/${userId}`)
  },

  // 分配角色
  grantRole(data: GrantRoleRequest) {
    return sharedRequest.post<any, { message: string }>('/v1/users/grant-role', data)
  },

  // 撤销角色
  revokeRole(data: RevokeRoleRequest) {
    return sharedRequest.post<any, { message: string }>('/v1/users/revoke-role', data)
  },

  // 禁用用户
  disableUser(userId: number) {
    return sharedRequest.post<any, { message: string }>(`/v1/users/${userId}/disable`)
  },

  // 启用用户
  enableUser(userId: number) {
    return sharedRequest.post<any, { message: string }>(`/v1/users/${userId}/enable`)
  }
}

export default usersApi
