<template>
  <div class="template-management">
    <!-- 顶部工具栏 -->
    <el-card
      shadow="never"
      class="toolbar-card"
    >
      <div class="toolbar">
        <div class="toolbar-left">
          <el-select
            v-model="selectedProjectId"
            placeholder="筛选项目"
            clearable
            @change="loadTemplates"
          >
            <el-option
              v-for="project in projects"
              :key="project.id"
              :label="project.name"
              :value="project.id"
            />
          </el-select>
        </div>

        <div class="toolbar-right">
          <el-button
            type="primary"
            @click="showCreateDialog"
          >
            <el-icon><Plus /></el-icon>
            新建模板
          </el-button>
        </div>
      </div>
    </el-card>

    <!-- 模板列表 -->
    <el-card
      shadow="never"
      class="table-card"
    >
      <el-table
        v-loading="loading"
        :data="templates"
        stripe
        style="width: 100%"
      >
        <el-table-column
          prop="id"
          label="ID"
          width="80"
        />
        <el-table-column
          prop="name"
          label="模板名称"
          min-width="180"
        />
        <el-table-column
          prop="project_name"
          label="所属项目"
          width="150"
        />
        <el-table-column
          prop="description"
          label="描述"
          min-width="200"
          show-overflow-tooltip
        />
        <el-table-column
          label="必填"
          width="80"
        >
          <template #default="{ row }">
            <el-tag
              :type="row.is_required ? 'danger' : 'info'"
              size="small"
            >
              {{ row.is_required ? '必填' : '选填' }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column
          label="字段数"
          width="80"
        >
          <template #default="{ row }">
            {{ row.fields?.length || 0 }}
          </template>
        </el-table-column>
        <el-table-column
          prop="sort_order"
          label="排序"
          width="80"
        />
        <el-table-column
          label="操作"
          width="280"
          fixed="right"
        >
          <template #default="{ row }">
            <el-button
              type="primary"
              link
              size="small"
              @click="viewTemplate(row)"
            >
              查看字段
            </el-button>
            <el-button
              type="primary"
              link
              size="small"
              @click="editTemplate(row)"
            >
              编辑
            </el-button>
            <el-button
              type="primary"
              link
              size="small"
              @click="copyTemplate(row)"
            >
              复制
            </el-button>
            <el-button
              type="danger"
              link
              size="small"
              @click="deleteTemplate(row)"
            >
              删除
            </el-button>
          </template>
        </el-table-column>
      </el-table>

      <div class="pagination">
        <el-pagination
          v-model:current-page="pagination.page"
          v-model:page-size="pagination.pageSize"
          :page-sizes="[10, 20, 50, 100]"
          :total="pagination.total"
          layout="total, sizes, prev, pager, next, jumper"
          @size-change="loadTemplates"
          @current-change="loadTemplates"
        />
      </div>
    </el-card>

    <!-- 创建/编辑模板对话框 -->
    <el-dialog
      v-model="templateDialogVisible"
      :title="isEdit ? '编辑模板' : '新建模板'"
      width="700px"
      @closed="resetForm"
    >
      <el-form
        ref="templateFormRef"
        :model="templateForm"
        :rules="templateRules"
        label-width="100px"
      >
        <el-row :gutter="20">
          <el-col :span="12">
            <el-form-item
              label="模板名称"
              prop="name"
            >
              <el-input
                v-model="templateForm.name"
                placeholder="请输入模板名称"
              />
            </el-form-item>
          </el-col>
          <el-col :span="12">
            <el-form-item
              label="所属项目"
              prop="project_id"
            >
              <el-select
                v-model="templateForm.project_id"
                placeholder="请选择项目"
                :disabled="isEdit"
                style="width: 100%"
              >
                <el-option
                  v-for="project in projects"
                  :key="project.id"
                  :label="project.name"
                  :value="project.id"
                />
              </el-select>
            </el-form-item>
          </el-col>
        </el-row>

        <el-form-item
          label="描述"
          prop="description"
        >
          <el-input
            v-model="templateForm.description"
            type="textarea"
            :rows="2"
            placeholder="请输入描述"
          />
        </el-form-item>

        <el-row :gutter="20">
          <el-col :span="12">
            <el-form-item label="是否必填">
              <el-switch v-model="templateForm.is_required" />
            </el-form-item>
          </el-col>
          <el-col :span="12">
            <el-form-item label="排序">
              <el-input-number
                v-model="templateForm.sort_order"
                :min="0"
              />
            </el-form-item>
          </el-col>
        </el-row>

        <!-- 字段列表 -->
        <el-divider content-position="left">
          模板字段
        </el-divider>

        <div
          v-for="(field, index) in templateForm.fields"
          :key="index"
          class="field-item"
        >
          <el-row :gutter="10">
            <el-col :span="6">
              <el-input
                v-model="field.field_name"
                placeholder="字段名称"
              />
            </el-col>
            <el-col :span="5">
              <el-select
                v-model="field.field_type"
                placeholder="类型"
              >
                <el-option
                  label="文本"
                  value="text"
                />
                <el-option
                  label="多行文本"
                  value="textarea"
                />
                <el-option
                  label="数字"
                  value="number"
                />
                <el-option
                  label="日期"
                  value="date"
                />
                <el-option
                  label="下拉选择"
                  value="select"
                />
              </el-select>
            </el-col>
            <el-col :span="3">
              <el-checkbox v-model="field.is_required">
                必填
              </el-checkbox>
            </el-col>
            <el-col :span="4">
              <el-input
                v-if="field.field_type === 'select'"
                v-model="field.options"
                placeholder="选项(JSON)"
              />
            </el-col>
            <el-col :span="3">
              <el-input-number
                v-model="field.sort_order"
                :min="0"
                size="small"
              />
            </el-col>
            <el-col :span="3">
              <el-button
                type="danger"
                link
                @click="removeField(index)"
              >
                <el-icon><Delete /></el-icon>
              </el-button>
            </el-col>
          </el-row>
        </div>

        <el-button
          type="primary"
          link
          @click="addField"
        >
          <el-icon><Plus /></el-icon>
          添加字段
        </el-button>
      </el-form>

      <template #footer>
        <el-button @click="templateDialogVisible = false">
          取消
        </el-button>
        <el-button
          type="primary"
          :loading="submitting"
          @click="submitTemplate"
        >
          确定
        </el-button>
      </template>
    </el-dialog>

    <!-- 查看模板字段对话框 -->
    <el-dialog
      v-model="viewDialogVisible"
      title="模板字段"
      width="600px"
    >
      <el-table
        :data="viewFields"
        stripe
      >
        <el-table-column
          prop="field_name"
          label="字段名称"
          width="150"
        />
        <el-table-column
          prop="field_type"
          label="类型"
          width="100"
        >
          <template #default="{ row }">
            {{ getFieldTypeText(row.field_type) }}
          </template>
        </el-table-column>
        <el-table-column
          label="必填"
          width="80"
        >
          <template #default="{ row }">
            <el-tag
              :type="row.is_required ? 'danger' : 'info'"
              size="small"
            >
              {{ row.is_required ? '是' : '否' }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column
          prop="sort_order"
          label="排序"
          width="80"
        />
      </el-table>
    </el-dialog>

    <!-- 复制模板对话框 -->
    <el-dialog
      v-model="copyDialogVisible"
      title="复制模板"
      width="400px"
    >
      <el-form
        :model="copyForm"
        label-width="80px"
      >
        <el-form-item label="目标项目">
          <el-select
            v-model="copyForm.targetProjectId"
            placeholder="请选择目标项目"
            style="width: 100%"
          >
            <el-option
              v-for="project in projects"
              :key="project.id"
              :label="project.name"
              :value="project.id"
              :disabled="project.id === copyForm.sourceProjectId"
            />
          </el-select>
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="copyDialogVisible = false">
          取消
        </el-button>
        <el-button
          type="primary"
          :loading="copying"
          @click="doCopyTemplate"
        >
          确定
        </el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { ref, reactive, onMounted } from 'vue'
import { ElMessage, ElMessageBox, type FormInstance, type FormRules } from 'element-plus'
import { Plus, Delete } from '@element-plus/icons-vue'
import templatesApi, { type DocumentTemplate, type TemplateFieldCreate, type DocumentTemplateCreate, type DocumentTemplateUpdate } from '@/api/templates'
import projectsApi, { type Project } from '@/api/projects'

// 数据
const loading = ref(false)
const templates = ref<DocumentTemplate[]>([])
const projects = ref<Project[]>([])
const selectedProjectId = ref<number | null>(null)

const pagination = reactive({
  page: 1,
  pageSize: 20,
  total: 0
})

// 模板表单
const templateDialogVisible = ref(false)
const isEdit = ref(false)
const submitting = ref(false)
const templateFormRef = ref<FormInstance>()
const editingTemplateId = ref<number | null>(null)

type TemplateFormModel = Omit<DocumentTemplateCreate, 'project_id'> & {
  project_id: number | null
  fields: TemplateFieldCreate[]
}

const templateForm = reactive<TemplateFormModel>({
  name: '',
  description: '',
  project_id: null,
  is_required: false,
  sort_order: 0,
  fields: []
})

const templateRules: FormRules = {
  name: [{ required: true, message: '请输入模板名称', trigger: 'blur' }],
  project_id: [{ required: true, message: '请选择项目', trigger: 'change' }]
}

// 查看字段
const viewDialogVisible = ref(false)
const viewFields = ref<any[]>([])

// 复制模板
const copyDialogVisible = ref(false)
const copying = ref(false)
const copyForm = reactive({
  sourceTemplateId: null as number | null,
  sourceProjectId: null as number | null,
  targetProjectId: null as number | null
})

// 加载数据
const loadProjects = async () => {
  try {
    const data = await projectsApi.list({ page_size: 100 })
    projects.value = data.items
  } catch (error) {
    ElMessage.error('加载项目列表失败')
  }
}

const loadTemplates = async () => {
  loading.value = true
  try {
    const data = await templatesApi.list({
      project_id: selectedProjectId.value || undefined,
      page: pagination.page,
      page_size: pagination.pageSize
    })
    templates.value = data.items
    pagination.total = data.total
  } catch (error) {
    ElMessage.error('加载模板列表失败')
  } finally {
    loading.value = false
  }
}

// 操作
const showCreateDialog = () => {
  isEdit.value = false
  templateForm.name = ''
  templateForm.description = ''
  templateForm.project_id = null
  templateForm.is_required = false
  templateForm.sort_order = 0
  templateForm.fields = []
  templateDialogVisible.value = true
}

const editTemplate = async (template: DocumentTemplate) => {
  isEdit.value = true
  editingTemplateId.value = template.id
  templateForm.name = template.name
  templateForm.description = template.description || ''
  templateForm.project_id = template.project_id
  templateForm.is_required = template.is_required
  templateForm.sort_order = template.sort_order
  templateForm.fields = []

  // 加载字段
  try {
    const detail = await templatesApi.get(template.id)
    templateForm.fields = detail.fields?.map(f => ({
      field_name: f.field_name,
      field_type: f.field_type as any,
      is_required: f.is_required,
      sort_order: f.sort_order,
      options: f.options
    })) || []
  } catch (error) {
    ElMessage.error('加载模板字段失败')
  }

  templateDialogVisible.value = true
}

const resetForm = () => {
  templateFormRef.value?.resetFields()
  editingTemplateId.value = null
}

const addField = () => {
  templateForm.fields.push({
    field_name: '',
    field_type: 'text',
    is_required: false,
    sort_order: templateForm.fields.length,
    options: ''
  })
}

const removeField = (index: number) => {
  templateForm.fields.splice(index, 1)
}

const submitTemplate = async () => {
  const valid = await templateFormRef.value?.validate()
  if (!valid) return
  if (templateForm.project_id === null) {
    ElMessage.warning('请选择项目')
    return
  }

  submitting.value = true
  try {
    const data = {
      name: templateForm.name,
      description: templateForm.description,
      project_id: templateForm.project_id,
      is_required: templateForm.is_required,
      sort_order: templateForm.sort_order,
      fields: templateForm.fields.filter(f => f.field_name)
    }

    if (isEdit.value && editingTemplateId.value) {
      await templatesApi.update(editingTemplateId.value, data as DocumentTemplateUpdate)
      ElMessage.success('模板更新成功')
    } else {
      await templatesApi.create(data as DocumentTemplateCreate)
      ElMessage.success('模板创建成功')
    }
    templateDialogVisible.value = false
    loadTemplates()
  } catch (error: any) {
    ElMessage.error(error.message || error.response?.data?.detail || '操作失败')
  } finally {
    submitting.value = false
  }
}

const viewTemplate = async (template: DocumentTemplate) => {
  try {
    const detail = await templatesApi.get(template.id)
    viewFields.value = detail.fields || []
    viewDialogVisible.value = true
  } catch (error) {
    ElMessage.error('加载模板字段失败')
  }
}

const copyTemplate = (template: DocumentTemplate) => {
  copyForm.sourceTemplateId = template.id
  copyForm.sourceProjectId = template.project_id
  copyForm.targetProjectId = null
  copyDialogVisible.value = true
}

const doCopyTemplate = async () => {
  if (!copyForm.targetProjectId) {
    ElMessage.warning('请选择目标项目')
    return
  }

  copying.value = true
  try {
    await templatesApi.copy(copyForm.sourceTemplateId!, copyForm.targetProjectId)
    ElMessage.success('模板复制成功')
    copyDialogVisible.value = false
    loadTemplates()
  } catch (error: any) {
    ElMessage.error(error.message || error.response?.data?.detail || '复制失败')
  } finally {
    copying.value = false
  }
}

const deleteTemplate = async (template: DocumentTemplate) => {
  try {
    await ElMessageBox.confirm(`确定要删除模板 "${template.name}" 吗？`, '确认删除', { type: 'warning' })
    await templatesApi.delete(template.id)
    ElMessage.success('模板删除成功')
    loadTemplates()
  } catch (error: any) {
    if (error !== 'cancel') {
      ElMessage.error(error.message || error.response?.data?.detail || '删除失败')
    }
  }
}

// 工具函数
const getFieldTypeText = (type: string): string => {
  const types: Record<string, string> = {
    text: '文本',
    textarea: '多行文本',
    number: '数字',
    date: '日期',
    select: '下拉选择'
  }
  return types[type] || type
}

// 初始化
onMounted(() => {
  loadProjects()
  loadTemplates()
})
</script>

<style scoped>
.template-management {
  padding: 20px;
}

.toolbar-card {
  margin-bottom: 20px;
}

.toolbar {
  display: flex;
  justify-content: space-between;
  align-items: center;
}

.table-card {
  margin-bottom: 20px;
}

.pagination {
  margin-top: 20px;
  display: flex;
  justify-content: flex-end;
}

.field-item {
  margin-bottom: 12px;
  padding: 12px;
  background: #f5f7fa;
  border-radius: 4px;
}
</style>
