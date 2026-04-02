/**
 * API Types
 */

/**
 * Standard API response envelope
 */
export interface ApiResponse<T> {
  success: boolean
  data: T | null
  error: ApiError | null
  meta?: PaginationMeta
}

/**
 * Pagination metadata
 */
export interface PaginationMeta {
  total: number
  page: number
  pageSize: number
}

/**
 * API Error
 */
export interface ApiError {
  code: string
  message: string
}

/**
 * Paginated response helper
 */
export interface PaginatedResponse<T> {
  items: T[]
  total: number
  page: number
  pageSize: number
}
