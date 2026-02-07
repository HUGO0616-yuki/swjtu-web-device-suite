<template>
  <div class="devices-page">
    <el-card>
      <template #header>
        <div class="card-header">
          <span>设备列表</span>
          <div class="header-actions">
            <el-button @click="handleMap">
              <el-icon><Location /></el-icon>
              地图视图
            </el-button>
            <el-button type="primary" @click="handleAdd">
              <el-icon><Plus /></el-icon>
              添加设备
            </el-button>
          </div>
        </div>
      </template>

      <!-- 搜索筛选 -->
      <div class="search-bar">
        <el-input
          v-model="searchText"
          placeholder="搜索设备名称或ID"
          clearable
          style="width: 300px; margin-right: 12px"
          @keyup.enter="handleSearch"
        >
          <template #prefix>
            <el-icon><Search /></el-icon>
          </template>
        </el-input>
        <el-select
          v-model="statusFilter"
          placeholder="状态筛选"
          clearable
          style="width: 150px; margin-right: 12px"
          @change="handleSearch"
        >
          <el-option label="全部" :value="undefined" />
          <el-option label="在线" :value="1" />
          <el-option label="离线" :value="0" />
          <el-option label="维护中" :value="2" />
        </el-select>
        <el-button type="primary" @click="handleSearch">
          <el-icon><Search /></el-icon>
          搜索
        </el-button>
        <el-button @click="handleReset">
          <el-icon><RefreshLeft /></el-icon>
          重置
        </el-button>
      </div>

      <!-- 设备表格 -->
      <el-table :data="devices" style="width: 100%" v-loading="loading" stripe>
        <el-table-column prop="short_id" label="设备ID" width="140" />
        <el-table-column prop="name" label="设备名称" min-width="200" />
        <el-table-column prop="description" label="描述" min-width="200" show-overflow-tooltip />
        <el-table-column label="状态" width="100" align="center">
          <template #default="{ row }">
            <el-tag :type="deviceStatusMap[row.status]?.color || 'info'">
              {{ deviceStatusMap[row.status]?.text || '未知' }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column prop="last_heartbeat_at" label="最后心跳" width="180">
          <template #default="{ row }">
            {{ formatRelativeTime(row.last_heartbeat_at) }}
          </template>
        </el-table-column>
        <el-table-column prop="created_at" label="创建时间" width="180">
          <template #default="{ row }">
            {{ formatDateTime(row.created_at) }}
          </template>
        </el-table-column>
        <el-table-column label="操作" width="220" fixed="right">
          <template #default="{ row }">
            <el-button link type="primary" @click="handleView(row)">
              <el-icon><View /></el-icon>
              查看
            </el-button>
            <el-button link type="primary" @click="handleEdit(row)">
              <el-icon><Edit /></el-icon>
              编辑
            </el-button>
            <el-button link type="danger" @click="handleDelete(row)">
              <el-icon><Delete /></el-icon>
              删除
            </el-button>
          </template>
        </el-table-column>
      </el-table>

      <!-- 分页 -->
      <div class="pagination-container">
        <el-pagination
          v-model:current-page="pagination.page"
          v-model:page-size="pagination.page_size"
          :total="pagination.total"
          :page-sizes="[10, 20, 50, 100]"
          layout="total, sizes, prev, pager, next, jumper"
          @size-change="fetchDevices"
          @current-change="fetchDevices"
        />
      </div>
    </el-card>

    <!-- 设备编辑对话框 -->
    <el-dialog
      v-model="dialogVisible"
      :title="dialogTitle"
      width="600px"
      @close="handleDialogClose"
    >
      <el-form
        ref="formRef"
        :model="formData"
        :rules="formRules"
        label-width="100px"
      >
        <el-form-item label="设备名称" prop="name">
          <el-input
            v-model="formData.name"
            placeholder="请输入设备名称"
            maxlength="100"
            show-word-limit
          />
        </el-form-item>
        <el-form-item label="设备描述" prop="description">
          <el-input
            v-model="formData.description"
            type="textarea"
            :rows="3"
            placeholder="请输入设备描述"
            maxlength="500"
            show-word-limit
          />
        </el-form-item>
        <el-form-item label="状态" prop="status">
          <el-radio-group v-model="formData.status">
            <el-radio :label="1">在线</el-radio>
            <el-radio :label="0">离线</el-radio>
            <el-radio :label="2">维护中</el-radio>
          </el-radio-group>
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="dialogVisible = false">取消</el-button>
        <el-button type="primary" :loading="submitting" @click="handleSubmit">
          确定
        </el-button>
      </template>
    </el-dialog>

    <!-- 设备详情抽屉 -->
    <el-drawer
      v-model="drawerVisible"
      title="设备详情"
      size="50%"
      @close="handleDrawerClose"
    >
      <div v-loading="detailLoading" class="device-detail">
        <template v-if="currentDevice">
          <!-- 基本信息 -->
          <el-descriptions title="基本信息" :column="2" border>
            <el-descriptions-item label="设备ID">
              {{ currentDevice.short_id }}
            </el-descriptions-item>
            <el-descriptions-item label="设备名称">
              {{ currentDevice.name }}
            </el-descriptions-item>
            <el-descriptions-item label="设备类型">
              {{ currentDevice.type || '-' }}
            </el-descriptions-item>
            <el-descriptions-item label="设备型号">
              {{ currentDevice.model || '-' }}
            </el-descriptions-item>
            <el-descriptions-item label="制造商">
              {{ currentDevice.manufacturer || '-' }}
            </el-descriptions-item>
            <el-descriptions-item label="状态">
              <el-tag :type="deviceStatusMap[currentDevice.status]?.color || 'info'">
                {{ deviceStatusMap[currentDevice.status]?.text || '未知' }}
              </el-tag>
            </el-descriptions-item>
            <el-descriptions-item label="IP地址">
              {{ currentDevice.ip_address || '-' }}
            </el-descriptions-item>
            <el-descriptions-item label="MAC地址">
              {{ currentDevice.mac_address || '-' }}
            </el-descriptions-item>
            <el-descriptions-item label="操作系统">
              {{ currentDevice.os_info || '-' }}
            </el-descriptions-item>
            <el-descriptions-item label="版本">
              {{ currentDevice.version || '-' }}
            </el-descriptions-item>
            <el-descriptions-item label="CPU核心" :span="1">
              {{ currentDevice.cpu_count || '-' }} 核
            </el-descriptions-item>
            <el-descriptions-item label="内存" :span="1">
              {{ currentDevice.memory_gb || '-' }} GB
            </el-descriptions-item>
            <el-descriptions-item label="最后心跳" :span="2">
              {{ formatDateTime(currentDevice.last_heartbeat_at) }}
            </el-descriptions-item>
            <el-descriptions-item label="最后在线" :span="2">
              {{ formatDateTime(currentDevice.last_online_at) }}
            </el-descriptions-item>
            <el-descriptions-item label="创建时间" :span="2">
              {{ formatDateTime(currentDevice.created_at) }}
            </el-descriptions-item>
            <el-descriptions-item label="更新时间" :span="2">
              {{ formatDateTime(currentDevice.updated_at) }}
            </el-descriptions-item>
            <el-descriptions-item label="设备描述" :span="2">
              {{ currentDevice.description || '-' }}
            </el-descriptions-item>
          </el-descriptions>

          <!-- 操作按钮 -->
          <div class="detail-actions">
            <el-button type="primary" @click="handleEditFromDetail">
              <el-icon><Edit /></el-icon>
              编辑设备
            </el-button>
            <el-button @click="refreshDetail">
              <el-icon><Refresh /></el-icon>
              刷新
            </el-button>
          </div>
        </template>
      </div>
    </el-drawer>
  </div>
</template>

<script setup lang="ts">
import { ref, reactive, onMounted, computed } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage, ElMessageBox, FormInstance, FormRules } from 'element-plus'
import {
  Plus, Search, RefreshLeft, View, Edit, Delete, Refresh, Location
} from '@element-plus/icons-vue'
import { deviceStatusMap, formatDateTime, formatRelativeTime } from '@/utils'
import {
  getDevices,
  createDevice,
  updateDevice,
  deleteDevice,
  getDevice,
  type Device,
  type DeviceCreate,
  type DeviceUpdate
} from '@/api/devices'

const router = useRouter()
const loading = ref(false)
const devices = ref<Device[]>([])
const searchText = ref('')
const statusFilter = ref<number | undefined>(undefined)

const pagination = reactive({
  page: 1,
  page_size: 20,
  total: 0
})

// 对话框相关
const dialogVisible = ref(false)
const dialogTitle = computed(() => isEditMode.value ? '编辑设备' : '添加设备')
const isEditMode = ref(false)
const currentDeviceId = ref('')
const submitting = ref(false)

// 抽屉相关
const drawerVisible = ref(false)
const detailLoading = ref(false)
const currentDevice = ref<Device | null>(null)

const formRef = ref<FormInstance>()
const formData = reactive<DeviceCreate & { status?: number }>({
  name: '',
  description: '',
  status: 1
})

const formRules: FormRules = {
  name: [
    { required: true, message: '请输入设备名称', trigger: 'blur' },
    { min: 2, max: 100, message: '设备名称长度在 2 到 100 个字符', trigger: 'blur' }
  ]
}

// 获取设备列表
async function fetchDevices() {
  loading.value = true
  try {
    const res = await getDevices({
      page: pagination.page,
      page_size: pagination.page_size,
      search: searchText.value || undefined,
      status: statusFilter.value
    })
    // 后端直接返回数组，需要手动处理分页
    const allDevices = Array.isArray(res) ? res : []

    // 客户端分页
    const start = (pagination.page - 1) * pagination.page_size
    const end = start + pagination.page_size
    devices.value = allDevices.slice(start, end)
    pagination.total = allDevices.length
  } catch (error: any) {
    ElMessage.error(error.message || '获取设备列表失败')
    devices.value = []
    pagination.total = 0
  } finally {
    loading.value = false
  }
}

// 搜索
function handleSearch() {
  pagination.page = 1
  fetchDevices()
}

// 重置
function handleReset() {
  searchText.value = ''
  statusFilter.value = undefined
  pagination.page = 1
  fetchDevices()
}

// 地图视图
function handleMap() {
  router.push({ name: 'DeviceMap' })
}

// 添加设备
function handleAdd() {
  isEditMode.value = false
  dialogVisible.value = true
  resetForm()
}

// 查看设备
async function handleView(row: Device) {
  drawerVisible.value = true
  await fetchDeviceDetail(row.device_id)
}

// 获取设备详情
async function fetchDeviceDetail(deviceId: string) {
  detailLoading.value = true
  try {
    const device = await getDevice(deviceId)
    currentDevice.value = device
  } catch (error: any) {
    ElMessage.error(error.message || '获取设备详情失败')
  } finally {
    detailLoading.value = false
  }
}

// 刷新详情
async function refreshDetail() {
  if (currentDevice.value) {
    await fetchDeviceDetail(currentDevice.value.device_id)
    // 同时刷新列表
    await fetchDevices()
  }
}

// 从详情页编辑
function handleEditFromDetail() {
  if (currentDevice.value) {
    drawerVisible.value = false
    handleEdit(currentDevice.value)
  }
}

// 关闭抽屉
function handleDrawerClose() {
  currentDevice.value = null
}

// 编辑设备
function handleEdit(row: Device) {
  isEditMode.value = true
  currentDeviceId.value = row.device_id
  dialogVisible.value = true

  // 填充表单数据
  formData.name = row.name
  formData.description = row.description || ''
  formData.status = row.status
}

// 删除设备
async function handleDelete(row: Device) {
  try {
    await ElMessageBox.confirm(
      `确定要删除设备"${row.name}"吗？此操作不可恢复。`,
      '删除确认',
      {
        type: 'warning',
        confirmButtonText: '确定',
        cancelButtonText: '取消'
      }
    )

    await deleteDevice(row.device_id)
    ElMessage.success('删除成功')
    fetchDevices()
  } catch (error: any) {
    if (error !== 'cancel') {
      ElMessage.error(error.message || '删除失败')
    }
  }
}

// 提交表单
async function handleSubmit() {
  if (!formRef.value) return

  try {
    await formRef.value.validate()
    submitting.value = true

    if (isEditMode.value) {
      await updateDevice(currentDeviceId.value, formData)
      ElMessage.success('更新成功')
    } else {
      await createDevice(formData)
      ElMessage.success('创建成功')
    }

    dialogVisible.value = false
    fetchDevices()
  } catch (error: any) {
    if (error.message) {
      ElMessage.error(error.message || '操作失败')
    }
  } finally {
    submitting.value = false
  }
}

// 关闭对话框
function handleDialogClose() {
  resetForm()
}

// 重置表单
function resetForm() {
  formData.name = ''
  formData.description = ''
  formData.status = 1
  formRef.value?.resetFields()
}

// 刷新数据（可暴露给父组件）
function refresh() {
  fetchDevices()
}

onMounted(() => {
  fetchDevices()
})

// 暴露方法给父组件
defineExpose({
  refresh
})
</script>

<style scoped>
.devices-page {
  width: 100%;
}

.card-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
}

.header-actions {
  display: flex;
  gap: 12px;
}

.search-bar {
  display: flex;
  align-items: center;
  margin-bottom: 20px;
  flex-wrap: wrap;
  gap: 12px;
}

.pagination-container {
  display: flex;
  justify-content: flex-end;
  margin-top: 20px;
}

.device-detail {
  padding: 20px;
}

.detail-actions {
  margin-top: 24px;
  padding-top: 20px;
  border-top: 1px solid #ebeef5;
  display: flex;
  gap: 12px;
}
</style>
