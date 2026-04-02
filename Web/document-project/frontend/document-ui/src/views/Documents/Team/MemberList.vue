<template>
  <div class="member-list">
    <!-- 成员列表 -->
    <el-table
      v-loading="loading"
      :data="members"
      stripe
    >
      <el-table-column
        prop="username"
        label="成员"
        width="140"
      >
        <template #default="{ row }">
          <div class="member-info">
            <el-avatar
              :size="32"
              class="avatar"
            >
              {{ (row.nickname || row.username)?.charAt(0)?.toUpperCase() }}
            </el-avatar>
            <span class="name">{{ row.nickname || row.username }}</span>
          </div>
        </template>
      </el-table-column>
      <el-table-column
        prop="role"
        label="角色"
        width="120"
      >
        <template #default="{ row }">
          <el-tag
            :type="row.role === 'admin' ? 'warning' : 'info'"
            size="small"
          >
            {{ getRoleLabel(row.role) }}
          </el-tag>
        </template>
      </el-table-column>
      <el-table-column
        prop="joined_at"
        label="加入时间"
        width="160"
      >
        <template #default="{ row }">
          {{ formatDate(row.joined_at) }}
        </template>
      </el-table-column>
      <el-table-column
        label="操作"
        width="100"
        fixed="right"
      >
        <template #default="{ row }">
          <!-- 只有普通成员可以移除 -->
          <el-button
            v-if="row.role === 'member'"
            type="danger"
            size="small"
            @click="handleRemove(row)"
          >
            移除
          </el-button>
          <span
            v-else
            class="no-action"
          >-</span>
        </template>
      </el-table-column>
    </el-table>

    <!-- 分页 -->
    <div
      v-if="total > pageSize"
      class="pagination"
    >
      <el-pagination
        v-model:current-page="currentPage"
        :page-size="pageSize"
        :total="total"
        layout="total, prev, pager, next"
        @current-change="loadMembers"
      />
    </div>
  </div>
</template>

<script setup lang="ts">
import { ref, onMounted, watch } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import teamApi, { type TeamMember } from '@/api/team'

const props = defineProps<{
  projectId: number
}>()

const loading = ref(false)
const members = ref<TeamMember[]>([])
const currentPage = ref(1)
const pageSize = ref(20)
const total = ref(0)

// 获取角色标签
const getRoleLabel = (role: string) => {
  const roleMap: Record<string, string> = {
    admin: '项目管理员',
    member: '团队成员'
  }
  return roleMap[role] || role
}

// 格式化日期
const formatDate = (dateStr: string) => {
  if (!dateStr) return '-'
  const date = new Date(dateStr)
  return date.toLocaleDateString('zh-CN', {
    year: 'numeric',
    month: '2-digit',
    day: '2-digit'
  })
}

// 加载成员列表
const loadMembers = async () => {
  loading.value = true
  try {
    const data = await teamApi.getProjectMembers(props.projectId)
    members.value = data.items || []
    total.value = data.total || 0
  } catch (error) {
    console.error('加载成员列表失败:', error)
    ElMessage.error('加载成员列表失败')
  } finally {
    loading.value = false
  }
}

// 移除成员
const handleRemove = async (row: TeamMember) => {
  try {
    await ElMessageBox.confirm(
      `确定移除成员 "${row.nickname || row.username}" 吗？`,
      '提示',
      { type: 'warning' }
    )

    await teamApi.removeMember(props.projectId, row.user_id)
    ElMessage.success('移除成功')
    loadMembers()
  } catch (error) {
    if (error !== 'cancel') {
      console.error('移除失败:', error)
      ElMessage.error('移除失败')
    }
  }
}

// 刷新
const refresh = () => {
  currentPage.value = 1
  loadMembers()
}

// 监听项目变化
watch(() => props.projectId, () => {
  refresh()
})

onMounted(() => {
  loadMembers()
})

defineExpose({ refresh })
</script>

<style scoped>
.member-list {
  min-height: 300px;
}

.member-info {
  display: flex;
  align-items: center;
  gap: 10px;
}

.avatar {
  background-color: #409eff;
  color: #fff;
  flex-shrink: 0;
}

.name {
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.no-action {
  color: #c0c4cc;
}

.pagination {
  margin-top: 16px;
  display: flex;
  justify-content: flex-end;
}
</style>
