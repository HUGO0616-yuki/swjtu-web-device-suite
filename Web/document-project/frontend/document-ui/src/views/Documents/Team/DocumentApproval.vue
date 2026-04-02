<template>
  <div class="document-approval">
    <!-- 待审批文档列表 -->
    <el-table
      v-loading="loading"
      :data="documents"
      stripe
    >
      <el-table-column
        prop="title"
        label="文档名"
        min-width="200"
      >
        <template #default="{ row }">
          <span class="doc-title">{{ row.title }}</span>
        </template>
      </el-table-column>
      <el-table-column
        prop="creator_name"
        label="上传者"
        width="120"
      >
        <template #default="{ row }">
          {{ row.creator_name || '-' }}
        </template>
      </el-table-column>
      <el-table-column
        prop="folder_name"
        label="文件夹"
        width="140"
      >
        <template #default="{ row }">
          {{ row.folder_name || '-' }}
        </template>
      </el-table-column>
      <el-table-column
        prop="created_at"
        label="上传时间"
        width="160"
      >
        <template #default="{ row }">
          {{ formatDate(row.created_at) }}
        </template>
      </el-table-column>
      <el-table-column
        prop="file_type"
        label="类型"
        width="80"
      >
        <template #default="{ row }">
          <el-tag
            size="small"
            type="info"
          >
            {{ row.file_type || '-' }}
          </el-tag>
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
            驳回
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
        @current-change="loadDocuments"
      />
    </div>

    <!-- 空状态 -->
    <el-empty
      v-if="!loading && documents.length === 0"
      description="暂无待审批文档"
    />

    <!-- 驳回对话框 -->
    <el-dialog
      v-model="rejectDialogVisible"
      title="驳回原因"
      width="400px"
    >
      <el-input
        v-model="rejectReason"
        type="textarea"
        :rows="3"
        placeholder="请输入驳回原因"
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
import {
  getPendingApprovals,
  approveDocument,
  rejectDocument,
  type PendingDocument
} from '@/api/approvals'

const props = defineProps<{
  projectId: number
}>()

const loading = ref(false)
const documents = ref<PendingDocument[]>([])
const currentPage = ref(1)
const pageSize = ref(20)
const total = ref(0)

// 驳回对话框
const rejectDialogVisible = ref(false)
const rejectReason = ref('')
const currentRejectDoc = ref<PendingDocument | null>(null)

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

// 加载待审批文档
const loadDocuments = async () => {
  loading.value = true
  try {
    const data = await getPendingApprovals({
      project_id: props.projectId,
      page: currentPage.value,
      page_size: pageSize.value
    })
    documents.value = data.items || []
    total.value = data.total || 0
  } catch (error) {
    console.error('加载待审批文档失败:', error)
    ElMessage.error('加载待审批文档失败')
  } finally {
    loading.value = false
  }
}

// 审批通过
const handleApprove = async (row: PendingDocument) => {
  try {
    await ElMessageBox.confirm('确定通过该文档吗？', '提示', { type: 'info' })
    await approveDocument(row.id)
    ElMessage.success('审批通过')
    loadDocuments()
  } catch (error) {
    if (error !== 'cancel') {
      console.error('审批失败:', error)
      ElMessage.error('审批失败')
    }
  }
}

// 驳回文档
const handleReject = (row: PendingDocument) => {
  currentRejectDoc.value = row
  rejectReason.value = ''
  rejectDialogVisible.value = true
}

// 确认驳回
const confirmReject = async () => {
  if (!rejectReason.value.trim()) {
    ElMessage.warning('请输入驳回原因')
    return
  }

  try {
    if (currentRejectDoc.value) {
      await rejectDocument(currentRejectDoc.value.id, { reason: rejectReason.value })
      ElMessage.success('已驳回')
      rejectDialogVisible.value = false
      loadDocuments()
    }
  } catch (error) {
    console.error('驳回失败:', error)
    ElMessage.error('驳回失败')
  }
}

// 刷新
const refresh = () => {
  currentPage.value = 1
  loadDocuments()
}

// 监听项目变化
watch(() => props.projectId, () => {
  refresh()
})

onMounted(() => {
  loadDocuments()
})

defineExpose({ refresh })
</script>

<style scoped>
.document-approval {
  min-height: 300px;
}

.doc-title {
  font-weight: 500;
}

.pagination {
  margin-top: 16px;
  display: flex;
  justify-content: flex-end;
}
</style>
