/**
 * 文档预览 API
 */
import request from './index'

export interface PreviewInfo {
  document_id: number
  title: string
  file_name: string
  file_type: string
  file_size: number
  preview_type: 'direct' | 'word' | 'cad' | null
  can_preview: boolean
}

export interface PreviewContent {
  content: string
  file_type: string
}

/**
 * 获取文档预览信息
 */
export const getPreviewInfo = (documentId: number) => {
  return request.get<any, PreviewInfo>(`/v1/preview/${documentId}/info`)
}

/**
 * 获取文档预览内容 (PDF/图片直接返回流)
 */
export const getPreviewContent = (documentId: number) => {
  return request.get(`/v1/preview/${documentId}/content`, {
    responseType: 'blob'
  })
}

/**
 * 获取转换后的预览内容 (Word转PDF/CAD转图片)
 */
export const getConvertedPreview = (documentId: number) => {
  return request.get(`/v1/preview/${documentId}/convert`, {
    responseType: 'blob'
  })
}

export default {
  getPreviewInfo,
  getPreviewContent,
  getConvertedPreview
}
