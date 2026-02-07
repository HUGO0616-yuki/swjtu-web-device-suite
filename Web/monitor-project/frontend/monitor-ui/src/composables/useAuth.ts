/**
 * 认证相关组合式函数
 * 处理会话管理、自动登出等功能
 */
import { onMounted, onUnmounted } from 'vue'
import { useRouter } from 'vue-router'
import { useUserStore } from '@/store'
import { ElMessageBox } from 'element-plus'

export interface UseAuthOptions {
  /**
   * 不活动超时时间（毫秒）
   * 默认 30 分钟
   */
  inactivityTimeout?: number
  /**
   * 会话过期前警告时间（毫秒）
   * 默认 5 分钟
   */
  warningTimeout?: number
  /**
   * 是否启用不活动检测
   * 默认 true
   */
  enableInactivityCheck?: boolean
}

export function useAuth(options: UseAuthOptions = {}) {
  const {
    inactivityTimeout = 30 * 60 * 1000, // 30 分钟
    warningTimeout = 5 * 60 * 1000, // 5 分钟
    enableInactivityCheck = true
  } = options

  const router = useRouter()
  const userStore = useUserStore()

  let inactivityTimer: ReturnType<typeof setTimeout> | null = null
  let warningTimer: ReturnType<typeof setTimeout> | null = null
  let lastActivityTime = Date.now()

  /**
   * 重置不活动计时器
   */
  const resetInactivityTimer = () => {
    lastActivityTime = Date.now()

    if (inactivityTimer) {
      clearTimeout(inactivityTimer)
    }

    if (warningTimer) {
      clearTimeout(warningTimer)
    }

    if (!enableInactivityCheck || !userStore.isLoggedIn) {
      return
    }

    // 设置警告定时器
    warningTimer = setTimeout(() => {
      showSessionWarning()
    }, inactivityTimeout - warningTimeout)

    // 设置自动登出定时器
    inactivityTimer = setTimeout(() => {
      handleAutoLogout()
    }, inactivityTimeout)
  }

  /**
   * 显示会话过期警告
   */
  const showSessionWarning = () => {
    if (!userStore.isLoggedIn) return

    ElMessageBox.alert(
      '由于长时间未操作，您的会话即将过期。是否继续使用？',
      '会话即将过期',
      {
        confirmButtonText: '继续使用',
        cancelButtonText: '退出登录',
        showCancelButton: true,
        type: 'warning',
        callback: (action: string) => {
          if (action === 'confirm') {
            // 用户选择继续使用，重置计时器
            resetInactivityTimer()
          } else {
            // 用户选择退出
            handleManualLogout()
          }
        }
      }
    )
  }

  /**
   * 处理自动登出
   */
  const handleAutoLogout = () => {
    if (!userStore.isLoggedIn) return

    userStore.logout()

    ElMessageBox.alert(
      '由于长时间未操作，您已自动登出。',
      '会话已过期',
      {
        confirmButtonText: '重新登录',
        type: 'warning',
        callback: () => {
          router.push('/login')
        }
      }
    )
  }

  /**
   * 处理手动登出
   */
  const handleManualLogout = () => {
    userStore.logout()
    router.push('/login')
  }

  /**
   * 用户活动事件处理
   */
  const handleUserActivity = () => {
    resetInactivityTimer()
  }

  /**
   * 启动不活动检测
   */
  const startInactivityCheck = () => {
    if (!enableInactivityCheck || !userStore.isLoggedIn) {
      return
    }

    // 监听用户活动事件
    const events = [
      'mousedown',
      'mousemove',
      'keypress',
      'scroll',
      'touchstart',
      'click'
    ]

    events.forEach((event) => {
      window.addEventListener(event, handleUserActivity, { passive: true })
    })

    // 初始化计时器
    resetInactivityTimer()
  }

  /**
   * 停止不活动检测
   */
  const stopInactivityCheck = () => {
    if (inactivityTimer) {
      clearTimeout(inactivityTimer)
      inactivityTimer = null
    }

    if (warningTimer) {
      clearTimeout(warningTimer)
      warningTimer = null
    }

    const events = [
      'mousedown',
      'mousemove',
      'keypress',
      'scroll',
      'touchstart',
      'click'
    ]

    events.forEach((event) => {
      window.removeEventListener(event, handleUserActivity)
    })
  }

  /**
   * 检查 Token 是否即将过期
   */
  const checkTokenExpiration = () => {
    const token = userStore.token
    if (!token) return false

    try {
      // 解析 JWT token
      const payload = JSON.parse(atob(token.split('.')[1]))
      const exp = payload.exp * 1000 // 转换为毫秒
      const now = Date.now()
      const timeUntilExpiry = exp - now

      // 如果 token 在 5 分钟内过期，返回 true
      return timeUntilExpiry < warningTimeout && timeUntilExpiry > 0
    } catch {
      return false
    }
  }

  /**
   * 获取当前 Token
   */
  const getToken = () => {
    return userStore.token
  }

  onMounted(() => {
    if (userStore.isLoggedIn) {
      startInactivityCheck()
    }
  })

  onUnmounted(() => {
    stopInactivityCheck()
  })

  return {
    resetInactivityTimer,
    handleManualLogout,
    handleAutoLogout,
    startInactivityCheck,
    stopInactivityCheck,
    checkTokenExpiration,
    getToken
  }
}
