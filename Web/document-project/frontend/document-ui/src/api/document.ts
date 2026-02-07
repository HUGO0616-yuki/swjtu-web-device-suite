/**
 * 文档管理 API
 */
import request from './index'

/**
 * 获取我可访问的分类
 */
export const getAccessibleCategories = () => {
  return request.get('/v1/documents/categories/accessible')
}

/**
 * 获取文档列表
 */
export const getDocumentList = (params: {
  page?: number
  page_size?: number
  category_id?: number
  keyword?: string
}) => {
  return request.get('/v1/documents/', { params })
}

/**
 * 获取文档详情
 */
export const getDocumentDetail = (id: number) => {
  return request.get(`/v1/documents/${id}`)
}

/**
 * 下载文档
 */
export const downloadDocument = (id: number) => {
  return request.get(`/v1/documents/${id}/download`, {
    responseType: 'blob'
  })
}

/**
 * 获取我的分类权限
 */
export const getMyPermissions = () => {
  return request.get('/v1/documents/categories/permissions/my')
}

/**
 * 检查分类权限
 */
export const checkPermission = (categoryId: number, permission: 'view' | 'upload' | 'download') => {
  return request.get('/v1/documents/categories/permissions/check', {
    params: { category_id: categoryId, permission }
  })
}

/**
 * 创建分类申请
 */
export const createCategoryApplication = (data: {
  category_name: string
  category_code: string
  parent_id?: number
  description?: string
  reason?: string
}) => {
  return request.post('/v1/documents/categories/applications/', data)
}

/**
 * 获取我的分类申请列表
 */
export const getMyApplications = (params?: {
  status?: 'pending' | 'approved' | 'rejected'
}) => {
  return request.get('/v1/documents/categories/applications/my', { params })
}

/**
 * 上传文档（本地）
 */
export const uploadLocalDocument = (data: FormData) => {
  return request.post('/v1/documents/uploads/local', data, {
    headers: {
      'Content-Type': 'multipart/form-data'
    }
  })
}

/**
 * 获取文档版本列表
 */
export const getDocumentVersions = (id: number) => {
  return request.get(`/v1/documents/${id}/versions`)
}

/**
 * 获取我的文档列表
 */
export const getMyDocuments = (params?: {
  page?: number
  page_size?: number
  status?: string
}) => {
  return request.get('/v1/documents/my', { params })
}

/**
 * 更新文档
 */
export const updateDocument = (id: number, data: {
  title?: string
  description?: string
  category_id?: number
}) => {
  return request.put(`/v1/documents/${id}`, data)
}

/**
 * 删除文档
 */
export const deleteDocument = (id: number) => {
  return request.delete(`/v1/documents/${id}`)
}

/**
 * 提交审批
 */
export const submitForApproval = (id: number) => {
  return request.post(`/v1/documents/${id}/submit`)
}

/**
 * 收藏文档
 */
export const favoriteDocument = (id: number) => {
  return request.post(`/v1/documents/${id}/favorite`)
}

/**
 * 取消收藏
 */
export const unfavoriteDocument = (id: number) => {
  return request.delete(`/v1/documents/${id}/favorite`)
}

/**
 * 获取收藏列表
 */
export const getFavoriteDocuments = (params?: {
  page?: number
  page_size?: number
}) => {
  return request.get('/v1/documents/favorites', { params })
}
