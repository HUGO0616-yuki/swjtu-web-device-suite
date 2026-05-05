/**
 * 认证 API（Shared Service）
 */
import { sharedRequest } from './index'

export interface LoginRequest {
  username: string
  password: string
}

export interface RegisterRequest {
  username: string
  password: string
  email: string
  nickname?: string
}

export interface UserInfo {
  id: number
  username: string
  email: string
  phone?: string
  nickname: string
  avatar?: string
  status: number
  roles: string[]
  created_at: string
}

export interface LoginResponse {
  access_token: string
  refresh_token: string
  token_type: string
  user: UserInfo
}

export interface RefreshResponse {
  access_token: string
  refresh_token?: string
  token_type: string
}

// 密码恢复相关接口
export interface ForgotPasswordRequest {
  email: string
}

export interface VerifyCodeRequest {
  email: string
  code: string
}

export interface ResetPasswordRequest {
  email: string
  code: string
  new_password: string
}

export interface ChangePasswordRequest {
  old_password: string
  new_password: string
}

// 认证 API
export const authApi = {
  // 登录
  login(data: LoginRequest) {
    return sharedRequest.post<any, LoginResponse>('/v1/auth/login', data)
  },

  // 注册
  register(data: RegisterRequest) {
    return sharedRequest.post<any, LoginResponse>('/v1/auth/register', data)
  },

  // 刷新 Token
  refreshToken(refreshToken: string) {
    return sharedRequest.post<any, RefreshResponse>('/v1/auth/refresh', {
      refresh_token: refreshToken
    })
  },

  // 获取当前用户信息
  getCurrentUser() {
    return sharedRequest.get<any, UserInfo>('/v1/auth/me')
  },

  // 验证 Token
  verifyToken(token: string) {
    return sharedRequest.post<any, { valid: boolean; user?: UserInfo }>('/v1/auth/verify', {
      token
    })
  },

  // 退出登录
  logout() {
    const refreshToken = localStorage.getItem('refresh_token')
    return sharedRequest.post('/v1/auth/logout', {
      refresh_token: refreshToken && refreshToken !== 'undefined' && refreshToken !== 'null'
        ? refreshToken
        : undefined
    })
  },

  // ========== 密码恢复相关 API ==========

  // 忘记密码 - 发送验证码
  forgotPassword(data: ForgotPasswordRequest) {
    return sharedRequest.post<any, { message: string; email: string; _dev_code?: string }>('/v1/auth/forgot-password', data)
  },

  // 验证验证码
  verifyCode(data: VerifyCodeRequest) {
    return sharedRequest.post<any, { message: string; verified: boolean }>('/v1/auth/verify-code', data)
  },

  // 重置密码
  resetPassword(data: ResetPasswordRequest) {
    return sharedRequest.post<any, { message: string; user_id: number }>('/v1/auth/reset-password', data)
  },

  // 修改密码（已登录用户）
  changePassword(data: ChangePasswordRequest) {
    return sharedRequest.put<any, { message: string }>('/v1/users/me/password', data)
  },

  // 更新个人信息
  updateProfile(data: { email?: string; phone?: string; nickname?: string }) {
    return sharedRequest.put<any, { message: string }>('/v1/users/me', data)
  }
}

export default authApi
