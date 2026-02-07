<template>
  <div class="processes-page">
    <!-- 页面头部 -->
    <div class="page-header">
      <h1>进程管理</h1>
      <el-button type="primary" @click="refreshData" :loading="loading">
        <el-icon><Refresh /></el-icon>
        刷新
      </el-button>
    </div>

    <!-- 加载状态 -->
    <el-skeleton v-if="loading && devices.length === 0" :rows="5" animated />

    <!-- 设备和进程列表 -->
    <div v-else class="devices-container">
      <el-empty v-if="devices.length === 0" description="暂无设备数据" />

      <div v-for="device in devices" :key="device.id" class="device-card">
        <!-- 设备头部 -->
        <div class="device-header">
          <div class="device-info">
            <el-icon :size="20" color="#409EFF">
              <Monitor />
            </el-icon>
            <h3>{{ device.name }}</h3>
            <el-tag :type="getDeviceStatusType(device.status)" size="small">
              {{ getDeviceStatusText(device.status) }}
            </el-tag>
          </div>
          <div class="device-meta">
            <span class="device-id">ID: {{ device.device_id }}</span>
          </div>
        </div>

        <!-- 进程列表 -->
        <div class="processes-list">
          <!-- 加载状态 -->
          <el-skeleton v-if="device.loading" :rows="2" animated />

          <!-- 空状态 -->
          <el-empty
            v-else-if="!device.processes || device.processes.length === 0"
            description="该设备暂无进程配置"
            :image-size="80"
          />

          <!-- 进程卡片 -->
          <div v-else class="process-cards">
            <div
              v-for="process in device.processes"
              :key="process.id"
              class="process-card"
            >
              <!-- 进程信息 -->
              <div class="process-info">
                <div class="process-name">
                  <el-icon :size="16" color="#67C23A">
                    <Cpu />
                  </el-icon>
                  <span>{{ process.process_name }}</span>
                </div>
                <div class="process-details">
                  <span class="detail-item">
                    <el-tag size="small" :type="process.is_active ? 'success' : 'info'">
                      {{ process.is_active ? '激活' : '未激活' }}
                    </el-tag>
                  </span>
                  <span class="detail-item" v-if="process.description">
                    {{ process.description }}
                  </span>
                </div>
              </div>

              <!-- 进程状态 -->
              <div class="process-status">
                <div class="status-item">
                  <span class="label">状态:</span>
                  <el-tag
                    :type="getProcessRunningStatusType(process)"
                    size="small"
                  >
                    {{ getProcessRunningStatusText(process) }}
                  </el-tag>
                </div>
                <div class="status-item" v-if="process.pid">
                  <span class="label">PID:</span>
                  <span class="value">{{ process.pid }}</span>
                </div>
                <div class="status-item" v-if="process.uptime_seconds !== undefined">
                  <span class="label">运行时间:</span>
                  <span class="value">{{ formatUptime(process.uptime_seconds) }}</span>
                </div>
                <div class="status-item" v-if="process.memory_kb">
                  <span class="label">内存:</span>
                  <span class="value">{{ formatMemory(process.memory_kb) }}</span>
                </div>
                <div class="status-item" v-if="process.cpu_percent !== undefined">
                  <span class="label">CPU:</span>
                  <span class="value">{{ process.cpu_percent }}%</span>
                </div>
              </div>

              <!-- 操作按钮 -->
              <div class="process-actions">
                <el-button-group>
                  <el-button
                    type="success"
                    size="small"
                    @click="handleStart(device.device_id, process)"
                    :disabled="!process.is_active || process.is_running"
                  >
                    <el-icon><VideoPlay /></el-icon>
                    启动
                  </el-button>
                  <el-button
                    type="warning"
                    size="small"
                    @click="handleStop(device.device_id, process)"
                    :disabled="!process.is_active || !process.is_running"
                  >
                    <el-icon><VideoPause /></el-icon>
                    停止
                  </el-button>
                  <el-button
                    type="primary"
                    size="small"
                    @click="handleRestart(device.device_id, process)"
                    :disabled="!process.is_active"
                  >
                    <el-icon><RefreshRight /></el-icon>
                    重启
                  </el-button>
                </el-button-group>
              </div>
            </div>
          </div>
        </div>
      </div>
    </div>

    <!-- 操作确认对话框 -->
    <el-dialog
      v-model="confirmDialogVisible"
      :title="confirmDialog.title"
      width="400px"
    >
      <p>{{ confirmDialog.message }}</p>
      <template #footer>
        <el-button @click="confirmDialogVisible = false">取消</el-button>
        <el-button type="primary" @click="confirmAction" :loading="actionLoading">
          确认
        </el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { ref, onMounted, onUnmounted } from 'vue'
import { ElMessage } from 'element-plus'
import {
  Refresh,
  Monitor,
  Cpu,
  VideoPlay,
  VideoPause,
  RefreshRight
} from '@element-plus/icons-vue'
import { devicesApi } from '@/api/devices'
import { useAuth } from '@/composables/useAuth'

// API基础URL辅助函数（VITE_API_BASE_URL已包含/api/v1，这里使用不带/api/v1的基础URL）
const getApiBase = () => {
  const apiBase = import.meta.env.VITE_API_BASE_URL || 'http://localhost:8000/api/v1'
  return apiBase.replace('/api/v1', '')
}

// 类型定义
interface ProcessState {
  id: number
  device_id: string
  process_name: string
  pid: number | null
  is_running: boolean
  uptime_seconds: number
  memory_kb: number | null
  cpu_percent: number | null
}

interface ProcessConfig {
  id: number
  device_id: string
  process_name: string
  description: string | null
  is_active: boolean
  exe_path: string | null
}

interface Device {
  id: number
  device_id: string
  name: string
  status: number
  loading?: boolean
  processes?: (ProcessConfig & Partial<ProcessState>)[]
}

// 响应式数据
const loading = ref(false)
const devices = ref<Device[]>([])
const refreshTimer = ref<number | null>(null)

// 确认对话框
const confirmDialogVisible = ref(false)
const confirmDialog = ref({
  title: '',
  message: '',
  action: '',
  deviceId: '',
  processName: ''
})
const actionLoading = ref(false)

const { getToken } = useAuth()

// 获取设备列表
const fetchDevices = async () => {
  try {
    const token = getToken()
    if (!token) return

    const response = await devicesApi.listDevices()
    devices.value = response.map((device: any) => ({
      ...device,
      loading: false,
      processes: []
    }))
  } catch (error: any) {
    ElMessage.error(error.message || '获取设备列表失败')
  }
}

// 获取设备进程状态
const fetchDeviceProcesses = async (device: Device) => {
  try {
    device.loading = true
    const token = getToken()
    if (!token) return

    // 获取进程配置
    const apiBase = getApiBase()
    const configsResponse = await fetch(
      `${apiBase}/api/v1/processes/configs/by-device/${device.device_id}`,
      {
        headers: {
          'Authorization': `Bearer ${token}`
        }
      }
    )

    if (configsResponse.ok) {
      const configs = await configsResponse.json()

      // 获取最新状态
      const stateResponse = await fetch(
        `${apiBase}/api/v1/processes/state/${device.device_id}?limit=100`,
        {
          headers: {
            'Authorization': `Bearer ${token}`
          }
        }
      )

      let states: ProcessState[] = []
      if (stateResponse.ok) {
        states = await stateResponse.json()
      }

      // 合并配置和状态
      device.processes = configs.map((config: ProcessConfig) => {
        const latestState = states.find(s => s.process_name === config.process_name)
        return {
          ...config,
          ...latestState
        }
      })
    }
  } catch (error: any) {
    console.error('获取设备进程失败:', error)
  } finally {
    device.loading = false
  }
}

// 获取所有设备的进程状态
const fetchAllProcesses = async () => {
  for (const device of devices.value) {
    await fetchDeviceProcesses(device)
  }
}

// 刷新数据
const refreshData = async () => {
  loading.value = true
  try {
    await fetchDevices()
    await fetchAllProcesses()
    ElMessage.success('刷新成功')
  } catch (error) {
    ElMessage.error('刷新失败')
  } finally {
    loading.value = false
  }
}

// 显示确认对话框
const showConfirmDialog = (
  title: string,
  message: string,
  action: string,
  deviceId: string,
  processName: string
) => {
  confirmDialog.value = {
    title,
    message,
    action,
    deviceId,
    processName
  }
  confirmDialogVisible.value = true
}

// 确认操作
const confirmAction = async () => {
  const { action, deviceId, processName } = confirmDialog.value
  actionLoading.value = true

  try {
    const token = getToken()
    if (!token) return

    // 发送指令到后端
    const apiBase = getApiBase()
    const response = await fetch(`${apiBase}/api/v1/commands/`, {
      method: 'POST',
      headers: {
        'Authorization': `Bearer ${token}`,
        'Content-Type': 'application/json'
      },
      body: JSON.stringify({
        device_id: deviceId,
        command_type: action,
        target_process: processName,
        priority: 5,
        timeout_seconds: 60
      })
    })

    if (response.ok) {
      ElMessage.success(`${confirmDialog.value.title}指令已发送`)
      confirmDialogVisible.value = false

      // 延迟刷新状态
      setTimeout(() => {
        const device = devices.value.find(d => d.device_id === deviceId)
        if (device) {
          fetchDeviceProcesses(device)
        }
      }, 2000)
    } else {
      const error = await response.json()
      ElMessage.error(error.detail || '指令发送失败')
    }
  } catch (error: any) {
    ElMessage.error('网络错误: ' + error.message)
  } finally {
    actionLoading.value = false
  }
}

// 启动进程
const handleStart = (deviceId: string, process: ProcessConfig) => {
  showConfirmDialog(
    '启动进程',
    `确定要启动进程 "${process.process_name}" 吗？`,
    'start',
    deviceId,
    process.process_name
  )
}

// 停止进程
const handleStop = (deviceId: string, process: ProcessConfig) => {
  showConfirmDialog(
    '停止进程',
    `确定要停止进程 "${process.process_name}" 吗？`,
    'stop',
    deviceId,
    process.process_name
  )
}

// 重启进程
const handleRestart = (deviceId: string, process: ProcessConfig) => {
  showConfirmDialog(
    '重启进程',
    `确定要重启进程 "${process.process_name}" 吗？`,
    'restart',
    deviceId,
    process.process_name
  )
}

// 辅助函数
const getDeviceStatusType = (status: number) => {
  const types: Record<number, any> = {
    1: 'success',
    0: 'info',
    2: 'warning'
  }
  return types[status] || 'info'
}

const getDeviceStatusText = (status: number) => {
  const texts: Record<number, string> = {
    1: '在线',
    0: '离线',
    2: '异常'
  }
  return texts[status] || '未知'
}

const getProcessRunningStatusType = (process: ProcessConfig & Partial<ProcessState>) => {
  if (!process.is_active) return 'info'
  if (process.is_running) return 'success'
  return 'warning'
}

const getProcessRunningStatusText = (process: ProcessConfig & Partial<ProcessState>) => {
  if (!process.is_active) return '未激活'
  if (process.is_running) return '运行中'
  return '已停止'
}

const formatUptime = (seconds: number) => {
  if (seconds < 60) return `${seconds}秒`
  if (seconds < 3600) return `${Math.floor(seconds / 60)}分钟`
  const hours = Math.floor(seconds / 3600)
  const minutes = Math.floor((seconds % 3600) / 60)
  return `${hours}小时${minutes}分钟`
}

const formatMemory = (kb: number) => {
  const mb = (kb / 1024).toFixed(1)
  return `${mb} MB`
}

// 生命周期
onMounted(async () => {
  await refreshData()

  // 每30秒自动刷新
  refreshTimer.value = window.setInterval(() => {
    fetchAllProcesses()
  }, 30000)
})

onUnmounted(() => {
  if (refreshTimer.value) {
    clearInterval(refreshTimer.value)
  }
})
</script>

<style scoped>
.processes-page {
  padding: 20px;
}

.page-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 24px;
}

.page-header h1 {
  font-size: 24px;
  font-weight: 600;
  margin: 0;
}

.devices-container {
  display: flex;
  flex-direction: column;
  gap: 20px;
}

.device-card {
  background: #fff;
  border-radius: 8px;
  box-shadow: 0 2px 8px rgba(0, 0, 0, 0.1);
  overflow: hidden;
}

.device-header {
  padding: 16px 20px;
  background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
  color: #fff;
  display: flex;
  justify-content: space-between;
  align-items: center;
}

.device-info {
  display: flex;
  align-items: center;
  gap: 12px;
}

.device-info h3 {
  margin: 0;
  font-size: 18px;
  font-weight: 600;
}

.device-meta {
  display: flex;
  align-items: center;
  gap: 16px;
}

.device-id {
  font-size: 12px;
  opacity: 0.9;
}

.processes-list {
  padding: 20px;
}

.process-cards {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(400px, 1fr));
  gap: 16px;
}

.process-card {
  border: 1px solid #e4e7ed;
  border-radius: 8px;
  padding: 16px;
  background: #fafafa;
  transition: all 0.3s;
}

.process-card:hover {
  box-shadow: 0 2px 12px rgba(0, 0, 0, 0.1);
  border-color: #409EFF;
}

.process-info {
  margin-bottom: 12px;
}

.process-name {
  display: flex;
  align-items: center;
  gap: 8px;
  font-size: 16px;
  font-weight: 600;
  margin-bottom: 8px;
}

.process-details {
  display: flex;
  gap: 12px;
  align-items: center;
  font-size: 13px;
  color: #606266;
}

.process-status {
  display: grid;
  grid-template-columns: repeat(2, 1fr);
  gap: 8px;
  margin-bottom: 12px;
  padding: 12px;
  background: #fff;
  border-radius: 6px;
}

.status-item {
  display: flex;
  align-items: center;
  gap: 6px;
  font-size: 13px;
}

.status-item .label {
  color: #909399;
}

.status-item .value {
  color: #303133;
  font-weight: 500;
}

.process-actions {
  display: flex;
  justify-content: flex-end;
}
</style>
