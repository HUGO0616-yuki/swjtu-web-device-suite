/**
 * 硬盘管理 API
 */
import request from './index'

// 硬盘相关类型
export interface StorageDisk {
  id: number
  name: string
  mount_path: string
  total_space: number
  used_space: number
  free_space: number
  usage_percentage: number
  is_active: boolean
  project_count?: number
  created_at: string
}

export interface StorageDiskCreate {
  name: string
  mount_path: string
  total_space: number
}

export interface StorageDiskUpdate {
  name?: string
  total_space?: number
  is_active?: boolean
}

export interface StorageDiskListResponse {
  items: StorageDisk[]
  total: number
}

// 扫描路径类型
export interface ScannedPath {
  name: string
  path: string
  total_space: number
  free_space: number
  used_space: number
  type: string
}

export interface ScannedPathsResponse {
  items: ScannedPath[]
  total: number
}

// 硬盘 API
export const disksApi = {
  // 获取硬盘列表
  list() {
    return request.get<any, StorageDiskListResponse>('/v1/disks')
  },

  // 获取硬盘详情
  get(id: number) {
    return request.get<any, StorageDisk>(`/v1/disks/${id}`)
  },

  // 添加硬盘配置（仅超级管理员)
  create(data: StorageDiskCreate) {
    return request.post<any, StorageDisk>('/v1/disks', data)
  },

  // 更新硬盘信息（仅超级管理员）
  update(id: number, data: StorageDiskUpdate) {
    return request.put<any, StorageDisk>(`/v1/disks/${id}`, data)
  },

  // 删除/停用硬盘（仅超级管理员)
  delete(id: number) {
    return request.delete(`/v1/disks/${id}`)
  },

  // 扫描可用存储路径（仅超级管理员)
  scanPaths() {
    return request.get<any, ScannedPathsResponse>('/v1/disks/scan')
  }
}

export default disksApi
