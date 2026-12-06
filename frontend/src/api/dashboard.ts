import { apiGet, apiPost } from './request'
import type { ListResult, SearchGroup } from '@/types/api'
import type { ActivityDTO, DashboardSummaryDTO, NotificationDTO } from '@/types/dashboard'

export function getSummary(): Promise<DashboardSummaryDTO> {
  return apiGet('/dashboard/summary')
}

export function getActivities(): Promise<ActivityDTO[]> {
  return apiGet('/dashboard/activities')
}

export function getNotifications(unread = false): Promise<{ items: NotificationDTO[]; unreadCount: number }> {
  return apiGet('/notifications', { unread })
}

export function markNotificationRead(id: string): Promise<{ items: NotificationDTO[]; unreadCount: number }> {
  return apiPost(`/notifications/${id}/read`)
}

export function searchAll(keyword: string): Promise<{
  keyword: string
  total: number
  groups: SearchGroup[]
}> {
  return apiGet('/search', { q: keyword })
}

export interface NotificationState extends ListResult<NotificationDTO> {
  unreadCount: number
}
