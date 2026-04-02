/**
 * 审批流程 API
 */
import request from './index'

export interface ApprovalRecord {
  id: number
  document_id: number
  approver_id: number
  action: 'submit' | 'approve' | 'reject' | 'resubmit'
  reason?: string
  created_at: string
}

export interface PendingDocument {
  id: number
  title: string
  status: string
  creator_name?: string
  folder_id?: number
  folder_name?: string
  project_id?: number
  project_name?: string
  created_by: number
  created_at?: string
  file_name?: string
  file_type?: string
}

export interface MySubmission extends PendingDocument {
  updated_at?: string
  approved_at?: string
}

/**
 * 提交文档审批
 */
export const submitForApproval = (documentId: number, data: {
  folder_id: number
  description?: string
}) => {
  return request.post(`/v1/approvals/documents/${documentId}/submit`, data)
}

/**
 * 审批通过文档
 */
export const approveDocument = (documentId: number, data?: { reason?: string }) => {
  return request.post(`/v1/approvals/documents/${documentId}/approve`, data || {})
}

/**
 * 驳回文档
 */
export const rejectDocument = (documentId: number, data: { reason: string }) => {
  return request.post(`/v1/approvals/documents/${documentId}/reject`, data)
}

/**
 * 重新提交被驳回的文档
 */
export const resubmitDocument = (documentId: number, data?: { reason?: string }) => {
  return request.post(`/v1/approvals/documents/${documentId}/resubmit`, data || {})
}

/**
 * 获取文档审批历史
 */
export const getApprovalHistory = async (documentId: number): Promise<ApprovalRecord[]> => {
  return request.get(`/v1/approvals/documents/${documentId}/history`)
}

/**
 * 获取待审批文档列表
 */
export const getPendingApprovals = (params?: {
  project_id?: number
  folder_id?: number
  page?: number
  page_size?: number
}) => {
  return request.get('/v1/approvals/pending', { params })
}

/**
 * 获取我提交的文档列表
 */
export const getMySubmissions = (params?: {
  status?: string
  page?: number
  page_size?: number
}): Promise<{ items: MySubmission[]; total: number; page: number; page_size: number }> => {
  return request.get('/v1/approvals/my-submissions', { params })
}
