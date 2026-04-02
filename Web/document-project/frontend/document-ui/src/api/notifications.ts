import request from './index'

export interface NotificationItem {
  id: string
  type: 'approval' | 'approval_pending'
  title: string
  content: string
  document_id?: number
  action?: string
  created_at: string
  is_read: boolean
}

export const notificationsApi = {
  list(limit = 20) {
    return request.get<any, { items: NotificationItem[]; total: number; unread_count: number }>('/v1/notifications', {
      params: { limit }
    })
  },

  unreadCount() {
    return request.get<any, { unread_count: number }>('/v1/notifications/unread-count')
  },

  markRead(notificationId?: string) {
    return request.post<any, { unread_count: number }>('/v1/notifications/read', {
      notification_id: notificationId
    })
  }
}

export default notificationsApi
