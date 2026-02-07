/**
 * WebSocket连接管理
 * 用于接收实时告警通知
 */
import { ref, onUnmounted } from 'vue'
import { ElNotification } from 'element-plus'

export interface WebSocketMessage {
  type: string
  data: any
  timestamp?: string
}

export interface AlertNotification {
  id: number
  alert_id: string
  subject: string
  content: string
  severity?: string
}

export function useWebSocket() {
  const ws = ref<WebSocket | null>(null)
  const isConnected = ref(false)
  const reconnectAttempts = ref(0)
  const maxReconnectAttempts = 5
  const reconnectDelay = 3000

  let reconnectTimer: number | null = null

  const getWsUrl = () => {
    const apiBase = import.meta.env.VITE_API_BASE_URL || 'http://localhost:8000/api/v1'
    // 移除 /api/v1 后缀，因为下面会自己添加
    const baseUrl = apiBase.replace('/api/v1', '')
    const wsProtocol = baseUrl.startsWith('https') ? 'wss' : 'ws'
    const wsHost = baseUrl.replace(/^https?:\/\//, '')
    return `${wsProtocol}://${wsHost}/api/v1/ws/notifications`
  }

  const connect = () => {
    const token = localStorage.getItem('access_token')
    if (!token) {
      console.log('[WebSocket] 未登录，跳过连接')
      return
    }

    if (ws.value?.readyState === WebSocket.OPEN) {
      console.log('[WebSocket] 已连接')
      return
    }

    const wsUrl = `${getWsUrl()}?token=${token}`
    console.log('[WebSocket] 正在连接...')

    try {
      ws.value = new WebSocket(wsUrl)

      ws.value.onopen = () => {
        console.log('[WebSocket] 连接成功')
        isConnected.value = true
        reconnectAttempts.value = 0
      }

      ws.value.onmessage = (event) => {
        try {
          const message: WebSocketMessage = JSON.parse(event.data)
          handleMessage(message)
        } catch (e) {
          console.error('[WebSocket] 消息解析失败:', e)
        }
      }

      ws.value.onclose = (event) => {
        console.log('[WebSocket] 连接关闭:', event.code, event.reason)
        isConnected.value = false

        // 非正常关闭时尝试重连
        if (event.code !== 1000 && event.code !== 4001) {
          scheduleReconnect()
        }
      }

      ws.value.onerror = (error) => {
        console.error('[WebSocket] 连接错误:', error)
        isConnected.value = false
      }
    } catch (error) {
      console.error('[WebSocket] 创建连接失败:', error)
    }
  }

  const handleMessage = (message: WebSocketMessage) => {
    console.log('[WebSocket] 收到消息:', message.type)

    switch (message.type) {
      case 'notification':
      case 'alert':
        showAlertNotification(message.data)
        break
      case 'device_status':
        // 设备状态更新
        console.log('[WebSocket] 设备状态更新:', message.data)
        break
      case 'command_result':
        // 指令执行结果
        console.log('[WebSocket] 指令执行结果:', message.data)
        break
      default:
        console.log('[WebSocket] 未知消息类型:', message.type)
    }
  }

  const showAlertNotification = (data: AlertNotification) => {
    const severityMap: Record<string, 'success' | 'warning' | 'info' | 'error'> = {
      emergency: 'error',
      critical: 'error',
      warning: 'warning',
      info: 'info'
    }

    ElNotification({
      title: data.subject || '告警通知',
      message: data.content || '收到新的告警',
      type: severityMap[data.severity || 'warning'] || 'warning',
      duration: 5000,
      position: 'top-right'
    })
  }

  const scheduleReconnect = () => {
    if (reconnectAttempts.value >= maxReconnectAttempts) {
      console.log('[WebSocket] 达到最大重连次数，停止重连')
      return
    }

    if (reconnectTimer) {
      clearTimeout(reconnectTimer)
    }

    reconnectAttempts.value++
    console.log(`[WebSocket] ${reconnectDelay/1000}秒后尝试重连 (${reconnectAttempts.value}/${maxReconnectAttempts})`)

    reconnectTimer = window.setTimeout(() => {
      connect()
    }, reconnectDelay)
  }

  const disconnect = () => {
    if (reconnectTimer) {
      clearTimeout(reconnectTimer)
      reconnectTimer = null
    }

    if (ws.value) {
      ws.value.close(1000, 'User disconnect')
      ws.value = null
    }
    isConnected.value = false
  }

  const send = (data: any) => {
    if (ws.value?.readyState === WebSocket.OPEN) {
      ws.value.send(JSON.stringify(data))
    } else {
      console.warn('[WebSocket] 连接未就绪，无法发送消息')
    }
  }

  onUnmounted(() => {
    disconnect()
  })

  return {
    isConnected,
    connect,
    disconnect,
    send
  }
}
