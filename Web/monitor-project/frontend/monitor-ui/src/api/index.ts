/**
 * Axios API 配置
 */
import axios, { AxiosError } from 'axios'
import { ElMessage } from 'element-plus'
import router from '@/router'
import { refreshToken } from './auth'
import { useUserStore } from '@/store'

// 扩展 axios 配置类型以支持自定义 _retry 字段
interface ExtendedAxiosRequestConfig {
  headers?: any
  _retry?: boolean
}

// 创建 axios 实例
const service = axios.create({
  baseURL: import.meta.env.VITE_API_BASE_URL || 'http://localhost:8001',
  timeout: 30000,
  headers: {
    'Content-Type': 'application/json'
  }
})

// Token 刷新状态管理
let isRefreshing = false
let failedQueue: Array<{
  resolve: (value?: any) => void
  reject: (reason?: any) => void
}> = []

const processQueue = (error: any, token: string | null = null) => {
  failedQueue.forEach((prom) => {
    if (error) {
      prom.reject(error)
    } else {
      prom.resolve(token)
    }
  })
  failedQueue = []
}

// 请求拦截器
service.interceptors.request.use(
  (config) => {
    // 添加 token
    const accessToken = localStorage.getItem('access_token')
    if (accessToken && config.headers) {
      config.headers.Authorization = `Bearer ${accessToken}`
    }
    return config
  },
  (error) => {
    return Promise.reject(error)
  }
)

// 响应拦截器
service.interceptors.response.use(
  (response) => {
    const res = response.data

    // 只在明确有错误码结构时才处理错误
    // 检查是否有标准的错误响应格式（有 code 和 message 字段）
    if (res && typeof res === 'object' && 'code' in res && 'message' in res) {
      // 如果 code 不是 0，表示有错误
      if (res.code !== 0) {
        ElMessage.error(res.message || '请求失败')

        // 1001: 未授权
        if (res.code === 1001) {
          localStorage.removeItem('access_token')
          localStorage.removeItem('refresh_token')
          router.push('/login')
        }

        return Promise.reject(new Error(res.message || 'Error'))
      }
    }

    return res
  },
  async (error: AxiosError) => {
    const originalRequest = error.config as ExtendedAxiosRequestConfig

    let message = '请求失败'

    if (error.response) {
      const { status } = error.response

      switch (status) {
        case 400:
          message = '请求参数错误'
          break
        case 401:
          // Token 过期，尝试刷新
          const refreshTokenValue = localStorage.getItem('refresh_token')

          if (refreshTokenValue && !originalRequest._retry) {
            if (isRefreshing) {
              // 如果正在刷新，将请求加入队列
              return new Promise((resolve, reject) => {
                failedQueue.push({ resolve, reject })
              })
                .then((token) => {
                  if (originalRequest.headers) {
                    originalRequest.headers.Authorization = `Bearer ${token}`
                  }
                  return service(originalRequest)
                })
                .catch((err) => {
                  return Promise.reject(err)
                })
            }

            originalRequest._retry = true
            isRefreshing = true

            try {
              // 尝试刷新 token
              const res = await refreshToken(refreshTokenValue)
              const newAccessToken = res.access_token
              const newRefreshToken = res.refresh_token

              // 更新 localStorage
              localStorage.setItem('access_token', newAccessToken)
              localStorage.setItem('refresh_token', newRefreshToken)

              // 更新 user store
              const userStore = useUserStore()
              userStore.setToken(newAccessToken, newRefreshToken, res.expires_in)

              // 更新原始请求的 token
              if (originalRequest.headers) {
                originalRequest.headers.Authorization = `Bearer ${newAccessToken}`
              }

              // 处理队列中的请求
              processQueue(null, newAccessToken)

              // 重试原始请求
              return service(originalRequest)
            } catch (refreshError) {
              // 刷新失败，清除 token 并跳转登录页
              processQueue(refreshError, null)
              localStorage.removeItem('access_token')
              localStorage.removeItem('refresh_token')

              const userStore = useUserStore()
              userStore.logout()

              ElMessage.error('登录已过期，请重新登录')
              router.push('/login')
              return Promise.reject(refreshError)
            } finally {
              isRefreshing = false
            }
          } else {
            // 没有 refresh token 或已经重试过，直接跳转登录页
            localStorage.removeItem('access_token')
            localStorage.removeItem('refresh_token')

            const userStore = useUserStore()
            userStore.logout()

            message = '未授权，请重新登录'
            router.push('/login')
          }
          break
        case 403:
          message = '拒绝访问'
          break
        case 404:
          message = '请求资源不存在'
          break
        case 500:
          message = '服务器内部错误'
          break
        case 502:
          message = '网关错误'
          break
        case 503:
          message = '服务不可用'
          break
        case 504:
          message = '网关超时'
          break
        default:
          message = `连接错误 ${status}`
      }
    } else if (error.request) {
      message = '网络连接失败'
    } else {
      message = error.message
    }

    ElMessage.error(message)
    return Promise.reject(error)
  }
)

export default service
