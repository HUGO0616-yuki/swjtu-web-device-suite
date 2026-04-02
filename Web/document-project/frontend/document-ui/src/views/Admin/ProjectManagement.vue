<template>
  <div class="project-management">
    <!-- 顶部工具栏 -->
    <el-card
      shadow="never"
      class="toolbar-card"
    >
      <div class="toolbar">
        <div class="toolbar-left">
          <el-input
            v-model="searchKeyword"
            placeholder="搜索项目名称"
            clearable
            style="width: 240px"
            @clear="loadProjects"
            @keyup.enter="loadProjects"
          >
            <template #prefix>
              <el-icon><Search /></el-icon>
            </template>
          </el-input>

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
            <el-option
              label="暂停"
              value="suspended"
            />
          </el-select>
        </div>

        <div class="toolbar-right">
          <el-button
            type="primary"
            @click="showCreateDialog"
          >
            <el-icon><Plus /></el-icon>
            新建项目
          </el-button>
        </div>
      </div>
    </el-card>

    <!-- 项目列表 -->
    <el-card
      shadow="never"
      class="table-card"
    >
      <el-table
        v-loading="loading"
        :data="projects"
        stripe
        style="width: 100%"
      >
        <el-table-column
          prop="id"
          label="ID"
          width="80"
        />
        <el-table-column
          prop="name"
          label="项目名称"
          min-width="180"
        />
        <el-table-column
          prop="description"
          label="描述"
          min-width="200"
          show-overflow-tooltip
        />
        <el-table-column
          prop="disk_name"
          label="存储硬盘"
          width="120"
        />
        <el-table-column
          label="状态"
          width="100"
        >
          <template #default="{ row }">
            <el-tag :type="getStatusType(row.status)">
              {{ getStatusText(row.status) }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column
          prop="member_count"
          label="成员数"
          width="90"
        />
        <el-table-column
          prop="document_count"
          label="文档数"
          width="90"
        />
        <el-table-column
          prop="created_at"
          label="创建时间"
          width="170"
        >
          <template #default="{ row }">
            {{ formatDate(row.created_at) }}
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
              @click="viewProject(row)"
            >
              查看
            </el-button>
            <el-button
              type="primary"
              link
              size="small"
              @click="editProject(row)"
            >
              编辑
            </el-button>
            <el-button
              type="primary"
              link
              size="small"
              @click="showMigrateDialog(row)"
            >
              迁移
            </el-button>
            <el-button
              type="danger"
              link
              size="small"
              :disabled="row.document_count > 0"
              @click="deleteProject(row)"
            >
              删除
            </el-button>
          </template>
        </el-table-column>
      </el-table>

      <!-- 分页 -->
      <div class="pagination">
        <el-pagination
          v-model:current-page="pagination.page"
          v-model:page-size="pagination.pageSize"
          :page-sizes="[10, 20, 50, 100]"
          :total="pagination.total"
          layout="total, sizes, prev, pager, next, jumper"
          @size-change="loadProjects"
          @current-change="loadProjects"
        />
      </div>
    </el-card>

    <!-- 创建/编辑项目对话框 -->
    <el-dialog
      v-model="projectDialogVisible"
      :title="isEdit ? '编辑项目' : '新建项目'"
      width="500px"
      @closed="resetForm"
    >
      <el-form
        ref="projectFormRef"
        :model="projectForm"
        :rules="projectRules"
        label-width="100px"
      >
        <el-form-item
          label="项目名称"
          prop="name"
        >
          <el-input
            v-model="projectForm.name"
            placeholder="请输入项目名称"
          />
        </el-form-item>

        <el-form-item
          label="项目描述"
          prop="description"
        >
          <el-input
            v-model="projectForm.description"
            type="textarea"
            :rows="3"
            placeholder="请输入项目描述"
          />
        </el-form-item>

        <el-form-item
          label="存储硬盘"
          prop="storage_disk_id"
        >
          <el-select
            v-model="projectForm.storage_disk_id"
            placeholder="请选择硬盘"
            :disabled="isEdit"
            style="width: 100%"
          >
            <el-option
              v-for="disk in disks"
              :key="disk.id"
              :label="`${disk.name} (${formatSize(disk.free_space)} 可用)`"
              :value="disk.id"
              :disabled="!disk.is_active"
            />
          </el-select>
        </el-form-item>

        <el-form-item
          v-if="isEdit"
          label="项目状态"
          prop="status"
        >
          <el-select
            v-model="projectForm.status"
            placeholder="请选择状态"
          >
            <el-option
              label="活跃"
              value="active"
            />
            <el-option
              label="归档"
              value="archived"
            />
            <el-option
              label="暂停"
              value="suspended"
            />
          </el-select>
        </el-form-item>
      </el-form>

      <template #footer>
        <el-button @click="projectDialogVisible = false">
          取消
        </el-button>
        <el-button
          type="primary"
          :loading="submitting"
          @click="submitProject"
        >
          确定
        </el-button>
      </template>
    </el-dialog>

    <!-- 迁移项目对话框 -->
    <el-dialog
      v-model="migrateDialogVisible"
      title="迁移项目"
      width="400px"
    >
      <el-alert
        type="warning"
        :closable="false"
        show-icon
        class="migrate-warning"
      >
        <template #title>
          注意
        </template>
        此操作仅更新数据库关联，文件迁移需手动完成
      </el-alert>

      <el-form
        :model="migrateForm"
        label-width="100px"
        class="migrate-form"
      >
        <el-form-item label="目标硬盘">
          <el-select
            v-model="migrateForm.targetDiskId"
            placeholder="请选择目标硬盘"
          >
            <el-option
              v-for="disk in availableDisks"
              :key="disk.id"
              :label="disk.name"
              :value="disk.id"
            />
          </el-select>
        </el-form-item>
      </el-form>

      <template #footer>
        <el-button @click="migrateDialogVisible = false">
          取消
        </el-button>
        <el-button
          type="primary"
          :loading="migrating"
          @click="migrateProject"
        >
          确认迁移
        </el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { ref, reactive, computed, onMounted } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage, ElMessageBox, type FormInstance, type FormRules } from 'element-plus'
import { Search, Plus } from '@element-plus/icons-vue'
import projectsApi, { type Project } from '@/api/projects'
import disksApi, { type StorageDisk } from '@/api/disks'

const router = useRouter()

// 数据
const loading = ref(false)
const projects = ref<Project[]>([])
const disks = ref<StorageDisk[]>([])
const searchKeyword = ref('')
const statusFilter = ref('')

const pagination = reactive({
  page: 1,
  pageSize: 20,
  total: 0
})

// 项目表单
const projectDialogVisible = ref(false)
const isEdit = ref(false)
const submitting = ref(false)
const projectFormRef = ref<FormInstance>()
const editingProjectId = ref<number | null>(null)

const projectForm = reactive({
  name: '',
  description: '',
  storage_disk_id: null as number | null,
  status: 'active'
})

const projectRules: FormRules = {
  name: [{ required: true, message: '请输入项目名称', trigger: 'blur' }],
  storage_disk_id: [{ required: true, message: '请选择硬盘', trigger: 'change' }]
}

// 迁移表单
const migrateDialogVisible = ref(false)
const migrating = ref(false)
const migrateProjectId = ref<number | null>(null)
const migrateForm = reactive({
  targetDiskId: null as number | null
})

const availableDisks = computed(() => {
  return disks.value.filter(d => d.is_active)
})

// 加载数据
const loadProjects = async () => {
  loading.value = true
  try {
    const data = await projectsApi.list({
      status: statusFilter.value || undefined,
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

const loadDisks = async () => {
  try {
    const data = await disksApi.list()
    disks.value = data.items
  } catch (error) {
    ElMessage.error('加载硬盘列表失败')
  }
}

// 工具函数
const formatSize = (bytes: number): string => {
  if (bytes === 0) return '0 B'
  const k = 1024
  const sizes = ['B', 'KB', 'MB', 'GB', 'TB']
  const i = Math.floor(Math.log(bytes) / Math.log(k))
  return parseFloat((bytes / Math.pow(k, i)).toFixed(2)) + ' ' + sizes[i]
}

const formatDate = (dateStr: string): string => {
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

// 操作
const showCreateDialog = () => {
  isEdit.value = false
  projectDialogVisible.value = true
}

const editProject = (project: Project) => {
  isEdit.value = true
  editingProjectId.value = project.id
  projectForm.name = project.name
  projectForm.description = project.description || ''
  projectForm.storage_disk_id = project.storage_disk_id
  projectForm.status = project.status
  projectDialogVisible.value = true
}

const viewProject = (project: Project) => {
  router.push(`/admin/projects/${project.id}`)
}

const resetForm = () => {
  projectForm.name = ''
  projectForm.description = ''
  projectForm.storage_disk_id = null
  projectForm.status = 'active'
  editingProjectId.value = null
  projectFormRef.value?.resetFields()
}

const submitProject = async () => {
  const valid = await projectFormRef.value?.validate()
  if (!valid) return

  submitting.value = true
  try {
    if (isEdit.value && editingProjectId.value) {
      await projectsApi.update(editingProjectId.value, {
        name: projectForm.name,
        description: projectForm.description,
        status: projectForm.status
      })
      ElMessage.success('项目更新成功')
    } else {
      await projectsApi.create({
        name: projectForm.name,
        description: projectForm.description,
        storage_disk_id: projectForm.storage_disk_id!
      })
      ElMessage.success('项目创建成功')
    }
    projectDialogVisible.value = false
    loadProjects()
  } catch (error: any) {
    ElMessage.error(error.message || error.response?.data?.detail || '操作失败')
  } finally {
    submitting.value = false
  }
}

const deleteProject = async (project: Project) => {
  try {
    await ElMessageBox.confirm(
      `确定要删除项目 "${project.name}" 吗？`,
      '确认删除',
      { type: 'warning' }
    )
    await projectsApi.delete(project.id)
    ElMessage.success('项目删除成功')
    loadProjects()
  } catch (error: any) {
    if (error !== 'cancel') {
      ElMessage.error(error.message || error.response?.data?.detail || '删除失败')
    }
  }
}

const showMigrateDialog = (project: Project) => {
  migrateProjectId.value = project.id
  migrateForm.targetDiskId = null
  migrateDialogVisible.value = true
}

const migrateProject = async () => {
  if (!migrateForm.targetDiskId) {
    ElMessage.warning('请选择目标硬盘')
    return
  }

  migrating.value = true
  try {
    await projectsApi.migrate(migrateProjectId.value!, migrateForm.targetDiskId)
    ElMessage.success('项目迁移成功')
    migrateDialogVisible.value = false
    loadProjects()
  } catch (error: any) {
    ElMessage.error(error.message || error.response?.data?.detail || '迁移失败')
  } finally {
    migrating.value = false
  }
}

// 初始化
onMounted(() => {
  loadProjects()
  loadDisks()
})
</script>

<style scoped>
.project-management {
  padding: 20px;
}

.toolbar-card {
  margin-bottom: 20px;
}

.toolbar {
  display: flex;
  justify-content: space-between;
  align-items: center;
}

.toolbar-left {
  display: flex;
  gap: 12px;
}

.table-card {
  margin-bottom: 20px;
}

.pagination {
  margin-top: 20px;
  display: flex;
  justify-content: flex-end;
}

.migrate-warning {
  margin-bottom: 20px;
}

.migrate-form {
  margin-top: 16px;
}
</style>
