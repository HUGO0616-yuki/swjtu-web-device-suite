<template>
  <div class="session-list">
    <!-- Toolbar -->
    <el-card
      shadow="never"
      class="toolbar-card"
    >
      <div class="toolbar">
        <div class="toolbar-left">
          <el-input
            v-model="searchUsername"
            placeholder="Search username"
            clearable
            style="width: 220px"
            @clear="loadSessions"
            @keyup.enter="loadSessions"
          >
            <template #prefix>
              <el-icon><Search /></el-icon>
            </template>
          </el-input>

          <el-select
            v-model="expiredFilter"
            placeholder="Session status"
            clearable
            @change="loadSessions"
          >
            <el-option
              label="Active"
              :value="false"
            />
            <el-option
              label="Expired"
              :value="true"
            />
          </el-select>
        </div>

        <div class="toolbar-right">
          <el-button
            type="danger"
            plain
            :disabled="selectedIds.length === 0"
            @click="revokeSelected"
          >
            <el-icon><Delete /></el-icon>
            Revoke Selected ({{ selectedIds.length }})
          </el-button>
          <el-button
            type="primary"
            @click="loadSessions"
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
        :data="sessions"
        stripe
        style="width: 100%"
        @selection-change="handleSelectionChange"
      >
        <el-table-column
          type="selection"
          width="50"
        />

        <el-table-column
          prop="id"
          label="Session ID"
          width="120"
          show-overflow-tooltip
        >
          <template #default="{ row }">
            <el-button
              type="primary"
              link
              size="small"
              @click="viewSession(row)"
            >
              {{ row.id.substring(0, 8) }}
            </el-button>
          </template>
        </el-table-column>

        <el-table-column
          prop="username"
          label="Username"
          width="140"
        />

        <el-table-column
          prop="ip_address"
          label="IP Address"
          width="150"
        />

        <el-table-column
          label="User Agent"
          min-width="200"
          show-overflow-tooltip
        >
          <template #default="{ row }">
            {{ formatUserAgent(row.user_agent) }}
          </template>
        </el-table-column>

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
          prop="last_active_at"
          label="Last Active"
          width="170"
        >
          <template #default="{ row }">
            {{ formatDate(row.last_active_at) }}
          </template>
        </el-table-column>

        <el-table-column
          label="Status"
          width="110"
        >
          <template #default="{ row }">
            <el-tag
              v-if="row.is_current"
              type="success"
              size="small"
            >
              Current
            </el-tag>
            <el-tag
              v-else-if="row.is_expired"
              type="info"
              size="small"
            >
              Expired
            </el-tag>
            <el-tag
              v-else
              type="primary"
              size="small"
            >
              Active
            </el-tag>
          </template>
        </el-table-column>

        <el-table-column
          label="Actions"
          width="140"
          fixed="right"
        >
          <template #default="{ row }">
            <el-button
              type="primary"
              link
              size="small"
              @click="viewSession(row)"
            >
              Details
            </el-button>
            <el-button
              v-if="!row.is_expired && !row.is_current"
              type="danger"
              link
              size="small"
              @click="revokeSession(row)"
            >
              Revoke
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
          @size-change="loadSessions"
          @current-change="loadSessions"
        />
      </div>
    </el-card>
  </div>
</template>

<script setup lang="ts">
import { ref, reactive, onMounted } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage, ElMessageBox } from 'element-plus'
import { Search, Refresh, Delete } from '@element-plus/icons-vue'
import sessionsApi, { type Session } from '@/api/sessions'

const router = useRouter()

// State
const loading = ref(false)
const sessions = ref<Session[]>([])
const selectedIds = ref<string[]>([])
const searchUsername = ref('')
const expiredFilter = ref<boolean | string>('')

const pagination = reactive({
  page: 1,
  pageSize: 20,
  total: 0
})

// Data loading
const loadSessions = async () => {
  loading.value = true
  try {
    const data = await sessionsApi.list({
      page: pagination.page,
      page_size: pagination.pageSize,
      username: searchUsername.value || undefined,
      is_expired: typeof expiredFilter.value === 'boolean' ? expiredFilter.value : undefined
    })
    sessions.value = data.items
    pagination.total = data.total
  } catch {
    ElMessage.error('Failed to load sessions')
  } finally {
    loading.value = false
  }
}

// Helpers
const formatDate = (dateStr: string): string => {
  return new Date(dateStr).toLocaleString()
}

const formatUserAgent = (ua: string): string => {
  if (!ua) return '-'
  // Extract browser name from user agent for readability
  if (ua.includes('Chrome')) return 'Chrome - ' + ua.substring(0, 60) + '...'
  if (ua.includes('Firefox')) return 'Firefox - ' + ua.substring(0, 60) + '...'
  if (ua.includes('Safari')) return 'Safari - ' + ua.substring(0, 60) + '...'
  return ua.substring(0, 80)
}

const handleSelectionChange = (selection: Session[]) => {
  selectedIds.value = selection
    .filter((s) => !s.is_expired && !s.is_current)
    .map((s) => s.id)
}

// Actions
const viewSession = (session: Session) => {
  router.push(`/admin/sessions/${session.id}`)
}

const revokeSession = async (session: Session) => {
  try {
    await ElMessageBox.confirm(
      `Revoke session for "${session.username}" (${session.ip_address})?`,
      'Confirm Revoke',
      { type: 'warning' }
    )
    await sessionsApi.revoke(session.id)
    ElMessage.success('Session revoked')
    loadSessions()
  } catch (error) {
    if (error !== 'cancel') {
      ElMessage.error('Failed to revoke session')
    }
  }
}

const revokeSelected = async () => {
  try {
    await ElMessageBox.confirm(
      `Revoke ${selectedIds.value.length} selected session(s)?`,
      'Confirm Revoke',
      { type: 'warning' }
    )
    for (const id of selectedIds.value) {
      await sessionsApi.revoke(id)
    }
    ElMessage.success('Selected sessions revoked')
    loadSessions()
  } catch (error) {
    if (error !== 'cancel') {
      ElMessage.error('Failed to revoke sessions')
    }
  }
}

onMounted(() => {
  loadSessions()
})
</script>

<style scoped>
.session-list {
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

.table-card {
  margin-bottom: 20px;
}

.pagination {
  margin-top: 20px;
  display: flex;
  justify-content: flex-end;
}
</style>
