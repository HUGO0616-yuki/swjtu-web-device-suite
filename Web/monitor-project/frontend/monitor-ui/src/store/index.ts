/**
 * Pinia 状态管理配置
 */
import { createPinia } from 'pinia'

const pinia = createPinia()

export default pinia

// ========== User Store ==========
import { defineStore } from 'pinia'
import { ref, computed } from 'vue'

export interface User {
  id: string
  username: string
  nickname?: string
  avatar?: string
  roles: Role[]
}

export interface Role {
  id: string
  name: string
  code: string
}

export const useUserStore = defineStore('user', () => {
  const token = ref<string>(localStorage.getItem('access_token') || '')
  const refreshToken = ref<string>(localStorage.getItem('refresh_token') || '')
  // 从localStorage恢复用户信息
  const savedUser = localStorage.getItem('user')
  const user = ref<User | null>(savedUser ? JSON.parse(savedUser) : null)
  const tokenExpiresAt = ref<number>(parseInt(localStorage.getItem('token_expires_at') || '0'))

  const isLoggedIn = computed(() => !!token.value)
  const isTokenExpired = computed(() => {
    if (!tokenExpiresAt.value) return false
    return Date.now() >= tokenExpiresAt.value
  })

  function setToken(accessToken: string, refreshTok: string, expiresIn?: number) {
    token.value = accessToken
    refreshToken.value = refreshTok
    localStorage.setItem('access_token', accessToken)
    localStorage.setItem('refresh_token', refreshTok)

    // 计算token过期时间
    if (expiresIn) {
      const expiresAt = Date.now() + expiresIn * 1000
      tokenExpiresAt.value = expiresAt
      localStorage.setItem('token_expires_at', expiresAt.toString())
    } else {
      // 尝试从JWT token中解析过期时间
      try {
        const payload = JSON.parse(atob(accessToken.split('.')[1]))
        if (payload.exp) {
          const expiresAt = payload.exp * 1000
          tokenExpiresAt.value = expiresAt
          localStorage.setItem('token_expires_at', expiresAt.toString())
        }
      } catch {
        // 如果解析失败，设置默认过期时间（15分钟）
        const expiresAt = Date.now() + 15 * 60 * 1000
        tokenExpiresAt.value = expiresAt
        localStorage.setItem('token_expires_at', expiresAt.toString())
      }
    }
  }

  function setUser(userData: User) {
    user.value = userData
    // 保存到localStorage，以便刷新后能恢复
    localStorage.setItem('user', JSON.stringify(userData))
  }

  function logout() {
    token.value = ''
    refreshToken.value = ''
    user.value = null
    tokenExpiresAt.value = 0
    localStorage.removeItem('access_token')
    localStorage.removeItem('refresh_token')
    localStorage.removeItem('token_expires_at')
    localStorage.removeItem('user')  // 同时清除用户信息
  }

  function hasRole(roleCode: string): boolean {
    if (!user.value || !user.value.roles) return false
    return user.value.roles.some(role => role.code === roleCode || role.name === roleCode)
  }

  return {
    token,
    refreshToken,
    user,
    tokenExpiresAt,
    isLoggedIn,
    isTokenExpired,
    setToken,
    setUser,
    logout,
    hasRole
  }
})

// ========== Device Store ==========
export const useDeviceStore = defineStore('device', () => {
  const devices = ref<any[]>([])
  const currentDevice = ref<any | null>(null)
  const loading = ref(false)

  function setDevices(deviceList: any[]) {
    devices.value = deviceList
  }

  function setCurrentDevice(device: any) {
    currentDevice.value = device
  }

  return {
    devices,
    currentDevice,
    loading,
    setDevices,
    setCurrentDevice
  }
})
