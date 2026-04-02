<template>
  <div class="session-detail">
    <!-- Back navigation -->
    <div class="back-bar">
      <el-button
        type="primary"
        link
        @click="goBack"
      >
        <el-icon><Back /></el-icon>
        Back to Sessions
      </el-button>
    </div>

    <el-card v-loading="loading">
      <template #header>
        <div class="card-header">
          <span>Session Detail</span>
          <div class="header-actions">
            <el-tag
              v-if="session"
              :type="session.is_current ? 'success' : session.is_expired ? 'info' : 'primary'"
            >
              {{ session.is_current ? 'Current' : session.is_expired ? 'Expired' : 'Active' }}
            </el-tag>
            <el-button
              v-if="session && !session.is_expired && !session.is_current"
              type="danger"
              size="small"
              @click="revokeSession"
            >
              Revoke Session
            </el-button>
          </div>
        </div>
      </template>

      <template v-if="session">
        <!-- Basic info -->
        <el-descriptions
          :column="2"
          border
          class="info-section"
        >
          <el-descriptions-item label="Session ID">
            {{ session.id }}
          </el-descriptions-item>
          <el-descriptions-item label="User ID">
            {{ session.user_id }}
          </el-descriptions-item>
          <el-descriptions-item label="Username">
            {{ session.username }}
          </el-descriptions-item>
          <el-descriptions-item label="IP Address">
            {{ session.ip_address }}
          </el-descriptions-item>
          <el-descriptions-item label="Created At">
            {{ formatDate(session.created_at) }}
          </el-descriptions-item>
          <el-descriptions-item label="Last Active At">
            {{ formatDate(session.last_active_at) }}
          </el-descriptions-item>
          <el-descriptions-item
            label="User Agent"
            :span="2"
          >
            {{ session.user_agent || '-' }}
          </el-descriptions-item>
        </el-descriptions>

        <!-- Session duration -->
        <el-card
          shadow="never"
          class="duration-card"
        >
          <template #header>
            <span>Session Duration</span>
          </template>
          <div class="duration-content">
            <div class="duration-item">
              <span class="duration-label">Created</span>
              <span class="duration-value">{{ formatDate(session.created_at) }}</span>
            </div>
            <div class="duration-item">
              <span class="duration-label">Last Active</span>
              <span class="duration-value">{{ formatDate(session.last_active_at) }}</span>
            </div>
            <div class="duration-item">
              <span class="duration-label">Duration</span>
              <span class="duration-value">{{ computeDuration(session.created_at, session.last_active_at) }}</span>
            </div>
          </div>
        </el-card>

        <!-- Metadata (if available) -->
        <el-card
          v-if="session.metadata && Object.keys(session.metadata).length > 0"
          shadow="never"
          class="metadata-card"
        >
          <template #header>
            <span>Session Metadata</span>
          </template>
          <el-descriptions
            :column="2"
            border
          >
            <el-descriptions-item
              v-for="(value, key) in session.metadata"
              :key="String(key)"
              :label="String(key)"
            >
              {{ typeof value === 'object' ? JSON.stringify(value) : String(value) }}
            </el-descriptions-item>
          </el-descriptions>
        </el-card>
      </template>

      <el-empty
        v-else-if="!loading"
        description="Session not found"
      />
    </el-card>
  </div>
</template>

<script setup lang="ts">
import { ref, onMounted } from 'vue'
import { useRouter, useRoute } from 'vue-router'
import { ElMessage, ElMessageBox } from 'element-plus'
import { Back } from '@element-plus/icons-vue'
import sessionsApi, { type SessionDetailResponse } from '@/api/sessions'

const router = useRouter()
const route = useRoute()

// State
const loading = ref(false)
const session = ref<SessionDetailResponse | null>(null)

// Data loading
const loadSession = async () => {
  const sessionId = route.params.id as string
  if (!sessionId) {
    ElMessage.error('Invalid session ID')
    goBack()
    return
  }

  loading.value = true
  try {
    session.value = await sessionsApi.getById(sessionId)
  } catch {
    ElMessage.error('Failed to load session details')
  } finally {
    loading.value = false
  }
}

// Helpers
const formatDate = (dateStr: string | null): string => {
  if (!dateStr) return '-'
  return new Date(dateStr).toLocaleString()
}

const computeDuration = (start: string, end: string): string => {
  const startTime = new Date(start).getTime()
  const endTime = new Date(end).getTime()
  const diffMs = endTime - startTime
  const hours = Math.floor(diffMs / (1000 * 60 * 60))
  const minutes = Math.floor((diffMs % (1000 * 60 * 60)) / (1000 * 60))
  const seconds = Math.floor((diffMs % (1000 * 60)) / 1000)
  if (hours > 0) return `${hours}h ${minutes}m ${seconds}s`
  if (minutes > 0) return `${minutes}m ${seconds}s`
  return `${seconds}s`
}

// Actions
const goBack = () => {
  router.push('/admin/sessions')
}

const revokeSession = async () => {
  if (!session.value) return
  try {
    await ElMessageBox.confirm(
      `Revoke session for "${session.value.username}" (${session.value.ip_address})?`,
      'Confirm Revoke',
      { type: 'warning' }
    )
    await sessionsApi.revoke(session.value.id)
    ElMessage.success('Session revoked successfully')
    goBack()
  } catch (error) {
    if (error !== 'cancel') {
      ElMessage.error('Failed to revoke session')
    }
  }
}

onMounted(() => {
  loadSession()
})
</script>

<style scoped>
.session-detail {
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

.duration-card {
  margin-bottom: 20px;
}

.duration-content {
  display: flex;
  gap: 40px;
  flex-wrap: wrap;
}

.duration-item {
  display: flex;
  flex-direction: column;
  gap: 4px;
}

.duration-label {
  font-size: 12px;
  color: #909399;
}

.duration-value {
  font-size: 15px;
  font-weight: 500;
  color: #303133;
}

.metadata-card {
  margin-bottom: 20px;
}
</style>
