<template>
  <div class="pending-requests">
    <!-- 批量操作工具栏 -->
    <div
      v-if="requests.length > 0"
      class="toolbar"
    >
      <el-button
        type="primary"
        :disabled="selectedIds.length === 0"
        @click="handleBatchApprove"
      >
        批量通过 ({{ selectedIds.length }})
      </el-button>
      <el-button
        type="danger"
        :disabled="selectedIds.length === 0"
        @click="handleBatchReject"
      >
        批量拒绝 ({{ selectedIds.length }})
      </el-button>
    </div>

    <!-- 申请列表 -->
    <el-table
      v-loading="loading"
      :data="requests"
      stripe
      @selection-change="handleSelectionChange"
    >
      <el-table-column
        type="selection"
        width="55"
      />
      <el-table-column
        prop="username"
        label="申请人"
        width="120"
      >
        <template #default="{ row }">
          {{ row.nickname || row.username }}
        </template>
      </el-table-column>
      <el-table-column
        prop="requested_role"
        label="申请角色"
        width="100"
      >
        <template #default="{ row }">
          <el-tag
            size="small"
            type="info"
          >
            {{ row.requested_role === 'member' ? '团队成员' : row.requested_role }}
          </el-tag>
        </template>
      </el-table-column>
      <el-table-column
        prop="reason"
        label="申请原因"
        min-width="200"
      >
        <template #default="{ row }">
          {{ row.reason || '-' }}
        </template>
      </el-table-column>
      <el-table-column
        prop="created_at"
        label="申请时间"
        width="160"
      >
        <template #default="{ row }">
          {{ formatDate(row.created_at) }}
        </template>
      </el-table-column>
      <el-table-column
        label="操作"
        width="160"
        fixed="right"
      >
        <template #default="{ row }">
          <el-button
            type="primary"
            size="small"
            @click="handleApprove(row)"
          >
            通过
          </el-button>
          <el-button
            type="danger"
            size="small"
            @click="handleReject(row)"
          >
            拒绝
          </el-button>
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
        @current-change="loadRequests"
      />
    </div>

    <!-- 拒绝对话框 -->
    <el-dialog
      v-model="rejectDialogVisible"
      title="拒绝原因"
      width="400px"
    >
      <el-input
        v-model="rejectReason"
        type="textarea"
        :rows="3"
        placeholder="请输入拒绝原因（可选）"
      />
      <template #footer>
        <el-button @click="rejectDialogVisible = false">
          取消
        </el-button>
        <el-button
          type="primary"
          @click="confirmReject"
        >
          确定
        </el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { ref, onMounted, watch } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import teamApi, { type TeamMemberRequest } from '@/api/team'

const props = defineProps<{
  projectId: number
}>()

const loading = ref(false)
const requests = ref<TeamMemberRequest[]>([])
const selectedIds = ref<number[]>([])
const currentPage = ref(1)
const pageSize = ref(20)
const total = ref(0)

// 拒绝对话框
const rejectDialogVisible = ref(false)
const rejectReason = ref('')
const currentRejectId = ref<number | null>(null)
const isBatchReject = ref(false)

// 格式化日期
const formatDate = (dateStr: string) => {
  if (!dateStr) return '-'
  const date = new Date(dateStr)
  return date.toLocaleString('zh-CN', {
    year: 'numeric',
    month: '2-digit',
    day: '2-digit',
    hour: '2-digit',
    minute: '2-digit'
  })
}

// 加载申请列表
const loadRequests = async () => {
  loading.value = true
  try {
    const data = await teamApi.getPendingMemberRequests(props.projectId, {
      page: currentPage.value,
      page_size: pageSize.value
    })
    requests.value = data.items || []
    total.value = data.total || 0
  } catch (error) {
    console.error('加载申请列表失败:', error)
    ElMessage.error('加载申请列表失败')
  } finally {
    loading.value = false
  }
}

// 选择变化
const handleSelectionChange = (selection: TeamMemberRequest[]) => {
  selectedIds.value = selection.map(item => item.id)
}

// 审批通过
const handleApprove = async (row: TeamMemberRequest) => {
  try {
    await ElMessageBox.confirm('确定通过该申请吗？', '提示', { type: 'info' })
    await teamApi.approveRequest(row.id)
    ElMessage.success('审批通过')
    loadRequests()
  } catch (error) {
    if (error !== 'cancel') {
      console.error('审批失败:', error)
      ElMessage.error('审批失败')
    }
  }
}

// 拒绝申请
const handleReject = (row: TeamMemberRequest) => {
  currentRejectId.value = row.id
  isBatchReject.value = false
  rejectReason.value = ''
  rejectDialogVisible.value = true
}

// 批量通过
const handleBatchApprove = async () => {
  try {
    await ElMessageBox.confirm(
      `确定批量通过 ${selectedIds.value.length} 个申请吗？`,
      '提示',
      { type: 'info' }
    )
    await teamApi.batchApproveRequests(props.projectId, {
      request_ids: selectedIds.value,
      approve: true
    })
    ElMessage.success('批量审批成功')
    loadRequests()
  } catch (error) {
    if (error !== 'cancel') {
      console.error('批量审批失败:', error)
      ElMessage.error('批量审批失败')
    }
  }
}

// 批量拒绝
const handleBatchReject = () => {
  isBatchReject.value = true
  rejectReason.value = ''
  rejectDialogVisible.value = true
}

// 确认拒绝
const confirmReject = async () => {
  try {
    if (isBatchReject.value) {
      await teamApi.batchApproveRequests(props.projectId, {
        request_ids: selectedIds.value,
        approve: false,
        reason: rejectReason.value
      })
      ElMessage.success('批量拒绝成功')
    } else if (currentRejectId.value) {
      await teamApi.rejectRequest(currentRejectId.value, rejectReason.value)
      ElMessage.success('已拒绝申请')
    }
    rejectDialogVisible.value = false
    loadRequests()
  } catch (error) {
    console.error('操作失败:', error)
    ElMessage.error('操作失败')
  }
}

// 刷新
const refresh = () => {
  currentPage.value = 1
  loadRequests()
}

// 监听项目变化
watch(() => props.projectId, () => {
  refresh()
})

onMounted(() => {
  loadRequests()
})

defineExpose({ refresh })
</script>

<style scoped>
.pending-requests {
  min-height: 300px;
}

.toolbar {
  margin-bottom: 16px;
  display: flex;
  gap: 12px;
}

.pagination {
  margin-top: 16px;
  display: flex;
  justify-content: flex-end;
}
</style>
