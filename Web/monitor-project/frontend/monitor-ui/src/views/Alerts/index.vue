<template>
  <div class="alerts-page">
    <!-- 页面头部 -->
    <div class="page-header">
      <div class="header-left">
        <h1>告警管理</h1>
        <!-- WebSocket 连接状态 -->
        <el-tag :type="isConnected ? 'success' : 'info'" size="small" class="ws-status">
          {{ isConnected ? '实时连接已启用' : '实时连接未启用' }}
        </el-tag>
      </div>
      <div class="header-actions">
        <el-button type="primary" @click="refreshData" :loading="loading">
          <el-icon><Refresh /></el-icon>
          刷新
        </el-button>
        <el-button @click="showStatsDialog = true">
          <el-icon><DataAnalysis /></el-icon>
          统计
        </el-button>
        <el-button type="warning" @click="$router.push('/dashboard/alerts/rules')">
          <el-icon><Setting /></el-icon>
          规则配置
        </el-button>
      </div>
    </div>

    <!-- 告警统计卡片 -->
    <div class="stats-cards">
      <el-card class="stat-card" shadow="hover">
        <div class="stat-content">
          <div class="stat-value">{{ stats.firing_alerts }}</div>
          <div class="stat-label">触发中</div>
        </div>
        <el-icon class="stat-icon" color="#f56c6c"><Warning /></el-icon>
      </el-card>
      <el-card class="stat-card" shadow="hover">
        <div class="stat-content">
          <div class="stat-value">{{ stats.acknowledged_alerts }}</div>
          <div class="stat-label">已确认</div>
        </div>
        <el-icon class="stat-icon" color="#e6a23c"><CircleCheck /></el-icon>
      </el-card>
      <el-card class="stat-card" shadow="hover">
        <div class="stat-content">
          <div class="stat-value">{{ stats.resolved_alerts }}</div>
          <div class="stat-label">已解决</div>
        </div>
        <el-icon class="stat-icon" color="#67c23a"><SuccessFilled /></el-icon>
      </el-card>
      <el-card class="stat-card" shadow="hover">
        <div class="stat-content">
          <div class="stat-value">{{ stats.total_alerts }}</div>
          <div class="stat-label">总计</div>
        </div>
        <el-icon class="stat-icon" color="#409eff"><Document /></el-icon>
      </el-card>
    </div>

    <!-- 筛选条件 -->
    <el-card class="filter-card" shadow="never">
      <el-form :model="filterForm" inline>
        <el-form-item label="状态">
          <el-select v-model="filterForm.status" placeholder="全部状态" clearable style="width: 150px">
            <el-option label="触发中" value="firing" />
            <el-option label="已确认" value="acknowledged" />
            <el-option label="已解决" value="resolved" />
          </el-select>
        </el-form-item>

        <el-form-item label="严重程度">
          <el-select v-model="filterForm.severity" placeholder="全部" clearable style="width: 150px">
            <el-option label="紧急" value="emergency" />
            <el-option label="严重" value="critical" />
            <el-option label="警告" value="warning" />
            <el-option label="信息" value="info" />
          </el-select>
        </el-form-item>

        <el-form-item>
          <el-button type="primary" @click="applyFilter">查询</el-button>
          <el-button @click="resetFilter">重置</el-button>
        </el-form-item>
      </el-form>
    </el-card>

    <!-- 告警记录表格 -->
    <el-card class="table-card" shadow="never">
      <template #header>
        <span>告警记录</span>
        <el-tag class="count-tag" type="info">共 {{ filteredAlerts.length }} 条</el-tag>
      </template>

      <el-table
        :data="paginatedAlerts"
        v-loading="loading"
        stripe
        style="width: 100%"
        :default-sort="{ prop: 'last_fired_at', order: 'descending' }"
      >
        <el-table-column label="严重程度" width="100">
          <template #default="{ row }">
            <el-tag :type="getSeverityColor(row.severity)" size="small">
              {{ getSeverityLabel(row.severity) }}
            </el-tag>
          </template>
        </el-table-column>

        <el-table-column prop="rule_name" label="规则名称" width="180" />

        <el-table-column prop="source_name" label="来源" width="150" />

        <el-table-column prop="message" label="告警消息" min-width="250" show-overflow-tooltip />

        <el-table-column label="状态" width="100">
          <template #default="{ row }">
            <el-tag :type="getStatusColor(row.status)" size="small">
              {{ getStatusLabel(row.status) }}
            </el-tag>
          </template>
        </el-table-column>

        <el-table-column prop="firing_count" label="触发次数" width="90" align="center" />

        <el-table-column prop="last_fired_at" label="最后触发" width="170" sortable />

        <el-table-column label="操作" width="200" fixed="right">
          <template #default="{ row }">
            <el-button
              v-if="row.status === 'firing'"
              type="warning"
              link
              size="small"
              @click="acknowledgeAlert(row)"
            >
              确认
            </el-button>
            <el-button
              v-if="row.status !== 'resolved'"
              type="success"
              link
              size="small"
              @click="resolveAlert(row)"
            >
              解决
            </el-button>
            <el-button
              type="primary"
              link
              size="small"
              @click="viewDetail(row)"
            >
              详情
            </el-button>
          </template>
        </el-table-column>
      </el-table>

      <!-- 分页 -->
      <div class="pagination-wrapper">
        <el-pagination
          v-model:current-page="pagination.page"
          v-model:page-size="pagination.pageSize"
          :page-sizes="[10, 20, 50, 100]"
          :total="filteredAlerts.length"
          layout="total, sizes, prev, pager, next, jumper"
          @size-change="handleSizeChange"
          @current-change="handlePageChange"
        />
      </div>
    </el-card>

    <!-- 详情对话框 -->
    <el-dialog v-model="detailDialogVisible" title="告警详情" width="700px">
      <el-descriptions :column="2" border v-if="currentAlert">
        <el-descriptions-item label="告警ID">{{ currentAlert.alert_id }}</el-descriptions-item>
        <el-descriptions-item label="规则名称">{{ currentAlert.rule_name }}</el-descriptions-item>

        <el-descriptions-item label="严重程度">
          <el-tag :type="getSeverityColor(currentAlert.severity)" size="small">
            {{ getSeverityLabel(currentAlert.severity) }}
          </el-tag>
        </el-descriptions-item>
        <el-descriptions-item label="状态">
          <el-tag :type="getStatusColor(currentAlert.status)" size="small">
            {{ getStatusLabel(currentAlert.status) }}
          </el-tag>
        </el-descriptions-item>

        <el-descriptions-item label="来源">{{ currentAlert.source_name }}</el-descriptions-item>
        <el-descriptions-item label="来源ID">{{ currentAlert.source_id }}</el-descriptions-item>

        <el-descriptions-item label="触发值">{{ currentAlert.trigger_value }}</el-descriptions-item>
        <el-descriptions-item label="阈值">{{ currentAlert.threshold_value }}</el-descriptions-item>

        <el-descriptions-item label="首次触发">{{ currentAlert.first_fired_at }}</el-descriptions-item>
        <el-descriptions-item label="最后触发">{{ currentAlert.last_fired_at }}</el-descriptions-item>

        <el-descriptions-item label="触发次数" :span="2">{{ currentAlert.firing_count }}</el-descriptions-item>

        <el-descriptions-item label="告警消息" :span="2">{{ currentAlert.message }}</el-descriptions-item>

        <el-descriptions-item v-if="currentAlert.acknowledged_at" label="确认时间">
          {{ currentAlert.acknowledged_at }}
        </el-descriptions-item>
        <el-descriptions-item v-if="currentAlert.resolved_at" label="解决时间">
          {{ currentAlert.resolved_at }}
        </el-descriptions-item>
      </el-descriptions>

      <template #footer v-if="currentAlert && currentAlert.status !== 'resolved'">
        <el-button @click="detailDialogVisible = false">关闭</el-button>
        <el-button
          v-if="currentAlert.status === 'firing'"
          type="warning"
          @click="acknowledgeAlert(currentAlert); detailDialogVisible = false"
        >
          确认告警
        </el-button>
        <el-button
          type="success"
          @click="resolveAlert(currentAlert); detailDialogVisible = false"
        >
          解决告警
        </el-button>
      </template>
    </el-dialog>

    <!-- 确认对话框 -->
    <el-dialog v-model="ackDialogVisible" title="确认告警" width="500px">
      <el-form :model="ackForm" label-width="80px">
        <el-form-item label="备注">
          <el-input
            v-model="ackForm.comment"
            type="textarea"
            :rows="3"
            placeholder="请输入确认备注（可选）"
          />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="ackDialogVisible = false">取消</el-button>
        <el-button type="warning" @click="confirmAcknowledge" :loading="ackLoading">确认</el-button>
      </template>
    </el-dialog>

    <!-- 解决对话框 -->
    <el-dialog v-model="resolveDialogVisible" title="解决告警" width="500px">
      <el-form :model="resolveForm" label-width="80px">
        <el-form-item label="备注">
          <el-input
            v-model="resolveForm.comment"
            type="textarea"
            :rows="3"
            placeholder="请输入解决备注（可选）"
          />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="resolveDialogVisible = false">取消</el-button>
        <el-button type="success" @click="confirmResolve" :loading="resolveLoading">解决</el-button>
      </template>
    </el-dialog>

    <!-- 统计对话框 -->
    <el-dialog v-model="showStatsDialog" title="告警统计" width="600px">
      <div v-if="statsDetail" class="stats-detail">
        <h3>严重程度分布</h3>
        <div class="severity-stats">
          <div v-for="(count, severity) in statsDetail.severity_breakdown" :key="severity" class="stat-item">
            <el-tag :type="getSeverityColor(severity)">{{ getSeverityLabel(severity) }}</el-tag>
            <span class="count">{{ count }}</span>
          </div>
        </div>

        <h3>最近告警</h3>
        <el-table :data="statsDetail.recent_alerts" size="small" max-height="300">
          <el-table-column prop="alert_id" label="告警ID" width="150" show-overflow-tooltip />
          <el-table-column prop="rule_name" label="规则" width="150" />
          <el-table-column prop="severity" label="严重程度" width="80">
            <template #default="{ row }">
              <el-tag :type="getSeverityColor(row.severity)" size="small">
                {{ getSeverityLabel(row.severity) }}
              </el-tag>
            </template>
          </el-table-column>
          <el-table-column prop="last_fired_at" label="触发时间" width="150" />
        </el-table>
      </div>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { ref, onMounted, onUnmounted, computed } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import {
  Refresh, DataAnalysis, Warning, CircleCheck, SuccessFilled, Document, Setting
} from '@element-plus/icons-vue'
import { useWebSocket } from '@/composables/useWebSocket'

// API基础URL辅助函数（VITE_API_BASE_URL已包含/api/v1，这里使用不带/api/v1的基础URL）
const getApiBase = () => {
  const apiBase = import.meta.env.VITE_API_BASE_URL || 'http://localhost:8000/api/v1'
  return apiBase.replace('/api/v1', '')
}
const getToken = () => localStorage.getItem('access_token')

// 类型定义
interface AlertRecord {
  id: number
  rule_id: number
  rule_name: string
  alert_id: string
  severity: string
  status: string
  source_type: string
  source_id: string
  source_name: string
  trigger_value: string
  threshold_value: string
  message: string
  first_fired_at: string
  last_fired_at: string
  resolved_at?: string
  acknowledged_at?: string
  firing_count: number
}

interface AlertStats {
  total_alerts: number
  firing_alerts: number
  resolved_alerts: number
  acknowledged_alerts: number
  severity_breakdown: Record<string, number>
  recent_alerts: AlertRecord[]
}

// 响应式数据
const loading = ref(false)
const alertRecords = ref<AlertRecord[]>([])
const stats = ref({
  total_alerts: 0,
  firing_alerts: 0,
  resolved_alerts: 0,
  acknowledged_alerts: 0,
  severity_breakdown: {} as Record<string, number>
})
const statsDetail = ref<AlertStats | null>(null)

const filterForm = ref({
  status: '',
  severity: ''
})

const pagination = ref({
  page: 1,
  pageSize: 20
})

const detailDialogVisible = ref(false)
const ackDialogVisible = ref(false)
const resolveDialogVisible = ref(false)
const showStatsDialog = ref(false)
const currentAlert = ref<AlertRecord | null>(null)
const ackLoading = ref(false)
const resolveLoading = ref(false)

const ackForm = ref({
  comment: ''
})

const resolveForm = ref({
  comment: ''
})

// WebSocket 连接
const { isConnected, connect: connectWebSocket, disconnect: disconnectWebSocket } = useWebSocket()

// 计算属性
const filteredAlerts = computed(() => {
  let result = alertRecords.value

  if (filterForm.value.status) {
    result = result.filter(a => a.status === filterForm.value.status)
  }

  if (filterForm.value.severity) {
    result = result.filter(a => a.severity === filterForm.value.severity)
  }

  return result
})

const paginatedAlerts = computed(() => {
  const start = (pagination.value.page - 1) * pagination.value.pageSize
  const end = start + pagination.value.pageSize
  return filteredAlerts.value.slice(start, end)
})

// 获取告警记录
const fetchAlerts = async () => {
  loading.value = true
  try {
    const token = getToken()
    if (!token) return

    const apiBase = getApiBase()
    const response = await fetch(`${apiBase}/api/v1/alerts/records?limit=100`, {
      headers: { 'Authorization': `Bearer ${token}` }
    })

    if (response.ok) {
      const data = await response.json()
      alertRecords.value = data || []
    } else {
      ElMessage.error('获取告警记录失败')
    }
  } catch (error: any) {
    console.error('获取告警记录失败:', error)
  } finally {
    loading.value = false
  }
}

// 获取统计信息
const fetchStats = async () => {
  try {
    const token = getToken()
    if (!token) return

    const apiBase = getApiBase()
    const response = await fetch(`${apiBase}/api/v1/alerts/stats?hours=24`, {
      headers: { 'Authorization': `Bearer ${token}` }
    })

    if (response.ok) {
      const data = await response.json()
      stats.value = {
        total_alerts: data.total_alerts,
        firing_alerts: data.firing_alerts,
        resolved_alerts: data.resolved_alerts,
        acknowledged_alerts: data.acknowledged_alerts,
        severity_breakdown: data.severity_breakdown
      }
      statsDetail.value = data
    }
  } catch (error) {
    console.error('获取统计信息失败:', error)
  }
}

// 确认告警
const acknowledgeAlert = (alert: AlertRecord) => {
  currentAlert.value = alert
  ackForm.value.comment = ''
  ackDialogVisible.value = true
}

const confirmAcknowledge = async () => {
  if (!currentAlert.value) return

  ackLoading.value = true
  try {
    const token = localStorage.getItem('access_token')
    const apiBase = import.meta.env.VITE_API_BASE_URL || 'http://localhost:8000'
    const response = await fetch(
      `${apiBase}/api/v1/alerts/records/${currentAlert.value.alert_id}/acknowledge`,
      {
        method: 'POST',
        headers: {
          'Authorization': `Bearer ${token}`,
          'Content-Type': 'application/json'
        },
        body: JSON.stringify({ comment: ackForm.value.comment })
      }
    )

    if (response.ok) {
      ElMessage.success('告警已确认')
      ackDialogVisible.value = false
      await fetchAlerts()
      await fetchStats()
    } else {
      ElMessage.error('确认告警失败')
    }
  } catch (error) {
    ElMessage.error('确认告警失败')
  } finally {
    ackLoading.value = false
  }
}

// 解决告警
const resolveAlert = (alert: AlertRecord) => {
  currentAlert.value = alert
  resolveForm.value.comment = ''
  resolveDialogVisible.value = true
}

const confirmResolve = async () => {
  if (!currentAlert.value) return

  resolveLoading.value = true
  try {
    const token = localStorage.getItem('access_token')
    const apiBase = import.meta.env.VITE_API_BASE_URL || 'http://localhost:8000'
    const response = await fetch(
      `${apiBase}/api/v1/alerts/records/${currentAlert.value.alert_id}/resolve`,
      {
        method: 'POST',
        headers: {
          'Authorization': `Bearer ${token}`,
          'Content-Type': 'application/json'
        },
        body: JSON.stringify({ comment: resolveForm.value.comment })
      }
    )

    if (response.ok) {
      ElMessage.success('告警已解决')
      resolveDialogVisible.value = false
      await fetchAlerts()
      await fetchStats()
    } else {
      ElMessage.error('解决告警失败')
    }
  } catch (error) {
    ElMessage.error('解决告警失败')
  } finally {
    resolveLoading.value = false
  }
}

// 查看详情
const viewDetail = (alert: AlertRecord) => {
  currentAlert.value = alert
  detailDialogVisible.value = true
}

// 操作函数
const refreshData = () => {
  fetchAlerts()
  fetchStats()
}

const applyFilter = () => {
  pagination.value.page = 1
}

const resetFilter = () => {
  filterForm.value = {
    status: '',
    severity: ''
  }
  pagination.value.page = 1
}

const handleSizeChange = (size: number) => {
  pagination.value.pageSize = size
  pagination.value.page = 1
}

const handlePageChange = (page: number) => {
  pagination.value.page = page
}

// 辅助函数
const getSeverityLabel = (severity: string) => {
  const labels: Record<string, string> = {
    emergency: '紧急',
    critical: '严重',
    warning: '警告',
    info: '信息'
  }
  return labels[severity] || severity
}

const getSeverityColor = (severity: string) => {
  const colors: Record<string, string> = {
    emergency: 'danger',
    critical: 'danger',
    warning: 'warning',
    info: 'info'
  }
  return colors[severity] || 'info'
}

const getStatusLabel = (status: string) => {
  const labels: Record<string, string> = {
    firing: '触发中',
    acknowledged: '已确认',
    resolved: '已解决'
  }
  return labels[status] || status
}

const getStatusColor = (status: string) => {
  const colors: Record<string, string> = {
    firing: 'danger',
    acknowledged: 'warning',
    resolved: 'success'
  }
  return colors[status] || 'info'
}

// 生命周期
onMounted(async () => {
  // 连接 WebSocket
  connectWebSocket()

  await fetchAlerts()
  await fetchStats()
})

onUnmounted(() => {
  disconnectWebSocket()
})
</script>

<style scoped>
.alerts-page {
  padding: 20px;
}

.page-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 20px;
}

.header-left {
  display: flex;
  align-items: center;
  gap: 12px;
}

.page-header h1 {
  font-size: 24px;
  font-weight: 600;
  margin: 0;
}

.ws-status {
  font-size: 12px;
}

.header-actions {
  display: flex;
  gap: 12px;
}

.stats-cards {
  display: grid;
  grid-template-columns: repeat(4, 1fr);
  gap: 16px;
  margin-bottom: 20px;
}

.stat-card {
  position: relative;
}

.stat-content {
  display: flex;
  flex-direction: column;
}

.stat-value {
  font-size: 28px;
  font-weight: 600;
  color: #303133;
}

.stat-label {
  font-size: 14px;
  color: #909399;
  margin-top: 4px;
}

.stat-icon {
  position: absolute;
  right: 16px;
  top: 50%;
  transform: translateY(-50%);
  font-size: 32px;
  opacity: 0.3;
}

.filter-card {
  margin-bottom: 20px;
}

.table-card {
  margin-bottom: 20px;
}

.count-tag {
  margin-left: auto;
}

.pagination-wrapper {
  display: flex;
  justify-content: flex-end;
  margin-top: 16px;
}

.stats-detail h3 {
  margin-bottom: 12px;
  font-size: 16px;
  font-weight: 600;
}

.severity-stats {
  display: flex;
  gap: 16px;
  margin-bottom: 24px;
}

.stat-item {
  display: flex;
  align-items: center;
  gap: 8px;
}

.stat-item .count {
  font-size: 18px;
  font-weight: 600;
}
</style>
