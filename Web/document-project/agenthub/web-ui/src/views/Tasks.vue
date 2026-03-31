<template>
  <div>
    <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:16px">
      <h2 style="margin:0">任务编排</h2>
      <div>
        <el-select v-model="selectedSession" placeholder="选择会话" style="width:300px" @change="loadTasks">
          <el-option v-for="s in sessions" :key="s.id" :label="s.project_path + ' (' + s.id.slice(0,8) + ')'" :value="s.id" />
        </el-select>
        <el-button type="primary" :disabled="!selectedSession" @click="showDecompose = true" style="margin-left:8px">分解任务</el-button>
      </div>
    </div>

    <el-empty v-if="!selectedSession" description="请先选择一个会话" />
    <el-table v-else :data="tasks" v-loading="loading" stripe>
      <el-table-column prop="id" label="ID" width="200" />
      <el-table-column prop="description" label="描述" />
      <el-table-column prop="status" label="状态" width="100">
        <template #default="{ row }">
          <el-tag :type="taskStatusType(row.status)">{{ row.status }}</el-tag>
        </template>
      </el-table-column>
      <el-table-column prop="priority" label="优先级" width="80" />
      <el-table-column prop="result" label="结果" show-overflow-tooltip />
    </el-table>

    <el-dialog v-model="showDecompose" title="分解任务" width="600px">
      <el-form :model="decomposeForm" label-width="80px">
        <el-form-item label="主任务">
          <el-input v-model="decomposeForm.main_description" type="textarea" :rows="3" placeholder="输入主任务描述" />
        </el-form-item>
        <el-form-item label="子任务">
          <div v-for="(d, i) in decomposeForm.sub_descriptions" :key="i" style="display:flex;gap:8px;margin-bottom:8px">
            <el-input v-model="decomposeForm.sub_descriptions[i]" :placeholder="'子任务 ' + (i + 1)" />
            <el-button type="danger" @click="decomposeForm.sub_descriptions.splice(i, 1)" circle size="small">-</el-button>
          </div>
          <el-button @click="decomposeForm.sub_descriptions.push('')">添加子任务</el-button>
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="showDecompose = false">取消</el-button>
        <el-button type="primary" @click="handleDecompose">分解</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { ref, onMounted } from 'vue'
import { ElMessage } from 'element-plus'
import { listSessions, getSessionTasks, decomposeTask, type SessionInfo, type TaskInfo } from '../api'

const sessions = ref<SessionInfo[]>([])
const tasks = ref<TaskInfo[]>([])
const loading = ref(false)
const selectedSession = ref('')
const showDecompose = ref(false)
const decomposeForm = ref({ main_description: '', sub_descriptions: ['', '', ''] })

function taskStatusType(status: string) {
  const map: Record<string, string> = {
    pending: 'info', running: 'success', completed: '', failed: 'danger', cancelled: 'warning',
  }
  return map[status] || 'info'
}

async function loadSessions() {
  const res = await listSessions()
  sessions.value = res.data
}

async function loadTasks() {
  if (!selectedSession.value) return
  loading.value = true
  try {
    tasks.value = await getSessionTasks(selectedSession.value)
  } finally {
    loading.value = false
  }
}

async function handleDecompose() {
  if (!decomposeForm.value.main_description) {
    ElMessage.warning('请输入主任务描述')
    return
  }
  const subs = decomposeForm.value.sub_descriptions.filter(d => d.trim())
  if (subs.length === 0) {
    ElMessage.warning('请至少添加一个子任务')
    return
  }
  try {
    await decomposeTask({
      session_id: selectedSession.value,
      main_description: decomposeForm.value.main_description,
      sub_descriptions: subs,
    })
    ElMessage.success('任务分解成功')
    showDecompose.value = false
    await loadTasks()
  } catch (e: any) {
    ElMessage.error('分解失败: ' + (e.message || '未知错误'))
  }
}

onMounted(() => loadSessions())
</script>
