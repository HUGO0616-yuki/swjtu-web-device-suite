<template>
  <div class="document-list-page">
    <el-row :gutter="20">
      <!-- 左侧项目/分类树 -->
      <el-col :span="5">
        <el-card
          shadow="never"
          class="category-card"
        >
          <template #header>
            <div class="card-header">
              <span>项目列表</span>
              <el-icon
                class="refresh-icon"
                @click="refreshProjects"
              >
                <Refresh />
              </el-icon>
            </div>
          </template>

          <el-tree
            ref="projectTreeRef"
            :data="projectTree"
            :props="treeProps"
            :highlight-current="true"
            node-key="id"
            class="category-tree"
            default-expand-all
            @node-click="handleProjectClick"
          >
            <template #default="{ node, data }">
              <div class="tree-node">
                <el-icon><Folder /></el-icon>
                <span class="node-label">{{ node.label }}</span>
                <span class="node-count">({{ data.document_count || 0 }})</span>
              </div>
            </template>
          </el-tree>
        </el-card>
      </el-col>

      <!-- 右侧文档列表 -->
      <el-col :span="19">
        <el-card
          shadow="never"
          class="list-card"
        >
          <!-- 搜索和筛选 -->
          <div class="filter-bar">
            <el-input
              v-model="searchKeyword"
              placeholder="搜索文档名称、描述..."
              clearable
              class="search-input"
              @clear="handleSearch"
              @keyup.enter="handleSearch"
            >
              <template #prefix>
                <el-icon><Search /></el-icon>
              </template>
            </el-input>

            <el-select
              v-model="statusFilter"
              placeholder="文档状态"
              clearable
              class="status-select"
              @change="handleSearch"
            >
              <el-option label="全部状态" value="" />
              <el-option label="已审批" value="approved" />
              <el-option label="待审批" value="pending_approval" />
              <el-option label="已驳回" value="rejected" />
              <el-option label="草稿" value="draft" />
            </el-select>

            <el-select
              v-model="fileTypeFilter"
              placeholder="文件类型"
              clearable
              class="type-select"
              @change="handleSearch"
            >
              <el-option label="全部类型" value="" />
              <el-option label="PDF" value="pdf" />
              <el-option label="Word" value="doc" />
              <el-option label="Excel" value="xls" />
              <el-option label="PPT" value="ppt" />
              <el-option label="图片" value="img" />
              <el-option label="视频" value="video" />
              <el-option label="CAD" value="cad" />
              <el-option label="压缩包" value="zip" />
            </el-select>

            <el-date-picker
              v-model="dateRange"
              type="daterange"
              range-separator="至"
              start-placeholder="开始日期"
              end-placeholder="结束日期"
              value-format="YYYY-MM-DD"
              class="date-range"
              @change="handleSearch"
            />

            <el-select
              v-model="sortBy"
              placeholder="排序"
              class="sort-select"
              @change="handleSearch"
            >
              <el-option label="最新上传" value="created_at" />
              <el-option label="文件名" value="title" />
              <el-option label="文件大小" value="file_size" />
              <el-option label="下载次数" value="download_count" />
            </el-select>

            <el-button
              type="primary"
              @click="handleSearch"
            >
              <el-icon><Search /></el-icon>
              搜索
            </el-button>
          </div>

          <!-- 批量操作栏 -->
          <div
            v-if="selectedDocs.length > 0"
            class="batch-bar"
          >
            <span class="batch-info">已选择 {{ selectedDocs.length }} 个文档</span>
            <el-button
              type="primary"
              size="small"
              :loading="batchDownloading"
              @click="handleBatchDownload"
            >
              <el-icon><Download /></el-icon>
              批量下载
            </el-button>
            <el-button
              size="small"
              @click="clearSelection"
            >
              取消选择
            </el-button>
          </div>

          <!-- 当前选中项目 -->
          <div
            v-if="selectedProject"
            class="selected-project-info"
          >
            <el-tag
              type="info"
              closable
              @close="clearProjectFilter"
            >
              当前项目: {{ selectedProject.name }}
            </el-tag>
            <span class="project-desc">{{ selectedProject.description }}</span>
          </div>

          <!-- 文档列表 -->
          <div
            v-loading="loading"
            class="document-list"
          >
            <el-row :gutter="20">
              <el-col
                v-for="doc in documents"
                :key="doc.id"
                :span="8"
                class="document-col"
              >
                <el-card
                  shadow="hover"
                  class="document-card document-item"
                  @click="handleDocumentClick(doc)"
                >
                  <div class="document-header">
                    <div class="header-left">
                      <el-checkbox
                        :model-value="isDocSelected(doc.id)"
                        @change="(val: boolean) => toggleDocSelect(doc, val)"
                        @click.stop
                      />
                      <el-icon
                        :size="40"
                        :color="getFileIcon(doc.filename || doc.file_name).color"
                      >
                        <component :is="getFileIcon(doc.filename || doc.file_name).icon === 'Picture' ? Picture : getFileIcon(doc.filename || doc.file_name).icon === 'Grid' ? Grid : getFileIcon(doc.filename || doc.file_name).icon === 'VideoPlay' ? VideoPlay : getFileIcon(doc.filename || doc.file_name).icon === 'Headset' ? Headset : getFileIcon(doc.filename || doc.file_name).icon === 'Files' ? Files : getFileIcon(doc.filename || doc.file_name).icon === 'DataBoard' ? DataBoard : getFileIcon(doc.filename || doc.file_name).icon === 'Notebook' ? Notebook : Document" />
                      </el-icon>
                    </div>
                    <el-tag
                      v-if="doc.status === 'approved'"
                      type="success"
                      size="small"
                    >
                      已审批
                    </el-tag>
                    <el-tag
                      v-else-if="doc.status === 'pending_approval'"
                      type="warning"
                      size="small"
                    >
                      待审批
                    </el-tag>
                    <el-tag
                      v-else-if="doc.status === 'rejected'"
                      type="danger"
                      size="small"
                    >
                      已驳回
                    </el-tag>
                    <el-tag
                      v-else-if="doc.status === 'draft'"
                      type="info"
                      size="small"
                    >
                      草稿
                    </el-tag>
                    <el-tag
                      v-if="doc.is_backed_up"
                      type="success"
                      size="small"
                      effect="plain"
                    >
                      已备份
                    </el-tag>
                  </div>

                  <div class="document-info">
                    <h3
                      class="document-title"
                      :title="doc.title"
                    >
                      {{ doc.title }}
                    </h3>
                    <p class="document-description">
                      {{ doc.description || '暂无描述' }}
                    </p>

                    <div class="document-meta">
                      <div class="meta-item">
                        <el-icon><Folder /></el-icon>
                        <span>{{ doc.project_name || '未分配项目' }}</span>
                      </div>
                      <div class="meta-item">
                        <el-icon><User /></el-icon>
                        <span>{{ doc.uploader_name || '未知' }}</span>
                      </div>
                      <div class="meta-item">
                        <el-icon><Calendar /></el-icon>
                        <span>{{ formatDate(doc.upload_time) }}</span>
                      </div>
                      <div class="meta-item">
                        <el-icon><DocumentCopy /></el-icon>
                        <span>{{ doc.is_backed_up ? `已备份${doc.backup_disk_name ? ` · ${doc.backup_disk_name}` : ''}` : '未备份' }}</span>
                      </div>
                    </div>
                  </div>

                  <div class="document-actions">
                    <el-button
                      type="primary"
                      size="small"
                      @click.stop="handleDownload(doc)"
                    >
                      <el-icon><Download /></el-icon>
                      下载
                    </el-button>
                    <el-button
                      size="small"
                      @click.stop="handleViewDetail(doc)"
                    >
                      <el-icon><View /></el-icon>
                      详情
                    </el-button>
                    <el-button
                      v-if="canManualBackup"
                      size="small"
                      @click.stop="showBackupDialog(doc)"
                    >
                      <el-icon><DocumentCopy /></el-icon>
                      备份
                    </el-button>
                  </div>
                </el-card>
              </el-col>
            </el-row>

            <!-- 空状态 -->
            <el-empty
              v-if="!loading && (documents?.length ?? 0) === 0"
              description="暂无文档"
            />

            <!-- 分页 -->
            <div
              v-if="total > 0"
              class="pagination-wrapper"
            >
              <el-pagination
                v-model:current-page="currentPage"
                v-model:page-size="pageSize"
                :page-sizes="[12, 24, 48, 96]"
                :total="total"
                layout="total, sizes, prev, pager, next, jumper"
                @size-change="handleSizeChange"
                @current-change="handlePageChange"
              />
            </div>
          </div>
        </el-card>
      </el-col>
    </el-row>

    <el-dialog
      v-model="backupDialogVisible"
      title="手动备份文档"
      width="520px"
    >
      <el-form
        label-width="100px"
        class="backup-form"
      >
        <el-form-item label="文档">
          <span>{{ backupTargetDocument?.title || '-' }}</span>
        </el-form-item>
        <el-form-item label="目标备份盘">
          <el-select
            v-model="backupForm.diskId"
            class="backup-disk-select"
            placeholder="请选择备份盘"
            :loading="loadingBackupDisks"
          >
            <el-option
              v-for="disk in activeBackupDisks"
              :key="disk.id"
              :label="`${disk.name} (${disk.mount_path})`"
              :value="disk.id"
            />
          </el-select>
        </el-form-item>
      </el-form>

      <template #footer>
        <el-button @click="backupDialogVisible = false">
          取消
        </el-button>
        <el-button
          type="primary"
          :loading="backupSubmitting"
          @click="handleConfirmBackup"
        >
          确认备份
        </el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { ref, onMounted, computed } from 'vue'
import { useRouter, useRoute } from 'vue-router'
import { ElMessage, ElMessageBox } from 'element-plus'
import {
  Refresh,
  Folder,
  Document,
  DocumentCopy,
  Search,
  User,
  Calendar,
  Download,
  View,
  Picture,
  Grid,
  VideoPlay,
  Headset,
  Files,
  DataBoard,
  Notebook
} from '@element-plus/icons-vue'
import { getDocumentList, downloadDocument, batchDownloadDocuments } from '@/api/document'
import backupsApi, { type BackupDisk } from '@/api/backups'
import projectsApi, { type Project } from '@/api/projects'
import { useAuthStore } from '@/stores/auth'
import { getFileIcon } from '@/utils/fileIcons'

const router = useRouter()
const route = useRoute()
const authStore = useAuthStore()

// 项目树数据
const projectTree = ref<Project[]>([])
const treeProps = {
  children: 'children',
  label: 'name'
}
const projectTreeRef = ref()

// 文档列表数据
const documents = ref<any[]>([])
const loading = ref(false)
const currentPage = ref(1)
const pageSize = ref(12)
const total = ref(0)

// 搜索关键词
const searchKeyword = ref('')

// 状态过滤
const statusFilter = ref('')

// 文件类型过滤
const fileTypeFilter = ref('')

// 日期范围
const dateRange = ref<string[]>([])

// 排序
const sortBy = ref('created_at')

// 批量选择
const selectedDocs = ref<any[]>([])
const batchDownloading = ref(false)

// 当前选中的项目
const selectedProjectId = ref<number | null>(null)
const selectedProject = ref<Project | null>(null)
const backupDialogVisible = ref(false)
const backupSubmitting = ref(false)
const loadingBackupDisks = ref(false)
const backupDisks = ref<BackupDisk[]>([])
const backupTargetDocument = ref<any | null>(null)
const backupForm = ref({
  diskId: null as number | null
})
const canManualBackup = computed(() => authStore.isSuperAdminOrHigher())
const activeBackupDisks = computed(() => backupDisks.value.filter((disk) => disk.is_active))

const extractErrorMessage = (error: unknown, fallback: string) => {
  const payload = (error as any)?.response?.data
  if (payload?.error?.message) return payload.error.message as string
  if (payload?.message) return payload.message as string
  if (payload?.detail) return payload.detail as string
  if (typeof (error as any)?.message === 'string' && (error as any).message) {
    return (error as any).message as string
  }
  return fallback
}

const loadBackupDisks = async () => {
  if (!canManualBackup.value) {
    backupDisks.value = []
    return
  }

  loadingBackupDisks.value = true
  try {
    const data = await backupsApi.listDisks()
    backupDisks.value = data.items || []
  } catch (error) {
    console.error('加载备份盘失败:', error)
    ElMessage.error('加载备份盘失败')
    backupDisks.value = []
  } finally {
    loadingBackupDisks.value = false
  }
}

/**
 * 加载可访问的项目
 */
const loadAccessibleProjects = async () => {
  try {
    const data = await projectsApi.list({ page_size: 100 })
    projectTree.value = canManualBackup.value
      ? data.items
      : data.items.filter((p: Project) => p.is_member)
  } catch (error) {
    console.error('加载项目列表失败:', error)
    ElMessage.error('加载项目列表失败')
  }
}

/**
 * 刷新项目列表
 */
const refreshProjects = () => {
  loadAccessibleProjects()
}

/**
 * 项目点击事件
 */
const handleProjectClick = (data: Project) => {
  selectedProjectId.value = data.id
  selectedProject.value = data
  currentPage.value = 1
  loadDocuments()
}

/**
 * 清除项目过滤
 */
const clearProjectFilter = () => {
  selectedProjectId.value = null
  selectedProject.value = null
  currentPage.value = 1
  loadDocuments()
}

/**
 * 加载文档列表
 */
const loadDocuments = async () => {
  loading.value = true
  try {
    const params: any = {
      page: currentPage.value,
      page_size: pageSize.value,
      sort_by: sortBy.value,
      sort_order: 'desc'
    }

    if (selectedProjectId.value) {
      params.project_id = selectedProjectId.value
    }

    if (searchKeyword.value) {
      params.keyword = searchKeyword.value
    }

    if (statusFilter.value) {
      params.status = statusFilter.value
    }

    if (fileTypeFilter.value) {
      params.file_type = fileTypeFilter.value
    }

    if (dateRange.value && dateRange.value.length === 2) {
      params.date_from = dateRange.value[0]
      params.date_to = dateRange.value[1]
    }

    const response = await getDocumentList(params) as { items: any[], total: number }
    documents.value = response.items
    total.value = response.total
  } catch (error) {
    console.error('加载文档失败:', error)
    ElMessage.error('加载文档失败')
  } finally {
    loading.value = false
  }
}

/**
 * 搜索
 */
const handleSearch = () => {
  currentPage.value = 1
  loadDocuments()
}

/**
 * 分页大小改变
 */
const handleSizeChange = (size: number) => {
  pageSize.value = size
  currentPage.value = 1
  loadDocuments()
}

/**
 * 页码改变
 */
const handlePageChange = (page: number) => {
  currentPage.value = page
  loadDocuments()
}

/**
 * 文档卡片点击
 */
const handleDocumentClick = (doc: any) => {
  handleViewDetail(doc)
}

/**
 * 查看详情
 */
const handleViewDetail = (doc: any) => {
  router.push({
    name: 'DocumentDetail',
    params: { id: doc.id }
  })
}

/**
 * 下载文档
 */
const handleDownload = async (doc: any) => {
  try {
    const blob = await downloadDocument(doc.id)

    const url = window.URL.createObjectURL(blob as Blob)
    const link = document.createElement('a')
    link.href = url
    link.download = doc.filename || doc.title
    link.click()
    window.URL.revokeObjectURL(url)

    ElMessage.success('下载成功')
  } catch (error) {
    console.error('下载失败:', error)
    ElMessage.error('下载失败')
  }
}

const showBackupDialog = async (doc: any) => {
  backupTargetDocument.value = doc
  await loadBackupDisks()
  if (!activeBackupDisks.value.length) {
    ElMessage.warning('当前没有可用的备份盘')
    return
  }

  backupForm.value.diskId =
    activeBackupDisks.value.find((disk) => disk.is_default)?.id || activeBackupDisks.value[0]?.id || null
  backupDialogVisible.value = true
}

const handleConfirmBackup = async () => {
  if (!backupTargetDocument.value) return
  if (!backupForm.value.diskId) {
    ElMessage.warning('请选择备份盘')
    return
  }

  backupSubmitting.value = true
  try {
    await backupsApi.backupDocument(backupTargetDocument.value.id, backupForm.value.diskId)
    ElMessage.success('文档备份成功')
    backupDialogVisible.value = false
    backupTargetDocument.value = null
    await loadDocuments()
  } catch (error) {
    console.error('文档备份失败:', error)
    ElMessage.error(extractErrorMessage(error, '文档备份失败'))
  } finally {
    backupSubmitting.value = false
  }
}

/**
 * 批量选择
 */
const isDocSelected = (id: number) => selectedDocs.value.some(d => d.id === id)

const toggleDocSelect = (doc: any, val: boolean) => {
  if (val) {
    if (!isDocSelected(doc.id)) selectedDocs.value.push(doc)
  } else {
    selectedDocs.value = selectedDocs.value.filter(d => d.id !== doc.id)
  }
}

const clearSelection = () => {
  selectedDocs.value = []
}

/**
 * 批量下载
 */
const handleBatchDownload = async () => {
  if (selectedDocs.value.length === 0) {
    ElMessage.warning('请先选择文档')
    return
  }

  try {
    batchDownloading.value = true
    const ids = selectedDocs.value.map(d => d.id)
    const blob = await batchDownloadDocuments(ids)

    const url = window.URL.createObjectURL(blob as Blob)
    const link = document.createElement('a')
    link.href = url
    link.download = `documents_batch_${Date.now()}.zip`
    link.click()
    window.URL.revokeObjectURL(url)

    ElMessage.success(`成功下载 ${ids.length} 个文档`)
    clearSelection()
  } catch (error) {
    console.error('批量下载失败:', error)
    ElMessage.error('批量下载失败')
  } finally {
    batchDownloading.value = false
  }
}

/**
 * 格式化日期
 */
const formatDate = (dateStr: string) => {
  if (!dateStr) return '-'
  const date = new Date(dateStr)
  return date.toLocaleDateString('zh-CN')
}

// 初始化
onMounted(async () => {
  await loadAccessibleProjects()
  // Support project_id query parameter for direct navigation from admin
  const queryProjectId = route.query.project_id
  if (queryProjectId) {
    const pid = Number(queryProjectId)
    if (!isNaN(pid)) {
      selectedProjectId.value = pid
      const project = projectTree.value.find((p: Project) => p.id === pid)
      if (project) {
        selectedProject.value = project
        // Highlight the project in tree
        setTimeout(() => {
          projectTreeRef.value?.setCurrentKey(pid)
        }, 100)
      }
    }
  }
  loadDocuments()
  if (canManualBackup.value) {
    loadBackupDisks()
  }
})
</script>

<style scoped>
.document-list-page {
  padding: 20px;
}

.category-card {
  min-height: calc(100vh - 140px);
}

.card-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
}

.refresh-icon {
  cursor: pointer;
  transition: transform 0.3s;
}

.refresh-icon:hover {
  transform: rotate(180deg);
}

.category-tree {
  margin-top: 10px;
}

.tree-node {
  display: flex;
  align-items: center;
  gap: 6px;
  flex: 1;
}

.node-label {
  flex: 1;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.node-count {
  color: #909399;
  font-size: 12px;
}

.list-card {
  min-height: calc(100vh - 140px);
}

.filter-bar {
  display: flex;
  gap: 12px;
  margin-bottom: 20px;
  flex-wrap: wrap;
  align-items: center;
}

.search-input {
  flex: 1;
  min-width: 200px;
  max-width: 400px;
}

.status-select {
  width: 130px;
}

.type-select {
  width: 120px;
}

.date-range {
  width: 260px;
}

.sort-select {
  width: 130px;
}

.batch-bar {
  display: flex;
  align-items: center;
  gap: 12px;
  margin-bottom: 16px;
  padding: 10px 16px;
  background-color: #ecf5ff;
  border-radius: 4px;
  border: 1px solid #b3d8ff;
}

.batch-info {
  font-size: 14px;
  color: #409eff;
}

.header-left {
  display: flex;
  align-items: center;
  gap: 8px;
}

.selected-project-info {
  display: flex;
  align-items: center;
  gap: 12px;
  margin-bottom: 16px;
  padding: 8px 12px;
  background-color: #f5f7fa;
  border-radius: 4px;
}

.project-desc {
  font-size: 13px;
  color: #909399;
}

.document-list {
  min-height: 400px;
}

.document-col {
  margin-bottom: 20px;
}

.document-card {
  cursor: pointer;
  height: 100%;
  display: flex;
  flex-direction: column;
}

.document-card:hover {
  transform: translateY(-4px);
  transition: transform 0.3s;
}

.document-header {
  display: flex;
  justify-content: space-between;
  align-items: flex-start;
  margin-bottom: 12px;
}

.document-info {
  flex: 1;
  margin-bottom: 16px;
}

.document-title {
  font-size: 16px;
  font-weight: 600;
  margin: 0 0 8px 0;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.document-description {
  font-size: 14px;
  color: #606266;
  margin: 0 0 12px 0;
  overflow: hidden;
  text-overflow: ellipsis;
  display: -webkit-box;
  -webkit-line-clamp: 2;
  -webkit-box-orient: vertical;
  min-height: 40px;
}

.document-meta {
  display: flex;
  flex-direction: column;
  gap: 6px;
}

.meta-item {
  display: flex;
  align-items: center;
  gap: 6px;
  font-size: 12px;
  color: #909399;
}

.document-actions {
  display: flex;
  gap: 8px;
  padding-top: 12px;
  border-top: 1px solid #ebeef5;
}

.backup-form {
  padding-top: 8px;
}

.backup-disk-select {
  width: 100%;
}

.pagination-wrapper {
  display: flex;
  justify-content: center;
  margin-top: 24px;
}

/* 响应式 */
@media (max-width: 768px) {
  .filter-bar {
    flex-direction: column;
  }
  .filter-bar .el-select,
  .filter-bar .el-date-editor {
    width: 100% !important;
  }
  .batch-bar {
    flex-direction: column;
    align-items: stretch;
  }
  .document-grid {
    grid-template-columns: 1fr !important;
  }
}
</style>
