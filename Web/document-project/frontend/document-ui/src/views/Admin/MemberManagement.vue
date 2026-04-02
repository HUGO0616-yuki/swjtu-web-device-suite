<template>
  <div class="member-management">
    <el-row :gutter="20">
      <!-- 待审批申请 -->
      <el-col :span="24">
        <el-card
          shadow="never"
          class="pending-card"
        >
          <template #header>
            <div class="card-header">
              <span>
                <el-badge
                  :value="pendingCount"
                  type="warning"
                >
                  待审批申请
                </el-badge>
              </span>
              <div class="header-actions">
                <el-button
                  type="success"
                  size="small"
                  :disabled="selectedRequests.length === 0"
                  @click="batchApprove(true)"
                >
                  批量批准
                </el-button>
                <el-button
                  type="danger"
                  size="small"
                  :disabled="selectedRequests.length === 0"
                  @click="batchApprove(false)"
                >
                  批量拒绝
                </el-button>
                <el-button
                  size="small"
                  @click="loadPendingRequests"
                >
                  <el-icon><Refresh /></el-icon>
                </el-button>
              </div>
            </div>
          </template>

          <el-table
            v-loading="loadingPending"
            :data="pendingRequests"
            stripe
            @selection-change="handleSelectionChange"
          >
            <el-table-column
              type="selection"
              width="50"
            />
            <el-table-column
              prop="user_id"
              label="用户ID"
              width="100"
            />
            <el-table-column
              prop="username"
              label="用户名"
              width="120"
            />
            <el-table-column
              prop="project_name"
              label="申请项目"
              width="150"
            />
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
              width="180"
              fixed="right"
            >
              <template #default="{ row }">
                <el-button
                  type="success"
                  link
                  size="small"
                  @click="approveRequest(row)"
                >
                  批准
                </el-button>
                <el-button
                  type="danger"
                  link
                  size="small"
                  @click="rejectRequest(row)"
                >
                  拒绝
                </el-button>
              </template>
            </el-table-column>
          </el-table>

          <div class="pagination">
            <el-pagination
              v-model:current-page="pendingPagination.page"
              v-model:page-size="pendingPagination.pageSize"
              :page-sizes="[10, 20, 50]"
              :total="pendingPagination.total"
              layout="total, sizes, prev, pager, next"
              @size-change="loadPendingRequests"
              @current-change="loadPendingRequests"
            />
          </div>
        </el-card>
      </el-col>
    </el-row>

    <!-- 成员列表 -->
    <el-card
      shadow="never"
      class="members-card"
    >
      <template #header>
        <div class="card-header">
          <span>项目成员</span>
          <div class="header-actions">
            <el-select
              v-model="searchProjectId"
              placeholder="选择项目筛选"
              clearable
              style="width: 200px; margin-right: 12px"
              @change="searchMembers"
            >
              <el-option
                v-for="project in projects"
                :key="project.id"
                :label="project.name"
                :value="project.id"
              />
            </el-select>
          </div>
        </div>
      </template>

      <el-table
        v-loading="loadingMembers"
        :data="members"
        stripe
      >
        <el-table-column
          prop="user_id"
          label="用户ID"
          width="100"
        />
        <el-table-column
          prop="username"
          label="用户名"
          width="120"
        />
        <el-table-column
          prop="project_name"
          label="所属项目"
          width="150"
        />
        <el-table-column
          label="角色"
          width="100"
        >
          <template #default="{ row }">
            <el-tag :type="row.role === 'admin' ? 'warning' : 'info'">
              {{ row.role === 'admin' ? '管理员' : '成员' }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column
          prop="joined_at"
          label="加入时间"
          width="170"
        >
          <template #default="{ row }">
            {{ formatDate(row.joined_at) }}
          </template>
        </el-table-column>
        <el-table-column
          label="操作"
          width="200"
        >
          <template #default="{ row }">
            <el-button
              type="primary"
              link
              size="small"
              @click="showMoveDialog(row)"
            >
              移动
            </el-button>
            <el-button
              v-if="row.role !== 'admin'"
              type="primary"
              link
              size="small"
              @click="toggleRole(row)"
            >
              升为管理员
            </el-button>
            <el-button
              type="danger"
              link
              size="small"
              @click="removeMember(row)"
            >
              移除
            </el-button>
          </template>
        </el-table-column>
      </el-table>

      <div class="pagination">
        <el-pagination
          v-model:current-page="memberPagination.page"
          v-model:page-size="memberPagination.pageSize"
          :page-sizes="[20, 50, 100]"
          :total="memberPagination.total"
          layout="total, sizes, prev, pager, next"
          @size-change="loadMembers"
          @current-change="loadMembers"
        />
      </div>
    </el-card>

    <!-- 移动成员对话框 -->
    <el-dialog
      v-model="moveDialogVisible"
      title="移动成员"
      width="400px"
    >
      <el-form
        :model="moveForm"
        label-width="80px"
      >
        <el-form-item label="目标项目">
          <el-select
            v-model="moveForm.targetProjectId"
            placeholder="请选择目标项目"
            style="width: 100%"
          >
            <el-option
              v-for="project in projects"
              :key="project.id"
              :label="project.name"
              :value="project.id"
              :disabled="project.id === currentMemberProjectId"
            />
          </el-select>
        </el-form-item>
        <el-form-item label="角色">
          <el-select
            v-model="moveForm.role"
            style="width: 100%"
          >
            <el-option
              label="成员"
              value="member"
            />
            <el-option
              label="管理员"
              value="admin"
            />
          </el-select>
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="moveDialogVisible = false">
          取消
        </el-button>
        <el-button
          type="primary"
          :loading="moving"
          @click="moveMember"
        >
          确定
        </el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { ref, reactive, onMounted } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { Refresh } from '@element-plus/icons-vue'
import membersApi, { type MemberRequest } from '@/api/members'
import projectsApi, { type Project } from '@/api/projects'

// 项目列表
const projects = ref<Project[]>([])

// 待审批申请
const pendingRequests = ref<MemberRequest[]>([])
const loadingPending = ref(false)
const pendingCount = ref(0)
const selectedRequests = ref<MemberRequest[]>([])

const pendingPagination = reactive({
  page: 1,
  pageSize: 10,
  total: 0
})

// 成员列表
const members = ref<any[]>([])
const loadingMembers = ref(false)
const searchProjectId = ref<number | null>(null)

const memberPagination = reactive({
  page: 1,
  pageSize: 20,
  total: 0
})

// 移动成员
const moveDialogVisible = ref(false)
const moving = ref(false)
const currentMemberProjectId = ref<number | null>(null)
const currentMemberUserId = ref<number | null>(null)
const moveForm = reactive({
  targetProjectId: null as number | null,
  role: 'member'
})

// 加载项目列表
const loadProjects = async () => {
  try {
    const data = await projectsApi.list({ page_size: 100 })
    projects.value = data.items
  } catch (error) {
    ElMessage.error('加载项目列表失败')
  }
}

// 加载待审批申请
const loadPendingRequests = async () => {
  loadingPending.value = true
  try {
    const data = await membersApi.getPendingRequests({
      page: pendingPagination.page,
      page_size: pendingPagination.pageSize
    })
    pendingRequests.value = data.items
    pendingPagination.total = data.total
    pendingCount.value = data.total
  } catch (error) {
    ElMessage.error('加载待审批列表失败')
  } finally {
    loadingPending.value = false
  }
}

// 加载成员列表
const loadMembers = async () => {
  loadingMembers.value = true
  try {
    // 加载所有项目的成员
    const allMembers: any[] = []
    for (const project of projects.value) {
      const data = await projectsApi.getMembers(project.id)
      const projectMembers = (data.items || data).map((m: any) => ({
        ...m,
        project_name: project.name
      }))
      allMembers.push(...projectMembers)
    }
    members.value = searchProjectId.value
      ? allMembers.filter((m: any) => m.project_id === searchProjectId.value)
      : allMembers
    memberPagination.total = members.value.length
  } catch (error) {
    ElMessage.error('加载成员列表失败')
  } finally {
    loadingMembers.value = false
  }
}

// 批量处理
const handleSelectionChange = (selection: MemberRequest[]) => {
  selectedRequests.value = selection
}

const batchApprove = async (approve: boolean) => {
  if (selectedRequests.value.length === 0) return

  try {
    const action = approve ? '批准' : '拒绝'
    await ElMessageBox.confirm(`确定要批量${action} ${selectedRequests.value.length} 个申请吗？`, '提示')

    await membersApi.batchApprove({
      request_ids: selectedRequests.value.map(r => r.id),
      approve
    })

    ElMessage.success(`批量${action}成功`)
    loadPendingRequests()
    loadMembers()
  } catch (error: any) {
    if (error !== 'cancel') {
      ElMessage.error(error.message || error.response?.data?.detail || '操作失败')
    }
  }
}

// 单个操作
const approveRequest = async (request: MemberRequest) => {
  try {
    await ElMessageBox.confirm('确定批准该申请吗？', '提示')
    await membersApi.approveRequest(request.id)
    ElMessage.success('批准成功')
    loadPendingRequests()
    loadMembers()
  } catch (error: any) {
    if (error !== 'cancel') {
      ElMessage.error(error.message || error.response?.data?.detail || '操作失败')
    }
  }
}

const rejectRequest = async (request: MemberRequest) => {
  try {
    const { value } = await ElMessageBox.prompt('请输入拒绝原因（可选）', '拒绝申请', {
      confirmButtonText: '确定',
      cancelButtonText: '取消',
      inputPattern: /.*/
    })
    await membersApi.rejectRequest(request.id, value)
    ElMessage.success('已拒绝')
    loadPendingRequests()
  } catch (error: any) {
    if (error !== 'cancel') {
      ElMessage.error(error.message || error.response?.data?.detail || '操作失败')
    }
  }
}

// 成员操作
const searchMembers = () => {
  memberPagination.page = 1
  loadMembers()
}

const showMoveDialog = (member: any) => {
  currentMemberProjectId.value = member.project_id
  currentMemberUserId.value = member.user_id
  moveForm.targetProjectId = null
  moveForm.role = 'member'
  moveDialogVisible.value = true
}

const moveMember = async () => {
  if (!moveForm.targetProjectId) {
    ElMessage.warning('请选择目标项目')
    return
  }
  if (!currentMemberProjectId.value || !currentMemberUserId.value) {
    ElMessage.warning('成员信息不完整，请重试')
    return
  }

  moving.value = true
  try {
    await projectsApi.moveMember(currentMemberProjectId.value, {
      user_id: currentMemberUserId.value,
      target_project_id: moveForm.targetProjectId!,
      role: moveForm.role as any
    })
    ElMessage.success('成员移动成功')
    moveDialogVisible.value = false
    loadMembers()
  } catch (error: any) {
    ElMessage.error(error.message || error.response?.data?.detail || '移动失败')
  } finally {
    moving.value = false
  }
}

const toggleRole = async (member: any) => {
  const targetRole = member.role === 'admin' ? 'member' : 'admin'
  try {
    const actionText = targetRole === 'admin' ? '升为项目管理员' : '调整为普通成员'
    await ElMessageBox.confirm(`确定将该成员${actionText}吗？`, '提示')
    await projectsApi.updateMemberRole(member.project_id, member.user_id, targetRole)
    ElMessage.success('角色更新成功')
    loadMembers()
  } catch (error) {
    // 取消操作
  }
}

const removeMember = async (member: any) => {
  try {
    await ElMessageBox.confirm('确定要移除该成员吗？', '提示', { type: 'warning' })
    await projectsApi.removeMember(member.project_id, member.user_id)
    ElMessage.success('成员已移除')
    loadMembers()
  } catch (error: any) {
    if (error !== 'cancel') {
      ElMessage.error(error.message || error.response?.data?.detail || '移除失败')
    }
  }
}

// 工具函数
const formatDate = (dateStr?: string): string => {
  if (!dateStr) return '-'
  return new Date(dateStr).toLocaleString()
}

// 初始化
onMounted(async () => {
  await loadProjects()
  loadPendingRequests()
  loadMembers()
})
</script>

<style scoped>
.member-management {
  padding: 20px;
}

.pending-card {
  margin-bottom: 20px;
}

.members-card {
  margin-bottom: 20px;
}

.card-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
}

.header-actions {
  display: flex;
  align-items: center;
}

.pagination {
  margin-top: 16px;
  display: flex;
  justify-content: flex-end;
}
</style>
