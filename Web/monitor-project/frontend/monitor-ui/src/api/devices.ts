/**
 * 设备管理相关 API
 */
import request from './index'

export interface Device {
  id: number
  device_id: string
  short_id: string
  name: string
  description?: string
  type?: string
  model?: string
  manufacturer?: string
  status: number
  last_heartbeat_at?: string
  last_online_at?: string
  version?: string
  ip_address?: string
  mac_address?: string
  os_info?: string
  cpu_count?: number
  memory_gb?: number
  created_at: string
  updated_at: string
}

export interface DeviceCreate {
  name: string
  description?: string
  type?: string
  model?: string
  manufacturer?: string
  status?: number
}

export interface DeviceUpdate {
  name?: string
  description?: string
  type?: string
  model?: string
  manufacturer?: string
  status?: number
}

export interface DeviceListParams {
  page?: number
  page_size?: number
  status?: number
  search?: string
}

export interface DeviceListResponse {
  total: number
  page: number
  page_size: number
}

export interface DeviceLocation {
  id: number
  device_id: string
  location_name: string
  address?: string
  latitude: number
  longitude: number
  altitude?: number
  timezone?: string
  is_default: number
  created_at: string
  updated_at: string
}

export interface DeviceWithLocation {
  id: number
  device_id: string
  short_id: string
  name: string
  description?: string
  type?: string
  status: number
  last_heartbeat_at?: string
  last_online_at?: string
  location?: DeviceLocation
}

/**
 * 获取设备列表
 * 注意：后端直接返回数组，不是包装在对象中
 */
export function getDevices(params: DeviceListParams = {}) {
  return request.get<any, Device[]>('/devices/', { params })
}

/**
 * 获取设备详情
 */
export function getDevice(deviceId: string) {
  return request.get<any, Device>(`/devices/${deviceId}`)
}

/**
 * 创建设备
 */
export function createDevice(data: DeviceCreate) {
  return request.post('/devices/', data)
}

/**
 * 更新设备
 */
export function updateDevice(deviceId: string, data: DeviceUpdate) {
  return request.put(`/devices/${deviceId}`, data)
}

/**
 * 删除设备
 */
export function deleteDevice(deviceId: string) {
  return request.delete(`/devices/${deviceId}`)
}

/**
 * 获取设备状态
 */
export function getDeviceStatus(deviceId: string) {
  return request.get(`/devices/${deviceId}/status`)
}

/**
 * 获取设备位置列表（用于地图展示）
 */
export function getDevicesWithLocations() {
  return request.get<any, DeviceWithLocation[]>('/devices/locations')
}

/**
 * 获取指定设备的位置信息
 */
export function getDeviceLocation(deviceId: string) {
  return request.get<any, DeviceLocation>(`/devices/${deviceId}/location`)
}

/**
 * 设备API对象（用于兼容性）
 */
export const devicesApi = {
  getDevices,
  getDevice,
  createDevice,
  updateDevice,
  deleteDevice,
  getDeviceStatus,
  getDevicesWithLocations,
  getDeviceLocation,
  listDevices: getDevices
}
