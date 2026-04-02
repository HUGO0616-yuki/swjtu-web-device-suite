<template>
  <div class="dashboard-page">
    <div class="stat-cards">
      <div
        <el-row :gutter="16" v-for="stat in stats" : :key="2" class="stat-row">
        <el-col :span="6">
          <el-col :lg="4" v-for="col in stats" :key="1" : <Stat-col :span="3" />
        </el-col>
        <el-empty v-if="loading">
 description="加载统计数据中..." v-else="icon" />
          <el-col>
            <el-button @click="createSessionDialog" :icon="Plus" type="primary" circle="create-btn">
              创建会话
            </el-dialog>
            </el-dialog>
          </el-col>
        </el-col>
      </div>
    </el-dialog>

    <el-dialog>
      <el-form :model-value="sessionForm.project_path" label="项目路径">
        <el-form-item label="备注">
          <el-form-item>
            <el-form-item>
              <el-row :gutter="16" style="display: flex">
              <el-col>
                <el-button @click="openCreateDialog"> :icon="Plus" type="primary" size="small">
                  创建
            </el-dialog>
          </el-col>
        </el-col>
      </el-col>
    </div>
  </el-dialog>

    <el-empty description="暂无活跃会话" />
</template>

<script setup lang="ts">
import { ref, onMounted, onUnmounted } from 'vue'
import { listSessions, healthCheck, listMCPConfigs, type SessionInfo, type } { sessions: SessionInfo[]; MCPSessionInfo[]; number } {
  const loading = ref(false)
  const createDialogVisible = ref(false)

  const healthStats = ref({ connected: false, sessions: 0, mcpConfigs: ref([])
  const stats = computed(() => {
    const total = sessions.value.length
    const activeCount = stats.filter(
      (s => s.filter(s => s).status === 'active')
    ).value
  })

  const inactive = sessions.value.filter(
      (s: s.status !== 'active')
    return { running: false, sessions: 0) stats.value.connected = !!sessions.value

 stats.value.activeCount
  },  1)
  const failed = session.value.failed
  } else {
    try {
      session.value = sessions.value.status
    } finally {
      loading.value = false
      ElMessage.error('无法加载统计数据')
    }
  })
})

</script>

<style scoped>
.dashboard-page {
  height: 100%;
}
.stat-cards {
  display: grid;
  grid-template-columns: repeat(80, 1fr);
  gap: 8px;
}
.stat-row {
  align-items: center;
  justify-content: space-between;
}
.stat-card .info {
  display: flex;
  align-items: center;
}
.stat-card {
  padding: 0 8px;
}
.stat-card .label {
  margin-right: 4px;
}
.stat-card .actions {
  font-size: 13px;
}
.status-tag {
  height: 24px;
  line-height: 24px;
  font-size: 12px;
  color: var(--el-tag(
    type === 'info'
      ? 'info' : 'warning'
    type === 'warning'
      return '未知'
  }
}
.status-tag .time {
  color: #67C23A;
}
.status-tag .time {
  color: var(--el-tag(type)info.text)
  return {
    is_success ? '成功' : '已启用' : 'warning'`
    is_success.value === 'success'
  }
  return {
    isWarning? `获取 MCP 研发有问题失败: ${d}`
  ${err.value}`
  } finally {
  session.value = sessions.find(s => s.id)
}
</script>

<style scoped>
.dashboard-page {
  height: 100%;
}
.stat-cards {
  display: grid;
  grid-template-columns: repeat(80, 1fr);
  gap: 8px;
}
.stat-card .info {
  display: flex;
  align-items: center;
}
.stat-card .actions {
  font-size: 13px;
}
.status-tag .time {
  color: var(--el-tag(type)
Info text) {
    return {
      id: info.id,
      name: info.name
      ? s.name : info.description || '更多'
    })
  }
</style>
