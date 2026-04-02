<template>
  <div class="task-list">
    <!-- Toolbar -->
    <el-card
      shadow="never"
      class="toolbar-card"
    >
      <div class="toolbar">
        <div class="toolbar-left">
          <el-input
            v-model="searchKeyword"
            placeholder="Search task name"
            clearable
            style="width: 220px"
            @clear="loadTasks"
            @keyup.enter="loadTasks"
          >
            <template #prefix>
              <el-icon><Search /></el-icon>
            </template>
          </el-input>

          <el-select
            v-model="statusFilter"
            placeholder="Task status"
            clearable
            @change="loadTasks"
          >
            <el-option
              label="Pending"
              value="pending"
            />
            <el-option
              label="Running"
              value="running"
            />
            <el-option
              label="Completed"
              value="completed"
            />
            <el-option
              label="Failed"
              value="failed"
            />
            <el-option
              label="Cancelled"
              value="cancelled"
            />
          </el-select>

          <el-select
            v-model="typeFilter"
            placeholder="Task type"
            clearable
            @change="loadTasks"
          >
            <el-option
              label="Backup"
              value="backup"
            />
            <el-option
              label="Restore"
              value="restore"
            />
            <el-option
              label="Migration"
              value="migration"
            />
            <el-option
              label="Export"
              value="export"
            />
            <el-option
              label="Batch Upload"
              value="batch_upload"
            />
          </el-select>
        </div>

        <div class="toolbar-right">
          <el-button
            type="primary"
            @click="loadTasks"
          >
            <el-icon><Refresh /></el-icon>
            Refresh
          </el-button>
        </div>
      </div>
    </el-card>

    <!-- Stats overview -->
    <el-row
      :gutter="16"
      class="stats-row"
    >
      <el-col :span="6">
        <el-card
          shadow="hover"
          class="stat-card"
        >
          <div class="stat-content">
            <div class="stat-icon running-icon">
              <el-icon><Loading /></el-icon>
            </div>
            <div class="stat-info">
              <div class="stat-value">{{ taskStats.running }}</div>
              <div class="stat-label">Running</div>
            </div>
          </div>
        </el-card>
      </el-col>
      <el-col :span="6">
        <el-card
          shadow="hover"
          class="stat-card"
        >
          <div class="stat-content">
            <div class="stat-icon pending-icon">
              <el-icon><Clock /></el-icon>
            </div>
            <div class="stat-info">
              <div class="stat-value">{{ taskStats.pending }}</div>
              <div class="stat-label">Pending</div>
            </div>
          </div>
        </el-card>
      </el-col>
      <el-col :span="6">
        <el-card
          shadow="hover"
          class="stat-card"
        >
          <div class="stat-content">
            <div class="stat-icon completed-icon">
              <el-icon><CircleCheck /></el-icon>
            </div>
            <div class="stat-info">
              <div class="stat-value">{{ taskStats.completed }}</div>
              <div class="stat-label">Completed</div>
            </div>
          </div>
        </el-card>
      </el-col>
      <el-col :span="6">
        <el-card
          shadow="hover"
          class="stat-card"
        >
          <div class="stat-content">
            <div class="stat-icon failed-icon">
              <el-icon><CircleClose /></el-icon>
            </div>
            <div class="stat-info">
              <div class="stat-value">{{ taskStats.failed }}</div>
              <div class="stat-label">Failed</div>
            </div>
          </div>
        </el-card>
      </el-col>
    </el-row>

    <!-- Table -->
    <el-card
      shadow="never"
      class="table-card"
    >
      <el-table
        v-loading="loading"
        :data="filteredTasks"
        stripe
        style="width: 100%"
      >
        <el-table-column
          prop="id"
          label="Task ID"
          width="120"
          show-overflow-tooltip
        >
          <template #default="{ row }">
            <el-button
              type="primary"
              link
              size="small"
              @click="viewTask(row)"
            >
              {{ row.id.substring(0, 8) }}
            </el-button>
          </template>
        </el-table-column>

        <el-table-column
          prop="name"
          label="Task Name"
          min-width="180"
          show-overflow-tooltip
        />

        <el-table-column
          prop="type"
          label="Type"
          width="120"
        >
          <template #default="{ row }">
            <el-tag
              size="small"
              effect="plain"
            >
              {{ formatTaskType(row.type) }}
            </el-tag>
          </template>
        </el-table-column>

        <el-table-column
          label="Status"
          width="120"
        >
          <template #default="{ row }">
            <el-tag
              :type="getStatusTagType(row.status)"
              size="small"
            >
              {{ formatStatus(row.status) }}
            </el-tag>
          </template>
        </el-table-column>

        <el-table-column
          label="Progress"
          width="180"
        >
          <template #default="{ row }">
            <div class="progress-cell">
              <el-progress
                :percentage="row.progress"
                :status="getProgressStatus(row.status)"
                :stroke-width="8"
              />
            </div>
          </template>
        </el-table-column>

        <el-table-column
          prop="created_by_name"
          label="Created By"
          width="130"
        />

        <el-table-column
          prop="created_at"
          label="Created"
          width="170"
        >
          <template #default="{ row }">
            {{ formatDate(row.created_at) }}
          </template>
        </el-table-column>

        <el-table-column
          label="Actions"
          width="180"
          fixed="right"
        >
          <template #default="{ row }">
            <el-button
              type="primary"
              link
              size="small"
              @click="viewTask(row)"
            >
              Details
            </el-button>
            <el-button
              v-if="row.status === 'running' || row.status === 'pending'"
              type="warning"
              link
              size="small"
              @click="cancelTask(row)"
            >
              Cancel
            </el-button>
            <el-button
              v-if="row.status === 'failed'"
              type="success"
              link
              size="small"
              @click="retryTask(row)"
            >
              Retry
            </el-button>
            <el-button
              v-if="row.status === 'completed' || row.status === 'failed' || row.status === 'cancelled'"
              type="danger"
              link
              size="small"
              @click="deleteTask(row)"
            >
              Delete
            </el-button>
          </template>
        </el-table-column>
      </el-table>

      <!-- Pagination -->
      <div class="pagination">
        <el-pagination
          v-model:current-page="pagination.page"
          v-model:page-size="pagination.pageSize"
          :page-sizes="[10, 20, 50, 100]"
          :total="pagination.total"
          layout="total, sizes, prev, pager, next, jumper"
          @size-change="loadTasks"
          @current-change="loadTasks"
        />
      </div>
    </el-card>
  </div>
</template>

<script setup lang="ts">
import { ref, reactive, computed, onMounted, onBeforeUnmount } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage, ElMessageBox } from 'element-plus'
import {
  Search,
  Refresh,
  Loading,
  Clock,
  CircleCheck,
  CircleClose
} from '@element-plus/icons-vue'
import tasksApi, { type Task, type TaskStatus } from '@/api/tasks'

const router = useRouter()

// State
const loading = ref(false)
const tasks = ref<Task[]>([])
const searchKeyword = ref('')
const statusFilter = ref<TaskStatus | ''>('')
const typeFilter = ref('')
let pollingTimer: number | null = null

const pagination = reactive({
  page: 1,
  pageSize: 20,
  total: 0
})

// Computed
const filteredTasks = computed(() => {
  const keyword = searchKeyword.value.trim().toLowerCase()
  if (!keyword) return tasks.value
  return tasks.value.filter(
    (task) =>
      task.name.toLowerCase().includes(keyword) ||
      task.id.toLowerCase().includes(keyword)
  )
})

const taskStats = computed(() => {
  const stats = { running: 0, pending: 0, completed: 0, failed: 0 }
  for (const task of tasks.value) {
    if (task.status === 'running') stats.running++
    else if (task.status === 'pending') stats.pending++
    else if (task.status === 'completed') stats.completed++
    else if (task.status === 'failed') stats.failed++
  }
  return stats
})

// Data loading
const loadTasks = async () => {
  loading.value = true
  try {
    const data = await tasksApi.list({
      page: pagination.page,
      page_size: pagination.pageSize,
      status: statusFilter.value || undefined,
      type: typeFilter.value || undefined
    })
    tasks.value = data.items
    pagination.total = data.total
  } catch {
    ElMessage.error('Failed to load tasks')
  } finally {
    loading.value = false
  }
}

// Helpers
const formatDate = (dateStr: string): string => {
  if (!dateStr) return '-'
  return new Date(dateStr).toLocaleString()
}

const formatStatus = (status: TaskStatus): string => {
  const map: Record<TaskStatus, string> = {
    pending: 'Pending',
    running: 'Running',
    completed: 'Completed',
    failed: 'Failed',
    cancelled: 'Cancelled'
  }
  return map[status] || status
}

const getStatusTagType = (status: TaskStatus): string => {
  const map: Record<TaskStatus, string> = {
    pending: 'info',
    running: 'warning',
    completed: 'success',
    failed: 'danger',
    cancelled: 'info'
  }
  return map[status] || 'info'
}

const getProgressStatus = (status: TaskStatus): '' | 'success' | 'warning' | 'exception' => {
  if (status === 'completed') return 'success'
  if (status === 'failed') return 'exception'
  if (status === 'running') return 'warning'
  return ''
}

const formatTaskType = (type: string): string => {
  const map: Record<string, string> = {
    backup: 'Backup',
    restore: 'Restore',
    migration: 'Migration',
    export: 'Export',
    batch_upload: 'Batch Upload'
  }
  return map[type] || type
}

// Actions
const viewTask = (task: Task) => {
  router.push(`/admin/tasks/${task.id}`)
}

const cancelTask = async (task: Task) => {
  try {
    await ElMessageBox.confirm(
      `Cancel task "${task.name}"?`,
      'Confirm Cancel',
      { type: 'warning' }
    )
    await tasksApi.cancel(task.id)
    ElMessage.success('Task cancelled')
    loadTasks()
  } catch (error) {
    if (error !== 'cancel') {
      ElMessage.error('Failed to cancel task')
    }
  }
}

const retryTask = async (task: Task) => {
  try {
    await tasksApi.retry(task.id)
    ElMessage.success('Task retry initiated')
    loadTasks()
  } catch {
    ElMessage.error('Failed to retry task')
  }
}

const deleteTask = async (task: Task) => {
  try {
    await ElMessageBox.confirm(
      `Delete task "${task.name}"? This action cannot be undone.`,
      'Confirm Delete',
      { type: 'warning' }
    )
    await tasksApi.delete(task.id)
    ElMessage.success('Task deleted')
    loadTasks()
  } catch (error) {
    if (error !== 'cancel') {
      ElMessage.error('Failed to delete task')
    }
  }
}

// Lifecycle
onMounted(() => {
  loadTasks()
  // Auto-refresh every 10 seconds to pick up task progress updates
  pollingTimer = window.setInterval(() => {
    loadTasks()
  }, 10000)
})

onBeforeUnmount(() => {
  if (pollingTimer !== null) {
    window.clearInterval(pollingTimer)
    pollingTimer = null
  }
})
</script>

<style scoped>
.task-list {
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

.toolbar-left {
  display: flex;
  gap: 12px;
}

.toolbar-right {
  display: flex;
  gap: 12px;
}

.stats-row {
  margin-bottom: 20px;
}

.stat-card {
  height: 100px;
}

.stat-content {
  display: flex;
  align-items: center;
  gap: 14px;
}

.stat-icon {
  width: 48px;
  height: 48px;
  border-radius: 10px;
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 24px;
  color: #fff;
}

.running-icon {
  background: linear-gradient(135deg, #e6a23c 0%, #f5c242 100%);
}

.pending-icon {
  background: linear-gradient(135deg, #909399 0%, #b1b3b8 100%);
}

.completed-icon {
  background: linear-gradient(135deg, #67c23a 0%, #85ce61 100%);
}

.failed-icon {
  background: linear-gradient(135deg, #f56c6c 0%, #f89898 100%);
}

.stat-value {
  font-size: 24px;
  font-weight: 600;
  color: #303133;
}

.stat-label {
  font-size: 13px;
  color: #909399;
  margin-top: 2px;
}

.table-card {
  margin-bottom: 20px;
}

.progress-cell {
  width: 100%;
}

.pagination {
  margin-top: 20px;
  display: flex;
  justify-content: flex-end;
}
</style>
