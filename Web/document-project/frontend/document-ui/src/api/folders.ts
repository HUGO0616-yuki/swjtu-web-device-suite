/**
 * 文件夹管理 API
 */
import { documentRequest } from './index'

// 文件夹树节点类型
export interface FolderTreeNode {
  id: number
  projectId: number
  parentId: number | null
  name: string
  pathKey: string
  targetCount: number
  capCount: number
  currentTotalCount: number
  currentApprovedCount: number
  status: 'active' | 'archived'
  sortOrder: number
  createdBy: number
  createdAt: string
  updatedAt: string
  children?: FolderTreeNode[]
}

// 文件夹详情类型（使用 snake_case 匹配后端返回格式）
export interface Folder {
  id: number
  project_id: number
  parent_id: number | null
  name: string
  path_key: string
  target_count: number
  cap_count: number
  current_total_count: number
  current_approved_count: number
  status: 'active' | 'archived'
  sort_order: number
  created_by: number
  created_at: string
  updated_at: string
  children?: Folder[]
}

// 文件夹树响应
export interface FolderTreeResponse {
  folders: Folder[]
  total_folders: number
  max_depth: number
}

// 文件夹列表响应
export interface FolderListResponse {
  items: Folder[]
  total: number
}

// 创建文件夹请求
export interface FolderCreateRequest {
  name: string
  parent_id?: number | null
  target_count?: number
  cap_count?: number
  sort_order?: number
}

// 更新文件夹请求
export interface FolderUpdateRequest {
  name?: string
  parent_id?: number | null
  target_count?: number
  cap_count?: number
  sort_order?: number
  status?: 'active' | 'archived'
}

// 文件夹容量响应
export interface FolderCapacityResponse {
  folder_id: number
  folder_name: string
  target_count: number
  cap_count: number
  current_total_count: number
  current_approved_count: number
  available_slots: number
  is_at_capacity: boolean
  progress_percentage: number
  capacity_percentage: number
}

export interface FolderReorderItem {
  id: number
  parent_id: number | null
  sort_order: number
}

// 文件夹 API 对象
export const foldersApi = {
  // 获取项目文件夹树
  getFolderTree(projectId: number): Promise<FolderTreeResponse> {
    return documentRequest.get(`/v1/projects/${projectId}/folders/tree`)
  },

  // 获取项目文件夹列表
  getProjectFolders(projectId: number, parentId?: number | null): Promise<FolderListResponse> {
    const params: Record<string, any> = {}
    if (parentId !== undefined && parentId !== null) {
      params.parent_id = parentId
    }
    return documentRequest.get(`/v1/projects/${projectId}/folders`, { params })
  },

  // 创建文件夹
  createFolder(projectId: number, data: FolderCreateRequest): Promise<Folder> {
    return documentRequest.post(`/v1/projects/${projectId}/folders`, data)
  },

  // 获取文件夹详情
  getFolder(folderId: number): Promise<Folder> {
    return documentRequest.get(`/v1/folders/${folderId}`)
  },

  // 更新文件夹
  updateFolder(folderId: number, data: FolderUpdateRequest): Promise<Folder> {
    return documentRequest.put(`/v1/folders/${folderId}`, data)
  },

  // 批量更新文件夹层级和排序
  reorderFolders(projectId: number, items: FolderReorderItem[]): Promise<{ message: string; updated_count: number }> {
    return documentRequest.post(`/v1/projects/${projectId}/folders/reorder`, { items })
  },

  // 删除文件夹（仅 root 管理员)
  deleteFolder(folderId: number): Promise<void> {
    return documentRequest.delete(`/v1/folders/${folderId}`)
  },

  // 获取文件夹面包屑导航
  getBreadcrumb(folderId: number): Promise<{
    items: { id: number; name: string; parent_id: number | null }[]
    full_path: string
  }> {
    return documentRequest.get(`/v1/folders/${folderId}/breadcrumb`)
  },

  // 检查文件夹容量状态
  checkCapacity(folderId: number): Promise<FolderCapacityResponse> {
    return documentRequest.get(`/v1/folders/${folderId}/capacity`)
  }
}

// 导出独立函数以保持向后兼容
export async function getFolderTree(projectId: number): Promise<FolderTreeResponse> {
  return foldersApi.getFolderTree(projectId)
}

export async function checkFolderCapacity(folderId: number): Promise<FolderCapacityResponse> {
  return foldersApi.checkCapacity(folderId)
}

export async function createFolder(data: FolderCreateRequest & { project_id: number }): Promise<Folder> {
  const { project_id, ...rest } = data
  return foldersApi.createFolder(project_id, rest)
}

export async function updateFolder(folderId: number, data: FolderUpdateRequest): Promise<Folder> {
  return foldersApi.updateFolder(folderId, data)
}

export async function deleteFolder(folderId: number): Promise<void> {
  return foldersApi.deleteFolder(folderId)
}

export default foldersApi
