<template>
  <div>
    <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:16px">
      <h2 style="margin:0">会话管理</h2>
      <el-button type="primary" @click="showCreate = true">创建会话</el-button>
    </div>

    <el-table :data="sessions" v-loading="loading" stripe>
      <el-table-column prop="id" label="ID" width="200" />
      <el-table-column prop="project_path" label="项目路径" />
      <el-table-column prop="adapter_type" label="Agent" width="120" />
      <el-table-column prop="status" label="状态" width="100">
        <template #default="{ row }">
          <el-tag :type="statusType(row.status)">{{ row.status }}</el-tag>
        </template>
      </el-table-column>
      <el-table-column prop="branch_name" label="分支" width="180" />
      <el-table-column label="操作" width="160">
        <template #default="{ row }">
          <el-button size="small" @click="handleStop(row)" :disabled="row.status !== 'running'">停止</el-button>
          <el-button size="small" type="danger" @click="handleDelete(row)">删除</el-button>
        </template>
      </el-table-column>
    </el-table>

    <el-dialog v-model="showCreate" title="创建会话" width="500px">
      <el-form :model="form" label-width="80px">
        <el-form-item label="项目路径">
          <el-input v-model="form.project_path" placeholder="/path/to/project" />
        </el-form-item>
        <el-form-item label="Agent">
          <el-select v-model="form.adapter_type">
            <el-option label="Claude Code" value="claude_code" />
            <el-option label="Gemini CLI" value="gemini_cli" />
            <el-option label="Codex" value="codex" />
          </el-select>
        </el-form-item>
        <el-form-item label="提示">
          <el-input v-model="form.prompt" type="textarea" :rows="3" placeholder="可选" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="showCreate = false">取消</el-button>
        <el-button type="primary" @click="handleCreate">创建</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { ref, onMounted } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { listSessions, createSession, stopSession, deleteSession, type SessionInfo } from '../api'

const sessions = ref<SessionInfo[]>([])
const loading = ref(false)
const showCreate = ref(false)
const form = ref({ project_path: '', adapter_type: 'claude_code', prompt: '' })

function statusType(status: string) {
  const map: Record<string, string> = {
    running: 'success', completed: '', failed: 'danger',
    stopped: 'warning', creating: 'info', paused: 'info',
  }
  return map[status] || 'info'
}

async function load() {
  loading.value = true
  try {
    const res = await listSessions()
    sessions.value = res.data
  } finally {
    loading.value = false
  }
}

async function handleCreate() {
  if (!form.value.project_path) {
    ElMessage.warning('请输入项目路径')
    return
  }
  try {
    await createSession(form.value)
    ElMessage.success('会话创建成功')
    showCreate.value = false
    await load()
  } catch (e: any) {
    ElMessage.error('创建失败: ' + (e.message || '未知错误'))
  }
}

async function handleStop(row: SessionInfo) {
  await ElMessageBox.confirm(`确定停止会话 ${row.id}?`, '确认')
  await stopSession(row.id)
  ElMessage.success('已停止')
  await load()
}

async function handleDelete(row: SessionInfo) {
  await ElMessageBox.confirm(`确定删除会话 ${row.id}?`, '确认', { type: 'warning' })
  await deleteSession(row.id)
  ElMessage.success('已删除')
  await load()
}

onMounted(() => load())
</script>
