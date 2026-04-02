/**
 * 统计监控 API
 */
import request from './index'

// 概览统计
export interface OverviewStatistics {
  projects: {
    total: number
    active: number
    archived: number
  }
  members: {
    total: number
    pending_requests: number
  }
  documents: {
    total: number
    pending_approval: number
    approved: number
  }
  storage: {
    total: number
    used: number
    free: number
    usage_percentage: number
  }
  disk_warnings: Array<{
    id: number
    name: string
    usage_percentage: number
    free_space: number
    total_space: number
  }>
  updated_at: string
}

// 项目完整度统计
export interface ProjectCompletion {
  project_id: number
  project_name: string
  total_templates: number
  required_templates: number
  uploaded_required: number
  completion_rate: number
  template_status: Array<{
    template_id: number
    template_name: string
    is_required: boolean
    uploaded: boolean
    document_count: number
  }>
}

// 热门文档
export interface PopularDocument {
  document_id: number
  title: string
  file_name: string
  view_count: number
  download_count: number
  score: number
}

export interface PopularDocumentsResponse {
  period_days: number
  items: PopularDocument[]
  total: number
}

// 存储统计
export interface StorageStatistics {
  disks: Array<{
    id: number
    name: string
    mount_path: string
    total_space: number
    used_space: number
    free_space: number
    usage_percentage: number
    is_active: boolean
    project_count: number
    warning: boolean
  }>
  summary: {
    total_disks: number
    active_disks: number
    warning_disks: number
    total_space: number
    used_space: number
    free_space: number
    usage_percentage: number
  }
}

// 文件夹层级统计
export interface FolderNode {
  id: number
  name: string
  parent_id: number | null
  target_count: number
  cap_count: number
  current_total_count: number
  current_approved_count: number
  progress_percentage: number
  capacity_percentage: number
  status: string
  children?: FolderNode[]
}

export interface FolderHierarchyProject {
  project_id: number
  project_name: string
  folders: FolderNode[]
  summary: {
    total_target: number
    total_approved: number
    total_current: number
    total_capacity: number
    progress_percentage: number
    capacity_percentage: number
  }
}

export interface FolderHierarchyStatistics {
  projects: FolderHierarchyProject[]
}

export interface GlobalProgressStatistics {
  summary: {
    project_count: number
    total_target: number
    total_approved: number
    total_current: number
    total_capacity: number
    progress_percentage: number
    capacity_percentage: number
  }
  projects: Array<{
    project_id: number
    project_name: string
    target_count: number
    approved_count: number
    current_count: number
    progress_percentage: number
  }>
}

// 操作日志
export interface OperationLog {
  id: string
  action: string
  user_id: number
  project_id?: number
  resource_type: string
  resource_id: number
  resource_name: string
  details?: Record<string, any>
  created_at: string
}

export interface OperationLogsResponse {
  items: OperationLog[]
  total: number
  page: number
  page_size: number
}

// 统计 API
export const statisticsApi = {
  // 获取总览统计（仅超级管理员）
  getOverview() {
    return request.get<any, OverviewStatistics>('/v1/statistics/overview')
  },

  // 获取项目上传完整度
  getProjectCompletion(projectId: number) {
    return request.get<any, ProjectCompletion>(`/v1/statistics/projects/${projectId}/completion`)
  },

  // 获取热门文档排行
  getPopularDocuments(params?: { days?: number; limit?: number }) {
    return request.get<any, PopularDocumentsResponse>('/v1/statistics/documents/popular', { params })
  },

  // 获取存储空间监控
  getStorage() {
    return request.get<any, StorageStatistics>('/v1/statistics/storage')
  },

  // 获取文件夹层级统计（仅超级管理员）
  getFolderHierarchy() {
    return request.get<any, FolderHierarchyStatistics>('/v1/statistics/folder-hierarchy')
  },

  // 获取项目总进度统计
  getGlobalProgress() {
    return request.get<any, GlobalProgressStatistics>('/v1/statistics/global-progress')
  },

  // 获取操作日志（仅超级管理员）
  getLogs(params?: {
    project_id?: number
    user_id?: number
    action?: string
    start_date?: string
    end_date?: string
    page?: number
    page_size?: number
  }) {
    return request.get<any, OperationLogsResponse>('/v1/statistics/logs', { params })
  },

  // 导出统计数据（仅超级管理员）
  export(format: 'json' | 'csv' = 'json') {
    return request.get('/v1/statistics/export', {
      params: { format },
      responseType: format === 'csv' ? 'blob' : 'json'
    })
  }
}

export default statisticsApi
