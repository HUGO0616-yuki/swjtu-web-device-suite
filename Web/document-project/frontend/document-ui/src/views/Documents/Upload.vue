<template>
  <div class="document-upload-page">
    <el-row :gutter="20">
      <!-- 左侧上传区域 -->
      <el-col :span="16">
        <el-card
          shadow="never"
          class="upload-card"
        >
          <template #header>
            <div class="card-header">
              <span>上传文档</span>
              <el-radio-group
                v-model="uploadMode"
                size="small"
                :disabled="uploading"
              >
                <el-radio-button value="single">
                  单文件
                </el-radio-button>
                <el-radio-button value="batch">
                  批量上传
                </el-radio-button>
              </el-radio-group>
            </div>
          </template>

          <el-form
            ref="formRef"
            v-loading="pageLoading"
            :model="form"
            :rules="rules"
            label-width="100px"
            class="upload-form"
          >
            <!-- 选择项目 -->
            <el-form-item
              label="所属项目"
              prop="project_id"
              required
            >
              <el-select
                v-model="form.project_id"
                placeholder="请选择项目"
                style="width: 100%"
                filterable
                :disabled="uploading"
                class="project-select"
                @change="handleProjectChange"
              >
                <el-option
                  v-for="project in myProjects"
                  :key="project.id"
                  :label="project.name"
                  :value="project.id"
                />
              </el-select>
              <div class="form-tip">
                普通用户仅显示已加入项目，超级管理员可查看全部项目
              </div>
            </el-form-item>

            <!-- 选择文件夹 -->
            <el-form-item
              label="目标文件夹"
              prop="folder_id"
              required
            >
              <div class="folder-select">
                <el-tree-select
                  v-model="form.folder_id"
                  :data="folderTreeData"
                  :props="{
                    label: 'name',
                    value: 'id',
                    children: 'children'
                  }"
                  placeholder="请选择目标文件夹"
                  style="width: 100%"
                  check-strictly
                  :render-after-expand="false"
                  :disabled="!form.project_id || uploading"
                  class="folder-tree-select"
                  @change="handleFolderChange"
                />
              </div>
              <div
                v-if="selectedFolder"
                class="form-tip"
              >
                <el-icon><InfoFilled /></el-icon>
                已选/目标/上限: {{ selectedFolder.current_total_count }} /
                {{ selectedFolder.target_count }} / {{ selectedFolder.cap_count }}
                <el-progress
                  :percentage="folderProgress"
                  :stroke-width="6"
                  :show-text="false"
                  style="width: 100px; margin-left: 8px;"
                />
              </div>
              <div
                v-else
                class="form-tip"
              >
                {{ form.project_id ? '请选择目标文件夹' : '请先选择项目' }}
              </div>
            </el-form-item>

            <!-- 文件上传区域 -->
            <el-form-item
              label="选择文件"
              required
            >
              <el-upload
                ref="uploadRef"
                class="upload-area"
                drag
                :auto-upload="false"
                :multiple="uploadMode === 'batch'"
                :limit="uploadMode === 'batch' ? 20 : 1"
                :on-change="handleFileChange"
                :on-remove="handleFileRemove"
                :on-exceed="handleExceed"
                :before-upload="beforeUpload"
                :file-list="fileList"
                accept=".pdf,.doc,.docx,.xls,.xlsx,.ppt,.pptx,.txt,.rtf,.odt,.jpg,.jpeg,.png,.gif,.bmp,.svg,.webp,.zip,.rar,.7z,.tar,.gz,.mp4,.mov,.avi,.mkv,.webm,.dwg,.dxf,.step,.stp,.igs,.iges,.json,.xml,.csv,.md"
                :disabled="uploading"
              >
                <el-icon class="el-icon--upload">
                  <UploadFilled />
                </el-icon>
                <div class="el-upload__text">
                  {{ uploadMode === 'batch' ? '将多个文件拖到此处，或' : '将文件拖到此处，或' }}<em>点击选择文件</em>
                </div>
                <template #tip>
                  <div class="el-upload__tip file-type-hint">
                    支持 PDF、Word、Excel、PPT、TXT、图片、压缩包、视频、CAD等格式
                    <span v-if="uploadMode === 'batch'">，最多20个文件</span>
                    <span class="upload-hint-detail">（超过 {{ chunkUploadThresholdText }} 自动采用分片上传）</span>
                  </div>
                </template>
              </el-upload>
            </el-form-item>

            <!-- 批量上传时显示文件列表 -->
            <el-form-item
              v-if="uploadMode === 'batch' && fileList.length > 0"
              label="待上传文件"
            >
              <div class="file-list-preview">
                <div
                  v-for="(file, index) in fileList"
                  :key="index"
                  class="file-item"
                >
                  <el-icon><Document /></el-icon>
                  <span class="file-name">{{ file.name }}</span>
                  <span class="file-size">{{ formatFileSize(file.size || 0) }}</span>
                  <el-button
                    type="danger"
                    link
                    size="small"
                    :disabled="uploading"
                    @click="removeFile(index)"
                  >
                    <el-icon><Close /></el-icon>
                  </el-button>
                </div>
              </div>
            </el-form-item>

            <!-- 文档标题（单文件模式） -->
            <el-form-item
              v-if="uploadMode === 'single'"
              label="文档标题"
              prop="title"
            >
              <el-input
                v-model="form.title"
                placeholder="请输入文档标题"
                maxlength="100"
                show-word-limit
                :disabled="uploading"
              />
            </el-form-item>

            <!-- 选择模板 -->
            <el-form-item
              label="文档模板"
              prop="template_id"
            >
              <el-select
                v-model="form.template_id"
                placeholder="请选择模板（可选）"
                style="width: 100%"
                clearable
                :disabled="!form.project_id || uploading"
                @change="handleTemplateChange"
              >
                <el-option
                  v-for="template in projectTemplates"
                  :key="template.id"
                  :label="template.name"
                  :value="template.id"
                >
                  <div class="template-option">
                    <span>{{ template.name }}</span>
                    <el-tag
                      v-if="template.is_required"
                      type="danger"
                      size="small"
                    >
                      必填
                    </el-tag>
                  </div>
                </el-option>
              </el-select>
              <div class="form-tip">
                {{ form.project_id ? '选择模板后需要填写额外的字段信息' : '请先选择项目' }}
              </div>
            </el-form-item>

            <!-- 动态表单字段 -->
            <DynamicFormFields
              v-if="form.template_id && templateFields.length > 0"
              ref="dynamicFormRef"
              v-model="form.fieldValues"
              :fields="templateFields"
              :template-name="selectedTemplate?.name"
            />

            <!-- 文档描述 -->
            <el-form-item
              label="文档描述"
              prop="description"
            >
              <el-input
                v-model="form.description"
                type="textarea"
                :rows="3"
                placeholder="请输入文档描述（选填）"
                maxlength="500"
                show-word-limit
                :disabled="uploading"
              />
            </el-form-item>

            <!-- 备份选项 -->
            <el-form-item label="备份选项">
              <el-checkbox
                v-model="form.enable_backup"
                :disabled="uploading || !hasBackupDisk"
              >
                启用自动备份
              </el-checkbox>
              <div
                v-if="!hasBackupDisk"
                class="form-tip"
              >
                <el-icon><WarningFilled /></el-icon>
                未配置备份硬盘，无法启用备份
              </div>
              <div
                v-else
                class="form-tip"
              >
                启用后，文档将同时备份到默认备份硬盘
              </div>
            </el-form-item>

            <!-- 上传进度区域 -->
            <el-form-item
              v-if="uploadResults.length > 0"
              label="上传结果"
            >
              <div class="upload-results">
                <div
                  v-for="(result, index) in uploadResults"
                  :key="index"
                  :class="['result-item', result.status]"
                >
                  <div class="result-info">
                    <el-icon
                      v-if="result.status === 'success'"
                      color="#67C23A"
                    >
                      <CircleCheckFilled />
                    </el-icon>
                    <el-icon
                      v-else-if="result.status === 'error'"
                      color="#F56C6C"
                    >
                      <CircleCloseFilled />
                    </el-icon>
                    <el-icon
                      v-else
                      color="#E6A23C"
                    >
                      <Loading />
                    </el-icon>
                    <span class="result-name">{{ result.fileName }}</span>
                  </div>
                  <div class="result-status">
                    <el-progress
                      v-if="result.status === 'uploading'"
                      :percentage="result.progress"
                      :stroke-width="4"
                      style="width: 100px;"
                    />
                    <span
                      v-else-if="result.status === 'success'"
                      class="success-text"
                    >上传成功</span>
                    <span
                      v-else
                      class="error-text"
                    >{{ result.error || '上传失败' }}</span>
                  </div>
                </div>
                <!-- 上传统计 -->
                <div
                  v-if="showUploadSummary"
                  class="upload-summary"
                >
                  <el-tag type="success">
                    成功: {{ successCount }}
                  </el-tag>
                  <el-tag
                    v-if="failCount > 0"
                    type="danger"
                  >
                    失败: {{ failCount }}
                  </el-tag>
                </div>
              </div>
            </el-form-item>

            <!-- 操作按钮 -->
            <el-form-item>
              <el-button
                type="primary"
                :loading="uploading"
                :disabled="fileList.length === 0 || !form.project_id || !form.folder_id"
                @click="handleSubmit"
              >
                <el-icon><Upload /></el-icon>
                {{ uploading ? '上传中...' : (uploadMode === 'batch' ? `上传 ${fileList.length} 个文件` : '开始上传') }}
              </el-button>
              <el-button
                :disabled="uploading"
                @click="handleReset"
              >
                重置
              </el-button>
              <el-button
                v-if="!uploading"
                @click="handleCancel"
              >
                取消
              </el-button>
            </el-form-item>
          </el-form>
        </el-card>
      </el-col>

      <!-- 右侧提示信息 -->
      <el-col :span="8">
        <el-card
          shadow="never"
          class="info-card"
        >
          <template #header>
            <span>上传须知</span>
          </template>

          <div class="info-content">
            <h4><el-icon><InfoFilled /></el-icon> 文件要求</h4>
            <ul>
              <li>
                文件大小：
                {{ maxSizeMB <= 0 ? '单文件大小不限' : `单文件最大 ${maxUploadSizeText}` }}，超过 {{ chunkUploadThresholdText }} 自动分片上传
              </li>
              <li>支持格式：PDF、Word、Excel、PPT、TXT、图片、压缩包、视频、CAD等</li>
              <li>文件名：不能包含特殊字符</li>
            </ul>

            <h4><el-icon><InfoFilled /></el-icon> 上传流程</h4>
            <ol>
              <li>选择所属项目（必须）</li>
              <li>选择目标文件夹（必须）</li>
              <li>选择要上传的文件</li>
              <li>填写文档信息（批量模式自动取文件名）</li>
              <li>选择是否启用备份</li>
              <li>点击"开始上传"按钮</li>
            </ol>

            <h4><el-icon><WarningFilled /></el-icon> 注意事项</h4>
            <ul>
              <li>必须选择有效的目标文件夹</li>
              <li>上传的文档默认为草稿状态</li>
              <li>需要提交审批后才能发布</li>
              <li>草稿状态的文档可以编辑或删除</li>
              <li>批量上传时部分失败不影响成功的文件</li>
            </ul>
          </div>
        </el-card>

        <!-- 我的上传统计 -->
        <el-card
          shadow="never"
          class="stats-card"
        >
          <template #header>
            <span>我的统计</span>
          </template>

          <div class="stats-content">
            <div class="stat-item">
              <el-icon
                :size="32"
                color="#409EFF"
              >
                <Document />
              </el-icon>
              <div class="stat-info">
                <div class="stat-label">
                  总上传数
                </div>
                <div class="stat-value">
                  {{ stats.total }}
                </div>
              </div>
            </div>
            <div class="stat-item">
              <el-icon
                :size="32"
                color="#67C23A"
              >
                <CircleCheckFilled />
              </el-icon>
              <div class="stat-info">
                <div class="stat-label">
                  已发布
                </div>
                <div class="stat-value">
                  {{ stats.published }}
                </div>
              </div>
            </div>
            <div class="stat-item">
              <el-icon
                :size="32"
                color="#E6A23C"
              >
                <Clock />
              </el-icon>
              <div class="stat-info">
                <div class="stat-label">
                  待审批
                </div>
                <div class="stat-value">
                  {{ stats.pending }}
                </div>
              </div>
            </div>
            <div class="stat-item">
              <el-icon
                :size="32"
                color="#909399"
              >
                <Edit />
              </el-icon>
              <div class="stat-info">
                <div class="stat-label">
                  草稿
                </div>
                <div class="stat-value">
                  {{ stats.draft }}
                </div>
              </div>
            </div>
          </div>
        </el-card>
      </el-col>
    </el-row>
  </div>
</template>

<script setup lang="ts">
import { ref, computed, onMounted, watch } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage, ElMessageBox, type FormInstance, type UploadFile, type UploadFiles, type UploadInstance } from 'element-plus'
import {
  Upload,
  UploadFilled,
  InfoFilled,
  WarningFilled,
  Document,
  CircleCheckFilled,
  CircleCloseFilled,
  Clock,
  Edit,
  Close,
  Loading
} from '@element-plus/icons-vue'
import {
  uploadLocalDocument,
  batchUploadDocuments,
  completeChunkUpload,
  getMyDocuments,
  initChunkUpload,
  uploadChunk
} from '@/api/document'
import projectsApi, { type Project } from '@/api/projects'
import templatesApi, { type DocumentTemplate, type TemplateField } from '@/api/templates'
import backupsApi from '@/api/backups'
import { getFolderTree, checkFolderCapacity, type Folder, type FolderCapacityResponse } from '@/api/folders'
import DynamicFormFields from '@/components/DynamicFormFields.vue'
import { useAuthStore } from '@/stores/auth'

interface UploadResult {
  fileName: string
  status: 'pending' | 'uploading' | 'success' | 'error'
  progress: number
  error?: string
  documentId?: number
}

const router = useRouter()
const authStore = useAuthStore()

// 配置
const maxSizeMB = ref(0) // 0 表示不限制上传大小
const chunkUploadThresholdMB = ref(200) // 超过200MB使用分片上传
const pageLoading = ref(false)
const defaultChunkSizeBytes = 1024 * 1024

// 上传模式
const uploadMode = ref<'single' | 'batch'>('single')

// 表单
const formRef = ref<FormInstance>()
const uploadRef = ref<UploadInstance>()
const dynamicFormRef = ref<InstanceType<typeof DynamicFormFields>>()

const form = ref({
  title: '',
  project_id: null as number | null,
  folder_id: null as number | null,
  template_id: null as number | null,
  description: '',
  fieldValues: {} as Record<number, string>,
  enable_backup: false
})

// 表单验证规则
const rules = {
  title: [
    { required: true, message: '请输入文档标题', trigger: 'blur' },
    { min: 2, max: 100, message: '标题长度在 2 到 100 个字符', trigger: 'blur' }
  ],
  project_id: [
    { required: true, message: '请选择所属项目', trigger: 'change' }
  ],
  folder_id: [
    { required: true, message: '请选择目标文件夹', trigger: 'change' }
  ]
}

// 文件列表
const fileList = ref<UploadFile[]>([])

// 上传状态
const uploading = ref(false)
const uploadResults = ref<UploadResult[]>([])

// 我的项目列表
const myProjects = ref<Project[]>([])

// 文件夹数据
const folderTreeData = ref<Folder[]>([])
const selectedFolder = ref<FolderCapacityResponse | null>(null)

// 备份硬盘状态
const hasBackupDisk = ref(false)

// 项目模板列表
const projectTemplates = ref<DocumentTemplate[]>([])
const templateFields = ref<TemplateField[]>([])
const selectedTemplate = ref<DocumentTemplate | null>(null)

// 我的统计
const stats = ref({
  total: 0,
  published: 0,
  pending: 0,
  draft: 0
})

// 计算属性
const folderProgress = computed(() => {
  if (!selectedFolder.value) return 0
  return Math.min(100, Math.round((selectedFolder.value.current_total_count / selectedFolder.value.target_count) * 100))
})

const successCount = computed(() => uploadResults.value.filter(r => r.status === 'success').length)
const failCount = computed(() => uploadResults.value.filter(r => r.status === 'error').length)
const showUploadSummary = computed(() => {
  return uploadResults.value.length > 0 && uploadResults.value.every(r => r.status !== 'uploading' && r.status !== 'pending')
})
const maxUploadSizeText = computed(() => {
  if (maxSizeMB.value <= 0) return '不限'
  return maxSizeMB.value >= 1024 ? `${(maxSizeMB.value / 1024).toFixed(0)}GB` : `${maxSizeMB.value}MB`
})
const chunkUploadThresholdText = computed(() => {
  return chunkUploadThresholdMB.value >= 1024 ? `${(chunkUploadThresholdMB.value / 1024).toFixed(0)}GB` : `${chunkUploadThresholdMB.value}MB`
})

/**
 * 加载我的项目列表
 */
const loadMyProjects = async () => {
  try {
    const data = await projectsApi.list({ page_size: 100 })
    const items = data.items || []
    myProjects.value = authStore.isSuperAdminOrHigher()
      ? items
      : items.filter((project: Project) => project.is_member)
  } catch (error) {
    console.error('加载项目列表失败:', error)
  }
}

/**
 * 项目改变时加载文件夹和模板
 */
const handleProjectChange = async () => {
  form.value.folder_id = null
  form.value.template_id = null
  selectedFolder.value = null
  templateFields.value = []
  selectedTemplate.value = null
  folderTreeData.value = []

  if (!form.value.project_id) {
    projectTemplates.value = []
    return
  }

  try {
    // 并行加载文件夹树和模板
    const [folderData, templateData] = await Promise.all([
      getFolderTree(form.value.project_id),
      templatesApi.list({ project_id: form.value.project_id, page_size: 100 })
    ])
    folderTreeData.value = folderData.folders || []
    projectTemplates.value = templateData.items || []
  } catch (error) {
    console.error('加载项目数据失败:', error)
    folderTreeData.value = []
    projectTemplates.value = []
  }
}

/**
 * 文件夹改变时检查容量
 */
const handleFolderChange = async (folderId: number) => {
  if (!folderId) {
    selectedFolder.value = null
    return
  }

  try {
    selectedFolder.value = await checkFolderCapacity(folderId)
  } catch (error) {
    console.error('检查文件夹容量失败:', error)
    selectedFolder.value = null
  }
}

/**
 * 模板改变时加载模板字段
 */
const handleTemplateChange = async () => {
  form.value.fieldValues = {}
  templateFields.value = []

  if (!form.value.template_id) {
    selectedTemplate.value = null
    return
  }

  try {
    const data = await templatesApi.get(form.value.template_id)
    selectedTemplate.value = data
    templateFields.value = data.fields || []
  } catch (error) {
    console.error('加载模板字段失败:', error)
    selectedTemplate.value = null
    templateFields.value = []
  }
}

/**
 * 加载我的统计
 */
const loadMyStats = async () => {
  try {
    const response: any = await getMyDocuments({ page: 1, page_size: 1 })
    const total = response.total || 0

    const [draftRes, pendingRes, publishedRes] = await Promise.all([
      getMyDocuments({ status: 'draft', page: 1, page_size: 1 }),
      getMyDocuments({ status: 'pending_approval', page: 1, page_size: 1 }),
      getMyDocuments({ status: 'approved', page: 1, page_size: 1 })
    ])

    stats.value = {
      total,
      draft: draftRes.total || 0,
      pending: pendingRes.total || 0,
      published: publishedRes.total || 0
    }
  } catch (error) {
    console.error('加载统计失败:', error)
  }
}

/**
 * 文件选择事件
 */
const handleFileChange = (file: UploadFile, files: UploadFiles) => {
  fileList.value = files

  // 单文件模式下自动填充标题
  if (uploadMode.value === 'single' && !form.value.title && file.name) {
    const fileName = file.name
    const title = fileName.substring(0, fileName.lastIndexOf('.'))
    form.value.title = title
  }
}

/**
 * 文件移除事件
 */
const handleFileRemove = (file: UploadFile, files: UploadFiles) => {
  fileList.value = files
}

/**
 * 手动移除文件
 */
const removeFile = (index: number) => {
  fileList.value.splice(index, 1)
}

/**
 * 超出文件数量限制
 */
const handleExceed = () => {
  const limit = uploadMode.value === 'batch' ? 20 : 1
  ElMessage.warning(`最多只能上传 ${limit} 个文件`)
}

/**
 * 上传前校验
 */
const beforeUpload = (file: File) => {
  if (maxSizeMB.value <= 0) {
    return true
  }

  const maxSize = maxSizeMB.value * 1024 * 1024

  if (file.size > maxSize) {
    ElMessage.error(`文件 ${file.name} 大小不能超过 ${maxSizeMB.value}MB`)
    return false
  }

  return true
}

const shouldUseChunkUpload = (file: File) => {
  return file.size > chunkUploadThresholdMB.value * 1024 * 1024
}

/**
 * 格式化文件大小
 */
const formatFileSize = (bytes: number): string => {
  if (bytes === 0) return '0 B'
  const k = 1024
  const sizes = ['B', 'KB', 'MB', 'GB']
  const i = Math.floor(Math.log(bytes) / Math.log(k))
  return parseFloat((bytes / Math.pow(k, i)).toFixed(2)) + ' ' + sizes[i]
}

const buildSingleUploadFormData = (file: File, title: string) => {
  const formData = new FormData()
  formData.append('file', file)
  formData.append('title', title)
  formData.append('project_id', form.value.project_id!.toString())
  formData.append('folder_id', form.value.folder_id!.toString())

  if (form.value.template_id) {
    formData.append('template_id', form.value.template_id.toString())
  }
  if (form.value.description) {
    formData.append('description', form.value.description)
  }
  if (Object.keys(form.value.fieldValues).length > 0) {
    formData.append('field_values', JSON.stringify(form.value.fieldValues))
  }
  if (form.value.enable_backup) {
    formData.append('enable_backup', 'true')
  }

  return formData
}

const uploadFileDirect = async (file: File, title: string) => {
  return uploadLocalDocument(buildSingleUploadFormData(file, title))
}

const uploadFileInChunks = async (
  file: File,
  title: string,
  onProgress?: (progress: number) => void
) => {
  const totalChunks = Math.max(1, Math.ceil(file.size / defaultChunkSizeBytes))
  const initResponse = await initChunkUpload({
    title,
    project_id: form.value.project_id!,
    folder_id: form.value.folder_id!,
    filename: file.name,
    content_type: file.type,
    file_size: file.size,
    total_chunks: totalChunks,
    template_id: form.value.template_id || undefined,
    description: form.value.description || undefined,
    field_values: Object.keys(form.value.fieldValues).length > 0 ? form.value.fieldValues : undefined,
    enable_backup: form.value.enable_backup
  })

  for (let chunkIndex = 0; chunkIndex < totalChunks; chunkIndex += 1) {
    const start = chunkIndex * defaultChunkSizeBytes
    const end = Math.min(file.size, start + defaultChunkSizeBytes)
    const chunk = file.slice(start, end)

    await uploadChunk({
      upload_id: initResponse.upload_id,
      chunk_index: chunkIndex,
      chunk
    })

    const progress = Math.round(((chunkIndex + 1) / totalChunks) * 95)
    onProgress?.(progress)
  }

  const completeResponse = await completeChunkUpload(initResponse.upload_id)
  onProgress?.(100)
  return completeResponse
}

/**
 * 提交上传
 */
const handleSubmit = async () => {
  const formEl = formRef.value
  if (!formEl) return

  // 单文件模式验证
  if (uploadMode.value === 'single') {
    const valid = await formEl.validate().catch(() => false)
    if (!valid) return
  }

  if (fileList.value.length === 0) {
    ElMessage.warning('请选择要上传的文件')
    return
  }

  if (!form.value.project_id) {
    ElMessage.warning('请选择所属项目')
    return
  }

  if (!form.value.folder_id) {
    ElMessage.warning('请选择目标文件夹')
    return
  }

  // 检查文件夹容量
  if (selectedFolder.value && selectedFolder.value.is_at_capacity) {
    ElMessage.warning('目标文件夹已达到容量上限')
    return
  }

  // 验证动态表单字段
  if (dynamicFormRef.value && !dynamicFormRef.value.validate()) {
    ElMessage.warning('请填写所有必填字段')
    return
  }

  uploading.value = true
  uploadResults.value = fileList.value.map(f => ({
    fileName: f.name,
    status: 'pending',
    progress: 0
  }))

  try {
    if (uploadMode.value === 'single') {
      // 单文件上传
      await uploadSingleFile()
    } else {
      // 批量上传
      await uploadBatchFiles()
    }
  } catch (error: any) {
    console.error('上传失败:', error)
    ElMessage.error(error.message || '上传失败')
  } finally {
    uploading.value = false
  }
}

/**
 * 单文件上传
 */
const uploadSingleFile = async () => {
  const file = fileList.value[0]
  if (!file || !file.raw) return

  uploadResults.value[0].status = 'uploading'
  uploadResults.value[0].progress = 10

  try {
    if (shouldUseChunkUpload(file.raw)) {
      await uploadFileInChunks(file.raw, form.value.title, (progress) => {
        uploadResults.value[0].progress = progress
      })
    } else {
      uploadResults.value[0].progress = 50
      await uploadFileDirect(file.raw, form.value.title)
    }

    uploadResults.value[0].progress = 100
    uploadResults.value[0].status = 'success'

    ElMessage.success('文档上传成功！')

    setTimeout(() => {
      showSuccessDialog()
    }, 500)
  } catch (error: any) {
    uploadResults.value[0].status = 'error'
    uploadResults.value[0].error = error.message || '上传失败'
    throw error
  }
}

/**
 * 批量上传
 */
const uploadBatchFiles = async () => {
  const files = fileList.value.filter(f => f.raw).map(f => f.raw as File)
  const hasLargeFiles = files.some((file) => shouldUseChunkUpload(file))

  // 更新所有状态为上传中
  uploadResults.value.forEach(r => r.status = 'uploading')

  try {
    if (hasLargeFiles) {
      for (const [index, file] of files.entries()) {
        const title = file.name.includes('.') ? file.name.slice(0, file.name.lastIndexOf('.')) : file.name
        try {
          uploadResults.value[index].progress = 10
          const response = shouldUseChunkUpload(file)
            ? await uploadFileInChunks(file, title, (progress) => {
              uploadResults.value[index].progress = progress
            })
            : await uploadFileDirect(file, title)

          uploadResults.value[index].progress = 100
          uploadResults.value[index].status = 'success'
          uploadResults.value[index].documentId = response?.id
        } catch (error: any) {
          uploadResults.value[index].status = 'error'
          uploadResults.value[index].error = error.message || '上传失败'
        }
      }

      if (successCount.value === fileList.value.length) {
        ElMessage.success(`全部 ${successCount.value} 个文件上传成功！`)
      } else if (successCount.value > 0) {
        ElMessage.warning(`成功上传 ${successCount.value} 个文件，${failCount.value} 个失败`)
      } else {
        ElMessage.error('所有文件上传失败')
      }

      loadMyStats()
      return
    }

    // 准备基础数据
    const baseData = {
      project_id: form.value.project_id!,
      folder_id: form.value.folder_id!,
      template_id: form.value.template_id || undefined,
      description: form.value.description || undefined,
      field_values: Object.keys(form.value.fieldValues).length > 0 ? form.value.fieldValues : undefined,
      enable_backup: form.value.enable_backup
    }

    // 模拟进度更新
    const progressInterval = setInterval(() => {
      uploadResults.value.forEach(r => {
        if (r.status === 'uploading' && r.progress < 90) {
          r.progress += 5
        }
      })
    }, 500)

    // 调用批量上传API
    const response = await batchUploadDocuments(files, baseData)

    clearInterval(progressInterval)

    // 更新结果
    if (response.results) {
      response.results.forEach((result: any, index: number) => {
        if (uploadResults.value[index]) {
          uploadResults.value[index].progress = 100
          uploadResults.value[index].status = result.success ? 'success' : 'error'
          uploadResults.value[index].error = result.error
          uploadResults.value[index].documentId = result.document_id
        }
      })
    }

    // 显示结果摘要
    if (successCount.value === fileList.value.length) {
      ElMessage.success(`全部 ${successCount.value} 个文件上传成功！`)
    } else if (successCount.value > 0) {
      ElMessage.warning(`成功上传 ${successCount.value} 个文件，${failCount.value} 个失败`)
    } else {
      ElMessage.error('所有文件上传失败')
    }

    // 更新统计
    loadMyStats()
  } catch (error: any) {
    // 标记所有为失败
    uploadResults.value.forEach(r => {
      if (r.status === 'uploading') {
        r.status = 'error'
        r.error = error.message || '上传失败'
      }
    })
    throw error
  }
}

/**
 * 显示成功对话框
 */
const showSuccessDialog = () => {
  ElMessageBox.confirm(
    '文档上传成功，是否继续上传？',
    '提示',
    {
      confirmButtonText: '继续上传',
      cancelButtonText: '返回我的文档',
      type: 'success'
    }
  ).then(() => {
    handleReset()
  }).catch(() => {
    router.push('/documents/my')
  })
}

/**
 * 重置表单
 */
const handleReset = () => {
  formRef.value?.resetFields()
  uploadRef.value?.clearFiles()
  fileList.value = []
  uploadResults.value = []
  form.value = {
    title: '',
    project_id: null,
    folder_id: null,
    template_id: null,
    description: '',
    fieldValues: {},
    enable_backup: false
  }
  folderTreeData.value = []
  selectedFolder.value = null
  templateFields.value = []
  selectedTemplate.value = null
  projectTemplates.value = []
}

/**
 * 取消上传
 */
const handleCancel = () => {
  router.back()
}

// 监听上传模式变化
watch(uploadMode, () => {
  fileList.value = []
  uploadResults.value = []
  form.value.title = ''
})

// 初始化
const loadBackupAvailability = async () => {
  try {
    const data = await backupsApi.getAvailability()
    hasBackupDisk.value = !!data.available
    if (!hasBackupDisk.value) {
      form.value.enable_backup = false
    }
  } catch (error) {
    console.error('加载备份状态失败:', error)
    hasBackupDisk.value = false
    form.value.enable_backup = false
  }
}

onMounted(() => {
  loadMyProjects()
  loadMyStats()
  loadBackupAvailability()
})
</script>

<style scoped>
.document-upload-page {
  padding: 20px;
}

.upload-card,
.info-card,
.stats-card {
  margin-bottom: 20px;
}

.card-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
}

.upload-area {
  width: 100%;
}

.el-icon--upload {
  font-size: 67px;
  color: #409EFF;
  margin-bottom: 16px;
}

.el-upload__text {
  font-size: 14px;
  color: #606266;
}

.el-upload__text em {
  color: #409EFF;
  font-style: normal;
}

.el-upload__tip {
  margin-top: 8px;
  font-size: 12px;
  color: #909399;
}

.form-tip {
  font-size: 12px;
  color: #909399;
  margin-top: 4px;
  display: flex;
  align-items: center;
  gap: 4px;
}

.folder-select {
  width: 100%;
}

.upload-form :deep(input[type="file"]) {
  display: block !important;
  width: 1px !important;
  height: 1px !important;
  opacity: 0 !important;
}

.file-list-preview {
  width: 100%;
  max-height: 200px;
  overflow-y: auto;
  border: 1px solid #e4e7ed;
  border-radius: 4px;
  padding: 8px;
}

.file-item {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 6px 8px;
  border-radius: 4px;
  margin-bottom: 4px;
}

.file-item:hover {
  background-color: #f5f7fa;
}

.file-item:last-child {
  margin-bottom: 0;
}

.file-name {
  flex: 1;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.file-size {
  color: #909399;
  font-size: 12px;
}

.upload-results {
  width: 100%;
  border: 1px solid #e4e7ed;
  border-radius: 4px;
  padding: 8px;
}

.result-item {
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding: 8px;
  border-radius: 4px;
  margin-bottom: 4px;
  background-color: #f5f7fa;
}

.result-item:last-child {
  margin-bottom: 0;
}

.result-item.success {
  background-color: #f0f9eb;
}

.result-item.error {
  background-color: #fef0f0;
}

.result-info {
  display: flex;
  align-items: center;
  gap: 8px;
  flex: 1;
  overflow: hidden;
}

.result-name {
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.result-status {
  flex-shrink: 0;
}

.success-text {
  color: #67c23a;
  font-size: 12px;
}

.error-text {
  color: #f56c6c;
  font-size: 12px;
}

.upload-summary {
  display: flex;
  gap: 8px;
  padding: 8px;
  margin-top: 8px;
  border-top: 1px solid #e4e7ed;
}

.template-option {
  display: flex;
  justify-content: space-between;
  align-items: center;
}

.info-content h4 {
  font-size: 16px;
  font-weight: 600;
  margin: 16px 0 12px 0;
  display: flex;
  align-items: center;
  gap: 6px;
}

.info-content h4:first-child {
  margin-top: 0;
}

.info-content ul,
.info-content ol {
  margin: 0;
  padding-left: 20px;
  color: #606266;
  font-size: 14px;
}

.info-content li {
  margin-bottom: 6px;
  line-height: 1.6;
}

.stats-content {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 16px;
}

.stat-item {
  display: flex;
  align-items: center;
  gap: 12px;
  padding: 12px;
  background-color: #f5f7fa;
  border-radius: 4px;
}

.stat-info {
  flex: 1;
}

.stat-label {
  font-size: 12px;
  color: #909399;
  margin-bottom: 4px;
}

.stat-value {
  font-size: 20px;
  font-weight: 600;
  color: #303133;
}
</style>
