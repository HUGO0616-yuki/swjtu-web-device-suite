/**
 * 反馈 API
 */
import request from './index'

export interface FeedbackItem {
  id: number
  user_id: number
  username: string
  type: string
  content: string
  contact: string
  status: string
  reply: string | null
  replied_by: number | null
  replied_at: string | null
  created_at: string
}

export const feedbackApi = {
  submit(data: { type: string; content: string; contact?: string }) {
    return request.post('/v1/feedback', data)
  },
  list(params?: { page?: number; page_size?: number; status?: string }) {
    return request.get('/v1/feedback', { params })
  },
  reply(feedbackId: number, reply: string) {
    return request.put(`/v1/feedback/${feedbackId}`, { reply })
  }
}

export default feedbackApi
