import { api } from '@/services/api'

export interface CardStats {
  totalClients: number
  activeClients: number
  totalPolicies: number
  activePolicies: number
  openActivities: number
  overdueFollowups: number
}

export interface MonthStats {
  newbusinesspremium: number
  newbusinesscommission: number
  renewalpremium: number
  renewalcommission: number
  totalpremium: number
  totalcommission: number
  period: string
}

export const dashboardApi = {
  getCardStats: (): Promise<CardStats> =>
    api.get<CardStats>('/dashboard/card-stats').then(r => r.data),

  getMonthStats: (month?: string): Promise<MonthStats> =>
    api.get<MonthStats>('/dashboard/stats', {
      params: month ? { month } : {},
    }).then(r => r.data),
}
