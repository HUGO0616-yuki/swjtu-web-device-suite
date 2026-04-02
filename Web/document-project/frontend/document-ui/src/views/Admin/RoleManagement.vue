<template>
  <div class="role-management">
    <el-card shadow="never">
      <template #header>
        <div class="card-header">
          <span>角色管理</span>
          <div class="header-actions">
            <el-input
              v-model="searchKeyword"
              placeholder="搜索用户名或邮箱"
              style="width: 200px"
              clearable
              @clear="loadUsers"
              @keyup.enter="loadUsers"
            >
              <template #prefix>
                <el-icon><Search /></el-icon>
              </template>
            </el-input>
          </div>
        </div>
      </template>

      <el-table
        v-loading="loading"
        :data="users"
        stripe
      >
        <el-table-column
          prop="id"
          label="ID"
          width="80"
        />
        <el-table-column
          prop="username"
          label="用户名"
          width="120"
        />
        <el-table-column
          prop="email"
          label="邮箱"
          min-width="180"
        />
        <el-table-column
          prop="nickname"
          label="昵称"
          width="120"
        />
        <el-table-column
          label="当前角色"
          min-width="200"
        >
          <template #default="{ row }">
            <el-tag
              v-for="role in row.roles"
              :key="role"
              :type="getRoleTagType(role)"
              size="small"
              style="margin-right: 4px"
            >
              {{ getRoleName(role) }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column
          label="状态"
          width="80"
        >
          <template #default="{ row }">
            <el-tag
              :type="row.status === 1 ? 'success' : 'danger'"
              size="small"
            >
              {{ row.status === 1 ? '正常' : '禁用' }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column
          label="操作"
          width="200"
          fixed="right"
        >
          <template #default="{ row }">
            <el-button
              type="primary"
              link
              size="small"
              @click="showRoleDialog(row)"
            >
              管理角色
            </el-button>
          </template>
        </el-table-column>
      </el-table>

      <div class="pagination">
        <el-pagination
          v-model:current-page="pagination.page"
          v-model:page-size="pagination.pageSize"
          :page-sizes="[10, 20, 50]"
          :total="pagination.total"
          layout="total, sizes, prev, pager, next"
          @size-change="loadUsers"
          @current-change="loadUsers"
        />
      </div>
    </el-card>

    <!-- 角色管理对话框 -->
    <el-dialog
      v-model="roleDialogVisible"
      title="管理用户角色"
      width="500px"
    >
      <div
        v-if="selectedUser"
        class="user-info"
      >
        <el-descriptions
          :column="1"
          border
        >
          <el-descriptions-item label="用户名">
            {{ selectedUser.username }}
          </el-descriptions-item>
          <el-descriptions-item label="邮箱">
            {{ selectedUser.email }}
          </el-descriptions-item>
          <el-descriptions-item label="昵称">
            {{ selectedUser.nickname || '-' }}
          </el-descriptions-item>
        </el-descriptions>
      </div>

      <el-divider />

      <div class="role-section">
        <h4>当前角色</h4>
        <div class="current-roles">
          <el-tag
            v-for="role in selectedUser?.roles"
            :key="role"
            :type="getRoleTagType(role)"
            closable
            :disable-transitions="false"
            @close="revokeRole(role)"
          >
            {{ getRoleName(role) }}
          </el-tag>
          <el-text
            v-if="!selectedUser?.roles?.length"
            type="info"
          >
            暂无角色
          </el-text>
        </div>
      </div>

      <el-divider />

      <div class="role-section">
        <h4>分配角色</h4>
        <el-alert
          title="项目管理员属于项目内权限，请在项目详情或成员管理中按项目设置。"
          type="info"
          :closable="false"
          style="margin-bottom: 12px"
        />
        <el-select
          v-model="selectedRole"
          placeholder="选择要分配的角色"
          style="width: 100%"
        >
          <el-option
            v-for="role in availableRoles"
            :key="role.code"
            :label="role.name"
            :value="role.code"
            :disabled="selectedUser?.roles?.includes(role.code)"
          />
        </el-select>
        <el-button
          type="primary"
          :disabled="!selectedRole"
          style="margin-left: 10px"
          @click="assignRole"
        >
          分配
        </el-button>
      </div>

      <template #footer>
        <el-button @click="roleDialogVisible = false">
          关闭
        </el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { ref, reactive, onMounted } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { Search } from '@element-plus/icons-vue'
import { usersApi, type UserWithRoles } from '@/api/users'

interface User {
  id: number
  username: string
  email: string
  nickname: string
  status: number
  roles: string[]
}

const loading = ref(false)
const users = ref<User[]>([])
const searchKeyword = ref('')

const pagination = reactive({
  page: 1,
  pageSize: 20,
  total: 0
})

const roleDialogVisible = ref(false)
const selectedUser = ref<User | null>(null)
const selectedRole = ref('')

const availableRoles = [
  { code: 'user', name: '普通用户' },
  { code: 'super_admin', name: '超级管理员' },
  { code: 'root_super_admin', name: 'ROOT超级管理员' }
]

const loadUsers = async () => {
  loading.value = true
  try {
    const data = await usersApi.getUsers({
      page: pagination.page,
      page_size: pagination.pageSize,
      keyword: searchKeyword.value || undefined
    })
    users.value = data.items
    pagination.total = data.total
  } catch (error: any) {
    ElMessage.error(error.message || '加载用户列表失败')
  } finally {
    loading.value = false
  }
}

const showRoleDialog = (user: User) => {
  selectedUser.value = user
  selectedRole.value = ''
  roleDialogVisible.value = true
}

const assignRole = async () => {
  if (!selectedUser.value || !selectedRole.value) return

  try {
    await usersApi.grantRole({
      user_id: selectedUser.value.id,
      role: selectedRole.value
    })
    ElMessage.success('角色分配成功')
    // 更新本地数据
    if (!selectedUser.value.roles.includes(selectedRole.value)) {
      selectedUser.value.roles.push(selectedRole.value)
    }
    loadUsers()
  } catch (error: any) {
    ElMessage.error(error.message || '角色分配失败')
  }
}

const revokeRole = async (roleCode: string) => {
  if (!selectedUser.value) return

  try {
    await ElMessageBox.confirm(
      `确定要撤销该用户的"${getRoleName(roleCode)}"角色吗？`,
      '确认撤销',
      { type: 'warning' }
    )

    await usersApi.revokeRole({
      user_id: selectedUser.value.id,
      role: roleCode
    })
    ElMessage.success('角色撤销成功')
    // 更新本地数据
    selectedUser.value.roles = selectedUser.value.roles.filter(r => r !== roleCode)
    loadUsers()
  } catch (error: any) {
    if (error !== 'cancel') {
      ElMessage.error(error.message || '角色撤销失败')
    }
  }
}

const getRoleName = (code: string): string => {
  if (code === 'project_admin' || code === 'projects_admin') return '旧版全局项目管理员'
  const role = availableRoles.find(r => r.code === code)
  return role?.name || code
}

const getRoleTagType = (code: string): string => {
  const types: Record<string, string> = {
    'root_super_admin': 'danger',
    'super_admin': 'warning',
    'projects_admin': 'warning',
    'project_admin': 'warning',
    'user': 'info'
  }
  return types[code] || 'info'
}

onMounted(() => {
  loadUsers()
})
</script>

<style scoped>
.role-management {
  padding: 20px;
}

.card-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
}

.header-actions {
  display: flex;
  gap: 10px;
}

.pagination {
  margin-top: 20px;
  display: flex;
  justify-content: flex-end;
}

.user-info {
  margin-bottom: 20px;
}

.role-section {
  margin: 10px 0;
}

.role-section h4 {
  margin-bottom: 10px;
  color: #606266;
}

.current-roles {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
}
</style>
