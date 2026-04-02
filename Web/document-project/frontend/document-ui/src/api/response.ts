/**
 * API Response Types and Error Handling
 */

/**
 * Error codes matching backend ErrorCode enum
 */
export const ErrorCodes = {
  // 通用错误
  UNKNOWN_ERROR: 'UNKNOWN_ERROR',
  BAD_REQUEST: 'BAD_REQUEST',
  UNAUTHORIZED: 'UNAUTHORIZED',
  FORBIDDEN: 'FORBIDDEN',
  NOT_FOUND: 'NOT_FOUND',
  INTERNAL_ERROR: 'INTERNAL_ERROR',

  // 认证相关
  INVALID_CREDENTIALS: 'INVALID_CREDENTIALS',
  USER_DISABLED: 'USER_DISABLED',
  TOKEN_EXPIRED: 'TOKEN_EXPIRED',
  TOKEN_INVALID: 'TOKEN_INVALID',

  // 用户相关
  USER_EXISTS: 'USER_EXISTS',
  USER_NOT_FOUND: 'USER_NOT_FOUND',

  // 文档相关
  DOCUMENT_NOT_FOUND: 'DOCUMENT_NOT_FOUND',
  DOCUMENT_ACCESS_DENIED: 'DOCUMENT_ACCESS_DENIED',
  DOCUMENT_ALREADY_EXISTS: 'DOCUMENT_ALREADY_EXISTS',

  // 项目相关
  PROJECT_NOT_FOUND: 'PROJECT_NOT_FOUND',
  PROJECT_ACCESS_DENIED: 'PROJECT_ACCESS_DENIED',
  NOT_PROJECT_MEMBER: 'NOT_PROJECT_MEMBER',

  // 文件相关
  FILE_TOO_LARGE: 'FILE_TOO_LARGE',
  INVALID_FILE_TYPE: 'INVALID_FILE_TYPE',
  UPLOAD_FAILED: 'UPLOAD_FAILED'
} as const

export type ErrorCode = (typeof ErrorCodes)[keyof typeof ErrorCodes]

/**
 * Custom API Error class
 */
export class ApiError extends Error {
  code: ErrorCode

  constructor(code: ErrorCode, message: string) {
    super(message)
    this.code = code
    this.name = 'ApiError'
  }

  /**
   * Check if error is of a specific code
   */
  is(code: ErrorCode): boolean {
    return this.code === code
  }

  /**
   * Create from backend error response
   */
  static fromResponse(code: string, message: string): ApiError {
    const validCode = Object.values(ErrorCodes).includes(code as ErrorCode)
      ? (code as ErrorCode)
      : ErrorCodes.UNKNOWN_ERROR
    return new ApiError(validCode, message)
  }
}

/**
 * Check if error is an API error
 */
export function isApiError(error: unknown): error is ApiError {
  return error instanceof ApiError
}

/**
 * Extract error info from unknown error
 */
export function getErrorInfo(error: unknown): { code: string; message: string } {
  if (isApiError(error)) {
    return { code: error.code, message: error.message }
  }

  // Axios error with response
  if (error && typeof error === 'object' && 'response' in error) {
    const axiosError = error as { response?: { data?: { error?: { message?: string; code?: string }; detail?: string } } }
    const errorData = axiosError.response?.data
    if (errorData?.error) {
      return {
        code: errorData.error.code || ErrorCodes.UNKNOWN_ERROR,
        message: errorData.error.message || '请求失败'
      }
    }
    if (errorData?.detail) {
      return { code: ErrorCodes.BAD_REQUEST, message: errorData.detail }
    }
  }

  // Standard error
  if (error instanceof Error) {
    return { code: ErrorCodes.UNKNOWN_ERROR, message: error.message || '发生未知错误' }
  }

  return { code: ErrorCodes.UNKNOWN_ERROR, message: '发生未知错误' }
}

/**
 * Map HTTP status codes to error codes
 */
export function httpStatusToErrorCode(status: number): ErrorCode {
  switch (status) {
    case 400:
      return ErrorCodes.BAD_REQUEST
    case 401:
      return ErrorCodes.UNAUTHORIZED
    case 403:
      return ErrorCodes.FORBIDDEN
    case 404:
      return ErrorCodes.NOT_FOUND
    case 500:
      return ErrorCodes.INTERNAL_ERROR
    default:
      return ErrorCodes.UNKNOWN_ERROR
  }
}
