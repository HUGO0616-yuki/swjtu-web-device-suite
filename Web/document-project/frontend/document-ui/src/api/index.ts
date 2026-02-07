/**
 * Axios 配置
 * 支持 Token 自动刷新
 */
import axios, { AxiosError } from 'axios'
import { ElMessage } from 'element-plus'
import router from '@/router'

// 扩展 axios 配置类型
interface ExtendedAxiosRequestConfig {
  headers?: any
  _retry?: boolean
}

const request = axios.create({
  baseURL: import.meta.env.VITE_API_BASE_URL || 'http://localhost:8001',
  timeout: 30000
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

// 刷新 Token 函数
const refreshToken = async (refreshToken: string) => {
  const response = await axios.post(
    `${import.meta.env.VITE_API_BASE_URL || 'http://localhost:8001'}/v1/auth/refresh`,
    { refresh_token: refreshToken }
  )
  return response.data
}

// 请求拦截器
request.interceptors.request.use(
  (config) => {
    const token = localStorage.getItem('access_token')
    if (token && config.headers) {
      config.headers.Authorization = `Bearer ${token}`
    }
    return config
  },
  (error) => {
    return Promise.reject(error)
  }
)

// 响应拦截器
request.interceptors.response.use(
  (response) => {
    // 直接返回数据
    return response.data
  },
  async (error: AxiosError) => {
    const originalRequest = error.config as ExtendedAxiosRequestConfig

    // 处理 401 错误 - Token 过期
    if (error.response?.status === 401 && !originalRequest._retry) {
      const refreshTokenValue = localStorage.getItem('refresh_token')

      if (refreshTokenValue) {
        if (isRefreshing) {
          // 如果正在刷新，将请求加入队列
          return new Promise((resolve, reject) => {
            failedQueue.push({ resolve, reject })
          })
            .then((token) => {
              if (originalRequest.headers) {
                originalRequest.headers.Authorization = `Bearer ${token}`
              }
              return request(originalRequest)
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
          if (newRefreshToken) {
            localStorage.setItem('refresh_token', newRefreshToken)
          }

          // 更新原始请求的 token
          if (originalRequest.headers) {
            originalRequest.headers.Authorization = `Bearer ${newAccessToken}`
          }

          // 处理队列中的请求
          processQueue(null, newAccessToken)

          // 重试原始请求
          return request(originalRequest)
        } catch (refreshError) {
          // 刷新失败，清除 token 并跳转登录页
          processQueue(refreshError, null)
          localStorage.removeItem('access_token')
          localStorage.removeItem('refresh_token')

          ElMessage.error('登录已过期，请重新登录')
          router.push('/login')
          return Promise.reject(refreshError)
        } finally {
          isRefreshing = false
        }
      } else {
        // 没有 refresh token，直接跳转登录页
        localStorage.removeItem('access_token')
        router.push('/login')
      }
    } else {
      // 其他错误
      const message = error.response?.data?.detail || error.message || '请求失败'
      ElMessage.error(message)
    }

    return Promise.reject(error)
  }
)

export default request
