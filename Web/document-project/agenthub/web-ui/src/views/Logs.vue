<template>
  <div>
    <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:16px">
      <h2 style="margin:0">系统日志</h2>
      <el-button @click="loadLogs">刷新</el-button>
    </div>

    <el-table :data="logs" v-loading="loading" stripe max-height="calc(100vh - 200px)">
      <el-table-column prop="time" label="时间" width="180" />
      <el-table-column prop="event" label="事件" width="200" />
      <el-table-column prop="level" label="级别" width="80">
        <template #default="{ row }">
          <el-tag :type="levelType(row.level)" size="small">{{ row.level }}</el-tag>
        </template>
      </el-table-column>
      <el-table-column prop="message" label="内容" show-overflow-tooltip />
    </el-table>

    <el-empty v-if="!loading && logs.length === 0" description="暂无日志" />
  </div>
</template>

<script setup lang="ts">
import { ref, onMounted, onUnmounted } from 'vue'
import { useWebSocket } from '../composables/useWebSocket'

interface LogEntry {
  time: string
  event: string
  level: string
  message: string
}

const logs = ref<LogEntry[]>([])
const loading = ref(false)
let timer: ReturnType<typeof setInterval> | null = null

function levelType(level: string) {
  const map: Record<string, string> = { info: 'info', success: 'success', warning: 'warning', error: 'danger' }
  return map[level] || 'info'
}

function addLog(event: string, data: Record<string, unknown>) {
  logs.value.unshift({
    time: new Date().toLocaleString('zh-CN'),
    event,
    level: (data.level as string) || 'info',
    message: JSON.stringify(data, null, 0),
  })
  if (logs.value.length > 500) {
    logs.value = logs.value.slice(0, 500)
  }
}

function loadLogs() {
  loading.value = true
  setTimeout(() => { loading.value = false }, 300)
}

const { on, off } = useWebSocket()

onMounted(() => {
  on('session_created', (d) => addLog('会话创建', d))
  on('session_status_changed', (d) => addLog('会话状态变更', d))
  on('session_output', (d) => addLog('会话输出', d))
  on('task_status_changed', (d) => addLog('任务状态变更', d))
  on('health_update', (d) => addLog('健康检查', d))

  timer = setInterval(() => {
    loading.value = false
  }, 5000)
})

onUnmounted(() => {
  off('session_created')
  off('session_status_changed')
  off('session_output')
  off('task_status_changed')
  off('health_update')
  if (timer) clearInterval(timer)
})
</script>
