<template>
  <div class="backup-center">
    <!-- 备份概览 -->
    <el-row
      :gutter="20"
      class="overview-row"
    >
      <el-col :span="6">
        <el-card
          shadow="hover"
          class="stat-card"
        >
          <div class="stat-content">
            <div class="stat-icon disk-icon">
              <el-icon><Coin /></el-icon>
            </div>
            <div class="stat-info">
              <div class="stat-value">
                {{ overview.totalDisks }}
              </div>
              <div class="stat-label">
                备份硬盘
              </div>
            </div>
          </div>
          <div class="stat-footer">
            <span>活跃: {{ overview.activeDisks }}</span>
          </div>
        </el-card>
      </el-col>

      <el-col :span="6">
        <el-card
          shadow="hover"
          class="stat-card"
        >
          <div class="stat-content">
            <div class="stat-icon backup-icon">
              <el-icon><DocumentCopy /></el-icon>
            </div>
            <div class="stat-info">
              <div class="stat-value">
                {{ overview.totalBackups }}
              </div>
              <div class="stat-label">
                备份文档
              </div>
            </div>
          </div>
          <div class="stat-footer">
            <span>成功率: {{ overview.successRate }}%</span>
          </div>
        </el-card>
      </el-col>

      <el-col :span="6">
        <el-card
          shadow="hover"
          class="stat-card"
        >
          <div class="stat-content">
            <div class="stat-icon size-icon">
              <el-icon><Folder /></el-icon>
            </div>
            <div class="stat-info">
              <div class="stat-value">
                {{ formatSize(overview.totalSize) }}
              </div>
              <div class="stat-label">
                备份大小
              </div>
            </div>
          </div>
          <div class="stat-footer">
            <el-progress
              :percentage="storageUsage"
              :color="getProgressColor(storageUsage)"
              :stroke-width="6"
            />
          </div>
        </el-card>
      </el-col>

      <el-col :span="6">
        <el-card
          shadow="hover"
          class="stat-card"
        >
          <div class="stat-content">
            <div class="stat-icon warning-icon">
              <el-icon><WarningFilled /></el-icon>
            </div>
            <div class="stat-info">
              <div class="stat-value">
                {{ overview.recentFailures }}
              </div>
              <div class="stat-label">
                最近失败
              </div>
            </div>
          </div>
          <div class="stat-footer">
            <span v-if="overview.lastBackupTime">
              最后备份: {{ formatDate(overview.lastBackupTime) }}
            </span>
            <span v-else>暂无备份</span>
          </div>
        </el-card>
      </el-col>
    </el-row>

    <!-- 主要内容区 -->
    <el-row :gutter="20">
      <!-- 左侧：备份硬盘管理 -->
      <el-col :span="16">
        <el-card
          shadow="never"
          class="disk-management-card"
        >
          <template #header>
            <div class="card-header">
              <span>备份硬盘管理</span>
              <el-button
                type="primary"
                size="small"
                @click="showAddDiskDialog"
              >
                <el-icon><Plus /></el-icon>
                添加备份硬盘
              </el-button>
            </div>
          </template>

          <el-table
            v-loading="loadingDisks"
            :data="backupDisks"
            stripe
          >
            <el-table-column
              prop="name"
              label="名称"
              min-width="120"
            />
            <el-table-column
              prop="mount_path"
              label="挂载路径"
              min-width="180"
            />
            <el-table-column
              label="默认"
              width="80"
              align="center"
            >
              <template #default="{ row }">
                <el-tag
                  v-if="row.is_default"
                  type="success"
                  size="small"
                >
                  默认
                </el-tag>
                <el-tag
                  v-else
                  type="info"
                  size="small"
                >
                  否
                </el-tag>
              </template>
            </el-table-column>
            <el-table-column
              prop="backup_count"
              label="备份文档数"
              width="100"
              align="center"
            >
              <template #default="{ row }">
                {{ row.backup_count || 0 }}
              </template>
            </el-table-column>
            <el-table-column
              label="状态"
              width="80"
              align="center"
            >
              <template #default="{ row }">
                <el-tag
                  v-if="row.is_active"
                  type="success"
                  size="small"
                >
                  活跃
                </el-tag>
                <el-tag
                  v-else
                  type="info"
                  size="small"
                >
                  停用
                </el-tag>
              </template>
            </el-table-column>
            <el-table-column
              label="使用率"
              width="120"
            >
              <template #default="{ row }">
                <el-progress
                  :percentage="row.usage_percentage || 0"
                  :color="getProgressColor(row.usage_percentage)"
                  :stroke-width="8"
                />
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
                  @click="setDefaultDisk(row)"
                >
                  设为默认
                </el-button>
                <el-button
                  type="warning"
                  link
                  size="small"
                  @click="toggleDiskStatus(row)"
                >
                  {{ row.is_active ? '停用' : '启用' }}
                </el-button>
                <el-button
                  type="danger"
                  link
                  size="small"
                  :disabled="row.is_active"
                  @click="deleteDisk(row)"
                >
                  删除
                </el-button>
              </template>
            </el-table-column>
          </el-table>
        </el-card>
      </el-col>

      <!-- 右侧：备份记录 -->
      <el-col :span="8">
        <el-card
          shadow="never"
          class="backup-records-card"
        >
          <template #header>
            <div class="card-header">
              <span>最近备份记录</span>
              <div class="card-actions">
                <el-button
                  v-if="hasRecordFilters"
                  link
                  size="small"
                  @click="resetRecordFilters"
                >
                  清除筛选
                </el-button>
                <el-button
                  type="primary"
                  link
                  size="small"
                  @click="loadBackupRecords"
                >
                  <el-icon><Refresh /></el-icon>
                </el-button>
              </div>
            </div>
          </template>

          <div class="record-filter-bar">
            <el-input
              v-model="recordFilters.documentId"
              placeholder="文档ID"
              clearable
              @clear="applyRecordFilters"
              @keyup.enter="applyRecordFilters"
            />
            <el-select
              v-model="recordFilters.status"
              placeholder="状态"
              clearable
              @change="applyRecordFilters"
            >
              <el-option
                label="全部状态"
                value=""
              />
              <el-option
                label="成功"
                value="success"
              />
              <el-option
                label="失败"
                value="failed"
              />
              <el-option
                label="待处理"
                value="pending"
              />
            </el-select>
            <el-button
              type="primary"
              @click="applyRecordFilters"
            >
              查询
            </el-button>
          </div>

          <el-table
            v-loading="loadingRecords"
            :data="backupRecords"
            stripe
            max-height="400"
          >
            <el-table-column
              prop="document_title"
              label="文档"
              min-width="150"
              show-overflow-tooltip
            >
              <template #default="{ row }">
                <el-button
                  link
                  type="primary"
                  class="record-document-link"
                  @click="goToDocumentDetail(row)"
                >
                  {{ row.document_title }}
                </el-button>
              </template>
            </el-table-column>
            <el-table-column
              prop="backup_disk_name"
              label="硬盘"
              width="100"
            />
            <el-table-column
              prop="file_size"
              label="大小"
              width="80"
            >
              <template #default="{ row }">
                {{ formatSize(row.file_size) }}
              </template>
            </el-table-column>
            <el-table-column
              prop="status"
              label="状态"
              width="70"
            >
              <template #default="{ row }">
                <el-tag
                  v-if="row.status === 'success'"
                  type="success"
                  size="small"
                >
                  成功
                </el-tag>
                <el-tag
                  v-else-if="row.status === 'failed'"
                  type="danger"
                  size="small"
                >
                  失败
                </el-tag>
                <el-tag
                  v-else
                  type="warning"
                  size="small"
                >
                  待处理
                </el-tag>
              </template>
            </el-table-column>
            <el-table-column
              prop="created_at"
              label="时间"
              width="140"
            >
              <template #default="{ row }">
                {{ formatDate(row.created_at) }}
              </template>
            </el-table-column>
            <el-table-column
              label="操作"
              width="180"
              fixed="right"
            >
              <template #default="{ row }">
                <div class="record-actions">
                  <el-button
                    link
                    type="primary"
                    size="small"
                    :loading="isRecordActionLoading(row.id, 'verify')"
                    @click="handleVerifyRecord(row)"
                  >
                    校验
                  </el-button>
                  <el-button
                    link
                    type="warning"
                    size="small"
                    :disabled="row.status !== 'success'"
                    :loading="isRecordActionLoading(row.id, 'restore')"
                    @click="handleRestoreRecord(row)"
                  >
                    恢复
                  </el-button>
                </div>
              </template>
            </el-table-column>
          </el-table>
        </el-card>
      </el-col>
    </el-row>
  </div>
</template>

<script setup lang="ts">
import { ref, reactive, onMounted, computed, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage, ElMessageBox } from 'element-plus'
import {
  Plus,
  Refresh,
  Coin,
  DocumentCopy,
  Folder,
  WarningFilled
} from '@element-plus/icons-vue'
import backupsApi, { type BackupDisk, type BackupRecord } from '@/api/backups'
import { useAuthStore } from '@/stores/auth'

interface OverviewStats {
  totalDisks: number
  activeDisks: number
  totalBackups: number
  totalSize: number
  successRate: number
  recentFailures: number
  lastBackupTime: string | null
}

const authStore = useAuthStore()
const route = useRoute()
const router = useRouter()

const loadingDisks = ref(false)
const loadingRecords = ref(false)
const savingDisk = ref(false)
const recordActionLoading = reactive<Record<string, boolean>>({})

const backupDisks = ref<BackupDisk[]>([])
const backupRecords = ref<BackupRecord[]>([])
const overview = ref<OverviewStats>({
  totalDisks: 0,
  activeDisks: 0,
  totalBackups: 0,
  totalSize: 0,
  successRate: 100,
  recentFailures: 0,
  lastBackupTime: null
})

const diskDialogVisible = ref(false)
const editingDisk = ref<BackupDisk | null>(null)
const diskForm = reactive({
  name: '',
  mount_path: '',
  is_default: false
})
const recordFilters = reactive({
  documentId: '',
  status: ''
})

const storageUsage = computed(() => {
  if (backupDisks.value.length === 0) return 0
  const totalUsed = backupDisks.value.reduce((sum, d) => sum + (d.used_size || 0), 0)
  const totalSpace = backupDisks.value.reduce((sum, d) => sum + (d.total_size || 0), 0)
  if (totalSpace === 0) return 0
  return Math.round((totalUsed / totalSpace) * 100)
})
const hasRecordFilters = computed(() => !!recordFilters.documentId || !!recordFilters.status)

const formatSize = (bytes: number): string => {
  if (bytes === 0) return '0 B'
  const k = 1024
  const sizes = ['B', 'KB', 'MB', 'GB', 'TB']
  const i = Math.floor(Math.log(bytes) / Math.log(k))
  return parseFloat((bytes / Math.pow(k, i)).toFixed(2)) + ' ' + sizes[i]
}

const formatDate = (dateStr?: string): string => {
  if (!dateStr) return '-'
  const d = new Date(dateStr)
  return d.toLocaleString('zh-CN', {
    month: '2-digit',
    day: '2-digit',
    hour: '2-digit',
    minute: '2-digit'
  })
}

const getProgressColor = (percentage: number): string => {
  if (percentage >= 90) return '#f56c6c'
  if (percentage >= 80) return '#e6a23c'
  return '#67c23a'
}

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

const getRecordActionKey = (recordId: number, action: 'verify' | 'restore') => `${recordId}:${action}`

const isRecordActionLoading = (recordId: number, action: 'verify' | 'restore') => {
  return !!recordActionLoading[getRecordActionKey(recordId, action)]
}

const refreshBackupPanels = async () => {
  await Promise.all([
    loadBackupRecords(),
    loadStatistics(),
    loadBackupDisks()
  ])
}

const loadBackupDisks = async () => {
  loadingDisks.value = true
  try {
    const data = await backupsApi.listDisks()
    backupDisks.value = data.items || []
    overview.value.totalDisks = backupDisks.value.length
    overview.value.activeDisks = backupDisks.value.filter(d => d.is_active).length
  } catch (error) {
    console.error('加载备份硬盘失败:', error)
    ElMessage.error('加载备份硬盘失败')
  } finally {
    loadingDisks.value = false
  }
}

const loadBackupRecords = async () => {
  loadingRecords.value = true
  try {
    const documentId = Number(recordFilters.documentId)
    const data = await backupsApi.listRecords({
      page_size: 20,
      document_id: Number.isFinite(documentId) && documentId > 0 ? documentId : undefined,
      status: recordFilters.status || undefined
    })
    backupRecords.value = data.items || []
    overview.value.totalBackups = data.total
  } catch (error) {
    console.error('加载备份记录失败:', error)
  } finally {
    loadingRecords.value = false
  }
}

const syncFiltersFromRoute = () => {
  const documentId = route.query.document_id
  const status = route.query.status
  recordFilters.documentId = typeof documentId === 'string' ? documentId : ''
  recordFilters.status = typeof status === 'string' ? status : ''
}

const applyRecordFilters = async () => {
  const nextQuery: Record<string, string> = {}
  if (recordFilters.documentId.trim()) {
    nextQuery.document_id = recordFilters.documentId.trim()
  }
  if (recordFilters.status) {
    nextQuery.status = recordFilters.status
  }

  await router.replace({
    path: route.path,
    query: nextQuery
  })
}

const resetRecordFilters = async () => {
  recordFilters.documentId = ''
  recordFilters.status = ''
  await router.replace({ path: route.path, query: {} })
}

const loadStatistics = async () => {
  try {
    const data = await backupsApi.getStatistics()
    overview.value = {
      ...overview.value,
      totalDisks: data.total_disks,
      activeDisks: data.active_disks,
      totalBackups: data.total_backups,
      totalSize: data.total_backup_size,
      successRate: data.success_rate,
      recentFailures: data.recent_failures,
      lastBackupTime: data.last_backup_time
    }
  } catch (error) {
    console.error('加载备份统计失败:', error)
  }
}

const showAddDiskDialog = () => {
  editingDisk.value = null
  diskForm.name = ''
  diskForm.mount_path = ''
  diskForm.is_default = false
  diskDialogVisible.value = true
}

const handleSaveDisk = async () => {
  if (!diskForm.name.trim()) {
    ElMessage.warning('请输入硬盘名称')
    return
  }
  if (!diskForm.mount_path.trim()) {
    ElMessage.warning('请输入挂载路径')
    return
  }

  savingDisk.value = true
  try {
    if (editingDisk.value) {
      await backupsApi.updateDisk(editingDisk.value.id, diskForm)
      ElMessage.success('备份硬盘更新成功')
    } else {
      await backupsApi.createDisk(diskForm)
      ElMessage.success('备份硬盘添加成功')
    }
    diskDialogVisible.value = false
    loadBackupDisks()
  } catch (error: any) {
    console.error('保存失败:', error)
    ElMessage.error(error.message || '操作失败')
  } finally {
    savingDisk.value = false
  }
}

const deleteDisk = async (disk: BackupDisk) => {
  try {
    await ElMessageBox.confirm(
      `确定要删除备份硬盘"${disk.name}"吗？此操作不可撤销。`,
      '确认删除',
      {
        confirmButtonText: '删除',
        cancelButtonText: '取消',
        type: 'warning'
      }
    )
  } catch {
    return
  }

  try {
    await backupsApi.deleteDisk(disk.id)
    ElMessage.success('备份硬盘已删除')
    loadBackupDisks()
  } catch (error: any) {
    console.error('删除失败:', error)
    ElMessage.error(error.message || '删除失败')
  }
}

const setDefaultDisk = async (disk: BackupDisk) => {
  try {
    await backupsApi.setDefaultDisk(disk.id)
    ElMessage.success('已设置为默认备份硬盘')
    loadBackupDisks()
  } catch (error: any) {
    console.error('设置默认失败:', error)
    ElMessage.error(error.message || '设置默认失败')
  }
}

const toggleDiskStatus = async (disk: BackupDisk) => {
  try {
    const newStatus = !disk.is_active
    await backupsApi.updateDisk(disk.id, { is_active: newStatus })
    ElMessage.success(newStatus ? '备份硬盘已启用' : '备份硬盘已停用')
    loadBackupDisks()
  } catch (error: any) {
    console.error('更新状态失败:', error)
    ElMessage.error(error.message || '更新状态失败')
  }
}

const goToDocumentDetail = (record: BackupRecord) => {
  router.push({
    name: 'DocumentDetail',
    params: {
      id: record.document_id
    }
  })
}

const handleVerifyRecord = async (record: BackupRecord) => {
  const actionKey = getRecordActionKey(record.id, 'verify')
  recordActionLoading[actionKey] = true
  try {
    const result = await backupsApi.verifyBackup(record.id)
    ElMessage.success(result.message || '备份校验完成')
    await refreshBackupPanels()
  } catch (error) {
    console.error('备份校验失败:', error)
    ElMessage.error(extractErrorMessage(error, '备份校验失败'))
  } finally {
    recordActionLoading[actionKey] = false
  }
}

const handleRestoreRecord = async (record: BackupRecord) => {
  try {
    await ElMessageBox.confirm(
      `确定使用备份记录恢复文档“${record.document_title}”吗？这会覆盖当前文件内容。`,
      '确认恢复',
      {
        confirmButtonText: '确认恢复',
        cancelButtonText: '取消',
        type: 'warning'
      }
    )
  } catch {
    return
  }

  const actionKey = getRecordActionKey(record.id, 'restore')
  recordActionLoading[actionKey] = true
  try {
    await backupsApi.restoreFromBackup(record.id)
    ElMessage.success('文档已从备份恢复')
    await refreshBackupPanels()
  } catch (error) {
    console.error('从备份恢复失败:', error)
    ElMessage.error(extractErrorMessage(error, '从备份恢复失败'))
  } finally {
    recordActionLoading[actionKey] = false
  }
}

onMounted(() => {
  syncFiltersFromRoute()
  loadBackupDisks()
  loadBackupRecords()
  loadStatistics()
})

watch(
  () => [route.query.document_id, route.query.status],
  () => {
    syncFiltersFromRoute()
    void loadBackupRecords()
  }
)
</script>

<style scoped>
.backup-center {
  padding: 20px;
}

.overview-row {
  margin-bottom: 20px;
}

.stat-card {
  height: 130px;
}

.stat-content {
  display: flex;
  align-items: center;
  gap: 16px;
}

.stat-icon {
  width: 50px;
  height: 50px;
  border-radius: 10px;
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 24px;
  color: #fff;
}

.disk-icon {
  background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
}

.backup-icon {
  background: linear-gradient(135deg, #4facfe 0%, #00f2fe 100%);
}

.size-icon {
  background: linear-gradient(135deg, #43e97b 0%, #38f9d7 100%);
}

.warning-icon {
  background: linear-gradient(135deg, #f093fb 0%, #f5576c 100%);
}

.stat-info {
  flex: 1;
}

.stat-value {
  font-size: 24px;
  font-weight: 600;
  color: #303133;
}

.stat-label {
  font-size: 13px;
  color: #909399;
  margin-top: 4px;
}

.stat-footer {
  margin-top: 10px;
  padding-top: 10px;
  border-top: 1px solid #ebeef5;
  font-size: 12px;
  color: #909399;
}

.disk-management-card,
.backup-records-card {
  margin-bottom: 20px;
}

.card-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
}

.card-actions {
  display: flex;
  align-items: center;
  gap: 8px;
}

.record-filter-bar {
  display: flex;
  gap: 8px;
  margin-bottom: 12px;
}

.record-document-link {
  padding: 0;
  white-space: normal;
  text-align: left;
  justify-content: flex-start;
}

.record-actions {
  display: flex;
  gap: 8px;
  justify-content: flex-start;
}
</style>
