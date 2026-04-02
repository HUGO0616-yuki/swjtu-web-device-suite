<template>
  <div class="log-detail">
    <!-- Back navigation -->
    <div class="back-bar">
      <el-button
        type="primary"
        link
        @click="goBack"
      >
        <el-icon><Back /></el-icon>
        Back to Logs
      </el-button>
    </div>

    <el-card v-loading="loading">
      <template #header>
        <div class="card-header">
          <span>Log Detail</span>
          <div class="header-actions">
            <el-tag
              v-if="log && log.status_code"
              :type="getStatusCodeType(log.status_code)"
            >
              HTTP {{ log.status_code }}
            </el-tag>
            <el-tag
              v-if="log"
              :type="log.service === 'shared-service' ? 'warning' : 'primary'"
              effect="plain"
            >
              {{ log.service }}
            </el-tag>
          </div>
        </div>
      </template>

      <template v-if="log">
        <!-- Basic info -->
        <el-descriptions
          :column="2"
          border
          class="info-section"
        >
          <el-descriptions-item label="Log ID">
            {{ log.id }}
          </el-descriptions-item>
          <el-descriptions-item label="Time">
            {{ formatDate(log.created_at) }}
          </el-descriptions-item>
          <el-descriptions-item label="User">
            {{ log.username || `User #${log.user_id}` }}
          </el-descriptions-item>
          <el-descriptions-item label="User ID">
            {{ log.user_id }}
          </el-descriptions-item>
          <el-descriptions-item label="Action">
            {{ getActionText(log.action) }}
          </el-descriptions-item>
          <el-descriptions-item label="Service">
            {{ log.service }}
          </el-descriptions-item>
        </el-descriptions>

        <!-- Resource info -->
        <el-card
          shadow="never"
          class="section-card"
        >
          <template #header>
            <span>Resource Information</span>
          </template>
          <el-descriptions
            :column="2"
            border
          >
            <el-descriptions-item label="Resource Type">
              {{ log.resource_type || '-' }}
            </el-descriptions-item>
            <el-descriptions-item label="Resource ID">
              {{ log.resource_id || '-' }}
            </el-descriptions-item>
            <el-descriptions-item
              label="Resource Name"
              :span="2"
            >
              {{ log.resource_name || '-' }}
            </el-descriptions-item>
            <el-descriptions-item label="Project ID">
              {{ log.project_id || '-' }}
            </el-descriptions-item>
          </el-descriptions>
        </el-card>

        <!-- Request info -->
        <el-card
          shadow="never"
          class="section-card"
        >
          <template #header>
            <span>Request Information</span>
          </template>
          <el-descriptions
            :column="2"
            border
          >
            <el-descriptions-item label="Request ID">
              {{ log.request_id || '-' }}
            </el-descriptions-item>
            <el-descriptions-item label="Status Code">
              <el-tag
                v-if="log.status_code"
                :type="getStatusCodeType(log.status_code)"
                size="small"
              >
                {{ log.status_code }}
              </el-tag>
              <span v-else>-</span>
            </el-descriptions-item>
            <el-descriptions-item label="Method">
              <el-tag
                v-if="log.method"
                size="small"
                :type="getMethodTagType(log.method)"
              >
                {{ log.method }}
              </el-tag>
              <span v-else>-</span>
            </el-descriptions-item>
            <el-descriptions-item label="Path">
              <code class="path-code">{{ log.path || '-' }}</code>
            </el-descriptions-item>
            <el-descriptions-item label="IP Address">
              {{ log.ip_address || '-' }}
            </el-descriptions-item>
            <el-descriptions-item label="Response Time">
              <span v-if="log.response_time_ms != null">
                {{ log.response_time_ms }}ms
              </span>
              <span v-else>-</span>
            </el-descriptions-item>
            <el-descriptions-item
              label="User Agent"
              :span="2"
            >
              {{ log.user_agent || '-' }}
            </el-descriptions-item>
          </el-descriptions>
        </el-card>

        <!-- Error message (for failed requests) -->
        <el-card
          v-if="log.error_message"
          shadow="never"
          class="section-card"
        >
          <template #header>
            <span class="error-header">
              <el-icon><WarningFilled /></el-icon>
              Error Information
            </span>
          </template>
          <el-alert
            :title="log.error_message"
            type="error"
            :closable="false"
            show-icon
          />
        </el-card>

        <!-- Details JSON -->
        <el-card
          v-if="log.details && Object.keys(log.details).length > 0"
          shadow="never"
          class="section-card"
        >
          <template #header>
            <span>Additional Details</span>
          </template>
          <pre class="details-json">{{ JSON.stringify(log.details, null, 2) }}</pre>
        </el-card>
      </template>

      <el-empty
        v-else-if="!loading"
        description="Log entry not found"
      />
    </el-card>
  </div>
</template>

<script setup lang="ts">
import { ref, onMounted } from 'vue'
import { useRouter, useRoute } from 'vue-router'
import { ElMessage } from 'element-plus'
import { Back, WarningFilled } from '@element-plus/icons-vue'
import logsApi, { type LogDetailResponse } from '@/api/logs'

const router = useRouter()
const route = useRoute()

// State
const loading = ref(false)
const log = ref<LogDetailResponse | null>(null)

// Data loading
const loadLog = async () => {
  const logId = route.params.id as string
  if (!logId) {
    ElMessage.error('Invalid log ID')
    goBack()
    return
  }

  loading.value = true
  try {
    log.value = await logsApi.getById(logId)
  } catch {
    ElMessage.error('Failed to load log details')
  } finally {
    loading.value = false
  }
}

// Helpers
const formatDate = (dateStr: string | null): string => {
  if (!dateStr) return '-'
  return new Date(dateStr).toLocaleString()
}

const getActionText = (action: string): string => {
  const map: Record<string, string> = {
    auth_login_success: 'Login Success',
    auth_login_failed: 'Login Failed',
    auth_login_locked: 'Account Locked',
    auth_register_success: 'Register',
    auth_logout: 'Logout',
    document_upload: 'Upload Document',
    document_view: 'View Document',
    document_preview: 'Preview Document',
    document_download: 'Download Document',
    document_submit: 'Submit for Approval',
    document_approve: 'Approve Document',
    document_reject: 'Reject Document',
    document_resubmit: 'Resubmit Document',
    document_update: 'Update Document',
    document_delete: 'Delete Document',
    document_backup: 'Backup Document',
    document_restore: 'Restore Document',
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
  if (code >= 300 && code < 400) return 'info'
  if (code >= 400 && code < 500) return 'warning'
  if (code >= 500) return 'danger'
  return 'info'
}

const getMethodTagType = (method: string): string => {
  const map: Record<string, string> = {
    GET: 'success',
    POST: 'primary',
    PUT: 'warning',
    PATCH: 'warning',
    DELETE: 'danger'
  }
  return map[method.toUpperCase()] || 'info'
}

// Actions
const goBack = () => {
  router.push('/admin/logs')
}

onMounted(() => {
  loadLog()
})
</script>

<style scoped>
.log-detail {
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

.info-section {
  margin-bottom: 20px;
}

.section-card {
  margin-bottom: 20px;
}

.error-header {
  display: flex;
  align-items: center;
  gap: 6px;
  color: #f56c6c;
}

.path-code {
  font-family: 'Consolas', 'Monaco', monospace;
  font-size: 13px;
  background: #f5f7fa;
  padding: 2px 6px;
  border-radius: 4px;
  color: #606266;
}

.details-json {
  font-family: 'Consolas', 'Monaco', monospace;
  font-size: 13px;
  line-height: 1.6;
  background: #f5f7fa;
  padding: 16px;
  border-radius: 8px;
  overflow-x: auto;
  margin: 0;
  color: #303133;
  white-space: pre-wrap;
  word-break: break-word;
}
</style>
