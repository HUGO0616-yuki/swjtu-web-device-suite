<template>
  <div class="my-documents-page">
    <el-card shadow="never">
      <template #header>
        <div class="card-header">
          <span>我的文档</span>
          <div class="header-actions">
            <el-button
              v-if="canManualBackup"
              :disabled="selectedDocumentIds.length === 0"
              @click="showBatchBackupDialog"
            >
              <el-icon><DocumentCopy /></el-icon>
              批量备份
            </el-button>
            <el-button
              type="primary"
              @click="handleUpload"
            >
              <el-icon><Upload /></el-icon>
              上传文档
            </el-button>
          </div>
        </div>
      </template>

      <!-- 筛选器 -->
      <div class="filter-bar">
        <el-radio-group
          v-model="statusFilter"
          @change="handleStatusChange"
        >
          <el-radio-button value="">
            全部
          </el-radio-button>
          <el-radio-button value="draft">
            草稿
          </el-radio-button>
          <el-radio-button value="pending_approval">
            待审批
          </el-radio-button>
          <el-radio-button value="approved">
            已发布
          </el-radio-button>
          <el-radio-button value="rejected">
            已驳回
          </el-radio-button>
        </el-radio-group>

        <el-select
          v-model="projectFilter"
          placeholder="筛选项目"
          clearable
          style="width: 200px"
          @change="handleProjectFilterChange"
        >
          <el-option
            v-for="project in myProjects"
            :key="project.id"
            :label="project.name"
            :value="project.id"
          />
        </el-select>

        <el-input
          v-model="searchKeyword"
          placeholder="搜索文档名称..."
          clearable
          class="search-input"
          @clear="handleSearch"
          @keyup.enter="handleSearch"
        >
          <template #prefix>
            <el-icon><Search /></el-icon>
          </template>
        </el-input>
      </div>

      <!-- 文档表格 -->
      <el-table
        ref="tableRef"
        v-loading="loading"
        :data="documents"
        style="width: 100%; margin-top: 20px"
        @selection-change="handleSelectionChange"
      >
        <el-table-column
          v-if="canManualBackup"
          type="selection"
          width="48"
        />
        <el-table-column
          prop="title"
          label="文档标题"
          min-width="200"
        >
          <template #default="{ row }">
            <div class="document-title-cell">
              <el-icon
                :size="24"
                color="#409EFF"
              >
                <Document />
              </el-icon>
              <span class="title">{{ row.title }}</span>
            </div>
          </template>
        </el-table-column>

        <el-table-column
          prop="project_name"
          label="所属项目"
          width="150"
        >
          <template #default="{ row }">
            <el-tag
              v-if="row.project_name"
              type="primary"
              size="small"
            >
              {{ row.project_name }}
            </el-tag>
            <span
              v-else
              class="no-project"
            >未分配</span>
          </template>
        </el-table-column>

        <el-table-column
          prop="template_name"
          label="模板"
          width="120"
        >
          <template #default="{ row }">
            <el-tag
              v-if="row.template_name"
              type="info"
              size="small"
            >
              {{ row.template_name }}
            </el-tag>
            <span v-else>-</span>
          </template>
        </el-table-column>

        <el-table-column
          prop="status"
          label="状态"
          width="100"
        >
          <template #default="{ row }">
            <el-tag
              v-if="row.status === 'draft'"
              type="info"
            >
              草稿
            </el-tag>
            <el-tag
              v-else-if="row.status === 'pending_approval'"
              type="warning"
            >
              待审批
            </el-tag>
            <el-tag
              v-else-if="row.status === 'approved'"
              type="success"
            >
              已发布
            </el-tag>
            <el-tag
              v-else-if="row.status === 'rejected'"
              type="danger"
            >
              已驳回
            </el-tag>
          </template>
        </el-table-column>

        <el-table-column
          prop="upload_time"
          label="上传时间"
          width="180"
        >
          <template #default="{ row }">
            {{ formatDate(row.upload_time) }}
          </template>
        </el-table-column>

        <el-table-column
          prop="version"
          label="版本"
          width="80"
          align="center"
        >
          <template #default="{ row }">
            v{{ row.version || 1 }}
          </template>
        </el-table-column>

        <el-table-column
          label="备份"
          width="180"
        >
          <template #default="{ row }">
            <div class="backup-cell">
              <el-tag
                :type="row.is_backed_up ? 'success' : 'info'"
                size="small"
              >
                {{ row.is_backed_up ? '已备份' : '未备份' }}
              </el-tag>
              <span
                v-if="row.backup_disk_name"
                class="backup-disk-name"
              >
                {{ row.backup_disk_name }}
              </span>
            </div>
          </template>
        </el-table-column>

        <el-table-column
          label="操作"
          width="280"
          fixed="right"
        >
          <template #default="{ row }">
            <el-button-group>
              <el-button
                size="small"
                @click="handleView(row)"
              >
                查看
              </el-button>
              <el-button
                size="small"
                :disabled="row.status !== 'draft'"
                @click="handleEdit(row)"
              >
                编辑
              </el-button>
              <el-dropdown @command="handleDropdownCommand($event, row)">
                <el-button size="small">
                  更多<el-icon class="el-icon--right">
                    <ArrowDown />
                  </el-icon>
                </el-button>
                <template #dropdown>
                  <el-dropdown-menu>
                    <el-dropdown-item
                      v-if="row.status === 'draft'"
                      command="submit"
                    >
                      <el-icon><Check /></el-icon>
                      提交审批
                    </el-dropdown-item>
                    <el-dropdown-item
                      v-if="!row.is_favorite"
                      command="favorite"
                    >
                      <el-icon><Star /></el-icon>
                      收藏
                    </el-dropdown-item>
                    <el-dropdown-item
                      v-if="row.is_favorite"
                      command="unfavorite"
                    >
                      <el-icon><StarFilled /></el-icon>
                      取消收藏
                    </el-dropdown-item>
                    <el-dropdown-item
                      v-if="canManualBackup"
                      command="backup"
                    >
                      <el-icon><DocumentCopy /></el-icon>
                      手动备份
                    </el-dropdown-item>
                    <el-dropdown-item
                      command="delete"
                      :disabled="row.status !== 'draft'"
                      divided
                    >
                      <el-icon><Delete /></el-icon>
                      删除
                    </el-dropdown-item>
                  </el-dropdown-menu>
                </template>
              </el-dropdown>
            </el-button-group>
          </template>
        </el-table-column>
      </el-table>

      <!-- 分页 -->
      <div
        v-if="total > 0"
        class="pagination-wrapper"
      >
        <el-pagination
          v-model:current-page="currentPage"
          v-model:page-size="pageSize"
          :page-sizes="[10, 20, 50, 100]"
          :total="total"
          layout="total, sizes, prev, pager, next, jumper"
          @size-change="handleSizeChange"
          @current-change="handlePageChange"
        />
      </div>
    </el-card>

    <!-- 手动备份对话框 -->
    <el-dialog
      v-model="backupDialogVisible"
      :title="backupDialogTitle"
      width="520px"
    >
      <el-form
        label-width="100px"
        class="backup-form"
      >
        <el-form-item label="备份范围">
          <span>{{ backupTargetSummary }}</span>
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

    <!-- 编辑对话框 -->
    <el-dialog
      v-model="editDialogVisible"
      title="编辑文档"
      width="600px"
    >
      <el-form
        :model="editForm"
        label-width="100px"
      >
        <el-form-item label="文档标题">
          <el-input
            v-model="editForm.title"
            placeholder="请输入文档标题"
          />
        </el-form-item>
        <el-form-item label="所属项目">
          <el-select
            v-model="editForm.project_id"
            placeholder="请选择项目"
            style="width: 100%"
          >
            <el-option
              v-for="project in myProjects"
              :key="project.id"
              :label="project.name"
              :value="project.id"
            />
          </el-select>
        </el-form-item>
        <el-form-item label="文档描述">
          <el-input
            v-model="editForm.description"
            type="textarea"
            :rows="4"
            placeholder="请输入文档描述"
          />
        </el-form-item>
      </el-form>

      <template #footer>
        <el-button @click="editDialogVisible = false">
          取消
        </el-button>
        <el-button
          type="primary"
          @click="handleSaveEdit"
        >
          保存
        </el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { ref, onMounted, computed } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage, ElMessageBox } from 'element-plus'
import {
  Upload,
  Search,
  Document,
  DocumentCopy,
  ArrowDown,
  Check,
  Star,
  StarFilled,
  Delete
} from '@element-plus/icons-vue'
import {
  getMyDocuments,
  updateDocument,
  deleteDocument,
  submitForApproval,
  favoriteDocument,
  unfavoriteDocument
} from '@/api/document'
import backupsApi, { type BackupDisk } from '@/api/backups'
import projectsApi, { type Project } from '@/api/projects'
import { useAuthStore } from '@/stores/auth'

const router = useRouter()
const authStore = useAuthStore()

// 数据
const documents = ref<any[]>([])
const loading = ref(false)
const currentPage = ref(1)
const pageSize = ref(10)
const total = ref(0)
const tableRef = ref()
const selectedRows = ref<any[]>([])
const backupDialogVisible = ref(false)
const backupSubmitting = ref(false)
const loadingBackupDisks = ref(false)
const backupDisks = ref<BackupDisk[]>([])
const backupForm = ref({
  diskId: null as number | null,
  documentIds: [] as number[]
})

// 筛选
const statusFilter = ref('')
const projectFilter = ref<number | null>(null)
const searchKeyword = ref('')

// 我的项目列表
const myProjects = ref<Project[]>([])

// 编辑对话框
const editDialogVisible = ref(false)
const editForm = ref({
  id: 0,
  title: '',
  description: '',
  project_id: null as number | null
})
const canManualBackup = computed(() => authStore.isSuperAdminOrHigher())
const selectedDocumentIds = computed(() => selectedRows.value.map((row) => row.id))
const activeBackupDisks = computed(() => backupDisks.value.filter((disk) => disk.is_active))
const backupDialogTitle = computed(() => {
  return backupForm.value.documentIds.length > 1 ? '批量手动备份' : '手动备份文档'
})
const backupTargetSummary = computed(() => {
  if (backupForm.value.documentIds.length > 1) {
    return `已选择 ${backupForm.value.documentIds.length} 个文档`
  }
  const target = documents.value.find((doc) => doc.id === backupForm.value.documentIds[0])
  return target?.title || '-'
})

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

const openBackupDialog = async (documentIds: number[]) => {
  if (!documentIds.length) {
    ElMessage.warning('请先选择要备份的文档')
    return
  }

  await loadBackupDisks()
  if (!activeBackupDisks.value.length) {
    ElMessage.warning('当前没有可用的备份盘')
    return
  }

  backupForm.value.documentIds = [...documentIds]
  backupForm.value.diskId =
    activeBackupDisks.value.find((disk) => disk.is_default)?.id || activeBackupDisks.value[0]?.id || null
  backupDialogVisible.value = true
}

/**
 * 加载我的项目列表
 */
const loadMyProjects = async () => {
  try {
    const data = await projectsApi.list({ page_size: 100 })
    myProjects.value = data.items.filter((p: Project) => p.is_member)
  } catch (error) {
    console.error('加载项目列表失败:', error)
  }
}

/**
 * 加载我的文档
 */
const loadMyDocuments = async () => {
  loading.value = true
  try {
    const params: any = {
      page: currentPage.value,
      page_size: pageSize.value
    }

    if (statusFilter.value) {
      params.status = statusFilter.value
    }

    if (projectFilter.value) {
      params.project_id = projectFilter.value
    }

    if (searchKeyword.value) {
      params.keyword = searchKeyword.value
    }

    const response = await getMyDocuments(params) as { items: any[], total: number }
    documents.value = response.items
    total.value = response.total
    selectedRows.value = []
  } catch (error) {
    console.error('加载文档失败:', error)
    ElMessage.error('加载文档失败')
  } finally {
    loading.value = false
  }
}

/**
 * 状态筛选
 */
const handleStatusChange = () => {
  currentPage.value = 1
  loadMyDocuments()
}

/**
 * 项目筛选
 */
const handleProjectFilterChange = () => {
  currentPage.value = 1
  loadMyDocuments()
}

/**
 * 搜索
 */
const handleSearch = () => {
  currentPage.value = 1
  loadMyDocuments()
}

/**
 * 分页大小改变
 */
const handleSizeChange = (size: number) => {
  pageSize.value = size
  currentPage.value = 1
  loadMyDocuments()
}

/**
 * 页码改变
 */
const handlePageChange = (page: number) => {
  currentPage.value = page
  loadMyDocuments()
}

/**
 * 上传文档
 */
const handleUpload = () => {
  router.push('/documents/upload')
}

const handleSelectionChange = (rows: any[]) => {
  selectedRows.value = rows
}

/**
 * 查看文档
 */
const handleView = (doc: any) => {
  router.push({
    name: 'DocumentDetail',
    params: { id: doc.id }
  })
}

/**
 * 编辑文档
 */
const handleEdit = (doc: any) => {
  editForm.value = {
    id: doc.id,
    title: doc.title,
    description: doc.description || '',
    project_id: doc.project_id
  }
  editDialogVisible.value = true
}

/**
 * 保存编辑
 */
const handleSaveEdit = async () => {
  try {
    await updateDocument(editForm.value.id, {
      title: editForm.value.title,
      description: editForm.value.description,
      project_id: editForm.value.project_id ?? undefined
    })

    ElMessage.success('保存成功')
    editDialogVisible.value = false
    loadMyDocuments()
  } catch (error) {
    console.error('保存失败:', error)
    ElMessage.error('保存失败')
  }
}

/**
 * 下拉菜单命令
 */
const handleDropdownCommand = async (command: string, doc: any) => {
  switch (command) {
    case 'submit':
      await handleSubmitForApproval(doc)
      break
    case 'favorite':
      await handleFavorite(doc)
      break
    case 'unfavorite':
      await handleUnfavorite(doc)
      break
    case 'backup':
      await openBackupDialog([doc.id])
      break
    case 'delete':
      await handleDelete(doc)
      break
  }
}

const showBatchBackupDialog = async () => {
  await openBackupDialog(selectedDocumentIds.value)
}

const handleConfirmBackup = async () => {
  if (!backupForm.value.diskId) {
    ElMessage.warning('请选择备份盘')
    return
  }

  backupSubmitting.value = true
  try {
    if (backupForm.value.documentIds.length > 1) {
      await backupsApi.backupDocuments(backupForm.value.documentIds, backupForm.value.diskId)
      ElMessage.success(`已提交 ${backupForm.value.documentIds.length} 个文档的备份`)
    } else {
      await backupsApi.backupDocument(backupForm.value.documentIds[0], backupForm.value.diskId)
      ElMessage.success('文档备份成功')
    }

    backupDialogVisible.value = false
    backupForm.value.documentIds = []
    selectedRows.value = []
    tableRef.value?.clearSelection?.()
    await loadMyDocuments()
  } catch (error) {
    console.error('备份失败:', error)
    ElMessage.error(extractErrorMessage(error, '备份失败'))
  } finally {
    backupSubmitting.value = false
  }
}

/**
 * 提交审批
 */
const handleSubmitForApproval = async (doc: any) => {
  try {
    await submitForApproval(doc.id)
    ElMessage.success('提交审批成功')
    loadMyDocuments()
  } catch (error) {
    console.error('提交审批失败:', error)
    ElMessage.error('提交审批失败')
  }
}

/**
 * 收藏
 */
const handleFavorite = async (doc: any) => {
  try {
    await favoriteDocument(doc.id)
    ElMessage.success('收藏成功')
    loadMyDocuments()
  } catch (error) {
    console.error('收藏失败:', error)
    ElMessage.error('收藏失败')
  }
}

/**
 * 取消收藏
 */
const handleUnfavorite = async (doc: any) => {
  try {
    await unfavoriteDocument(doc.id)
    ElMessage.success('取消收藏成功')
    loadMyDocuments()
  } catch (error) {
    console.error('取消收藏失败:', error)
    ElMessage.error('取消收藏失败')
  }
}

/**
 * 删除文档
 */
const handleDelete = async (doc: any) => {
  try {
    await ElMessageBox.confirm(
      `确定要删除文档"${doc.title}"吗？此操作不可恢复。`,
      '提示',
      {
        confirmButtonText: '确定',
        cancelButtonText: '取消',
        type: 'warning'
      }
    )

    await deleteDocument(doc.id)
    ElMessage.success('删除成功')
    loadMyDocuments()
  } catch (error) {
    if (error !== 'cancel') {
      console.error('删除失败:', error)
      ElMessage.error('删除失败')
    }
  }
}

/**
 * 格式化日期
 */
const formatDate = (dateStr: string) => {
  if (!dateStr) return '-'
  const date = new Date(dateStr)
  return date.toLocaleString('zh-CN')
}

// 初始化
onMounted(() => {
  loadMyProjects()
  loadMyDocuments()
  if (canManualBackup.value) {
    loadBackupDisks()
  }
})
</script>

<style scoped>
.my-documents-page {
  padding: 20px;
}

.card-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
}

.header-actions {
  display: flex;
  align-items: center;
  gap: 12px;
}

.filter-bar {
  display: flex;
  align-items: center;
  gap: 16px;
  flex-wrap: wrap;
}

.search-input {
  width: 300px;
}

.document-title-cell {
  display: flex;
  align-items: center;
  gap: 8px;
}

.document-title-cell .title {
  font-weight: 500;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.backup-cell {
  display: flex;
  flex-direction: column;
  gap: 4px;
}

.backup-disk-name {
  font-size: 12px;
  color: #909399;
}

.no-project {
  color: #909399;
  font-size: 12px;
}

.pagination-wrapper {
  display: flex;
  justify-content: center;
  margin-top: 20px;
}

.backup-form {
  padding-top: 8px;
}

.backup-disk-select {
  width: 100%;
}
</style>
