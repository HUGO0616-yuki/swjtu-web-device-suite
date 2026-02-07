/**
 * 工具函数
 */

/**
 * 格式化日期时间
 */
export function formatDateTime(dateStr: string): string {
  if (!dateStr) return '-'
  const date = new Date(dateStr)
  return date.toLocaleString('zh-CN', {
    year: 'numeric',
    month: '2-digit',
    day: '2-digit',
    hour: '2-digit',
    minute: '2-digit',
    second: '2-digit',
    hour12: false
  })
}

/**
 * 格式化相对时间
 */
export function formatRelativeTime(dateStr: string): string {
  if (!dateStr) return '-'
  const date = new Date(dateStr)
  const now = new Date()
  const diff = now.getTime() - date.getTime()

  const seconds = Math.floor(diff / 1000)
  const minutes = Math.floor(seconds / 60)
  const hours = Math.floor(minutes / 60)
  const days = Math.floor(hours / 24)

  if (seconds < 60) return '刚刚'
  if (minutes < 60) return `${minutes}分钟前`
  if (hours < 24) return `${hours}小时前`
  if (days < 7) return `${days}天前`
  return formatDateTime(dateStr)
}

/**
 * 设备状态映射
 */
export const deviceStatusMap: Record<number, { text: string; color: string }> = {
  0: { text: '离线', color: 'danger' },
  1: { text: '在线', color: 'success' },
  2: { text: '维护中', color: 'info' }
}

/**
 * 告警严重程度映射
 */
export const alertSeverityMap: Record<number, { text: string; color: string }> = {
  1: { text: '信息', color: 'info' },
  2: { text: '警告', color: 'warning' },
  3: { text: '严重', color: 'danger' },
  4: { text: '紧急', color: 'danger' }
}

/**
 * 告警状态映射
 */
export const alertStatusMap: Record<number, { text: string; color: string }> = {
  0: { text: '未处理', color: 'danger' },
  1: { text: '已确认', color: 'warning' },
  2: { text: '已解决', color: 'success' }
}

/**
 * 防抖函数
 */
export function debounce<T extends (...args: any[]) => any>(
  func: T,
  wait: number
): (...args: Parameters<T>) => void {
  let timeout: ReturnType<typeof setTimeout> | null = null
  return function (this: any, ...args: Parameters<T>) {
    if (timeout) clearTimeout(timeout)
    timeout = setTimeout(() => {
      func.apply(this, args)
    }, wait)
  }
}

/**
 * 节流函数
 */
export function throttle<T extends (...args: any[]) => any>(
  func: T,
  wait: number
): (...args: Parameters<T>) => void {
  let timeout: ReturnType<typeof setTimeout> | null = null
  return function (this: any, ...args: Parameters<T>) {
    if (!timeout) {
      timeout = setTimeout(() => {
        timeout = null
        func.apply(this, args)
      }, wait)
    }
  }
}
