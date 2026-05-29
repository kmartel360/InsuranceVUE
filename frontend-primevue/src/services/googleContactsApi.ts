import { api } from '@/services/api'

export interface GoogleContactEmail {
  value: string
  type: string
}

export interface GoogleContactPhone {
  value: string
  type: string
}

export interface GoogleContact {
  id: number
  google_resource_name: string
  display_name: string | null
  given_name: string | null
  family_name: string | null
  organization: string | null
  photo_url: string | null
  emails: GoogleContactEmail[]
  phone_numbers: GoogleContactPhone[]
  synced_at: string | null
  match_status: 'pending' | 'approved' | 'rejected'
  match_score: number | null
  matched_client_id: string | null
  matched_client_name: string | null
}

export interface ContactMatchCandidate {
  customer_code: string
  name: string
  company_name: string | null
  email: string | null
  phone: string | null
  customer_type: string | null
  score: number
  reasons: string[]
}

export interface SyncResult {
  created: number
  updated: number
  total: number
}

export const googleContactsApi = {
  sync() {
    return api.post<{ success: boolean; data: SyncResult }>('/google-contacts/sync')
  },

  list(params?: {
    status?: 'pending' | 'approved' | 'rejected' | 'all'
    search?: string
    page?: number
    per_page?: number
  }) {
    return api.get<{
      success: boolean
      data: { contacts: GoogleContact[]; total: number; page: number; per_page: number }
    }>('/google-contacts/', { params })
  },

  getMatches(contactId: number) {
    return api.get<{ success: boolean; data: ContactMatchCandidate[] }>(
      `/google-contacts/${contactId}/matches`
    )
  },

  approve(contactId: number, customerCode: string) {
    return api.post<{ success: boolean; data: GoogleContact }>(
      `/google-contacts/${contactId}/approve`,
      { customer_code: customerCode }
    )
  },

  reject(contactId: number) {
    return api.post<{ success: boolean; data: GoogleContact }>(
      `/google-contacts/${contactId}/reject`
    )
  },

  reset(contactId: number) {
    return api.post<{ success: boolean; data: GoogleContact }>(
      `/google-contacts/${contactId}/reset`
    )
  },

  remove(contactId: number) {
    return api.delete(`/google-contacts/${contactId}`)
  },
}
