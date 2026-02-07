<template>
  <div class="dashboard">
    <el-row :gutter="20">
      <el-col :span="6">
        <el-card class="stat-card">
          <div class="stat-content">
            <div class="stat-icon online">
              <el-icon><Monitor /></el-icon>
            </div>
            <div class="stat-info">
              <p class="stat-value">{{ stats.online }}</p>
              <p class="stat-label">在线设备</p>
            </div>
          </div>
        </el-card>
      </el-col>

      <el-col :span="6">
        <el-card class="stat-card">
          <div class="stat-content">
            <div class="stat-icon offline">
              <el-icon><Monitor /></el-icon>
            </div>
            <div class="stat-info">
              <p class="stat-value">{{ stats.offline }}</p>
              <p class="stat-label">离线设备</p>
            </div>
          </div>
        </el-card>
      </el-col>

      <el-col :span="6">
        <el-card class="stat-card">
          <div class="stat-content">
            <div class="stat-icon alert">
              <el-icon><Bell /></el-icon>
            </div>
            <div class="stat-info">
              <p class="stat-value">{{ stats.alerts }}</p>
              <p class="stat-label">告警数量</p>
            </div>
          </div>
        </el-card>
      </el-col>

      <el-col :span="6">
        <el-card class="stat-card">
          <div class="stat-content">
            <div class="stat-icon process">
              <el-icon><Cpu /></el-icon>
            </div>
            <div class="stat-info">
              <p class="stat-value">{{ stats.processes }}</p>
              <p class="stat-label">运行进程</p>
            </div>
          </div>
        </el-card>
      </el-col>
    </el-row>

    <el-row :gutter="20" style="margin-top: 20px">
      <el-col :span="12">
        <el-card header="设备状态分布">
          <div ref="chartRef" style="width: 100%; height: 300px"></div>
        </el-card>
      </el-col>

      <el-col :span="12">
        <el-card header="最近告警">
          <el-table :data="recentAlerts" style="width: 100%">
            <el-table-column prop="device_name" label="设备" width="120" />
            <el-table-column prop="alert_title" label="告警" />
            <el-table-column prop="alert_at" label="时间" width="160">
              <template #default="{ row }">
                {{ formatRelativeTime(row.alert_at) }}
              </template>
            </el-table-column>
          </el-table>
        </el-card>
      </el-col>
    </el-row>
  </div>
</template>

<script setup lang="ts">
import { ref, onMounted } from 'vue'
import * as echarts from 'echarts'
import { formatRelativeTime } from '@/utils'

const chartRef = ref<HTMLElement>()

const stats = ref({
  online: 0,
  offline: 0,
  alerts: 0,
  processes: 0
})

const recentAlerts = ref<any[]>([])

onMounted(() => {
  // 模拟数据
  stats.value = {
    online: 35,
    offline: 5,
    alerts: 12,
    processes: 120
  }

  recentAlerts.value = [
    { device_name: 'DEV-A7B4', alert_title: '进程崩溃', alert_at: '2026-01-13T15:30:00Z' },
    { device_name: 'DEV-C3D8', alert_title: '设备离线', alert_at: '2026-01-13T15:25:00Z' },
    { device_name: 'DEV-E9F2', alert_title: 'CPU过高', alert_at: '2026-01-13T15:20:00Z' }
  ]

  // 初始化图表
  if (chartRef.value) {
    const chart = echarts.init(chartRef.value)
    chart.setOption({
      tooltip: {
        trigger: 'item'
      },
      legend: {
        orient: 'vertical',
        left: 'left'
      },
      series: [
        {
          name: '设备状态',
          type: 'pie',
          radius: '70%',
          data: [
            { value: stats.value.online, name: '在线' },
            { value: stats.value.offline, name: '离线' }
          ],
          emphasis: {
            itemStyle: {
              shadowBlur: 10,
              shadowOffsetX: 0,
              shadowColor: 'rgba(0, 0, 0, 0.5)'
            }
          }
        }
      ]
    })
  }
})
</script>

<style scoped>
.dashboard {
  width: 100%;
}

.stat-card {
  cursor: pointer;
  transition: all 0.3s;
}

.stat-card:hover {
  transform: translateY(-5px);
  box-shadow: 0 4px 20px rgba(0, 0, 0, 0.15);
}

.stat-content {
  display: flex;
  align-items: center;
  gap: 20px;
}

.stat-icon {
  width: 60px;
  height: 60px;
  border-radius: 10px;
  display: flex;
  justify-content: center;
  align-items: center;
  font-size: 28px;
  color: #fff;
}

.stat-icon.online {
  background: linear-gradient(135deg, #67c23a 0%, #85ce61 100%);
}

.stat-icon.offline {
  background: linear-gradient(135deg, #f56c6c 0%, #f78989 100%);
}

.stat-icon.alert {
  background: linear-gradient(135deg, #e6a23c 0%, #ebb563 100%);
}

.stat-icon.process {
  background: linear-gradient(135deg, #409eff 0%, #66b1ff 100%);
}

.stat-info {
  flex: 1;
}

.stat-value {
  font-size: 28px;
  font-weight: bold;
  color: #333;
  margin-bottom: 5px;
}

.stat-label {
  font-size: 14px;
  color: #999;
  margin: 0;
}
</style>
