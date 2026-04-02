/**
 * Axios 配置
 * 支持 Token 自动刷新
 * 支持多服务调用（shared-service 和 document-service）
 */
import axios, {
  AxiosError,
  type AxiosInstance,
  type AxiosRequestConfig,
  type AxiosResponse,
  type InternalAxiosRequestConfig
} from 'axios'
import { ElMessage } from 'element-plus'
import router from '@/router'
import type { ApiResponse } from '@/types'
import { ApiError, ErrorCodes, httpStatusToErrorCode } from './response'

interface ExtendedAxiosRequestConfig extends InternalAxiosRequestConfig {
  _retry?: boolean
}

interface RefreshTokenResponse {
  access_token: string
  refresh_token?: string
}

type RefreshTokenEnvelope = {
  success: boolean
  data?: RefreshTokenResponse | null
  error?: {
    message?: string
  } | null
}

type ResponseEnvelope<T> = ApiResponse<T> & {
  detail?: string
}

type ApiRequestClient = {
  get<T = any, R = T, D = any>(url: string, config?: AxiosRequestConfig<D>): Promise<R>
  post<T = any, R = T, D = any>(url: string, data?: D, config?: AxiosRequestConfig<D>): Promise<R>
  put<T = any, R = T, D = any>(url: string, data?: D, config?: AxiosRequestConfig<D>): Promise<R>
  patch<T = any, R = T, D = any>(url: string, data?: D, config?: AxiosRequestConfig<D>): Promise<R>
  delete<T = any, R = T, D = any>(url: string, config?: AxiosRequestConfig<D>): Promise<R>
}

const sharedAxios = axios.create({
  baseURL: import.meta.env.VITE_SHARED_API_URL || '/api',
  timeout: 30000
})

const documentAxios = axios.create({
  baseURL: import.meta.env.VITE_API_BASE_URL || '/api',
  timeout: 30000
})

let isRefreshing = false
let failedQueue: Array<{
  resolve: (value?: string | null) => void
  reject: (reason?: unknown) => void
}> = []

const processQueue = (error: unknown, token: string | null = null) => {
  failedQueue.forEach((prom) => {
    if (error) {
      prom.reject(error)
    } else {
      prom.resolve(token)
    }
  })
  failedQueue = []
}

const refreshToken = async (refreshTokenValue: string): Promise<RefreshTokenResponse> => {
  const response = await axios.post<RefreshTokenResponse | RefreshTokenEnvelope>(
    `${import.meta.env.VITE_SHARED_API_URL || '/api'}/v1/auth/refresh`,
    { refresh_token: refreshTokenValue }
  )
  const payload = response.data as RefreshTokenResponse | RefreshTokenEnvelope

  if (payload && typeof payload === 'object' && 'success' in payload) {
    if (!payload.success || !payload.data?.access_token) {
      throw new Error(payload.error?.message || '刷新登录状态失败')
    }
    return payload.data
  }

  if (!payload || typeof payload !== 'object' || !('access_token' in payload)) {
    throw new Error('刷新登录状态失败')
  }

  return payload
}

const createRequestInterceptor = () => {
  return (config: InternalAxiosRequestConfig) => {
    const token = localStorage.getItem('access_token')
    if ((token === 'undefined' || token === 'null') && config.headers) {
      localStorage.removeItem('access_token')
    }

    if (token && token !== 'undefined' && token !== 'null' && config.headers) {
      config.headers.Authorization = `Bearer ${token}`
    }
    return config
  }
}

/**
 * 响应成功拦截器 - 解包响应信封
 */
const createSuccessInterceptor = () => {
  return (response: AxiosResponse<ResponseEnvelope<unknown> | unknown>) => {
    const payload = response.data

    // 旧格式兼容：直接返回 payload
    if (!payload || typeof payload !== 'object' || !('success' in payload)) {
      return payload
    }

    const standardResponse = payload as ResponseEnvelope<unknown>

    if (!standardResponse.success) {
      const errorMessage = standardResponse.error?.message || standardResponse.detail || '请求失败'
      const errorCode = standardResponse.error?.code || 'RESPONSE_ERROR'
      ElMessage.error(errorMessage)
      throw ApiError.fromResponse(errorCode, errorMessage)
    }

    return standardResponse.data
  }
}

/**
 * 响应错误拦截器 - 处理标准错误格式
 */
const createErrorInterceptor = (request: AxiosInstance) => {
  return async (error: AxiosError) => {
    const originalRequest = error.config as ExtendedAxiosRequestConfig | undefined

    if (error.response?.status === 401 && originalRequest && !originalRequest._retry) {
      const refreshTokenValue = localStorage.getItem('refresh_token')
      const hasValidRefreshToken = !!refreshTokenValue && refreshTokenValue !== 'undefined' && refreshTokenValue !== 'null'

      if (hasValidRefreshToken) {
        if (isRefreshing) {
          return new Promise((resolve, reject) => {
            failedQueue.push({ resolve, reject })
          })
            .then((token) => {
              if (originalRequest.headers && token) {
                originalRequest.headers.Authorization = `Bearer ${token}`
              }
              return request(originalRequest)
            })
            .catch((err) => Promise.reject(err))
        }

        originalRequest._retry = true
        isRefreshing = true

        try {
          const res = await refreshToken(refreshTokenValue as string)
          const newAccessToken = res.access_token
          const newRefreshToken = res.refresh_token

          if (!newAccessToken) {
            throw new Error('刷新登录状态失败')
          }

          localStorage.setItem('access_token', newAccessToken)
          if (newRefreshToken) {
            localStorage.setItem('refresh_token', newRefreshToken)
          }

          if (originalRequest.headers) {
            originalRequest.headers.Authorization = `Bearer ${newAccessToken}`
          }

          processQueue(null, newAccessToken)
          return request(originalRequest)
        } catch (refreshError) {
          processQueue(refreshError, null)
          localStorage.removeItem('access_token')
          localStorage.removeItem('refresh_token')

          ElMessage.error('登录已过期，请重新登录')
          router.push('/login')
          return Promise.reject(refreshError)
        } finally {
          isRefreshing = false
        }
      }

      localStorage.removeItem('access_token')
      localStorage.removeItem('refresh_token')
      router.push('/login')
    }

    return Promise.reject(error)
  }
}

sharedAxios.interceptors.request.use(createRequestInterceptor(), (error) => Promise.reject(error))
sharedAxios.interceptors.response.use(
  createSuccessInterceptor() as any,
  createErrorInterceptor(sharedAxios)
)

documentAxios.interceptors.request.use(createRequestInterceptor(), (error) => Promise.reject(error))
documentAxios.interceptors.response.use(
  createSuccessInterceptor() as any,
  createErrorInterceptor(documentAxios)
)

const sharedRequest = sharedAxios as unknown as ApiRequestClient
const documentRequest = documentAxios as unknown as ApiRequestClient
const request = documentRequest

export { sharedRequest, documentRequest }
export default request
