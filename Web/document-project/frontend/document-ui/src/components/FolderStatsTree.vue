<template>
  <div class="folder-stats-tree">
    <div class="tree-header">
      <span class="tree-title">文件夹层级统计</span>
      <div class="tree-controls">
        <el-select
          v-if="projects.length > 1"
          v-model="selectedProjectId"
          placeholder="选择项目"
          size="small"
          class="project-select"
        >
          <el-option
            v-for="project in projects"
            :key="project.project_id"
            :label="project.project_name"
            :value="project.project_id"
          />
        </el-select>
        <el-button
          size="small"
          :loading="loading"
          @click="loadFolderHierarchy"
        >
          刷新
        </el-button>
      </div>
    </div>

    <el-empty
      v-if="!loading && projects.length === 0"
      description="暂无文件夹数据"
    />

    <div
      v-else-if="selectedProject"
      v-loading="loading"
      class="tree-body"
    >
      <div class="project-summary">
        <span>{{ selectedProject.project_name }}</span>
        <span>进度 {{ formatPercent(selectedProject.summary.progress_percentage) }}</span>
        <span>容量 {{ formatPercent(selectedProject.summary.capacity_percentage) }}</span>
      </div>

      <el-tree
        :data="selectedProject.folders"
        :props="treeProps"
        node-key="id"
        default-expand-all
        :expand-on-click-node="false"
      >
        <template #default="{ data }">
          <div class="tree-node">
            <span class="node-name">{{ data.name }}</span>
            <span class="node-stat">
              审批 {{ data.current_approved_count }}/{{ data.target_count }}
            </span>
            <span class="node-stat">
              容量 {{ data.current_total_count }}/{{ data.cap_count }}
            </span>
          </div>
        </template>
      </el-tree>
    </div>
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { ElMessage } from 'element-plus'
import statisticsApi from '@/api/statistics'
import type { FolderHierarchyProject } from '@/api/statistics'

const loading = ref(false)
const projects = ref<FolderHierarchyProject[]>([])
const selectedProjectId = ref<number | null>(null)

const treeProps = {
  children: 'children',
  label: 'name'
}

const selectedProject = computed(() => {
  if (projects.value.length === 0) return null
  return projects.value.find((project) => project.project_id === selectedProjectId.value) || projects.value[0]
})

const formatPercent = (value: number) => `${value.toFixed(2)}%`

const loadFolderHierarchy = async () => {
  loading.value = true
  try {
    const data = await statisticsApi.getFolderHierarchy()
    projects.value = data.projects || []
    if (projects.value.length > 0 && !projects.value.some((project) => project.project_id === selectedProjectId.value)) {
      selectedProjectId.value = projects.value[0].project_id
    }
  } catch (error) {
    ElMessage.error('加载文件夹层级统计失败')
    projects.value = []
    selectedProjectId.value = null
  } finally {
    loading.value = false
  }
}

onMounted(() => {
  loadFolderHierarchy()
})
</script>

<style scoped>
.folder-stats-tree {
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.tree-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
}

.tree-title {
  font-weight: 600;
  color: #303133;
}

.tree-controls {
  display: flex;
  align-items: center;
  gap: 12px;
}

.project-select {
  width: 220px;
}

.tree-body {
  border: 1px solid #ebeef5;
  border-radius: 8px;
  padding: 12px;
}

.project-summary {
  display: flex;
  gap: 16px;
  margin-bottom: 12px;
  font-size: 13px;
  color: #606266;
}

.tree-node {
  display: flex;
  align-items: center;
  gap: 12px;
  width: 100%;
  padding-right: 12px;
}

.node-name {
  min-width: 160px;
  color: #303133;
}

.node-stat {
  font-size: 12px;
  color: #909399;
  white-space: nowrap;
}
</style>
