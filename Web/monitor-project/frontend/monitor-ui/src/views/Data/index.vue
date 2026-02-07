<template>
  <div class="data-page">
    <!-- 页面头部 -->
    <div class="page-header">
      <h1>数据查看</h1>
      <div class="header-actions">
        <el-button type="primary" @click="refreshData" :loading="loading">
          <el-icon><Refresh /></el-icon>
          刷新
        </el-button>
        <el-button @click="exportData" :disabled="dataList.length === 0">
          <el-icon><Download /></el-icon>
          导出
        </el-button>
      </div>
    </div>

    <!-- 筛选条件 -->
    <el-card class="filter-card" shadow="never">
      <el-form :model="filterForm" inline>
        <el-form-item label="设备">
          <el-select v-model="filterForm.device_id" placeholder="全部设备" clearable style="width: 200px">
            <el-option
              v-for="device in devices"
              :key="device.device_id"
              :label="device.name"
              :value="device.device_id"
            />
          </el-select>
        </el-form-item>

        <el-form-item label="数据类型">
          <el-select v-model="filterForm.data_type" placeholder="全部类型" clearable style="width: 150px">
            <el-option label="CPU使用率" value="cpu" />
            <el-option label="内存使用" value="memory" />
            <el-option label="磁盘使用" value="disk" />
            <el-option label="网络流量" value="network" />
          </el-select>
        </el-form-item>

        <el-form-item label="时间范围">
          <el-date-picker
            v-model="filterForm.dateRange"
            type="datetimerange"
            range-separator="至"
            start-placeholder="开始时间"
            end-placeholder="结束时间"
            format="YYYY-MM-DD HH:mm:ss"
            value-format="YYYY-MM-DD HH:mm:ss"
            style="width: 360px"
          />
        </el-form-item>

        <el-form-item>
          <el-button type="primary" @click="applyFilter">查询</el-button>
          <el-button @click="resetFilter">重置</el-button>
        </el-form-item>
      </el-form>
    </el-card>

    <!-- 图表展示 -->
    <el-card class="chart-card" shadow="never">
      <template #header>
        <div class="chart-header">
          <span>数据趋势图</span>
          <el-radio-group v-model="chartType" size="small">
            <el-radio-button value="line">折线图</el-radio-button>
            <el-radio-button value="bar">柱状图</el-radio-button>
            <el-radio-button value="area">面积图</el-radio-button>
          </el-radio-group>
        </div>
      </template>
      <div ref="chartRef" class="chart-container"></div>
    </el-card>

    <!-- 数据表格 -->
    <el-card class="table-card" shadow="never">
      <template #header>
        <span>数据明细</span>
        <el-tag class="count-tag" type="info">共 {{ filteredData.length }} 条</el-tag>
      </template>

      <el-table
        :data="paginatedData"
        v-loading="loading"
        stripe
        style="width: 100%"
        :default-sort="{ prop: 'created_at', order: 'descending' }"
      >
        <el-table-column prop="device_id" label="设备ID" width="120" />
        <el-table-column prop="data_type" label="数据类型" width="120">
          <template #default="{ row }">
            <el-tag :type="getDataTypeColor(row.data_type)" size="small">
              {{ getDataTypeLabel(row.data_type) }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column prop="data_key" label="数据键" width="150" />
        <el-table-column prop="data_value" label="数据值" width="120">
          <template #default="{ row }">
            {{ formatValue(row.data_value, row.data_type) }}
          </template>
        </el-table-column>
        <el-table-column prop="data_unit" label="单位" width="80" />
        <el-table-column prop="created_at" label="采集时间" width="180" sortable />
        <el-table-column label="操作" width="100" fixed="right">
          <template #default="{ row }">
            <el-button type="primary" link size="small" @click="viewDetail(row)">
              详情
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
          :total="filteredData.length"
          layout="total, sizes, prev, pager, next, jumper"
          @size-change="handleSizeChange"
          @current-change="handlePageChange"
        />
      </div>
    </el-card>

    <!-- 详情对话框 -->
    <el-dialog v-model="detailDialogVisible" title="数据详情" width="600px">
      <el-descriptions :column="2" border v-if="currentRow">
        <el-descriptions-item label="设备ID">{{ currentRow.device_id }}</el-descriptions-item>
        <el-descriptions-item label="数据类型">
          <el-tag :type="getDataTypeColor(currentRow.data_type)" size="small">
            {{ getDataTypeLabel(currentRow.data_type) }}
          </el-tag>
        </el-descriptions-item>
        <el-descriptions-item label="数据键">{{ currentRow.data_key }}</el-descriptions-item>
        <el-descriptions-item label="数据值">{{ currentRow.data_value }}</el-descriptions-item>
        <el-descriptions-item label="单位">{{ currentRow.data_unit || '-' }}</el-descriptions-item>
        <el-descriptions-item label="采集时间">{{ currentRow.created_at }}</el-descriptions-item>
        <el-descriptions-item label="原始数据" :span="2">
          <pre class="raw-data">{{ currentRow.data_json || '-' }}</pre>
        </el-descriptions-item>
      </el-descriptions>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { ref, onMounted, computed, watch, nextTick } from 'vue'
import { ElMessage } from 'element-plus'
import { Refresh, Download } from '@element-plus/icons-vue'
import * as echarts from 'echarts'
import type { EChartsOption } from 'echarts'

// API基础URL辅助函数（VITE_API_BASE_URL已包含/api/v1，这里使用不带/api/v1的基础URL）
const getApiBase = () => {
  const apiBase = import.meta.env.VITE_API_BASE_URL || 'http://localhost:8000/api/v1'
  return apiBase.replace('/api/v1', '')
}
const getToken = () => localStorage.getItem('access_token')

// 类型定义
interface Device {
  id: number
  device_id: string
  name: string
  status: number
}

interface DataRecord {
  id: number
  device_id: string
  data_type: string
  data_key: string
  data_value: number
  data_unit: string | null
  data_json: string | null
  created_at: string
}

// 响应式数据
const loading = ref(false)
const dataList = ref<DataRecord[]>([])
const devices = ref<Device[]>([])
const chartRef = ref<HTMLElement>()
let chartInstance: echarts.ECharts | null = null

const filterForm = ref({
  device_id: '',
  data_type: '',
  dateRange: [] as string[]
})

const chartType = ref<'line' | 'bar' | 'area'>('line')
const pagination = ref({
  page: 1,
  pageSize: 20
})

const detailDialogVisible = ref(false)
const currentRow = ref<DataRecord | null>(null)

// 计算属性
const filteredData = computed(() => {
  let result = dataList.value

  if (filterForm.value.device_id) {
    result = result.filter(d => d.device_id === filterForm.value.device_id)
  }

  if (filterForm.value.data_type) {
    result = result.filter(d => d.data_type === filterForm.value.data_type)
  }

  if (filterForm.value.dateRange && filterForm.value.dateRange.length === 2) {
    const [start, end] = filterForm.value.dateRange
    result = result.filter(d => {
      const createdAt = new Date(d.created_at).getTime()
      return createdAt >= new Date(start).getTime() && createdAt <= new Date(end).getTime()
    })
  }

  return result
})

const paginatedData = computed(() => {
  const start = (pagination.value.page - 1) * pagination.value.pageSize
  const end = start + pagination.value.pageSize
  return filteredData.value.slice(start, end)
})

// 获取设备列表
const fetchDevices = async () => {
  try {
    const token = getToken()
    if (!token) return

    const apiBase = getApiBase()
    const response = await fetch(`${apiBase}/api/v1/devices/`, {
      headers: { 'Authorization': `Bearer ${token}` }
    })

    if (response.ok) {
      const result = await response.json()
      devices.value = result.data || []
    }
  } catch (error) {
    console.error('获取设备列表失败:', error)
  }
}

// 获取数据列表
const fetchData = async () => {
  loading.value = true
  try {
    const token = localStorage.getItem('access_token')
    if (!token) return

    // 模拟数据（实际应该从后端API获取）
    // const response = await fetch('http://localhost:8000/api/v1/data/', {
    //   headers: { 'Authorization': `Bearer ${token}` }
    // })

    // 模拟生成一些测试数据
    const now = Date.now()
    const mockData: DataRecord[] = []
    const deviceIds = devices.value.map(d => d.device_id).slice(0, 3)

    for (let i = 0; i < 50; i++) {
      const deviceId = deviceIds[i % deviceIds.length] || 'device-001'
      const types = ['cpu', 'memory', 'disk', 'network']
      const type = types[i % 4]

      mockData.push({
        id: i + 1,
        device_id: deviceId,
        data_type: type,
        data_key: `${type}_usage`,
        data_value: Math.random() * 100,
        data_unit: type === 'cpu' ? '%' : type === 'memory' ? 'MB' : 'GB',
        data_json: JSON.stringify({ source: 'monitor', timestamp: now - i * 60000 }),
        created_at: new Date(now - i * 60000).toISOString().replace('T', ' ').substring(0, 19)
      })
    }

    dataList.value = mockData

    // 初始化图表
    nextTick(() => {
      initChart()
    })
  } catch (error: any) {
    ElMessage.error('获取数据失败: ' + error.message)
  } finally {
    loading.value = false
  }
}

// 初始化图表
const initChart = () => {
  if (!chartRef.value) return

  if (chartInstance) {
    chartInstance.dispose()
  }

  chartInstance = echarts.init(chartRef.value)
  updateChart()
}

// 更新图表
const updateChart = () => {
  if (!chartInstance) return

  // 按设备分组数据
  const deviceGroups: Record<string, DataRecord[]> = {}
  filteredData.value.forEach(d => {
    if (!deviceGroups[d.device_id]) {
      deviceGroups[d.device_id] = []
    }
    deviceGroups[d.device_id].push(d)
  })

  // 准备图表数据
  const xAxisData = [...new Set(filteredData.value.map(d => d.created_at.substring(11, 19)))].sort()
  const series = Object.keys(deviceGroups).map(deviceId => {
    const deviceData = deviceGroups[deviceId]
    const values = xAxisData.map(time => {
      const record = deviceData.find(d => d.created_at.substring(11, 19) === time)
      return record ? record.data_value : 0
    })

    return {
      name: deviceId,
      type: chartType.value === 'area' ? 'line' : chartType.value,
      data: values,
      smooth: true,
      areaStyle: chartType.value === 'area' ? {} : undefined
    }
  })

  const option: EChartsOption = {
    tooltip: {
      trigger: 'axis'
    },
    legend: {
      data: Object.keys(deviceGroups)
    },
    grid: {
      left: '3%',
      right: '4%',
      bottom: '3%',
      containLabel: true
    },
    xAxis: {
      type: 'category',
      boundaryGap: false,
      data: xAxisData
    },
    yAxis: {
      type: 'value'
    },
    series: series
  }

  chartInstance.setOption(option)
}

// 监听图表类型变化
watch(chartType, () => {
  updateChart()
})

// 监听筛选条件变化
watch([filterForm, filteredData], () => {
  updateChart()
}, { deep: true })

// 辅助函数
const getDataTypeLabel = (type: string) => {
  const labels: Record<string, string> = {
    cpu: 'CPU使用率',
    memory: '内存使用',
    disk: '磁盘使用',
    network: '网络流量'
  }
  return labels[type] || type
}

const getDataTypeColor = (type: string) => {
  const colors: Record<string, string> = {
    cpu: 'danger',
    memory: 'warning',
    disk: 'success',
    network: 'primary'
  }
  return colors[type] || 'info'
}

const formatValue = (value: number, type: string) => {
  if (type === 'cpu' || type === 'memory') {
    return value.toFixed(1) + '%'
  }
  return value.toString()
}

// 操作函数
const refreshData = () => {
  fetchData()
}

const applyFilter = () => {
  pagination.value.page = 1
}

const resetFilter = () => {
  filterForm.value = {
    device_id: '',
    data_type: '',
    dateRange: []
  }
  pagination.value.page = 1
}

const exportData = () => {
  // 导出CSV
  const headers = ['设备ID', '数据类型', '数据键', '数据值', '单位', '采集时间']
  const rows = filteredData.value.map(d => [
    d.device_id,
    getDataTypeLabel(d.data_type),
    d.data_key,
    d.data_value,
    d.data_unit || '',
    d.created_at
  ])

  const csv = [headers.join(','), ...rows.map(r => r.join(','))].join('\n')
  const blob = new Blob([csv], { type: 'text/csv' })
  const url = URL.createObjectURL(blob)
  const a = document.createElement('a')
  a.href = url
  a.download = `data_export_${Date.now()}.csv`
  a.click()
  URL.revokeObjectURL(url)

  ElMessage.success('导出成功')
}

const viewDetail = (row: DataRecord) => {
  currentRow.value = row
  detailDialogVisible.value = true
}

const handleSizeChange = (size: number) => {
  pagination.value.pageSize = size
  pagination.value.page = 1
}

const handlePageChange = (page: number) => {
  pagination.value.page = page
}

// 生命周期
onMounted(async () => {
  await fetchDevices()
  await fetchData()
})
</script>

<style scoped>
.data-page {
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

.chart-card {
  margin-bottom: 20px;
}

.chart-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
}

.chart-container {
  width: 100%;
  height: 400px;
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

.raw-data {
  margin: 0;
  padding: 8px;
  background: #f5f7fa;
  border-radius: 4px;
  font-size: 12px;
  max-height: 200px;
  overflow-y: auto;
}
</style>
