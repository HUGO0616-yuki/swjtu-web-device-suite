/**
 * 认证状态管理
 */
import { defineStore } from 'pinia'
import { ref, computed } from 'vue'
import request from '@/api'

export interface User {
  id: number
  username: string
  nickname?: string
  email?: string
  avatar?: string
}

export const useAuthStore = defineStore('auth', () => {
  const token = ref<string>(localStorage.getItem('access_token') || '')
  const user = ref<User | null>(null)

  const isLoggedIn = computed(() => !!token.value)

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
      const response: any = await request.post('/v1/auth/login', {
        username,
        password
      })
      setToken(response.access_token)
      localStorage.setItem('refresh_token', response.refresh_token)

      // 获取用户信息
      await fetchUserInfo()

      return true
    } catch (error) {
      console.error('登录失败:', error)
      return false
    }
  }

  // 获取用户信息
  const fetchUserInfo = async () => {
    try {
      const userInfo: any = await request.get('/v1/auth/me')
      setUser(userInfo)
    } catch (error) {
      console.error('获取用户信息失败:', error)
      logout()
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
    isLoggedIn,
    setToken,
    setUser,
    login,
    fetchUserInfo,
    logout
  }
})
