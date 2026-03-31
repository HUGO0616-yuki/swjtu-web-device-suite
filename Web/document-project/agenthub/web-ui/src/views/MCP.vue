<template>
  <div>
    <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:16px">
      <h2 style="margin:0">MCP 管理</h2>
      <el-button type="primary" @click="showAdd = true">添加配置</el-button>
    </div>

    <el-table :data="configs" v-loading="loading" stripe>
      <el-table-column prop="name" label="名称" width="200" />
      <el-table-column prop="scope" label="作用域" width="100">
        <template #default="{ row }">
          <el-tag size="small">{{ row.scope }}</el-tag>
        </template>
      </el-table-column>
      <el-table-column label="服务器" width="80">
        <template #default="{ row }">{{ row.server_count }}</template>
      </el-table-column>
      <el-table-column prop="enabled" label="状态" width="80">
        <template #default="{ row }">
          <el-switch v-model="row.enabled" @change="handleToggle(row)" />
        </template>
      </el-table-column>
      <el-table-column prop="description" label="描述" show-overflow-tooltip />
      <el-table-column label="操作" width="100">
        <template #default="{ row }">
          <el-button size="small" type="danger" @click="handleDelete(row)">删除</el-button>
        </template>
      </el-table-column>
    </el-table>

    <el-dialog v-model="showAdd" title="添加 MCP 配置" width="600px">
      <el-form :model="form" label-width="80px">
        <el-form-item label="名称">
          <el-input v-model="form.name" placeholder="配置名称" />
        </el-form-item>
        <el-form-item label="作用域">
          <el-select v-model="form.scope">
            <el-option label="全局" value="global" />
            <el-option label="项目" value="project" />
            <el-option label="会话" value="session" />
          </el-select>
        </el-form-item>
        <el-form-item label="JSON">
          <el-input v-model="form.config_json" type="textarea" :rows="8" placeholder='{"mcpServers": {"name": {"command": "..."}}}' />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="showAdd = false">取消</el-button>
        <el-button type="primary" @click="handleAdd">添加</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { ref, onMounted } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { listMCPConfigs, createMCPConfig, toggleMCPConfig, deleteMCPConfig, type MCPConfigInfo } from '../api'

const configs = ref<MCPConfigInfo[]>([])
const loading = ref(false)
const showAdd = ref(false)
const form = ref({ name: '', config_json: '', scope: 'global' })

async function load() {
  loading.value = true
  try {
    const res = await listMCPConfigs()
    configs.value = res.configs
  } finally {
    loading.value = false
  }
}

async function handleAdd() {
  if (!form.value.name || !form.value.config_json) {
    ElMessage.warning('名称和 JSON 配置不能为空')
    return
  }
  try {
    await createMCPConfig(form.value)
    ElMessage.success('MCP 配置添加成功')
    showAdd.value = false
    form.value = { name: '', config_json: '', scope: 'global' }
    await load()
  } catch (e: any) {
    ElMessage.error('添加失败: ' + (e.message || '未知错误'))
  }
}

async function handleToggle(row: MCPConfigInfo) {
  try {
    await toggleMCPConfig(row.id, row.enabled)
    ElMessage.success(row.enabled ? '已启用' : '已禁用')
  } catch {
    row.enabled = !row.enabled
    ElMessage.error('操作失败')
  }
}

async function handleDelete(row: MCPConfigInfo) {
  await ElMessageBox.confirm(`确定删除配置 "${row.name}"?`, '确认', { type: 'warning' })
  await deleteMCPConfig(row.id)
  ElMessage.success('已删除')
  await load()
}

onMounted(() => load())
</script>
