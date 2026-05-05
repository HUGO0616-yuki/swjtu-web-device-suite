<template>
  <div class="join-project">
    <el-card
      shadow="never"
      class="page-header"
    >
      <h2>加入项目</h2>
      <p>选择您想要加入的项目，提交申请后等待管理员审批</p>
    </el-card>

    <!-- 搜索和筛选 -->
    <el-card
      shadow="never"
      class="filter-card"
    >
      <el-row :gutter="20">
        <el-col :span="12">
          <el-input
            v-model="searchKeyword"
            placeholder="搜索项目名称或描述"
            clearable
            @clear="loadProjects"
            @keyup.enter="loadProjects"
          >
            <template #prefix>
              <el-icon><Search /></el-icon>
            </template>
          </el-input>
        </el-col>
        <el-col :span="6">
          <el-select
            v-model="statusFilter"
            placeholder="状态筛选"
            clearable
            @change="loadProjects"
          >
            <el-option
              label="活跃"
              value="active"
            />
            <el-option
              label="归档"
              value="archived"
            />
          </el-select>
        </el-col>
      </el-row>
    </el-card>

    <!-- 项目列表 -->
    <el-row
      v-loading="loading"
      :gutter="20"
    >
      <el-col
        v-for="project in projects"
        :key="project.id"
        :span="8"
        class="project-col"
      >
        <el-card
          shadow="hover"
          class="project-card"
        >
          <div class="project-header">
            <el-icon class="project-icon">
              <Folder />
            </el-icon>
            <div class="project-info">
              <h3>{{ project.name }}</h3>
              <el-tag
                :type="getStatusType(project.status)"
                size="small"
              >
                {{ getStatusText(project.status) }}
              </el-tag>
            </div>
          </div>

          <p class="project-desc">
            {{ project.description || '暂无描述' }}
          </p>

          <div class="project-stats">
            <span>
              <el-icon><User /></el-icon>
              {{ project.member_count || 0 }} 成员
            </span>
            <span>
              <el-icon><Document /></el-icon>
              {{ project.document_count || 0 }} 文档
            </span>
          </div>

          <div class="project-actions">
            <el-button
              v-if="!project.is_member && !project.has_pending_request"
              type="primary"
              @click="showApplyDialog(project)"
            >
              申请加入
            </el-button>
            <el-button
              v-if="project.is_member"
              disabled
            >
              <el-icon><Check /></el-icon>
              已加入
            </el-button>
            <el-button
              v-if="project.has_pending_request"
              disabled
              type="warning"
            >
              <el-icon><Clock /></el-icon>
              待审批
            </el-button>
          </div>
        </el-card>
      </el-col>
    </el-row>

    <!-- 分页 -->
    <div class="pagination">
      <el-pagination
        v-model:current-page="pagination.page"
        v-model:page-size="pagination.pageSize"
        :page-sizes="[9, 18, 36]"
        :total="pagination.total"
        layout="total, sizes, prev, pager, next"
        @size-change="loadProjects"
        @current-change="loadProjects"
      />
    </div>

    <!-- 申请加入对话框 -->
    <el-dialog
      v-model="applyDialogVisible"
      title="申请加入项目"
      width="450px"
    >
      <el-form
        :model="applyForm"
        label-width="80px"
      >
        <el-form-item label="项目名称">
          <el-input
            :value="selectedProject?.name"
            disabled
          />
        </el-form-item>
        <el-form-item label="申请角色">
          <el-radio-group
            v-model="applyForm.requested_role"
            :disabled="submitting"
          >
            <el-radio value="member">
              普通成员
            </el-radio>
            <el-radio value="project_admin">
              项目管理员
            </el-radio>
          </el-radio-group>
          <div class="role-hint">
            <el-icon><InfoFilled /></el-icon>
            <span>申请「项目管理员」需要超级管理员审批</span>
          </div>
        </el-form-item>
        <el-form-item label="申请理由">
          <el-input
            v-model="applyForm.reason"
            type="textarea"
            :rows="3"
            placeholder="请简要说明您想加入此项目的原因"
          />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="applyDialogVisible = false">
          取消
        </el-button>
        <el-button
          type="primary"
          :loading="submitting"
          @click="submitApply"
        >
          提交申请
        </el-button>
      </template>
    </el-dialog>

    <!-- 我的申请记录 -->
    <el-card
      shadow="never"
      class="my-requests-card"
    >
      <template #header>
        <div class="card-header">
          <span>我的申请记录</span>
          <el-button
            type="primary"
            link
            size="small"
            @click="loadMyRequests"
          >
            <el-icon><Refresh /></el-icon>
          </el-button>
        </div>
      </template>

      <el-table
        v-loading="loadingMyRequests"
        :data="myRequests"
        stripe
      >
        <el-table-column
          prop="project_name"
          label="项目名称"
          width="200"
        />
        <el-table-column
          label="状态"
          width="100"
        >
          <template #default="{ row }">
            <el-tag :type="getRequestStatusType(row.status)">
              {{ getRequestStatusText(row.status) }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column
          prop="reason"
          label="申请理由"
          min-width="200"
          show-overflow-tooltip
        />
        <el-table-column
          prop="created_at"
          label="申请时间"
          width="170"
        >
          <template #default="{ row }">
            {{ formatDate(row.created_at) }}
          </template>
        </el-table-column>
        <el-table-column
          label="操作"
          width="100"
          align="center"
        >
          <template #default="{ row }">
            <el-button
              v-if="row.status === 'pending'"
              type="danger"
              link
              size="small"
              @click="handleCancelRequest(row)"
            >
              撤回
            </el-button>
            <span v-else style="color: #909399; font-size: 13px">-</span>
          </template>
        </el-table-column>
      </el-table>
    </el-card>
  </div>
</template>

<script setup lang="ts">
import { ref, reactive, onMounted } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import {
  Search,
  Folder,
  User,
  Document,
  Check,
  Clock,
  Refresh,
  InfoFilled
} from '@element-plus/icons-vue'
import projectsApi, { type Project } from '@/api/projects'
import membersApi, { type MemberRequest } from '@/api/members'

// 数据
const loading = ref(false)
const projects = ref<Project[]>([])
const searchKeyword = ref('')
const statusFilter = ref('')

const pagination = reactive({
  page: 1,
  pageSize: 9,
  total: 0
})

// 申请表单
const applyDialogVisible = ref(false)
const submitting = ref(false)
const selectedProject = ref<Project | null>(null)
const applyForm = reactive({
  reason: '',
  requested_role: 'member' as 'member' | 'project_admin'
})

// 我的申请
const myRequests = ref<MemberRequest[]>([])
const loadingMyRequests = ref(false)

// 加载项目列表
const loadProjects = async () => {
  loading.value = true
  try {
    const data = await projectsApi.list({
      status: statusFilter.value || undefined,
      keyword: searchKeyword.value.trim() || undefined,
      page: pagination.page,
      page_size: pagination.pageSize
    })
    projects.value = data.items
    pagination.total = data.total
  } catch (error) {
    ElMessage.error('加载项目列表失败')
  } finally {
    loading.value = false
  }
}

// 加载我的申请记录
const loadMyRequests = async () => {
  loadingMyRequests.value = true
  try {
    const data = await membersApi.getMyRequests({ page_size: 20 })
    myRequests.value = data.items
  } catch (error) {
    ElMessage.error('加载申请记录失败')
  } finally {
    loadingMyRequests.value = false
  }
}

// 显示申请对话框
const showApplyDialog = (project: Project) => {
  selectedProject.value = project
  applyForm.reason = ''
  applyDialogVisible.value = true
}

// 提交申请
const submitApply = async () => {
  if (!selectedProject.value) return

  if (!applyForm.reason.trim()) {
    ElMessage.warning('请填写申请理由')
    return
  }

  submitting.value = true
  try {
    await membersApi.createRequest({
      project_id: selectedProject.value.id,
      reason: applyForm.reason,
      requested_role: applyForm.requested_role // 添加 requested_role参数
    })
    ElMessage.success('申请已提交，请等待管理员审批')
    applyDialogVisible.value = false
    loadProjects()
    loadMyRequests()
  } catch (error: any) {
    ElMessage.error(error.message || error.response?.data?.detail || '提交申请失败')
  } finally {
    submitting.value = false
  }
}

// 撤回申请
const handleCancelRequest = async (row: MemberRequest) => {
  try {
    await ElMessageBox.confirm('确定要撤回该申请吗？', '提示', { type: 'warning' })
    await membersApi.cancelRequest(row.id)
    ElMessage.success('申请已撤回')
    loadProjects()
    loadMyRequests()
  } catch (error: any) {
    if (error !== 'cancel') {
      ElMessage.error(error?.response?.data?.detail || '撤回失败')
    }
  }
}

// 工具函数
const formatDate = (dateStr?: string): string => {
  if (!dateStr) return '-'
  return new Date(dateStr).toLocaleString()
}

const getStatusType = (status: string): string => {
  const types: Record<string, string> = {
    active: 'success',
    archived: 'info',
    suspended: 'warning'
  }
  return types[status] || 'info'
}

const getStatusText = (status: string): string => {
  const texts: Record<string, string> = {
    active: '活跃',
    archived: '归档',
    suspended: '暂停'
  }
  return texts[status] || status
}

const getRequestStatusType = (status: string): string => {
  const types: Record<string, string> = {
    pending: 'warning',
    approved: 'success',
    rejected: 'danger'
  }
  return types[status] || 'info'
}

const getRequestStatusText = (status: string): string => {
  const texts: Record<string, string> = {
    pending: '待审批',
    approved: '已通过',
    rejected: '已拒绝'
  }
  return texts[status] || status
}

// 初始化
onMounted(() => {
  loadProjects()
  loadMyRequests()
})
</script>

<style scoped>
.join-project {
  padding: 20px;
}

.page-header {
  margin-bottom: 20px;
  text-align: center;
}

.page-header h2 {
  margin: 0 0 8px 0;
}

.page-header p {
  margin: 0;
  color: #909399;
}

.filter-card {
  margin-bottom: 20px;
}

.project-col {
  margin-bottom: 20px;
}

.project-card {
  height: 100%;
}

.project-header {
  display: flex;
  align-items: flex-start;
  gap: 12px;
  margin-bottom: 12px;
}

.project-icon {
  font-size: 32px;
  color: #409eff;
}

.project-info {
  flex: 1;
}

.project-info h3 {
  margin: 0 0 4px 0;
  font-size: 16px;
}

.project-desc {
  color: #606266;
  font-size: 14px;
  margin: 0 0 12px 0;
  min-height: 40px;
}

.project-stats {
  display: flex;
  gap: 16px;
  color: #909399;
  font-size: 13px;
  margin-bottom: 16px;
}

.project-stats span {
  display: flex;
  align-items: center;
  gap: 4px;
}

.project-actions {
  display: flex;
  justify-content: center;
}

.pagination {
  margin: 20px 0;
  display: flex;
  justify-content: center;
}

.my-requests-card {
  margin-top: 20px;
}

.card-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
}
</style>
