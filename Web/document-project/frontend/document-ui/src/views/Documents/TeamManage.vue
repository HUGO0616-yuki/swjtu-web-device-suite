<template>
  <div class="team-manage-container">
    <el-skeleton
      v-if="!accessChecked"
      :rows="6"
      animated
    />

    <el-empty
      v-else-if="!hasManagedProjects"
      description="当前账号没有可管理的项目"
    />

    <template v-else>
      <!-- 顶部：项目选择器 -->
      <div class="header-section">
        <div class="project-selector">
          <span class="label">当前管理项目：</span>
          <el-select
            v-model="currentProjectId"
            placeholder="请选择要管理的项目"
            class="selector"
            @change="handleProjectChange"
          >
            <el-option
              v-for="project in managedProjects"
              :key="project.id"
              :label="project.name"
              :value="project.id"
            >
              <span>{{ project.name }}</span>
              <span
                v-if="project.member_count"
                class="member-count"
              >
                ({{ project.member_count }} 人)
              </span>
            </el-option>
          </el-select>
        </div>
      </div>

      <!-- Tab 切换 -->
      <el-tabs
        v-model="activeTab"
        class="team-tabs"
        @tab-change="handleTabChange"
      >
        <el-tab-pane
          label="待审批申请"
          name="pending"
        >
          <PendingRequests
            v-if="currentProjectId"
            ref="pendingRequestsRef"
            :project-id="currentProjectId"
          />
          <el-empty
            v-else
            description="请先选择项目"
          />
        </el-tab-pane>

        <el-tab-pane
          label="团队成员"
          name="members"
        >
          <MemberList
            v-if="currentProjectId"
            ref="memberListRef"
            :project-id="currentProjectId"
          />
          <el-empty
            v-else
            description="请先选择项目"
          />
        </el-tab-pane>

        <el-tab-pane
          label="文件夹管理"
          name="folders"
        >
          <FolderManager
            v-if="currentProjectId"
            ref="folderManagerRef"
            :project-id="currentProjectId"
          />
          <el-empty
            v-else
            description="请先选择项目"
          />
        </el-tab-pane>

        <el-tab-pane
          label="文档审批"
          name="documents"
        >
          <DocumentApproval
            v-if="currentProjectId"
            ref="documentApprovalRef"
            :project-id="currentProjectId"
          />
          <el-empty
            v-else
            description="请先选择项目"
          />
        </el-tab-pane>
      </el-tabs>
    </template>
  </div>
</template>

<script setup lang="ts">
import { ref, onMounted, computed } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import teamApi, { type ManagedProject } from '@/api/team'
import { useAuthStore } from '@/stores/auth'
import PendingRequests from './Team/PendingRequests.vue'
import MemberList from './Team/MemberList.vue'
import FolderManager from './Team/FolderManager.vue'
import DocumentApproval from './Team/DocumentApproval.vue'

const router = useRouter()
const authStore = useAuthStore()

// 状态
const managedProjects = ref<ManagedProject[]>([])
const currentProjectId = ref<number | null>(null)
const activeTab = ref('pending')
const accessChecked = ref(false)

// 组件引用
const pendingRequestsRef = ref()
const memberListRef = ref()
const folderManagerRef = ref()
const documentApprovalRef = ref()

// 是否有管理权限
const hasManagedProjects = computed(() => managedProjects.value.length > 0)
const canAccessTeamManage = computed(() => {
  return hasManagedProjects.value || authStore.isSuperAdminOrHigher()
})

// 加载管理的项目列表
const loadManagedProjects = async () => {
  try {
    const data = await teamApi.getMyManagedProjects()
    managedProjects.value = data.items || []

    // 自动选择第一个项目
    if (managedProjects.value.length > 0 && !currentProjectId.value) {
      currentProjectId.value = managedProjects.value[0].id
    }

    if (!canAccessTeamManage.value) {
      ElMessage.error('您没有权限访问团队管理')
      router.replace('/403')
      return
    }
  } catch (error) {
    console.error('获取管理项目失败:', error)
    managedProjects.value = []
    currentProjectId.value = null
    ElMessage.error('获取管理项目失败')
  } finally {
    accessChecked.value = true
  }
}

// 项目切换
const handleProjectChange = () => {
  // 刷新当前 tab 的数据
  refreshCurrentTab()
}

// Tab 切换
const handleTabChange = () => {
  refreshCurrentTab()
}

// 刷新当前 Tab
const refreshCurrentTab = () => {
  switch (activeTab.value) {
    case 'pending':
      pendingRequestsRef.value?.refresh()
      break
    case 'members':
      memberListRef.value?.refresh()
      break
    case 'folders':
      folderManagerRef.value?.refresh()
      break
    case 'documents':
      documentApprovalRef.value?.refresh()
      break
  }
}

onMounted(() => {
  loadManagedProjects()
})
</script>

<style scoped>
.team-manage-container {
  padding: 20px;
  background: #fff;
  min-height: calc(100vh - 120px);
}

.header-section {
  margin-bottom: 20px;
  padding-bottom: 16px;
  border-bottom: 1px solid #ebeef5;
}

.project-selector {
  display: flex;
  align-items: center;
  gap: 12px;
}

.project-selector .label {
  font-size: 14px;
  color: #606266;
  font-weight: 500;
}

.project-selector .selector {
  width: 300px;
}

.member-count {
  color: #909399;
  font-size: 12px;
  margin-left: 8px;
}

.team-tabs {
  min-height: 500px;
}

.team-tabs :deep(.el-tabs__content) {
  padding: 16px 0;
}
</style>
