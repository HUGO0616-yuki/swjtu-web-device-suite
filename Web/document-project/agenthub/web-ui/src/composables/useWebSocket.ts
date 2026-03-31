import { ref, onMounted, onUnmounted } from 'vue'
import { WS_BASE_URL } from '../env'

interface WSMessage {
  event: string
  data: Record<string, unknown>
}

export function useWebSocket() {
  const connected = ref(false)
  const lastEvent = ref<WSMessage | null>(null)
  const listeners = new Map<string, (data: Record<string, unknown>) => void>()
  let ws: WebSocket | null = null
  let reconnectTimer: ReturnType<typeof setTimeout> | null = null

  function connect() {
    if (ws && ws.readyState === WebSocket.OPEN) return

    ws = new WebSocket(`${WS_BASE_URL}/api/v1/ws/live`)

    ws.onopen = () => {
      connected.value = true
      ws?.send(JSON.stringify({
        type: 'subscribe',
        channels: ['sessions', 'tasks', 'health'],
      }))
    }

    ws.onmessage = (event) => {
      try {
        const msg: WSMessage = JSON.parse(event.data)
        lastEvent.value = msg
        const handler = listeners.get(msg.event)
        if (handler) handler(msg.data)
      } catch {
        // ignore parse errors
      }
    }

    ws.onclose = () => {
      connected.value = false
      scheduleReconnect()
    }

    ws.onerror = () => {
      connected.value = false
    }
  }

  function disconnect() {
    if (reconnectTimer) clearTimeout(reconnectTimer)
    ws?.close()
    ws = null
    connected.value = false
  }

  function scheduleReconnect() {
    if (reconnectTimer) clearTimeout(reconnectTimer)
    reconnectTimer = setTimeout(() => connect(), 3000)
  }

  function on(event: string, handler: (data: Record<string, unknown>) => void) {
    listeners.set(event, handler)
  }

  function off(event: string) {
    listeners.delete(event)
  }

  onMounted(() => connect())
  onUnmounted(() => disconnect())

  return { connected, lastEvent, on, off, connect, disconnect }
}
