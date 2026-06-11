<template>
  <div class="project-detail">
    <el-card
      shadow="never"
      class="info-card"
    >
      <template #header>
        <div class="card-header">
          <span>项目信息</span>
          <el-button
            type="primary"
            size="small"
            @click="editMode = !editMode"
          >
            {{ editMode ? '取消' : '编辑' }}
          </el-button>
        </div>
      </template>

      <el-form
        ref="formRef"
        :model="projectForm"
        :rules="rules"
        label-width="100px"
        :disabled="!editMode"
      >
        <el-row :gutter="20">
          <el-col :span="12">
            <el-form-item
              label="项目名称"
              prop="name"
            >
              <el-input v-model="projectForm.name" />
            </el-form-item>
          </el-col>
          <el-col :span="12">
            <el-form-item
              label="项目状态"
              prop="status"
            >
              <el-select
                v-model="projectForm.status"
                style="width: 100%"
              >
                <el-option
                  label="活跃"
                  value="active"
                />
                <el-option
                  label="归档"
                  value="archived"
                />
                <el-option
                  label="暂停"
                  value="suspended"
                />
              </el-select>
            </el-form-item>
          </el-col>
        </el-row>

        <el-form-item
          label="项目描述"
          prop="description"
        >
          <el-input
            v-model="projectForm.description"
            type="textarea"
            :rows="3"
          />
        </el-form-item>

        <el-row :gutter="20">
          <el-col :span="12">
            <el-form-item label="存储硬盘">
              <el-input
                :value="project?.disk_name"
                disabled
              />
            </el-form-item>
          </el-col>
          <el-col :span="12">
            <el-form-item label="创建时间">
              <el-input
                :value="formatDate(project?.created_at)"
                disabled
              />
            </el-form-item>
          </el-col>
        </el-row>

        <el-form-item v-if="editMode">
          <el-button
            type="primary"
            :loading="saving"
            @click="saveProject"
          >
            保存修改
          </el-button>
        </el-form-item>
      </el-form>
    </el-card>

    <!-- 统计信息 -->
    <el-row
      :gutter="20"
      class="stats-row"
    >
      <el-col :span="6">
        <el-card
          shadow="hover"
          class="stat-card"
        >
          <div class="stat-value">
            {{ project?.member_count || 0 }}
          </div>
          <div class="stat-label">
            成员数
          </div>
        </el-card>
      </el-col>
      <el-col :span="6">
        <el-card
          shadow="hover"
          class="stat-card stat-card-clickable"
          @click="viewProjectDocuments"
        >
          <div class="stat-value">
            {{ project?.document_count || 0 }}
          </div>
          <div class="stat-label">
            文档数（点击查看）
          </div>
        </el-card>
      </el-col>
      <el-col :span="6">
        <el-card
          shadow="hover"
          class="stat-card"
        >
          <div class="stat-value">
            {{ project?.template_count || 0 }}
          </div>
          <div class="stat-label">
            模板数
          </div>
        </el-card>
      </el-col>
      <el-col :span="6">
        <el-card
          shadow="hover"
          class="stat-card"
        >
          <div class="stat-value">
            {{ formatSize(project?.storage_used || 0) }}
          </div>
          <div class="stat-label">
            存储使用
          </div>
        </el-card>
      </el-col>
    </el-row>

    <!-- 项目成员 -->
    <el-card
      shadow="never"
      class="members-card"
    >
      <template #header>
        <div class="card-header">
          <span>项目成员</span>
          <el-button
            type="primary"
            size="small"
            @click="showAddMemberDialog"
          >
            添加成员
          </el-button>
        </div>
      </template>

      <el-table
        v-loading="loadingMembers"
        :data="members"
        stripe
      >
        <el-table-column
          prop="user_id"
          label="用户ID"
          width="100"
        />
        <el-table-column
          prop="username"
          label="用户名"
          width="150"
        />
        <el-table-column
          prop="nickname"
          label="昵称"
          width="150"
        />
        <el-table-column
          label="角色"
          width="120"
        >
          <template #default="{ row }">
            <el-tag :type="row.role === 'admin' ? 'warning' : 'info'">
              {{ row.role === 'admin' ? '管理员' : '成员' }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column
          prop="joined_at"
          label="加入时间"
          width="170"
        >
          <template #default="{ row }">
            {{ formatDate(row.joined_at) }}
          </template>
        </el-table-column>
        <el-table-column
          label="操作"
          width="180"
        >
          <template #default="{ row }">
            <el-button
              v-if="row.role !== 'admin'"
              type="primary"
              link
              size="small"
              @click="toggleMemberRole(row)"
            >
              设为管理员
            </el-button>
            <el-button
              type="danger"
              link
              size="small"
              @click="removeMember(row)"
            >
              移除
            </el-button>
          </template>
        </el-table-column>
      </el-table>
    </el-card>

    <!-- 项目文档列表 -->
    <el-card
      shadow="never"
      class="documents-card"
    >
      <template #header>
        <div class="card-header">
          <span>项目文档 ({{ project?.document_count || 0 }})</span>
          <el-button
            type="primary"
            size="small"
            @click="viewProjectDocuments"
          >
            查看全部
          </el-button>
        </div>
      </template>

      <el-table
        v-loading="loadingDocuments"
        :data="projectDocuments"
        stripe
        style="width: 100%"
      >
        <el-table-column
          prop="title"
          label="文档标题"
          min-width="200"
          show-overflow-tooltip
        />
        <el-table-column
          prop="file_name"
          label="文件名"
          min-width="180"
          show-overflow-tooltip
        />
        <el-table-column
          label="状态"
          width="100"
        >
          <template #default="{ row }">
            <el-tag
              v-if="row.status === 'approved'"
              type="success"
              size="small"
            >
              已审批
            </el-tag>
            <el-tag
              v-else-if="row.status === 'pending_approval'"
              type="warning"
              size="small"
            >
              待审批
            </el-tag>
            <el-tag
              v-else-if="row.status === 'rejected'"
              type="danger"
              size="small"
            >
              已驳回
            </el-tag>
            <el-tag
              v-else
              type="info"
              size="small"
            >
              草稿
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column
          label="文件大小"
          width="100"
        >
          <template #default="{ row }">
            {{ formatSize(row.file_size || 0) }}
          </template>
        </el-table-column>
        <el-table-column
          label="上传者"
          width="100"
        >
          <template #default="{ row }">
            {{ row.uploader_name || '-' }}
          </template>
        </el-table-column>
        <el-table-column
          label="上传时间"
          width="170"
        >
          <template #default="{ row }">
            {{ formatDate(row.upload_time || row.created_at) }}
          </template>
        </el-table-column>
        <el-table-column
          label="操作"
          width="180"
          fixed="right"
        >
          <template #default="{ row }">
            <el-button
              type="primary"
              link
              size="small"
              @click="handlePreviewDocument(row)"
            >
              预览
            </el-button>
            <el-button
              type="primary"
              link
              size="small"
              @click="handleDownloadDocument(row)"
            >
              下载
            </el-button>
            <el-button
              type="primary"
              link
              size="small"
              @click="handleViewDocumentDetail(row)"
            >
              详情
            </el-button>
          </template>
        </el-table-column>
      </el-table>

      <div
        v-if="projectDocumentsTotal > projectDocumentsPageSize"
        class="pagination-wrapper"
      >
        <el-pagination
          v-model:current-page="projectDocumentsPage"
          :page-size="projectDocumentsPageSize"
          :total="projectDocumentsTotal"
          layout="total, prev, pager, next"
          @current-change="loadProjectDocuments"
        />
      </div>
    </el-card>

    <!-- 文档预览对话框 -->
    <el-dialog
      v-model="previewDialogVisible"
      :title="previewDocumentTitle"
      width="80%"
      fullscreen
      destroy-on-close
    >
      <div
        v-if="previewLoading"
        class="preview-loading"
      >
        <el-icon class="is-loading"><Loading /></el-icon>
        <span>正在加载预览...</span>
      </div>
      <div v-else-if="previewError">
        <el-empty :description="previewError" />
      </div>
      <div v-else class="preview-content">
        <iframe
          v-if="previewFileType === 'pdf'"
          :src="previewBlobUrl"
          class="preview-frame-full"
        />
        <el-image
          v-else-if="previewFileType === 'image'"
          :src="previewBlobUrl"
          fit="contain"
          class="preview-image-full"
        />
        <div
          v-else-if="previewFileType === 'text'"
          class="text-preview"
        >
          <pre class="text-content">{{ previewTextContent }}</pre>
        </div>
        <el-empty
          v-else
          description="此文件类型暂不支持在线预览，请下载后查看"
          :image-size="120"
        />
      </div>
    </el-dialog>

    <!-- 添加成员对话框 -->
    <el-dialog
      v-model="addMemberDialogVisible"
      title="添加成员"
      width="400px"
    >
      <el-form
        :model="addMemberForm"
        label-width="80px"
      >
        <el-form-item label="用户ID">
          <el-input
            v-model="addMemberForm.userId"
            placeholder="请输入用户ID"
          />
        </el-form-item>
        <el-form-item label="角色">
          <el-select
            v-model="addMemberForm.role"
            style="width: 100%"
          >
            <el-option
              label="成员"
              value="member"
            />
            <el-option
              label="管理员"
              value="admin"
            />
          </el-select>
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="addMemberDialogVisible = false">
          取消
        </el-button>
        <el-button
          type="primary"
          @click="addMember"
        >
          确定
        </el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { ref, reactive, onMounted, computed } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage, ElMessageBox, type FormInstance, type FormRules } from 'element-plus'
import { Loading } from '@element-plus/icons-vue'
import projectsApi, { type ProjectDetail, type ProjectUpdate } from '@/api/projects'
import { getDocumentList, downloadDocument } from '@/api/document'
import { getPreviewInfo, getPreviewContent, getConvertedPreview } from '@/api/preview'

const route = useRoute()
const router = useRouter()

const projectId = computed(() => Number(route.params.id))

// 项目数据
const project = ref<ProjectDetail | null>(null)
const loading = ref(false)
const editMode = ref(false)
const saving = ref(false)

const formRef = ref<FormInstance>()
const projectForm = reactive<ProjectUpdate>({
  name: '',
  description: '',
  status: 'active'
})

const rules: FormRules = {
  name: [{ required: true, message: '请输入项目名称', trigger: 'blur' }]
}

// 成员数据
const members = ref<any[]>([])
const loadingMembers = ref(false)
const addMemberDialogVisible = ref(false)
const addMemberForm = reactive({
  userId: '',
  role: 'member'
})

// 加载项目信息
const loadProject = async () => {
  loading.value = true
  try {
    const data = await projectsApi.get(projectId.value)
    project.value = data
    projectForm.name = data.name
    projectForm.description = data.description || ''
    projectForm.status = data.status
  } catch (error) {
    ElMessage.error('加载项目信息失败')
    router.push('/admin/projects')
  } finally {
    loading.value = false
  }
}

// 加载成员列表
const loadMembers = async () => {
  loadingMembers.value = true
  try {
    const data = await projectsApi.getMembers(projectId.value)
    members.value = data.items || data
  } catch (error) {
    ElMessage.error('加载成员列表失败')
  } finally {
    loadingMembers.value = false
  }
}

// 保存项目
const saveProject = async () => {
  const valid = await formRef.value?.validate()
  if (!valid) return

  saving.value = true
  try {
    await projectsApi.update(projectId.value, projectForm)
    ElMessage.success('保存成功')
    editMode.value = false
    loadProject()
  } catch (error: any) {
    ElMessage.error(error.message || error.response?.data?.detail || '保存失败')
  } finally {
    saving.value = false
  }
}

// 成员操作
const showAddMemberDialog = () => {
  addMemberForm.userId = ''
  addMemberForm.role = 'member'
  addMemberDialogVisible.value = true
}

const addMember = async () => {
  if (!addMemberForm.userId) {
    ElMessage.warning('请输入用户ID')
    return
  }
  try {
    await projectsApi.addMember(projectId.value, {
      user_id: Number(addMemberForm.userId),
      role: addMemberForm.role
    })
    ElMessage.success('添加成员成功')
    addMemberDialogVisible.value = false
    loadMembers()
  } catch (error: any) {
    ElMessage.error(error.message || error.response?.data?.detail || '添加成员失败')
  }
}

const toggleMemberRole = async (member: any) => {
  const targetRole = member.role === 'admin' ? 'member' : 'admin'
  try {
    const actionText = targetRole === 'admin' ? '设为项目管理员' : '设为普通成员'
    await ElMessageBox.confirm(`确定要将该成员${actionText}吗？`, '提示')
    await projectsApi.updateMemberRole(projectId.value, member.user_id, targetRole)
    ElMessage.success('角色更新成功')
    loadMembers()
  } catch (error) {
    // 取消操作
  }
}

const removeMember = async (member: any) => {
  try {
    await ElMessageBox.confirm('确定要移除该成员吗？', '提示', { type: 'warning' })
    await projectsApi.removeMember(projectId.value, member.user_id)
    ElMessage.success('成员已移除')
    loadMembers()
  } catch (error: any) {
    if (error !== 'cancel') {
      ElMessage.error(error.message || error.response?.data?.detail || '移除失败')
    }
  }
}

// 查看项目文档
const viewProjectDocuments = () => {
  router.push({
    path: '/documents/list',
    query: { project_id: String(projectId.value) }
  })
}

// 项目文档列表
const projectDocuments = ref<any[]>([])
const loadingDocuments = ref(false)
const projectDocumentsPage = ref(1)
const projectDocumentsPageSize = 10
const projectDocumentsTotal = ref(0)

// 文档预览
const previewDialogVisible = ref(false)
const previewDocumentTitle = ref('')
const previewLoading = ref(false)
const previewError = ref('')
const previewBlobUrl = ref('')
const previewFileType = ref('')
const previewTextContent = ref('')

const loadProjectDocuments = async () => {
  loadingDocuments.value = true
  try {
    const response = await getDocumentList({
      project_id: projectId.value,
      page: projectDocumentsPage.value,
      page_size: projectDocumentsPageSize,
      sort_by: 'created_at',
      sort_order: 'desc'
    }) as { items: any[], total: number }
    projectDocuments.value = response.items
    projectDocumentsTotal.value = response.total
  } catch (error) {
    console.error('加载项目文档失败:', error)
    ElMessage.error('加载项目文档失败')
  } finally {
    loadingDocuments.value = false
  }
}

const resolvePreviewDisplayType = (fileType?: string, fileName?: string): string => {
  if (!fileType && !fileName) return 'unknown'
  const ext = fileName ? fileName.split('.').pop()?.toLowerCase() : ''
  const mime = fileType?.toLowerCase() || ''
  if (mime === 'application/pdf' || ext === 'pdf') return 'pdf'
  if (mime.startsWith('image/') || ['png', 'jpg', 'jpeg', 'gif', 'bmp', 'webp', 'svg'].includes(ext || '')) return 'image'
  if (mime.startsWith('text/') || ['txt', 'csv', 'json', 'xml', 'md', 'log'].includes(ext || '')) return 'text'
  if (mime.includes('word') || ['doc', 'docx'].includes(ext || '')) return 'word'
  if (['xls', 'xlsx'].includes(ext || '')) return 'unknown'
  return 'unknown'
}

const handlePreviewDocument = async (doc: any) => {
  previewDocumentTitle.value = doc.title || doc.file_name
  previewDialogVisible.value = true
  previewLoading.value = true
  previewError.value = ''
  previewBlobUrl.value = ''
  previewTextContent.value = ''

  try {
    const info = await getPreviewInfo(doc.id) as any
    if (!info?.can_preview) {
      previewError.value = '此文件类型不支持在线预览，请下载后查看'
      previewLoading.value = false
      return
    }

    const displayType = resolvePreviewDisplayType(
      info.file_type || doc.file_type,
      info.file_name || doc.file_name
    )

    if (info.preview_type === 'word' || displayType === 'word') {
      try {
        const blob = await getConvertedPreview(doc.id) as Blob
        if (previewBlobUrl.value) window.URL.revokeObjectURL(previewBlobUrl.value)
        previewBlobUrl.value = window.URL.createObjectURL(blob)
        previewFileType.value = 'pdf'
      } catch {
        previewError.value = 'Word文档预览需要服务器安装LibreOffice，请下载后查看'
      }
    } else if (displayType === 'text') {
      const blob = await getPreviewContent(doc.id) as Blob
      previewTextContent.value = await blob.text()
      previewFileType.value = 'text'
    } else if (displayType === 'pdf' || displayType === 'image') {
      const blob = await getPreviewContent(doc.id) as Blob
      if (previewBlobUrl.value) window.URL.revokeObjectURL(previewBlobUrl.value)
      previewBlobUrl.value = window.URL.createObjectURL(blob)
      previewFileType.value = displayType
    } else {
      previewError.value = '此文件类型暂不支持在线预览，请下载后查看'
    }
  } catch (error) {
    console.error('预览失败:', error)
    previewError.value = '预览加载失败'
  } finally {
    previewLoading.value = false
  }
}

const handleDownloadDocument = async (doc: any) => {
  try {
    const blob = await downloadDocument(doc.id)
    const url = window.URL.createObjectURL(blob as Blob)
    const link = document.createElement('a')
    link.href = url
    link.download = doc.file_name || doc.title
    link.click()
    window.URL.revokeObjectURL(url)
    ElMessage.success('下载成功')
  } catch (error) {
    console.error('下载失败:', error)
    ElMessage.error('下载失败')
  }
}

const handleViewDocumentDetail = (doc: any) => {
  router.push({ name: 'DocumentDetail', params: { id: doc.id } })
}

// 工具函数
const formatDate = (dateStr?: string): string => {
  if (!dateStr) return '-'
  return new Date(dateStr).toLocaleString()
}

const formatSize = (bytes: number): string => {
  if (bytes === 0) return '0 B'
  const k = 1024
  const sizes = ['B', 'KB', 'MB', 'GB', 'TB']
  const i = Math.floor(Math.log(bytes) / Math.log(k))
  return parseFloat((bytes / Math.pow(k, i)).toFixed(2)) + ' ' + sizes[i]
}

// 初始化
onMounted(() => {
  loadProject()
  loadMembers()
  loadProjectDocuments()
})
</script>

<style scoped>
.project-detail {
  padding: 20px;
}

.info-card {
  margin-bottom: 20px;
}

.card-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
}

.stats-row {
  margin-bottom: 20px;
}

.stat-card {
  text-align: center;
  padding: 20px 0;
}

.stat-card-clickable {
  cursor: pointer;
  transition: all 0.3s;
}

.stat-card-clickable:hover {
  transform: translateY(-2px);
  box-shadow: 0 4px 12px rgba(64, 158, 255, 0.3);
}

.stat-card-clickable .stat-label {
  color: #409eff;
}

.stat-value {
  font-size: 28px;
  font-weight: 600;
  color: #409eff;
}

.stat-label {
  font-size: 14px;
  color: #909399;
  margin-top: 8px;
}

.members-card {
  margin-bottom: 20px;
}

.documents-card {
  margin-bottom: 20px;
}

.pagination-wrapper {
  display: flex;
  justify-content: center;
  margin-top: 16px;
}

.preview-loading {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  min-height: 400px;
  gap: 12px;
  color: #409eff;
  font-size: 16px;
}

.preview-frame-full {
  width: 100%;
  height: calc(100vh - 120px);
  border: none;
}

.preview-image-full {
  width: 100%;
  max-height: calc(100vh - 120px);
}

.text-preview {
  background-color: #f5f7fa;
  border-radius: 4px;
  padding: 16px;
  max-height: calc(100vh - 160px);
  overflow: auto;
}

.text-content {
  margin: 0;
  font-family: 'Consolas', 'Monaco', 'Courier New', monospace;
  font-size: 13px;
  line-height: 1.6;
  white-space: pre-wrap;
  word-break: break-all;
  color: #303133;
}
</style>
