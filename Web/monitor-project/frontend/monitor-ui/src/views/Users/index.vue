<template>
  <div class="users-page">
    <!-- 页面头部 -->
    <div class="page-header">
      <h1>用户管理</h1>
      <div class="header-actions">
        <el-button type="primary" @click="refreshData" :loading="loading">
          <el-icon><Refresh /></el-icon>
          刷新
        </el-button>
        <el-button type="success" @click="showCreateDialog">
          <el-icon><Plus /></el-icon>
          新建用户
        </el-button>
      </div>
    </div>

    <!-- 筛选条件 -->
    <el-card class="filter-card" shadow="never">
      <el-form :model="filterForm" inline>
        <el-form-item label="关键词">
          <el-input
            v-model="filterForm.keyword"
            placeholder="用户名/邮箱/手机号"
            clearable
            style="width: 200px"
            @keyup.enter="applyFilter"
          />
        </el-form-item>

        <el-form-item label="状态">
          <el-select v-model="filterForm.status" placeholder="全部状态" clearable style="width: 120px">
            <el-option label="启用" :value="1" />
            <el-option label="禁用" :value="0" />
          </el-select>
        </el-form-item>

        <el-form-item>
          <el-button type="primary" @click="applyFilter">查询</el-button>
          <el-button @click="resetFilter">重置</el-button>
        </el-form-item>
      </el-form>
    </el-card>

    <!-- 用户列表表格 -->
    <el-card class="table-card" shadow="never">
      <template #header>
        <span>用户列表</span>
        <el-tag class="count-tag" type="info">共 {{ total }} 条</el-tag>
      </template>

      <el-table
        :data="userList"
        v-loading="loading"
        stripe
        style="width: 100%"
      >
        <el-table-column prop="id" label="ID" width="80" />
        <el-table-column prop="username" label="用户名" width="120" />
        <el-table-column prop="nickname" label="昵称" width="120">
          <template #default="{ row }">
            {{ row.nickname || '-' }}
          </template>
        </el-table-column>
        <el-table-column prop="email" label="邮箱" width="180">
          <template #default="{ row }">
            {{ row.email || '-' }}
          </template>
        </el-table-column>
        <el-table-column prop="phone" label="手机号" width="130">
          <template #default="{ row }">
            {{ row.phone || '-' }}
          </template>
        </el-table-column>
        <el-table-column label="角色" width="150">
          <template #default="{ row }">
            <el-tag
              v-for="role in row.roles"
              :key="role"
              :type="getRoleTagType(role)"
              size="small"
              class="role-tag"
            >
              {{ getRoleLabel(role) }}
            </el-tag>
            <span v-if="!row.roles || row.roles.length === 0">-</span>
          </template>
        </el-table-column>
        <el-table-column label="状态" width="80">
          <template #default="{ row }">
            <el-tag :type="row.status === 1 ? 'success' : 'danger'" size="small">
              {{ row.status === 1 ? '启用' : '禁用' }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column prop="last_login_at" label="最后登录" width="170">
          <template #default="{ row }">
            {{ row.last_login_at || '-' }}
          </template>
        </el-table-column>
        <el-table-column prop="created_at" label="创建时间" width="170" />
        <el-table-column label="操作" width="200" fixed="right">
          <template #default="{ row }">
            <el-button type="primary" link size="small" @click="editUser(row)">
              编辑
            </el-button>
            <el-button type="warning" link size="small" @click="showRoleDialog(row)">
              角色
            </el-button>
            <el-button
              :type="row.status === 1 ? 'danger' : 'success'"
              link
              size="small"
              @click="toggleUserStatus(row)"
            >
              {{ row.status === 1 ? '禁用' : '启用' }}
            </el-button>
            <el-button type="danger" link size="small" @click="deleteUser(row)">
              删除
            </el-button>
          </template>
        </el-table-column>
      </el-table>

      <!-- 分页 -->
      <div class="pagination-wrapper">
        <el-pagination
          v-model:current-page="pagination.page"
          v-model:page-size="pagination.pageSize"
          :page-sizes="[10, 20, 50, 100]"
          :total="total"
          layout="total, sizes, prev, pager, next, jumper"
          @size-change="handleSizeChange"
          @current-change="handlePageChange"
        />
      </div>
    </el-card>

    <!-- 创建/编辑用户对话框 -->
    <el-dialog
      v-model="userDialogVisible"
      :title="isEdit ? '编辑用户' : '新建用户'"
      width="500px"
    >
      <el-form
        ref="userFormRef"
        :model="userForm"
        :rules="userRules"
        label-width="80px"
      >
        <el-form-item label="用户名" prop="username">
          <el-input
            v-model="userForm.username"
            :disabled="isEdit"
            placeholder="请输入用户名"
          />
        </el-form-item>
        <el-form-item v-if="!isEdit" label="密码" prop="password">
          <el-input
            v-model="userForm.password"
            type="password"
            placeholder="请输入密码"
            show-password
          />
        </el-form-item>
        <el-form-item label="昵称" prop="nickname">
          <el-input v-model="userForm.nickname" placeholder="请输入昵称" />
        </el-form-item>
        <el-form-item label="邮箱" prop="email">
          <el-input v-model="userForm.email" placeholder="请输入邮箱" />
        </el-form-item>
        <el-form-item label="手机号" prop="phone">
          <el-input v-model="userForm.phone" placeholder="请输入手机号" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="userDialogVisible = false">取消</el-button>
        <el-button type="primary" @click="submitUserForm" :loading="submitLoading">
          确定
        </el-button>
      </template>
    </el-dialog>

    <!-- 角色分配对话框 -->
    <el-dialog v-model="roleDialogVisible" title="分配角色" width="500px">
      <div v-if="currentUser" class="role-dialog-content">
        <p class="user-info-text">
          用户: <strong>{{ currentUser.username }}</strong>
          <span v-if="currentUser.nickname">({{ currentUser.nickname }})</span>
        </p>
        <el-divider />
        <el-checkbox-group v-model="selectedRoles">
          <el-checkbox
            v-for="role in roleList"
            :key="role.id"
            :value="role.id"
            :label="role.id"
            class="role-checkbox"
          >
            <span class="role-name">{{ role.name }}</span>
            <span class="role-desc">{{ role.description }}</span>
          </el-checkbox>
        </el-checkbox-group>
      </div>
      <template #footer>
        <el-button @click="roleDialogVisible = false">取消</el-button>
        <el-button type="primary" @click="submitRoleAssign" :loading="roleLoading">
          确定
        </el-button>
      </template>
    </el-dialog>

    <!-- 重置密码对话框 -->
    <el-dialog v-model="passwordDialogVisible" title="重置密码" width="400px">
      <el-form
        ref="passwordFormRef"
        :model="passwordForm"
        :rules="passwordRules"
        label-width="80px"
      >
        <el-form-item label="新密码" prop="new_password">
          <el-input
            v-model="passwordForm.new_password"
            type="password"
            placeholder="请输入新密码"
            show-password
          />
        </el-form-item>
        <el-form-item label="确认密码" prop="confirm_password">
          <el-input
            v-model="passwordForm.confirm_password"
            type="password"
            placeholder="请再次输入新密码"
            show-password
          />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="passwordDialogVisible = false">取消</el-button>
        <el-button type="primary" @click="submitPasswordReset" :loading="passwordLoading">
          确定
        </el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { ref, reactive, onMounted } from 'vue'
import { ElMessage, ElMessageBox, type FormInstance, type FormRules } from 'element-plus'
import { Refresh, Plus } from '@element-plus/icons-vue'

// 类型定义
interface UserInfo {
  id: number
  username: string
  nickname: string | null
  email: string | null
  phone: string | null
  avatar: string | null
  status: number
  last_login_at: string | null
  last_login_ip: string | null
  created_at: string
  roles: string[]
}

interface RoleInfo {
  id: number
  name: string
  code: string
  description: string | null
  level: number
  is_system: boolean
}

// 响应式数据
const loading = ref(false)
const submitLoading = ref(false)
const roleLoading = ref(false)
const passwordLoading = ref(false)
const userList = ref<UserInfo[]>([])
const roleList = ref<RoleInfo[]>([])
const total = ref(0)

const filterForm = ref({
  keyword: '',
  status: undefined as number | undefined
})

const pagination = ref({
  page: 1,
  pageSize: 20
})

// 对话框状态
const userDialogVisible = ref(false)
const roleDialogVisible = ref(false)
const passwordDialogVisible = ref(false)
const isEdit = ref(false)
const currentUser = ref<UserInfo | null>(null)
const selectedRoles = ref<number[]>([])

// 表单引用
const userFormRef = ref<FormInstance>()
const passwordFormRef = ref<FormInstance>()

// 用户表单
const userForm = reactive({
  id: 0,
  username: '',
  password: '',
  nickname: '',
  email: '',
  phone: ''
})

// 密码表单
const passwordForm = reactive({
  new_password: '',
  confirm_password: ''
})

// 表单验证规则
const userRules: FormRules = {
  username: [
    { required: true, message: '请输入用户名', trigger: 'blur' },
    { min: 3, max: 20, message: '用户名长度为3-20个字符', trigger: 'blur' }
  ],
  password: [
    { required: true, message: '请输入密码', trigger: 'blur' },
    { min: 6, max: 20, message: '密码长度为6-20个字符', trigger: 'blur' }
  ],
  email: [
    { type: 'email', message: '请输入正确的邮箱格式', trigger: 'blur' }
  ],
  phone: [
    { pattern: /^1[3-9]\d{9}$/, message: '请输入正确的手机号', trigger: 'blur' }
  ]
}

const passwordRules: FormRules = {
  new_password: [
    { required: true, message: '请输入新密码', trigger: 'blur' },
    { min: 6, max: 20, message: '密码长度为6-20个字符', trigger: 'blur' }
  ],
  confirm_password: [
    { required: true, message: '请再次输入新密码', trigger: 'blur' },
    {
      validator: (rule, value, callback) => {
        if (value !== passwordForm.new_password) {
          callback(new Error('两次输入的密码不一致'))
        } else {
          callback()
        }
      },
      trigger: 'blur'
    }
  ]
}

// API基础URL（VITE_API_BASE_URL已包含/api/v1，这里使用不带/api/v1的基础URL）
const getApiBase = () => {
  const apiBase = import.meta.env.VITE_API_BASE_URL || 'http://localhost:8000/api/v1'
  // 移除 /api/v1 后缀，因为下面的调用会自己添加
  return apiBase.replace('/api/v1', '')
}

// 获取Token
const getToken = () => localStorage.getItem('access_token')

// 获取用户列表
const fetchUsers = async () => {
  loading.value = true
  try {
    const token = getToken()
    if (!token) return

    const params = new URLSearchParams({
      page: pagination.value.page.toString(),
      page_size: pagination.value.pageSize.toString()
    })

    if (filterForm.value.keyword) {
      params.append('keyword', filterForm.value.keyword)
    }
    if (filterForm.value.status !== undefined) {
      params.append('status', filterForm.value.status.toString())
    }

    const response = await fetch(`${getApiBase()}/api/v1/users?${params}`, {
      headers: { 'Authorization': `Bearer ${token}` }
    })

    if (response.ok) {
      const data = await response.json()
      userList.value = data.items || []
      total.value = data.total || 0
    } else if (response.status === 403) {
      ElMessage.warning('需要管理员权限')
    } else {
      ElMessage.error('获取用户列表失败')
    }
  } catch (error: any) {
    console.error('获取用户列表失败:', error)
    ElMessage.error('网络错误')
  } finally {
    loading.value = false
  }
}

// 获取角色列表
const fetchRoles = async () => {
  try {
    const token = getToken()
    if (!token) return

    const response = await fetch(`${getApiBase()}/api/v1/users/roles/list`, {
      headers: { 'Authorization': `Bearer ${token}` }
    })

    if (response.ok) {
      const data = await response.json()
      roleList.value = data.items || []
    }
  } catch (error) {
    console.error('获取角色列表失败:', error)
  }
}

// 显示创建对话框
const showCreateDialog = () => {
  isEdit.value = false
  userForm.id = 0
  userForm.username = ''
  userForm.password = ''
  userForm.nickname = ''
  userForm.email = ''
  userForm.phone = ''
  userDialogVisible.value = true
}

// 编辑用户
const editUser = (user: UserInfo) => {
  isEdit.value = true
  userForm.id = user.id
  userForm.username = user.username
  userForm.password = ''
  userForm.nickname = user.nickname || ''
  userForm.email = user.email || ''
  userForm.phone = user.phone || ''
  userDialogVisible.value = true
}

// 提交用户表单
const submitUserForm = async () => {
  if (!userFormRef.value) return

  await userFormRef.value.validate(async (valid) => {
    if (!valid) return

    submitLoading.value = true
    try {
      const token = getToken()
      if (!token) return

      const url = isEdit.value
        ? `${getApiBase()}/api/v1/users/${userForm.id}`
        : `${getApiBase()}/api/v1/users`

      const body: any = {
        nickname: userForm.nickname || null,
        email: userForm.email || null,
        phone: userForm.phone || null
      }

      if (!isEdit.value) {
        body.username = userForm.username
        body.password = userForm.password
      }

      const response = await fetch(url, {
        method: isEdit.value ? 'PUT' : 'POST',
        headers: {
          'Authorization': `Bearer ${token}`,
          'Content-Type': 'application/json'
        },
        body: JSON.stringify(body)
      })

      if (response.ok) {
        ElMessage.success(isEdit.value ? '更新成功' : '创建成功')
        userDialogVisible.value = false
        await fetchUsers()
      } else {
        const error = await response.json()
        ElMessage.error(error.detail || '操作失败')
      }
    } catch (error) {
      ElMessage.error('网络错误')
    } finally {
      submitLoading.value = false
    }
  })
}

// 显示角色分配对话框
const showRoleDialog = async (user: UserInfo) => {
  currentUser.value = user
  // 根据用户当前角色设置选中状态
  selectedRoles.value = roleList.value
    .filter(role => user.roles.includes(role.code))
    .map(role => role.id)
  roleDialogVisible.value = true
}

// 提交角色分配
const submitRoleAssign = async () => {
  if (!currentUser.value) return

  roleLoading.value = true
  try {
    const token = getToken()
    if (!token) return

    const response = await fetch(
      `${getApiBase()}/api/v1/users/${currentUser.value.id}/roles`,
      {
        method: 'PUT',
        headers: {
          'Authorization': `Bearer ${token}`,
          'Content-Type': 'application/json'
        },
        body: JSON.stringify({ role_ids: selectedRoles.value })
      }
    )

    if (response.ok) {
      ElMessage.success('角色分配成功')
      roleDialogVisible.value = false
      await fetchUsers()
    } else {
      const error = await response.json()
      ElMessage.error(error.detail || '角色分配失败')
    }
  } catch (error) {
    ElMessage.error('网络错误')
  } finally {
    roleLoading.value = false
  }
}

// 切换用户状态
const toggleUserStatus = async (user: UserInfo) => {
  const newStatus = user.status === 1 ? 0 : 1
  const action = newStatus === 1 ? '启用' : '禁用'

  try {
    await ElMessageBox.confirm(`确定要${action}用户 "${user.username}" 吗？`, '提示', {
      type: 'warning'
    })

    const token = getToken()
    if (!token) return

    const response = await fetch(
      `${getApiBase()}/api/v1/users/${user.id}/status`,
      {
        method: 'PATCH',
        headers: {
          'Authorization': `Bearer ${token}`,
          'Content-Type': 'application/json'
        },
        body: JSON.stringify({ status: newStatus })
      }
    )

    if (response.ok) {
      ElMessage.success(`${action}成功`)
      await fetchUsers()
    } else {
      const error = await response.json()
      ElMessage.error(error.detail || `${action}失败`)
    }
  } catch (error: any) {
    if (error !== 'cancel') {
      ElMessage.error('网络错误')
    }
  }
}

// 删除用户
const deleteUser = async (user: UserInfo) => {
  try {
    await ElMessageBox.confirm(
      `确定要删除用户 "${user.username}" 吗？此操作不可恢复。`,
      '警告',
      { type: 'warning' }
    )

    const token = getToken()
    if (!token) return

    const response = await fetch(`${getApiBase()}/api/v1/users/${user.id}`, {
      method: 'DELETE',
      headers: { 'Authorization': `Bearer ${token}` }
    })

    if (response.ok) {
      ElMessage.success('删除成功')
      await fetchUsers()
    } else {
      const error = await response.json()
      ElMessage.error(error.detail || '删除失败')
    }
  } catch (error: any) {
    if (error !== 'cancel') {
      ElMessage.error('网络错误')
    }
  }
}

// 重置密码
const submitPasswordReset = async () => {
  if (!passwordFormRef.value || !currentUser.value) return

  await passwordFormRef.value.validate(async (valid) => {
    if (!valid) return

    passwordLoading.value = true
    try {
      const token = getToken()
      if (!token) return

      const response = await fetch(
        `${getApiBase()}/api/v1/users/${currentUser.value.id}/password`,
        {
          method: 'PUT',
          headers: {
            'Authorization': `Bearer ${token}`,
            'Content-Type': 'application/json'
          },
          body: JSON.stringify({ new_password: passwordForm.new_password })
        }
      )

      if (response.ok) {
        ElMessage.success('密码重置成功')
        passwordDialogVisible.value = false
      } else {
        const error = await response.json()
        ElMessage.error(error.detail || '密码重置失败')
      }
    } catch (error) {
      ElMessage.error('网络错误')
    } finally {
      passwordLoading.value = false
    }
  })
}

// 辅助函数
const getRoleLabel = (code: string) => {
  const labels: Record<string, string> = {
    super_admin: '超级管理员',
    admin: '管理员',
    operator: '操作员',
    viewer: '查看者'
  }
  return labels[code] || code
}

const getRoleTagType = (code: string) => {
  const types: Record<string, string> = {
    super_admin: 'danger',
    admin: 'warning',
    operator: 'primary',
    viewer: 'info'
  }
  return types[code] || 'info'
}

// 操作函数
const refreshData = () => {
  fetchUsers()
  fetchRoles()
}

const applyFilter = () => {
  pagination.value.page = 1
  fetchUsers()
}

const resetFilter = () => {
  filterForm.value = {
    keyword: '',
    status: undefined
  }
  pagination.value.page = 1
  fetchUsers()
}

const handleSizeChange = (size: number) => {
  pagination.value.pageSize = size
  pagination.value.page = 1
  fetchUsers()
}

const handlePageChange = (page: number) => {
  pagination.value.page = page
  fetchUsers()
}

// 生命周期
onMounted(async () => {
  await fetchUsers()
  await fetchRoles()
})
</script>

<style scoped>
.users-page {
  padding: 20px;
}

.page-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 20px;
}

.page-header h1 {
  font-size: 24px;
  font-weight: 600;
  margin: 0;
}

.header-actions {
  display: flex;
  gap: 12px;
}

.filter-card {
  margin-bottom: 20px;
}

.table-card {
  margin-bottom: 20px;
}

.count-tag {
  margin-left: auto;
}

.pagination-wrapper {
  display: flex;
  justify-content: flex-end;
  margin-top: 16px;
}

.role-tag {
  margin-right: 4px;
}

.role-dialog-content {
  padding: 0 20px;
}

.user-info-text {
  font-size: 14px;
  color: #606266;
}

.role-checkbox {
  display: flex;
  align-items: flex-start;
  margin-bottom: 12px;
  width: 100%;
}

.role-name {
  font-weight: 500;
  margin-right: 8px;
}

.role-desc {
  font-size: 12px;
  color: #909399;
}
</style>
