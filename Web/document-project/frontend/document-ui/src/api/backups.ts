/**
 * 备份管理 API
 */
import request from './index'

// 备份硬盘类型
export interface BackupDisk {
  id: number
  name: string
  mount_path: string
  is_default: boolean
  is_active: boolean
  backup_count: number
  total_size: number
  used_size: number
  free_size: number
  usage_percentage: number
  created_at: string
}

export interface BackupDiskCreate {
  name: string
  mount_path: string
  is_default?: boolean
}

export interface BackupDiskUpdate {
  name?: string
  is_default?: boolean
  is_active?: boolean
}

export interface BackupDiskListResponse {
  items: BackupDisk[]
  total: number
}

// 备份记录类型
export interface BackupRecord {
  id: number
  document_id: number
  document_title: string
  project_name: string
  backup_disk_id: number
  backup_disk_name: string
  file_size: number
  checksum: string
  status: 'success' | 'failed' | 'pending'
  error_message?: string
  created_at: string
}

export interface BackupRecordListResponse {
  items: BackupRecord[]
  total: number
  page: number
  page_size: number
}

// 备份统计
export interface BackupStatistics {
  total_disks: number
  active_disks: number
  total_backups: number
  total_backup_size: number
  success_rate: number
  recent_failures: number
  last_backup_time: string | null
}

export interface BackupAvailability {
  available: boolean
  default_disk_id: number | null
  default_disk_name: string | null
}

// 备份 API
export const backupsApi = {
  // 获取备份硬盘列表
  listDisks() {
    return request.get<any, BackupDiskListResponse>('/v1/backups/disks')
  },

  // 获取备份硬盘详情
  getDisk(id: number) {
    return request.get<any, BackupDisk>(`/v1/backups/disks/${id}`)
  },

  // 创建备份硬盘配置（仅超级管理员）
  createDisk(data: BackupDiskCreate) {
    return request.post<any, BackupDisk>('/v1/backups/disks', data)
  },

  // 更新备份硬盘配置（仅超级管理员）
  updateDisk(id: number, data: BackupDiskUpdate) {
    return request.put<any, BackupDisk>(`/v1/backups/disks/${id}`, data)
  },

  // 删除备份硬盘（仅超级管理员）
  deleteDisk(id: number) {
    return request.delete(`/v1/backups/disks/${id}`)
  },

  // 设置默认备份硬盘
  setDefaultDisk(id: number) {
    return request.patch<any, BackupDisk>(`/v1/backups/disks/${id}/default`)
  },

  // 获取备份记录列表
  listRecords(params?: {
    disk_id?: number
    document_id?: number
    status?: string
    page?: number
    page_size?: number
  }) {
    return request.get<any, BackupRecordListResponse>('/v1/backups/records', { params })
  },

  // 获取备份统计
  getStatistics() {
    return request.get<any, BackupStatistics>('/v1/backups/statistics')
  },

  getAvailability() {
    return request.get<any, BackupAvailability>('/v1/backups/availability')
  },

  // 手动触发文档备份
  backupDocument(documentId: number, diskId?: number) {
    return request.post(`/v1/backups/documents/${documentId}`, {
      backup_disk_id: diskId
    })
  },

  // 批量备份文档
  backupDocuments(documentIds: number[], diskId?: number) {
    return request.post('/v1/backups/documents/batch', {
      document_ids: documentIds,
      backup_disk_id: diskId
    })
  },

  // 验证备份完整性
  verifyBackup(backupId: number) {
    return request.post<any, { valid: boolean; message: string }>(
      `/v1/backups/records/${backupId}/verify`
    )
  },

  // 从备份恢复文档
  restoreFromBackup(backupId: number) {
    return request.post(`/v1/backups/records/${backupId}/restore`)
  }
}

export default backupsApi
