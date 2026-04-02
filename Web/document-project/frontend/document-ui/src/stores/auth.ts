/**
 * 认证状态管理
 */
import { defineStore } from 'pinia'
import { ref, computed } from 'vue'
import authApi, { type UserInfo } from '@/api/auth'

export type User = UserInfo

const normalizeStoredToken = () => {
  const raw = localStorage.getItem('access_token')
  if (!raw || raw === 'undefined' || raw === 'null') return ''
  return raw
}

export const useAuthStore = defineStore('auth', () => {
  const token = ref<string>(normalizeStoredToken())
  const user = ref<User | null>(null)

  const isLoggedIn = computed(() => !!token.value)

  // 角色相关计算属性
  const roles = computed(() => user.value?.roles || [])

  const isSuperAdmin = computed(() => roles.value.includes('super_admin'))

  const isRootAdmin = computed(() => roles.value.includes('root_super_admin'))

  const isProjectAdmin = computed(() =>
    roles.value.includes('project_admin') ||
    roles.value.includes('projects_admin') ||
    roles.value.includes('super_admin') ||
    roles.value.includes('root_super_admin')
  )

  const isProjectMember = computed(() =>
    roles.value.includes('project_member') ||
    roles.value.includes('member') ||
    roles.value.includes('project_admin') ||
    roles.value.includes('super_admin') ||
    roles.value.includes('root_super_admin')
  )

  // 检查是否拥有指定角色
  const hasRole = (role: string): boolean => {
    if (roles.value.includes(role)) {
      return true
    }

    if (roles.value.includes('root_super_admin')) {
      return role !== 'root_super_admin' ? true : roles.value.includes('root_super_admin')
    }

    if (roles.value.includes('super_admin')) {
      return role !== 'root_super_admin'
    }

    return false
  }

  // 检查是否是超级管理员或更高权限
  const isSuperAdminOrHigher = (): boolean => {
    return roles.value.includes('super_admin') ||
           roles.value.includes('root_super_admin')
  }

  // 检查是否拥有任意一个指定角色
  const hasAnyRole = (roleList: string[]): boolean => {
    return roleList.some(role => hasRole(role))
  }

  // 设置token
  const setToken = (newToken: string) => {
    token.value = newToken
    localStorage.setItem('access_token', newToken)
  }

  // 设置用户信息
  const setUser = (userData: User) => {
    user.value = userData
  }

  // 登录
  const login = async (username: string, password: string) => {
    try {
      const response = await authApi.login({ username, password })
      setToken(response.access_token)
      localStorage.setItem('refresh_token', response.refresh_token)

      // 设置用户信息
      setUser(response.user)

      return true
    } catch (error) {
      console.error('登录失败:', error)
      return false
    }
  }

  // 获取用户信息
  const fetchUserInfo = async () => {
    try {
      const userInfo = await authApi.getCurrentUser()
      setUser(userInfo)
    } catch (error) {
      console.error('获取用户信息失败:', error)
      logout()
      throw error
    }
  }

  // 退出登录
  const logout = () => {
    token.value = ''
    user.value = null
    localStorage.removeItem('access_token')
    localStorage.removeItem('refresh_token')
  }

  return {
    token,
    user,
    roles,
    isLoggedIn,
    isSuperAdmin,
    isRootAdmin,
    isProjectAdmin,
    isProjectMember,
    isSuperAdminOrHigher,
    hasRole,
    hasAnyRole,
    setToken,
    setUser,
    login,
    fetchUserInfo,
    logout
  }
})
