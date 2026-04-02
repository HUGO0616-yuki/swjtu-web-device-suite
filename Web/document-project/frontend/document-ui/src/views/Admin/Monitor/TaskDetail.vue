<template>
  <div class="task-detail">
    <!-- Back navigation -->
    <div class="back-bar">
      <el-button
        type="primary"
        link
        @click="goBack"
      >
        <el-icon><Back /></el-icon>
        Back to Tasks
      </el-button>
    </div>

    <el-card v-loading="loading">
      <template #header>
        <div class="card-header">
          <span>Task Detail</span>
          <div class="header-actions">
            <el-tag
              v-if="task"
              :type="getStatusTagType(task.status)"
              size="large"
            >
              {{ formatStatus(task.status) }}
            </el-tag>
            <el-button
              v-if="task && (task.status === 'running' || task.status === 'pending')"
              type="warning"
              size="small"
              @click="cancelTask"
            >
              Cancel Task
            </el-button>
            <el-button
              v-if="task && task.status === 'failed'"
              type="success"
              size="small"
              @click="retryTask"
            >
              Retry Task
            </el-button>
            <el-button
              v-if="task && (task.status === 'completed' || task.status === 'failed' || task.status === 'cancelled')"
              type="danger"
              size="small"
              @click="deleteTask"
            >
              Delete Task
            </el-button>
          </div>
        </div>
      </template>

      <template v-if="task">
        <!-- Progress bar -->
        <div class="progress-section">
          <div class="progress-header">
            <span class="progress-title">Progress</span>
            <span class="progress-value">{{ task.progress }}%</span>
          </div>
          <el-progress
            :percentage="task.progress"
            :status="getProgressStatus(task.status)"
            :stroke-width="20"
          />
        </div>

        <!-- Basic info -->
        <el-descriptions
          :column="2"
          border
          class="info-section"
        >
          <el-descriptions-item label="Task ID">
            {{ task.id }}
          </el-descriptions-item>
          <el-descriptions-item label="Task Name">
            {{ task.name }}
          </el-descriptions-item>
          <el-descriptions-item label="Type">
            <el-tag
              size="small"
              effect="plain"
            >
              {{ formatTaskType(task.type) }}
            </el-tag>
          </el-descriptions-item>
          <el-descriptions-item label="Created By">
            {{ task.created_by_name || `User #${task.created_by}` }}
          </el-descriptions-item>
          <el-descriptions-item label="Created At">
            {{ formatDate(task.created_at) }}
          </el-descriptions-item>
          <el-descriptions-item label="Started At">
            {{ formatDate(task.started_at) }}
          </el-descriptions-item>
          <el-descriptions-item label="Completed At">
            {{ formatDate(task.completed_at) }}
          </el-descriptions-item>
          <el-descriptions-item label="Duration">
            {{ computeDuration() }}
          </el-descriptions-item>
        </el-descriptions>

        <!-- Error message (for failed tasks) -->
        <el-card
          v-if="task.error_message"
          shadow="never"
          class="error-card"
        >
          <template #header>
            <span class="error-header">
              <el-icon><WarningFilled /></el-icon>
              Error Details
            </span>
          </template>
          <el-alert
            :title="task.error_message"
            type="error"
            :closable="false"
            show-icon
          />
        </el-card>

        <!-- Result data (for completed tasks) -->
        <el-card
          v-if="task.result && Object.keys(task.result).length > 0"
          shadow="never"
          class="result-card"
        >
          <template #header>
            <span>Task Result</span>
          </template>
          <el-descriptions
            :column="2"
            border
          >
            <el-descriptions-item
              v-for="(value, key) in task.result"
              :key="String(key)"
              :label="String(key)"
            >
              {{ typeof value === 'object' ? JSON.stringify(value, null, 2) : String(value) }}
            </el-descriptions-item>
          </el-descriptions>
        </el-card>

        <!-- Task logs -->
        <el-card
          v-if="task.logs && task.logs.length > 0"
          shadow="never"
          class="logs-card"
        >
          <template #header>
            <span>Task Logs</span>
          </template>
          <div class="task-log-entries">
            <div
              v-for="(entry, index) in task.logs"
              :key="index"
              :class="['log-entry', `log-level-${entry.level}`]"
            >
              <span class="log-timestamp">{{ formatDate(entry.timestamp) }}</span>
              <el-tag
                :type="getLogLevelTagType(entry.level)"
                size="small"
                class="log-level"
              >
                {{ entry.level.toUpperCase() }}
              </el-tag>
              <span class="log-message">{{ entry.message }}</span>
            </div>
          </div>
        </el-card>
      </template>

      <el-empty
        v-else-if="!loading"
        description="Task not found"
      />
    </el-card>
  </div>
</template>

<script setup lang="ts">
import { ref, onMounted, onBeforeUnmount } from 'vue'
import { useRouter, useRoute } from 'vue-router'
import { ElMessage, ElMessageBox } from 'element-plus'
import { Back, WarningFilled } from '@element-plus/icons-vue'
import tasksApi, { type TaskDetailResponse, type TaskStatus } from '@/api/tasks'

const router = useRouter()
const route = useRoute()

// State
const loading = ref(false)
const task = ref<TaskDetailResponse | null>(null)
let pollingTimer: number | null = null

// Data loading
const loadTask = async () => {
  const taskId = route.params.id as string
  if (!taskId) {
    ElMessage.error('Invalid task ID')
    goBack()
    return
  }

  loading.value = true
  try {
    task.value = await tasksApi.getById(taskId)
  } catch {
    ElMessage.error('Failed to load task details')
  } finally {
    loading.value = false
  }
}

// Helpers
const formatDate = (dateStr: string | null): string => {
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

const getLogLevelTagType = (level: string): string => {
  const map: Record<string, string> = {
    info: 'primary',
    warn: 'warning',
    error: 'danger',
    debug: 'info'
  }
  return map[level] || 'info'
}

const computeDuration = (): string => {
  if (!task.value) return '-'
  const start = task.value.started_at || task.value.created_at
  const end = task.value.completed_at || new Date().toISOString()
  const diffMs = new Date(end).getTime() - new Date(start).getTime()
  const hours = Math.floor(diffMs / (1000 * 60 * 60))
  const minutes = Math.floor((diffMs % (1000 * 60 * 60)) / (1000 * 60))
  const seconds = Math.floor((diffMs % (1000 * 60)) / 1000)
  if (hours > 0) return `${hours}h ${minutes}m ${seconds}s`
  if (minutes > 0) return `${minutes}m ${seconds}s`
  return `${seconds}s`
}

// Actions
const goBack = () => {
  router.push('/admin/tasks')
}

const cancelTask = async () => {
  if (!task.value) return
  try {
    await ElMessageBox.confirm(
      `Cancel task "${task.value.name}"?`,
      'Confirm Cancel',
      { type: 'warning' }
    )
    await tasksApi.cancel(task.value.id)
    ElMessage.success('Task cancelled')
    loadTask()
  } catch (error) {
    if (error !== 'cancel') {
      ElMessage.error('Failed to cancel task')
    }
  }
}

const retryTask = async () => {
  if (!task.value) return
  try {
    await tasksApi.retry(task.value.id)
    ElMessage.success('Task retry initiated')
    loadTask()
  } catch {
    ElMessage.error('Failed to retry task')
  }
}

const deleteTask = async () => {
  if (!task.value) return
  try {
    await ElMessageBox.confirm(
      `Delete task "${task.value.name}"? This action cannot be undone.`,
      'Confirm Delete',
      { type: 'warning' }
    )
    await tasksApi.delete(task.value.id)
    ElMessage.success('Task deleted')
    goBack()
  } catch (error) {
    if (error !== 'cancel') {
      ElMessage.error('Failed to delete task')
    }
  }
}

// Lifecycle - poll for running tasks
onMounted(() => {
  loadTask()
  pollingTimer = window.setInterval(() => {
    if (task.value && (task.value.status === 'running' || task.value.status === 'pending')) {
      loadTask()
    }
  }, 5000)
})

onBeforeUnmount(() => {
  if (pollingTimer !== null) {
    window.clearInterval(pollingTimer)
    pollingTimer = null
  }
})
</script>

<style scoped>
.task-detail {
  padding: 20px;
}

.back-bar {
  margin-bottom: 16px;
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

.progress-section {
  margin-bottom: 24px;
  padding: 16px 20px;
  background: #f8fafc;
  border-radius: 8px;
}

.progress-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 12px;
}

.progress-title {
  font-size: 15px;
  font-weight: 600;
  color: #303133;
}

.progress-value {
  font-size: 18px;
  font-weight: 700;
  color: #303133;
}

.info-section {
  margin-bottom: 20px;
}

.error-card {
  margin-bottom: 20px;
}

.error-header {
  display: flex;
  align-items: center;
  gap: 6px;
  color: #f56c6c;
}

.result-card {
  margin-bottom: 20px;
}

.logs-card {
  margin-bottom: 20px;
}

.task-log-entries {
  display: flex;
  flex-direction: column;
  gap: 6px;
  max-height: 400px;
  overflow-y: auto;
  font-family: 'Consolas', 'Monaco', monospace;
  font-size: 13px;
}

.log-entry {
  display: flex;
  align-items: flex-start;
  gap: 10px;
  padding: 8px 12px;
  border-radius: 6px;
  background: #f5f7fa;
}

.log-entry.log-level-error {
  background: #fef0f0;
}

.log-entry.log-level-warn {
  background: #fdf6ec;
}

.log-timestamp {
  color: #909399;
  white-space: nowrap;
  font-size: 12px;
  min-width: 160px;
}

.log-level {
  min-width: 50px;
}

.log-message {
  color: #303133;
  word-break: break-word;
}
</style>
