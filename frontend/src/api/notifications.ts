import { api } from '@/api/client'

export interface Notification {
  id: string
  portfolio_id: string | null
  kind: 'new_signal' | 'proposal_ready' | 'proposal_stale' | 'limit_breach'
  title: string
  text: string
  payload: Record<string, unknown>
  read_at: string | null
  created_at: string
}

export const notificationsApi = {
  list: () =>
    api
      .get<{ unread: number; results: Notification[] }>('/portfolios/notifications/')
      .then((r) => r.data),
  markRead: (ids?: string[]) =>
    api.post<{ marked: number }>('/portfolios/notifications/', { ids }).then((r) => r.data),
}
