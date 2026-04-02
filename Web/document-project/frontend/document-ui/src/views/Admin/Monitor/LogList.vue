<template>
  <div class="log-list">
    <!-- Toolbar -->
    <el-card
      shadow="never"
      class="toolbar-card"
    >
      <div class="toolbar">
        <div class="toolbar-left">
          <el-input
            v-model="searchKeyword"
            placeholder="Search keyword"
            clearable
            style="width: 200px"
            @clear="loadLogs"
            @keyup.enter="loadLogs"
          >
            <template #prefix>
              <el-icon><Search /></el-icon>
            </template>
          </el-input>

          <el-select
            v-model="actionFilter"
            placeholder="Action type"
            clearable
            @change="loadLogs"
          >
            <el-option
              v-for="opt in actionOptions"
              :key="opt.value"
              :label="opt.label"
              :value="opt.value"
            />
          </el-select>

          <el-select
            v-model="serviceFilter"
            placeholder="Service"
            clearable
            @change="loadLogs"
          >
            <el-option
              label="Document Service"
              value="document-service"
            />
            <el-option
              label="Shared Service"
              value="shared-service"
            />
          </el-select>

          <el-date-picker
            v-model="dateRange"
            type="datetimerange"
            range-separator="-"
            start-placeholder="Start date"
            end-placeholder="End date"
            format="YYYY-MM-DD HH:mm"
            value-format="YYYY-MM-DDTHH:mm:ss"
            @change="loadLogs"
          />
        </div>

        <div class="toolbar-right">
          <el-button
            @click="exportLogs"
          >
            <el-icon><Download /></el-icon>
            Export
          </el-button>
          <el-button
            type="primary"
            @click="loadLogs"
          >
            <el-icon><Refresh /></el-icon>
            Refresh
          </el-button>
        </div>
      </div>
    </el-card>

    <!-- Table -->
    <el-card
      shadow="never"
      class="table-card"
    >
      <el-table
        v-loading="loading"
        :data="logs"
        stripe
        style="width: 100%"
      >
        <el-table-column
          prop="id"
          label="Log ID"
          width="100"
          show-overflow-tooltip
        >
          <template #default="{ row }">
            <el-button
              type="primary"
              link
              size="small"
              @click="viewLog(row)"
            >
              {{ String(row.id).substring(0, 8) }}
            </el-button>
          </template>
        </el-table-column>

        <el-table-column
          prop="created_at"
          label="Time"
          width="170"
        >
          <template #default="{ row }">
            {{ formatDate(row.created_at) }}
          </template>
        </el-table-column>

        <el-table-column
          prop="username"
          label="User"
          width="120"
        />

        <el-table-column
          prop="service"
          label="Service"
          width="140"
        >
          <template #default="{ row }">
            <el-tag
              size="small"
              effect="plain"
              :type="row.service === 'shared-service' ? 'warning' : 'primary'"
            >
              {{ row.service }}
            </el-tag>
          </template>
        </el-table-column>

        <el-table-column
          prop="action"
          label="Action"
          width="170"
        >
          <template #default="{ row }">
            {{ getActionText(row.action) }}
          </template>
        </el-table-column>

        <el-table-column
          prop="resource_name"
          label="Resource"
          min-width="180"
          show-overflow-tooltip
        />

        <el-table-column
          label="Status"
          width="90"
        >
          <template #default="{ row }">
            <el-tag
              v-if="row.status_code"
              :type="getStatusCodeType(row.status_code)"
              size="small"
            >
              {{ row.status_code }}
            </el-tag>
            <span v-else>-</span>
          </template>
        </el-table-column>

        <el-table-column
          label="Response"
          width="100"
        >
          <template #default="{ row }">
            <span v-if="row.response_time_ms != null">
              {{ row.response_time_ms }}ms
            </span>
            <span v-else>-</span>
          </template>
        </el-table-column>

        <el-table-column
          prop="ip_address"
          label="IP"
          width="140"
        />

        <el-table-column
          label="Actions"
          width="100"
          fixed="right"
        >
          <template #default="{ row }">
            <el-button
              type="primary"
              link
              size="small"
              @click="viewLog(row)"
            >
              Details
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
          @size-change="loadLogs"
          @current-change="loadLogs"
        />
      </div>
    </el-card>
  </div>
</template>

<script setup lang="ts">
import { ref, reactive, onMounted } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import { Search, Refresh, Download } from '@element-plus/icons-vue'
import logsApi, { type LogEntry } from '@/api/logs'

const router = useRouter()

// State
const loading = ref(false)
const logs = ref<LogEntry[]>([])
const searchKeyword = ref('')
const actionFilter = ref('')
const serviceFilter = ref('')
const dateRange = ref<[string, string] | null>(null)

const pagination = reactive({
  page: 1,
  pageSize: 20,
  total: 0
})

// Action options for filter dropdown
const actionOptions = [
  { label: 'Login', value: 'auth_login_success' },
  { label: 'Login Failed', value: 'auth_login_failed' },
  { label: 'Upload Document', value: 'document_upload' },
  { label: 'View Document', value: 'document_view' },
  { label: 'Download Document', value: 'document_download' },
  { label: 'Submit Approval', value: 'document_submit' },
  { label: 'Approve Document', value: 'document_approve' },
  { label: 'Reject Document', value: 'document_reject' },
  { label: 'Delete Document', value: 'document_delete' },
  { label: 'Create Project', value: 'project_create' },
  { label: 'Update Project', value: 'project_update' },
  { label: 'Backup Document', value: 'document_backup' }
]

// Data loading
const loadLogs = async () => {
  loading.value = true
  try {
    const params: Record<string, unknown> = {
      page: pagination.page,
      page_size: pagination.pageSize
    }
    if (searchKeyword.value) params.keyword = searchKeyword.value
    if (actionFilter.value) params.action = actionFilter.value
    if (serviceFilter.value) params.service = serviceFilter.value
    if (dateRange.value) {
      params.start_date = dateRange.value[0]
      params.end_date = dateRange.value[1]
    }
    const data = await logsApi.list(params as Parameters<typeof logsApi.list>[0])
    logs.value = data.items
    pagination.total = data.total
  } catch {
    ElMessage.error('Failed to load logs')
  } finally {
    loading.value = false
  }
}

// Helpers
const formatDate = (dateStr: string): string => {
  if (!dateStr) return '-'
  return new Date(dateStr).toLocaleString()
}

const getActionText = (action: string): string => {
  const map: Record<string, string> = {
    auth_login_success: 'Login',
    auth_login_failed: 'Login Failed',
    auth_login_locked: 'Account Locked',
    auth_register_success: 'Register',
    auth_logout: 'Logout',
    document_upload: 'Upload',
    document_view: 'View',
    document_preview: 'Preview',
    document_download: 'Download',
    document_submit: 'Submit',
    document_approve: 'Approve',
    document_reject: 'Reject',
    document_resubmit: 'Resubmit',
    document_update: 'Update',
    document_delete: 'Delete',
    document_backup: 'Backup',
    document_restore: 'Restore',
    project_create: 'Create Project',
    project_update: 'Update Project',
    project_delete: 'Delete Project',
    member_request_create: 'Join Request',
    member_request_approve: 'Approve Member',
    member_request_reject: 'Reject Member',
    disk_create: 'Create Disk',
    disk_update: 'Update Disk',
    folder_create: 'Create Folder',
    folder_update: 'Update Folder'
  }
  return map[action] || action
}

const getStatusCodeType = (code: number): string => {
  if (code >= 200 && code < 300) return 'success'
  if (code >= 400 && code < 500) return 'warning'
  if (code >= 500) return 'danger'
  return 'info'
}

// Actions
const viewLog = (log: LogEntry) => {
  router.push(`/admin/logs/${log.id}`)
}

const exportLogs = async () => {
  try {
    const params: Record<string, unknown> = { format: 'csv' }
    if (actionFilter.value) params.action = actionFilter.value
    if (serviceFilter.value) params.service = serviceFilter.value
    if (dateRange.value) {
      params.start_date = dateRange.value[0]
      params.end_date = dateRange.value[1]
    }
    const blob = await logsApi.export(params as Parameters<typeof logsApi.export>[0]) as unknown as Blob
    const url = window.URL.createObjectURL(blob)
    const link = document.createElement('a')
    link.href = url
    link.download = `logs-export-${new Date().toISOString().slice(0, 10)}.csv`
    document.body.appendChild(link)
    link.click()
    document.body.removeChild(link)
    window.URL.revokeObjectURL(url)
    ElMessage.success('Logs exported successfully')
  } catch {
    ElMessage.error('Failed to export logs')
  }
}

onMounted(() => {
  loadLogs()
})
</script>

<style scoped>
.log-list {
  padding: 20px;
}

.toolbar-card {
  margin-bottom: 20px;
}

.toolbar {
  display: flex;
  justify-content: space-between;
  align-items: center;
  flex-wrap: wrap;
  gap: 12px;
}

.toolbar-left {
  display: flex;
  gap: 12px;
  flex-wrap: wrap;
  align-items: center;
}

.toolbar-right {
  display: flex;
  gap: 12px;
}

.table-card {
  margin-bottom: 20px;
}

.pagination {
  margin-top: 20px;
  display: flex;
  justify-content: flex-end;
}
</style>
