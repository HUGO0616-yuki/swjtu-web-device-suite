/**
 * 文档管理 API
 */
import request from './index'

type PermissionAction = 'view' | 'upload' | 'download'

const normalizeStatus = (status?: string) => {
  return status
}

const normalizeDocument = (doc: any) => ({
  ...doc,
  status: normalizeStatus(doc?.status),
  upload_time: doc?.upload_time || doc?.created_at || '',
  filename: doc?.filename || doc?.file_name || '',
  project_name: doc?.project_name || '',
  uploader_name: doc?.uploader_name || '',
  is_backed_up: !!doc?.is_backed_up,
  backed_up_at: doc?.backed_up_at || '',
  backup_disk_id: doc?.backup_disk_id ?? null,
  backup_disk_name: doc?.backup_disk_name || ''
})

/**
 * 获取我可访问的分类
 */
export const getAccessibleCategories = () => {
  return request.get('/v1/permissions/categories/accessible')
}

/**
 * 获取文档列表
 */
export const getDocumentList = (params: {
  page?: number
  page_size?: number
  category_id?: number
  keyword?: string
  project_id?: number
  template_id?: number
  file_type?: string
  uploader?: string
  date_from?: string
  date_to?: string
  sort_by?: string
  sort_order?: string
  status?: string
  folder_id?: number
}) => {
  return request.get('/v1/documents', { params }).then((response: any) => ({
    ...response,
    items: (response?.items || []).map((item: any) => normalizeDocument(item))
  }))
}

/**
 * 获取文档详情
 */
export const getDocumentDetail = (id: number) => {
  return request.get(`/v1/documents/${id}`).then((response: any) => normalizeDocument(response))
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
  return request.get('/v1/permissions/my')
}

/**
 * 检查分类权限
 */
export const checkPermission = async (categoryId: number, permission: PermissionAction) => {
  const myPermissions: any[] = await getMyPermissions().catch(() => [])
  const matched = myPermissions.find((p: any) => p.category_id === categoryId)

  if (matched) {
    return {
      has_permission:
        permission === 'view'
          ? !!matched.can_view
          : permission === 'upload'
            ? !!matched.can_upload
            : !!matched.can_download
    }
  }

  const categories: any[] = await getAccessibleCategories().catch(() => [])
  const hasCategoryAccess = categories.some((c: any) => c.id === categoryId)

  return { has_permission: hasCategoryAccess }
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
  return request.post('/v1/applications', null, { params: data })
}

/**
 * 获取我的分类申请列表
 */
export const getMyApplications = (params?: {
  status?: 'pending' | 'approved' | 'rejected'
  page?: number
  page_size?: number
}) => {
  return request.get('/v1/applications/my').then((items: any[] = []) => {
    const status = params?.status
    const page = params?.page || 1
    const pageSize = params?.page_size || 10
    const filtered = status ? items.filter((item: any) => item.status === status) : items
    const start = (page - 1) * pageSize
    const end = start + pageSize

    return {
      items: filtered.slice(start, end),
      total: filtered.length,
      page,
      page_size: pageSize
    }
  })
}

/**
 * 撤销分类申请
 */
export const deleteCategoryApplication = (id: number) => {
  return request.delete(`/v1/applications/${id}`)
}

/**
 * 上传文档（本地）
 */
export const uploadLocalDocument = (data: FormData) => {
  return request.post('/v1/uploads/local', data)
}

/**
 * 获取文档版本列表
 */
export const getDocumentVersions = (id: number) => {
  return request.get(`/v1/documents/${id}/versions`).then((items: any[] = []) => ({
    items: items.map((item: any) => ({
      ...item,
      changelog: item?.changelog || item?.change_log || '',
      version_name: item?.version_name || `版本 ${item?.version || ''}`,
      creator_name: item?.creator_name || '',
      is_current: false
    })),
    total: items.length
  }))
}

/**
 * 获取我的文档列表
 */
export const getMyDocuments = (params?: {
  page?: number
  page_size?: number
  status?: string
  project_id?: number
  keyword?: string
}) => {
  return request.get('/v1/documents/my', { params }).then((response: any) => ({
    ...response,
    items: (response?.items || []).map((item: any) => normalizeDocument(item))
  }))
}

/**
 * 更新文档
 */
export const updateDocument = (id: number, data: {
  title?: string
  description?: string
  category_id?: number
  project_id?: number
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
  return request.get('/v1/documents/favorites', { params }).then((items: any[] = []) => {
    const page = params?.page || 1
    const pageSize = params?.page_size || 12
    const normalized = items.map((item: any) => {
      const doc = normalizeDocument(item)
      return {
        id: doc.id,
        created_at: item?.favorited_at || item?.created_at,
        document: {
          ...doc
        }
      }
    })

    const start = (page - 1) * pageSize
    const end = start + pageSize

    return {
      items: normalized.slice(start, end),
      total: normalized.length,
      page,
      page_size: pageSize
    }
  })
}

/**
 * 批量上传文档
 */
export interface BatchUploadResult {
  success: boolean
  file_name: string
  document_id?: number
  error?: string
}

export interface BatchUploadResponse {
  total: number
  success_count: number
  fail_count: number
  results: BatchUploadResult[]
}

export const batchUploadDocuments = async (
  files: File[],
  baseData: {
    project_id: number
    folder_id: number
    template_id?: number
    description?: string
    field_values?: Record<number, string>
    enable_backup?: boolean
  }
): Promise<BatchUploadResponse> => {
  const formData = new FormData()

  // 添加所有文件
  files.forEach((file) => {
    formData.append('files', file)
  })

  // 添加基础数据
  formData.append('project_id', baseData.project_id.toString())
  formData.append('folder_id', baseData.folder_id.toString())

  if (baseData.template_id) {
    formData.append('template_id', baseData.template_id.toString())
  }
  if (baseData.description) {
    formData.append('description', baseData.description)
  }
  if (baseData.field_values && Object.keys(baseData.field_values).length > 0) {
    formData.append('field_values', JSON.stringify(baseData.field_values))
  }
  if (baseData.enable_backup) {
    formData.append('enable_backup', 'true')
  }
  return request.post('/v1/uploads/batch', formData)
}

/**
 * 分片上传相关API
 */

// 分片上传初始化响应
export interface ChunkUploadInitResponse {
    upload_id: string
    chunk_size: number
}

export interface ChunkUploadInitRequest {
    title: string
    project_id: number
    filename: string
    content_type?: string
    file_size: number
    total_chunks: number
    folder_id?: number
    template_id?: number
    description?: string
    field_values?: Record<number, string>
    enable_backup?: boolean
}

/**
 * 初始化分片上传
 */
export const initChunkUpload = async (data: ChunkUploadInitRequest): Promise<ChunkUploadInitResponse> => {
    const formData = new FormData()
    formData.append('title', data.title)
    formData.append('project_id', data.project_id.toString())
    formData.append('filename', data.filename)
    if (data.content_type) {
      formData.append('content_type', data.content_type)
    }
    formData.append('file_size', data.file_size.toString())
    formData.append('total_chunks', data.total_chunks.toString())
    if (data.folder_id !== undefined) {
      formData.append('folder_id', data.folder_id.toString())
    }
    if (data.template_id !== undefined) {
      formData.append('template_id', data.template_id.toString())
    }
    if (data.description) {
      formData.append('description', data.description)
    }
    if (data.field_values && Object.keys(data.field_values).length > 0) {
      formData.append('field_values', JSON.stringify(data.field_values))
    }
    if (data.enable_backup) {
      formData.append('enable_backup', 'true')
    }
    return request.post('/v1/uploads/chunk/init', formData)
}

 /**
 * 上传分片
 */
export interface ChunkUploadRequest {
    upload_id: string
    chunk_index: number
    chunk: Blob
}

export const uploadChunk = async (data: ChunkUploadRequest): Promise<any> => {
    const formData = new FormData()
    formData.append('upload_id', data.upload_id)
    formData.append('chunk_index', data.chunk_index.toString())
    formData.append('chunk', data.chunk, `chunk_${data.chunk_index}`)
    return request.post('/v1/uploads/chunk/upload', formData)
}

/**
 * 完成分片上传
 */
export const completeChunkUpload = async (uploadId: string): Promise<any> => {
    const formData = new FormData()
    formData.append('upload_id', uploadId)
    return request.post('/v1/uploads/chunk/complete', formData)
}

/**
 * 批量下载文档（ZIP打包）
 */
export const batchDownloadDocuments = (documentIds: number[]) => {
  return request.post('/v1/documents/batch-download', {
    document_ids: documentIds
  }, {
    responseType: 'blob'
  })
}

/**
 * 恢复文档版本
 */
export const restoreDocumentVersion = (documentId: number, versionId: number) => {
  return request.post(`/v1/documents/${documentId}/versions/${versionId}/restore`)
}

/**
 * 版本对比
 */
export const compareVersions = (documentId: number, sourceVersionId: number, targetVersionId: number) => {
  return request.get(`/v1/documents/${documentId}/versions/compare`, {
    params: {
      source_version_id: sourceVersionId,
      target_version_id: targetVersionId
    }
  })
}

/**
 * 标签相关 API
 */
export const getTags = (keyword?: string) => {
  return request.get('/v1/tags', { params: { keyword } })
}

export const createTag = (name: string, color?: string) => {
  return request.post('/v1/tags', null, { params: { name, color: color || '#409EFF' } })
}

export const deleteTag = (tagId: number) => {
  return request.delete(`/v1/tags/${tagId}`)
}

export const getDocumentTags = (documentId: number) => {
  return request.get(`/v1/tags/${documentId}/tags`)
}

export const setDocumentTags = (documentId: number, tagIds: number[]) => {
  return request.post(`/v1/tags/${documentId}/tags`, tagIds)
}
