<template>
  <div class="disk-management">
    <!-- 顶部工具栏 -->
    <el-card
      shadow="never"
      class="toolbar-card"
    >
      <div class="toolbar">
        <div class="toolbar-left">
          <el-statistic
            title="硬盘总数"
            :value="disks.length"
          />
          <el-divider direction="vertical" />
          <el-statistic
            title="活跃硬盘"
            :value="activeDiskCount"
          />
          <el-divider direction="vertical" />
          <el-statistic
            title="总容量"
            :value="formatSize(totalSpace)"
          />
          <el-divider direction="vertical" />
          <el-statistic
            title="已用容量"
            :value="formatSize(usedSpace)"
          />
        </div>

        <div class="toolbar-right">
          <el-button
            type="primary"
            @click="showCreateDialog"
          >
            <el-icon><Plus /></el-icon>
            添加硬盘
          </el-button>
          <el-button
            type="success"
            @click="showScanDialog"
          >
            <el-icon><FolderOpened /></el-icon>
            扫描路径
          </el-button>
          <el-button @click="loadDisks">
            <el-icon><Refresh /></el-icon>
            刷新
          </el-button>
        </div>
      </div>
    </el-card>

    <!-- 硬盘列表 -->
    <el-card
      shadow="never"
      class="table-card"
    >
      <el-table
        v-loading="loading"
        :data="disks"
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
          label="硬盘名称"
          width="150"
        />
        <el-table-column
          prop="mount_path"
          label="挂载路径"
          min-width="200"
        />

        <el-table-column
          label="使用情况"
          width="300"
        >
          <template #default="{ row }">
            <div class="usage-cell">
              <el-progress
                :percentage="row.usage_percentage"
                :color="getProgressColor(row.usage_percentage)"
                :stroke-width="16"
              />
              <div class="usage-text">
                {{ formatSize(row.used_space) }} / {{ formatSize(row.total_space) }}
                ({{ row.usage_percentage.toFixed(1) }}%)
              </div>
            </div>
          </template>
        </el-table-column>

        <el-table-column
          label="状态"
          width="100"
        >
          <template #default="{ row }">
            <el-tag :type="row.is_active ? 'success' : 'danger'">
              {{ row.is_active ? '正常' : '停用' }}
            </el-tag>
          </template>
        </el-table-column>

        <el-table-column
          prop="project_count"
          label="项目数"
          width="100"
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
          width="180"
          fixed="right"
        >
          <template #default="{ row }">
            <el-button
              type="primary"
              link
              size="small"
              @click="editDisk(row)"
            >
              编辑
            </el-button>
            <el-button
              :type="row.is_active ? 'warning' : 'success'"
              link
              size="small"
              @click="toggleDiskStatus(row)"
            >
              {{ row.is_active ? '停用' : '启用' }}
            </el-button>
          </template>
        </el-table-column>
      </el-table>
    </el-card>

    <!-- 存储空间可视化 -->
    <el-card
      shadow="never"
      class="chart-card"
    >
      <template #header>
        <span>存储空间分布</span>
      </template>
      <div class="disk-grid">
        <div
          v-for="disk in disks"
          :key="disk.id"
          class="disk-card"
        >
          <div class="disk-header">
            <span class="disk-name">{{ disk.name }}</span>
            <el-tag
              :type="disk.is_active ? 'success' : 'danger'"
              size="small"
            >
              {{ disk.is_active ? '正常' : '停用' }}
            </el-tag>
          </div>
          <div class="disk-visual">
            <div
              class="used-bar"
              :style="{
                width: `${disk.usage_percentage}%`,
                backgroundColor: getProgressColor(disk.usage_percentage)
              }"
            />
          </div>
          <div class="disk-stats">
            <span>已用: {{ formatSize(disk.used_space) }}</span>
            <span>可用: {{ formatSize(disk.free_space) }}</span>
          </div>
          <div class="disk-path">
            {{ disk.mount_path }}
          </div>
        </div>
      </div>
    </el-card>

    <!-- 添加/编辑硬盘对话框 -->
    <el-dialog
      v-model="diskDialogVisible"
      :title="isEdit ? '编辑硬盘' : '添加硬盘'"
      width="500px"
      @closed="resetForm"
    >
      <el-form
        ref="diskFormRef"
        :model="diskForm"
        :rules="diskRules"
        label-width="100px"
      >
        <el-form-item
          label="硬盘名称"
          prop="name"
        >
          <el-input
            v-model="diskForm.name"
            placeholder="例如: Disk1, HDD-A"
          />
        </el-form-item>

        <el-form-item
          label="挂载路径"
          prop="mount_path"
        >
          <div class="mount-path-input">
            <el-input
              v-model="diskForm.mount_path"
              placeholder="例如: /disk1, /mnt/storage1"
              :disabled="isEdit"
              style="flex: 1"
            />
            <el-button
              v-if="!isEdit"
              type="primary"
              :disabled="scanningPaths"
              @click="showPathSelectDialog"
            >
              <el-icon v-if="!scanningPaths">
                <FolderOpened />
              </el-icon>
              <el-icon
                v-else
                class="is-loading"
              >
                <Loading />
              </el-icon>
              {{ scanningPaths ? '扫描中...' : '扫描' }}
            </el-button>
          </div>
        </el-form-item>

        <el-form-item
          label="总容量(GB)"
          prop="total_space_gb"
        >
          <el-input-number
            v-model="diskForm.total_space_gb"
            :min="1"
            :max="100000"
            :disabled="isEdit"
            style="width: 100%"
          />
        </el-form-item>

        <el-form-item
          v-if="isEdit"
          label="是否启用"
        >
          <el-switch v-model="diskForm.is_active" />
        </el-form-item>
      </el-form>

      <template #footer>
        <el-button @click="diskDialogVisible = false">
          取消
        </el-button>
        <el-button
          type="primary"
          :loading="submitting"
          @click="submitDisk"
        >
          确定
        </el-button>
      </template>
    </el-dialog>

    <!-- 扫描路径对话框 -->
    <el-dialog
      v-model="scanDialogVisible"
      title="扫描可用路径"
      width="600px"
    >
      <el-table
        v-loading="scanningPaths"
        :data="scannedPaths"
        stripe
        style="width: 100%"
      >
        <el-table-column
          prop="name"
          label="名称"
          width="150"
        />
        <el-table-column
          prop="path"
          label="路径"
          min-width="180"
        />
        <el-table-column
          label="容量"
          width="180"
        >
          <template #default="{ row }">
            {{ formatSize(row.total_space) }}
            ({{ ((row.used_space / row.total_space) * 100).toFixed(1) }}% 已用)
          </template>
        </el-table-column>
        <el-table-column
          label="操作"
          width="100"
        >
          <template #default="{ row }">
            <el-button
              type="primary"
              link
              size="small"
              @click="selectPath(row)"
            >
              选择
            </el-button>
          </template>
        </el-table-column>
      </el-table>

      <template #footer>
        <el-button @click="scanDialogVisible = false">
          关闭
        </el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { ref, reactive, computed, onMounted } from 'vue'
import { ElMessage, ElMessageBox, type FormInstance, type FormRules } from 'element-plus'
import { Plus, Refresh, FolderOpened, Loading } from '@element-plus/icons-vue'
import disksApi, { type StorageDisk, type StorageDiskCreate, type StorageDiskUpdate } from '@/api/disks'

// 数据
const loading = ref(false)
const disks = ref<StorageDisk[]>([])

// 计算属性
const activeDiskCount = computed(() => disks.value.filter(d => d.is_active).length)
const totalSpace = computed(() => disks.value.reduce((sum, d) => sum + d.total_space, 0))
const usedSpace = computed(() => disks.value.reduce((sum, d) => sum + d.used_space, 0))

// 硬盘表单
const diskDialogVisible = ref(false)
const isEdit = ref(false)
const submitting = ref(false)
const diskFormRef = ref<FormInstance>()
const editingDiskId = ref<number | null>(null)

// 扫描路径
const scanDialogVisible = ref(false)
const scanningPaths = ref(false)
const scannedPaths = ref<any[]>([])

interface ScannedPath {
  name: string
  path: string
  total_space: number
  free_space: number
  used_space: number
  type: string
}

const diskForm = reactive({
  name: '',
  mount_path: '',
  total_space_gb: 100,
  is_active: true
})

const diskRules: FormRules = {
  name: [{ required: true, message: '请输入硬盘名称', trigger: 'blur' }],
  mount_path: [{ required: true, message: '请输入挂载路径', trigger: 'blur' }],
  total_space_gb: [{ required: true, message: '请输入总容量', trigger: 'change' }]
}

// 加载数据
const loadDisks = async () => {
  loading.value = true
  try {
    const data = await disksApi.list()
    disks.value = data.items
  } catch (error) {
    ElMessage.error('加载硬盘列表失败')
  } finally {
    loading.value = false
  }
}

// 操作
const showCreateDialog = () => {
  isEdit.value = false
  diskForm.name = ''
  diskForm.mount_path = ''
  diskForm.total_space_gb = 100
  diskForm.is_active = true
  diskDialogVisible.value = true
}

const editDisk = (disk: StorageDisk) => {
  isEdit.value = true
  editingDiskId.value = disk.id
  diskForm.name = disk.name
  diskForm.mount_path = disk.mount_path
  diskForm.total_space_gb = Math.round(disk.total_space / (1024 * 1024 * 1024))
  diskForm.is_active = disk.is_active
  diskDialogVisible.value = true
}

const resetForm = () => {
  diskFormRef.value?.resetFields()
  editingDiskId.value = null
}

const submitDisk = async () => {
  const valid = await diskFormRef.value?.validate()
  if (!valid) return

  submitting.value = true
  try {
    const totalSpace = diskForm.total_space_gb * 1024 * 1024 * 1024

    if (isEdit.value && editingDiskId.value) {
      await disksApi.update(editingDiskId.value, {
        name: diskForm.name,
        total_space: totalSpace,
        is_active: diskForm.is_active
      })
      ElMessage.success('硬盘更新成功')
    } else {
      await disksApi.create({
        name: diskForm.name,
        mount_path: diskForm.mount_path,
        total_space: totalSpace
      })
      ElMessage.success('硬盘添加成功')
    }
    diskDialogVisible.value = false
    loadDisks()
  } catch (error: any) {
    ElMessage.error(error.message || error.response?.data?.detail || '操作失败')
  } finally {
    submitting.value = false
  }
}

const toggleDiskStatus = async (disk: StorageDisk) => {
  const action = disk.is_active ? '停用' : '启用'
  try {
    await ElMessageBox.confirm(`确定要${action}硬盘 "${disk.name}" 吗？`, '提示')
    await disksApi.update(disk.id, { is_active: !disk.is_active })
    ElMessage.success(`硬盘已${action}`)
    loadDisks()
  } catch (error: any) {
    if (error !== 'cancel') {
      ElMessage.error(error.message || error.response?.data?.detail || '操作失败')
    }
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

const formatDate = (dateStr?: string): string => {
  if (!dateStr) return '-'
  return new Date(dateStr).toLocaleString()
}

const getProgressColor = (percentage: number): string => {
  if (percentage >= 90) return '#f56c6c'
  if (percentage >= 80) return '#e6a23c'
  if (percentage >= 60) return '#409eff'
  return '#67c23a'
}

// 初始化
onMounted(() => {
  loadDisks()
})

// 扫描路径相关
const showScanDialog = async () => {
  scanDialogVisible.value = true
  await scanAvailablePaths()
}

const scanAvailablePaths = async () => {
  scanningPaths.value = true
  try {
    const response = await disksApi.scanPaths()
    scannedPaths.value = response.items || []
    if (scannedPaths.value.length === 0) {
      ElMessage.warning('未扫描到可用路径')
    }
  } catch (error: any) {
    ElMessage.error(error.message || error.response?.data?.detail || '扫描路径失败')
  } finally {
    scanningPaths.value = false
  }
}

const selectPath = (path: ScannedPath) => {
  // 填充表单
  diskForm.name = path.name
  diskForm.mount_path = path.path
  // 自动设置容量（GB）
  diskForm.total_space_gb = Math.round(path.total_space / (1024 * 1024 * 1024))
  scanDialogVisible.value = false
  diskDialogVisible.value = true
  ElMessage.success('已选择路径: ' + path.path)
}

const showPathSelectDialog = () => {
  showScanDialog()
}
</script>

<style scoped>
.disk-management {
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
  align-items: center;
}

.table-card {
  margin-bottom: 20px;
}

.usage-cell {
  display: flex;
  flex-direction: column;
  gap: 4px;
}

.usage-text {
  font-size: 12px;
  color: #909399;
}

.chart-card {
  margin-bottom: 20px;
}

.disk-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(280px, 1fr));
  gap: 16px;
}

.disk-card {
  border: 1px solid #e4e7ed;
  border-radius: 8px;
  padding: 16px;
  background: #fafafa;
}

.disk-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 12px;
}

.disk-name {
  font-weight: 600;
  font-size: 16px;
}

.disk-visual {
  height: 20px;
  background: #e4e7ed;
  border-radius: 4px;
  overflow: hidden;
  margin-bottom: 8px;
}

.used-bar {
  height: 100%;
  transition: width 0.3s;
}

.disk-stats {
  display: flex;
  justify-content: space-between;
  font-size: 13px;
  color: #606266;
  margin-bottom: 8px;
}

.disk-path {
  font-size: 12px;
  color: #909399;
  word-break: break-all;
}

.mount-path-input {
  display: flex;
  gap: 10px;
}
</style>
