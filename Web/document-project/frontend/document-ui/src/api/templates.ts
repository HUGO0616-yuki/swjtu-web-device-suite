/**
 * 模板管理 API
 */
import request from './index'

// 字段类型
export type FieldType = 'text' | 'textarea' | 'number' | 'date' | 'select'

// 模板字段相关类型
export interface TemplateField {
  id: number
  template_id: number
  field_name: string
  field_type: FieldType
  is_required: boolean
  sort_order: number
  options?: string
  created_at: string
}

export interface TemplateFieldCreate {
  field_name: string
  field_type: FieldType
  is_required?: boolean
  sort_order?: number
  options?: string
}

export interface TemplateFieldUpdate {
  field_name?: string
  field_type?: FieldType
  is_required?: boolean
  sort_order?: number
  options?: string
}

// 模板相关类型
export interface DocumentTemplate {
  id: number
  project_id: number
  name: string
  description?: string
  is_required: boolean
  sort_order: number
  created_at: string
  updated_at: string
}

export interface DocumentTemplateDetail extends DocumentTemplate {
  project_name?: string
  fields: TemplateField[]
}

export interface DocumentTemplateCreate {
  project_id: number
  name: string
  description?: string
  is_required?: boolean
  sort_order?: number
  fields?: TemplateFieldCreate[]
}

export interface DocumentTemplateUpdate {
  name?: string
  description?: string
  is_required?: boolean
  sort_order?: number
}

export interface DocumentTemplateListResponse {
  items: DocumentTemplate[]
  total: number
  page: number
  page_size: number
}

// 模板 API
export const templatesApi = {
  // 获取模板列表
  list(params?: { project_id?: number; page?: number; page_size?: number }) {
    return request.get<any, DocumentTemplateListResponse>('/v1/templates', { params })
  },

  // 获取模板详情（含字段列表）
  get(id: number) {
    return request.get<any, DocumentTemplateDetail>(`/v1/templates/${id}`)
  },

  // 创建模板
  create(data: DocumentTemplateCreate) {
    return request.post<any, DocumentTemplate>('/v1/templates', data)
  },

  // 更新模板
  update(id: number, data: DocumentTemplateUpdate) {
    return request.put<any, DocumentTemplate>(`/v1/templates/${id}`, data)
  },

  // 删除模板
  delete(id: number) {
    return request.delete(`/v1/templates/${id}`)
  },

  // 添加模板字段
  addField(templateId: number, data: TemplateFieldCreate) {
    return request.post<any, TemplateField>(`/v1/templates/${templateId}/fields`, data)
  },

  // 更新模板字段
  updateField(templateId: number, fieldId: number, data: TemplateFieldUpdate) {
    return request.put<any, TemplateField>(`/v1/templates/${templateId}/fields/${fieldId}`, data)
  },

  // 删除模板字段
  deleteField(templateId: number, fieldId: number) {
    return request.delete(`/v1/templates/${templateId}/fields/${fieldId}`)
  },

  // 复制模板到其他项目
  copy(id: number, targetProjectId: number) {
    return request.post<any, DocumentTemplate>(`/v1/templates/${id}/copy`, {
      target_project_id: targetProjectId
    })
  }
}

export default templatesApi
