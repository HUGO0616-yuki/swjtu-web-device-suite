<template>
  <div class="device-map-page">
    <el-card>
      <template #header>
        <div class="card-header">
          <span>设备地图</span>
          <div class="header-actions">
            <el-button @click="handleBackToList">
              <el-icon><List /></el-icon>
              返回列表
            </el-button>
            <el-button type="primary" @click="refreshMap">
              <el-icon><Refresh /></el-icon>
              刷新
            </el-button>
          </div>
        </div>
      </template>

      <!-- 地图统计 -->
      <div class="map-stats">
        <el-row :gutter="16">
          <el-col :span="6">
            <el-statistic title="总设备数" :value="totalDevices" />
          </el-col>
          <el-col :span="6">
            <el-statistic title="在线设备" :value="onlineDevices">
              <template #suffix>
                <span class="stat-online">在线</span>
              </template>
            </el-statistic>
          </el-col>
          <el-col :span="6">
            <el-statistic title="离线设备" :value="offlineDevices">
              <template #suffix>
                <span class="stat-offline">离线</span>
              </template>
            </el-statistic>
          </el-col>
          <el-col :span="6">
            <el-statistic title="维护中" :value="maintenanceDevices">
              <template #suffix>
                <span class="stat-maintenance">维护中</span>
              </template>
            </el-statistic>
          </el-col>
        </el-row>
      </div>

      <!-- 高德地图容器 -->
      <div id="amap-container" class="amap-container" v-loading="loading"></div>

      <!-- 图例 -->
      <div class="map-legend">
        <div class="legend-title">图例</div>
        <div class="legend-items">
          <div class="legend-item">
            <span class="legend-marker marker-online"></span>
            <span>在线设备</span>
          </div>
          <div class="legend-item">
            <span class="legend-marker marker-offline"></span>
            <span>离线设备</span>
          </div>
          <div class="legend-item">
            <span class="legend-marker marker-maintenance"></span>
            <span>维护中</span>
          </div>
        </div>
      </div>
    </el-card>
  </div>
</template>

<script setup lang="ts">
import { ref, computed, onMounted, onBeforeUnmount } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import { List, Refresh } from '@element-plus/icons-vue'
import { getDevicesWithLocations, type DeviceWithLocation } from '@/api/devices'

// 声明高德地图类型
declare global {
  interface Window {
    AMap: any
  }
}

const router = useRouter()
const loading = ref(false)
const devices = ref<DeviceWithLocation[]>([])

// 地图实例
let map: any = null
let markers: any[] = []

// 统计数据
const totalDevices = computed(() => devices.value.length)
const onlineDevices = computed(() => devices.value.filter(d => d.status === 1).length)
const offlineDevices = computed(() => devices.value.filter(d => d.status === 0).length)
const maintenanceDevices = computed(() => devices.value.filter(d => d.status === 2).length)

// 初始化地图
function initMap() {
  if (!window.AMap) {
    ElMessage.error('高德地图API加载失败')
    return
  }

  // 创建地图实例（中心点设置为成都）
  map = new window.AMap.Map('amap-container', {
    zoom: 12,
    center: [104.0668, 30.5728], // 成都中心
    mapStyle: 'amap://styles/normal',
    viewMode: '3D',
    pitch: 50
  })

  // 添加工具栏
  window.AMap.plugin(['AMap.ToolBar', 'AMap.Scale', 'AMap.ControlBar'], () => {
    map.addControl(new window.AMap.ToolBar())
    map.addControl(new window.AMap.Scale())
    map.addControl(new window.AMap.ControlBar({
      showZoomBar: true,
      showControlButton: true,
      position: {
        right: '10px',
        top: '10px'
      }
    }))
  })
}

// 添加设备标记
function addMarkers() {
  // 清除现有标记
  markers.forEach(marker => marker.setMap(null))
  markers = []

  if (devices.value.length === 0) return

  devices.value.forEach(device => {
    if (!device.location) return

    const { latitude, longitude } = device.location

    // 根据设备状态设置标记样式
    let markerColor = '#999' // 默认灰色（离线）
    if (device.status === 1) markerColor = '#67C23A' // 绿色（在线）
    else if (device.status === 2) markerColor = '#E6A23C' // 橙色（维护中）

    // 创建标记内容
    const content = `
      <div style="
        background-color: ${markerColor};
        width: 24px;
        height: 24px;
        border-radius: 50%;
        border: 2px solid white;
        box-shadow: 0 2px 6px rgba(0,0,0,0.3);
        display: flex;
        align-items: center;
        justify-content: center;
        color: white;
        font-size: 12px;
        font-weight: bold;
      ">📍</div>
    `

    const marker = new window.AMap.Marker({
      position: [longitude, latitude],
      content: content,
      offset: new window.AMap.Pixel(-12, -12),
      title: device.name
    })

    // 添加点击事件
    marker.on('click', () => {
      showDeviceInfo(device)
    })

    marker.setMap(map)
    markers.push(marker)
  })

  // 自动调整视野以包含所有标记
  if (markers.length > 0) {
    map.setFitView(markers, false, [60, 60, 60, 60])
  }
}

// 显示设备信息
function showDeviceInfo(device: DeviceWithLocation) {
  const statusText = device.status === 1 ? '在线' : device.status === 2 ? '维护中' : '离线'
  const statusColor = device.status === 1 ? '#67C23A' : device.status === 2 ? '#E6A23C' : '#F56C6C'

  const content = `
    <div style="padding: 12px; min-width: 200px;">
      <h4 style="margin: 0 0 8px 0; font-size: 16px;">${device.name}</h4>
      <p style="margin: 4px 0; color: #666;"><strong>设备ID:</strong> ${device.short_id}</p>
      <p style="margin: 4px 0; color: #666;"><strong>状态:</strong> <span style="color: ${statusColor}; font-weight: bold;">${statusText}</span></p>
      ${device.location ? `
        <p style="margin: 4px 0; color: #666;"><strong>位置:</strong> ${device.location.location_name}</p>
        <p style="margin: 4px 0; color: #666;"><strong>地址:</strong> ${device.location.address || '-'}</p>
        <p style="margin: 4px 0; color: #666;"><strong>坐标:</strong> ${device.location.latitude.toFixed(4)}, ${device.location.longitude.toFixed(4)}</p>
      ` : ''}
      <p style="margin: 4px 0; color: #999; font-size: 12px;">点击查看详情</p>
    </div>
  `

  const infoWindow = new window.AMap.InfoWindow({
    content: content,
    offset: new window.AMap.Pixel(0, -30)
  })

  infoWindow.open(map, [device.location!.longitude, device.location!.latitude])

  // 点击信息窗格跳转到设备详情
  infoWindow.on('open', () => {
    const dom = infoWindow.getContentDom()
    if (dom) {
      dom.style.cursor = 'pointer'
      dom.onclick = () => {
        router.push({ name: 'Devices', query: { deviceId: device.device_id } })
      }
    }
  })
}

// 获取设备位置数据
async function fetchDevicesWithLocations() {
  loading.value = true
  try {
    const data = await getDevicesWithLocations()
    // 过滤出有位置信息的设备
    devices.value = data.filter(d => d.location !== undefined && d.location !== null)
    addMarkers()
  } catch (error: any) {
    ElMessage.error(error.message || '获取设备位置数据失败')
  } finally {
    loading.value = false
  }
}

// 刷新地图
function refreshMap() {
  fetchDevicesWithLocations()
}

// 返回列表
function handleBackToList() {
  router.push({ name: 'Devices' })
}

// 加载高德地图API
function loadAMapScript() {
  return new Promise<void>((resolve, reject) => {
    if (window.AMap) {
      resolve()
      return 
    }

    const script = document.createElement('script')
    script.type = 'text/javascript'
    // 这里使用测试用的key，实际使用时需要在高德开放平台申请
    script.src = 'https://webapi.amap.com/maps?v=2.0&key=c89d789bdb8013b65d0736cd28d2753f'
    script.onload = () => resolve()
    script.onerror = () => reject(new Error('高德地图API加载失败'))
    document.head.appendChild(script)
  })
}

onMounted(async () => {
  try {
    // 加载高德地图API
    await loadAMapScript()

    // 初始化地图
    initMap()

    // 获取设备数据
    await fetchDevicesWithLocations()
  } catch (error: any) {
    ElMessage.error(error.message || '地图初始化失败')
  }
})

onBeforeUnmount(() => {
  // 清理标记
  markers.forEach(marker => marker.setMap(null))
  markers = []
  if (map) {
    map.destroy()
    map = null
  }
})
</script>

<style scoped>
.device-map-page {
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

.map-stats {
  margin-bottom: 20px;
  padding: 16px;
  background-color: #f5f7fa;
  border-radius: 4px;
}

.stat-online {
  color: #67C23A;
  font-size: 14px;
}

.stat-offline {
  color: #F56C6C;
  font-size: 14px;
}

.stat-maintenance {
  color: #E6A23C;
  font-size: 14px;
}

.amap-container {
  width: 100%;
  height: 600px;
  border-radius: 4px;
  overflow: hidden;
  position: relative;
}

.map-legend {
  position: absolute;
  bottom: 20px;
  left: 20px;
  background-color: white;
  padding: 12px 16px;
  border-radius: 4px;
  box-shadow: 0 2px 8px rgba(0, 0, 0, 0.15);
  z-index: 999;
}

.legend-title {
  font-weight: bold;
  margin-bottom: 8px;
  font-size: 14px;
}

.legend-items {
  display: flex;
  flex-direction: column;
  gap: 6px;
}

.legend-item {
  display: flex;
  align-items: center;
  gap: 8px;
  font-size: 13px;
}

.legend-marker {
  width: 16px;
  height: 16px;
  border-radius: 50%;
  border: 2px solid white;
  box-shadow: 0 1px 3px rgba(0, 0, 0, 0.2);
}

.marker-online {
  background-color: #67C23A;
}

.marker-offline {
  background-color: #F56C6C;
}

.marker-maintenance {
  background-color: #E6A23C;
}
</style>
