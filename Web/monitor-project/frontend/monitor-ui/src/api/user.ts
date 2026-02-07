/**
 * 用户和角色管理相关 API
 */
import request from './index'

/**
 * 用户管理接口
 */
export const userApi = {
  /**
   * 获取用户列表
   */
  getList: (params?: {
    page?: number
    page_size?: number
    keyword?: string
    status?: number
  }) => {
    return request.get('/users/', { params })
  },

  /**
   * 获取用户详情
   */
  getDetail: (userId: number) => {
    return request.get(`/users/${userId}`)
  },

  /**
   * 创建用户
   */
  create: (data: {
    username: string
    password: string
    email?: string
    phone?: string
    nickname?: string
  }) => {
    return request.post('/users/', data)
  },

  /**
   * 更新用户
   */
  update: (userId: number, data: {
    email?: string
    phone?: string
    nickname?: string
    status?: number
  }) => {
    return request.put(`/users/${userId}`, data)
  },

  /**
   * 删除用户
   */
  delete: (userId: number) => {
    return request.delete(`/users/${userId}`)
  }
}

/**
 * 角色管理接口
 */
export const roleApi = {
  /**
   * 获取角色列表
   */
  getList: () => {
    return request.get('/users/roles/list')
  },

  /**
   * 获取角色详情
   */
  getDetail: (roleId: number) => {
    return request.get(`/users/roles/${roleId}`)
  },

  /**
   * 创建角色
   */
  create: (data: {
    name: string
    code: string
    description?: string
    level?: number
  }) => {
    return request.post('/users/roles', data)
  },

  /**
   * 更新角色
   */
  update: (roleId: number, data: {
    name?: string
    description?: string
    level?: number
  }) => {
    return request.put(`/users/roles/${roleId}`, data)
  },

  /**
   * 删除角色
   */
  delete: (roleId: number) => {
    return request.delete(`/users/roles/${roleId}`)
  }
}
