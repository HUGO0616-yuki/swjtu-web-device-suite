/**
 * 认证相关 API
 */
import request from './index'

export interface LoginRequest {
  username: string
  password: string
}

export interface RegisterRequest {
  username: string
  password: string
  email?: string
  phone?: string
}

export interface LoginResponse {
  access_token: string
  refresh_token: string
  token_type: string
  expires_in: number
  user: {
    id: string
    username: string
    nickname?: string
    avatar?: string
    roles: Array<{
      id: string
      name: string
      code: string
    }>
  }
}

/**
 * 用户登录
 */
export function login(data: LoginRequest) {
  return request.post<any, LoginResponse>('/auth/login', data)
}

/**
 * 用户注册
 */
export function register(data: RegisterRequest) {
  return request.post('/auth/register', data)
}

/**
 * 刷新 Token
 */
export function refreshToken(refreshToken: string) {
  return request.post('/auth/refresh', { refresh_token: refreshToken })
}

/**
 * 用户登出
 */
export function logout() {
  return request.post('/auth/logout')
}
