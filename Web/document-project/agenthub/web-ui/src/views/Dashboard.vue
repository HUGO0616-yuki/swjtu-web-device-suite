<template>
  <div>
    <h2>仪表盘</h2>
    <el-row :gutter="16">
      <el-col :span="6" v-for="s in cards" :key="s.label">
        <el-card shadow="hover">
          <div style="text-align:center">
            <div style="font-size:28px;font-weight:bold">{{ s.value }}</div>
            <div style="color:#999;margin-top:8px">{{ s.label }}</div>
          </div>
        </el-card>
      </el-col>
    </el-row>
    <div style="margin-top:20px">
      <el-button @click="loadData">刷新数据</el-button>
    </div>
  </div>
</template>

<script setup lang="ts">
import { ref, onMounted } from 'vue'
import { listSessions, healthCheck, type SessionInfo } from '../api'

const cards = ref([
  { label: '总会话', value: 0 },
  { label: '运行中', value: 0 },
  { label: '已完成', value: 0 },
  { label: '失败', value: 0 },
])

async function loadData() {
  try {
    const res = await listSessions()
    const health = await healthCheck()
    cards.value = [
      { label: '总会话', value: res.total },
      { label: '运行中', value: res.data.filter((s: SessionInfo) => s.status === 'running').length },
      { label: '已完成', value: res.data.filter((s: SessionInfo) => s.status === 'completed').length },
      { label: '失败', value: res.data.filter((s: SessionInfo) => s.status === 'failed').length },
    ]
  } catch {
    // ignore
  }
}

onMounted(() => loadData())
</script>
